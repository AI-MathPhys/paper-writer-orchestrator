from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch
import os

from pwo import agents, exploration, lean_index as idx, lean_loop as loop, mathlib_support as ml, verification as v
from pwo.common import Stop, read, write


class ProofReuse(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.code = ("-- theorem fake : False := by sorry\n"
                     "/- lemma hidden : False := by sorry -/\n"
                     "lemma finite_marginal' (p : ℝ) :\n  p = p := by rfl\n"
                     "theorem sum_mass : let x := 1; x = 1 := by rfl\n"
                     "theorem budget_marginal (p : ℝ) : p = p := by rfl\n")
        self.docs = {"lean/F.lean":self.code, "lean/lean-toolchain":ml.PIN}
        self.source = ("dag-cert", "a"*40, self.docs)
        self.record = dict(test="finite budget marginal", proposal=dict(status="DERIVED", impact="finite budget"))
        self.draft = dict(kind="partial", source="import Std\ntheorem part : True := by trivial",
                          declarations=["part"], remaining="goal", correspondence="helper")

    def test_candidates_keep_pinned_location_and_hypotheses(self):
        rows = list(idx.declarations(*self.source))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["name"], "finite_marginal'")
        self.assertTrue(rows[0]["link"].endswith("a"*40+"/lean/F.lean#L3"))
        self.assertNotIn("by rfl", str(rows))
        self.assertIn("x = 1", rows[1]["statement"])
        self.assertEqual(rows[0]["toolchain"], ml.PIN)
        self.assertFalse(idx.search({"declarations":rows}, "finite marginal", "other")[0]["pin_matches"])
        self.assertFalse(idx._wanted("lean/.lake/packages/vendor/File.lean"))
        self.assertFalse(idx._wanted("../other/Untrusted.lean"))
        self.assertFalse(idx.search({"declarations":rows}, "unrelated chirality", ml.PIN))

    def test_github_pinned_blobs_no_execution(self):
        def api(endpoint, payload=None):
            if endpoint.endswith("/commits/HEAD"):
                return {"sha":"b"*40}
            if "git/trees" in endpoint:
                self.assertIn("b"*40, endpoint)
                return dict(tree=[dict(path="lean/T.lean", type="blob", mode="100644", size=400,sha="c"*40),
                                  dict(path="not.lean", type="blob", mode="120000", size=1,sha="x")])
            self.assertEqual(endpoint, "graphql")
            self.assertIn("c"*40, payload["query"])
            return dict(data=dict(repository=dict(f0=dict(text=self.code,isTruncated=False))))
        with patch.object(idx,"_gh",side_effect=api):
            self.assertEqual(idx.github("dag-cert")[2], {"lean/T.lean":self.code})
            with self.assertRaises(Stop):
                idx.github("../another-org")
        with patch.object(idx, "_gh", side_effect=[{"sha":"b"*40},dict(truncated=True)]):
            with self.assertRaises(Stop):
                idx.github("dag-cert")

    def index(self):
        args = SimpleNamespace(project=self.root, github=True, checkout=[], repo=["dag-cert"])
        with patch.object(idx,"github",return_value=self.source):
            self.assertEqual(idx.command(args),0)

    def test_index_precedes_initial_agent_and_does_not_rebill_existing_seed(self):
        self.index()
        with patch.object(agents,"auth"), patch.object(agents,"ask",return_value=self.draft) as ask:
            seed = v._step(self.root,"bound",self.record,"lean",run=True)
            resources = ask.call_args.args[2]["resources"]
            self.assertIn("budget_marginal", str(resources))
            self.assertNotIn("by rfl", str(resources))
            self.assertEqual(seed["_support"],resources)
            self.assertEqual(seed, v._step(self.root,"bound",self.record,"lean",run=True))
            self.assertEqual(ask.call_count,1)
        data = read(self.root/idx.INDEX)
        data["index"]["declarations"][0]["statement"] = "tamper"
        write(self.root/idx.INDEX,data)
        with self.assertRaises(Stop):
            idx.candidates(self.root,self.record,ml.PIN)

    def test_upgrading_does_not_discard_std_proof(self):
        with patch.object(agents,"auth"), patch.object(agents,"ask",return_value=self.draft) as ask:
            old = v._step(self.root,"bound",self.record,"lean",run=True)
            self.index()
            seed = v._step(self.root,"bound",self.record,"lean",run=True)
            self.assertEqual(ask.call_count,1)
        self.assertEqual(seed["source"],old["source"])
        self.assertNotEqual(loop.directory(self.root,seed,ml.PIN),loop.directory(self.root,old,ml.PIN))

    def test_mathlib_prefix_and_untrusted_library_rejected(self):
        profile = dict(library="fake", names=["prior"], foundation="theorem prior : True := by trivial")
        draft = ml.extend(self.draft, profile)
        self.assertTrue(draft["source"].startswith(ml.HEADER))
        self.assertEqual(draft["source"].count("import Std"),0)
        self.assertEqual(draft["declarations"],["prior","part"])
        self.assertEqual(ml.extend(self.draft,{}),self.draft)
        with self.assertRaises(Stop):
            ml.environment("../invalid")
        write(self.root/ml.CONFIG,dict(library="bad"))
        with self.assertRaises(Stop):
            ml.context(self.root,"other")
        with self.assertRaises(Stop):
            ml.context(self.root,ml.PIN)

    def test_shared_helpers_alone_cannot_certify_new_theorem(self):
        profile = dict(library="test", names=["prior"], foundation="theorem prior : True := by trivial",
                       imports=ml.MODULES)
        proof = dict(self.draft,_support=profile)
        def review(role,folder,packet,model):
            if role == "lean-coverage":
                return dict(verdict="EXACT",theorems=["prior"],coverage="helper",advanced=False,
                            remaining="none",next_step="none")
            return dict(kind="proof", edits=[], add=[],remove=[],correspondence="helper",remaining="none")
        with patch.object(agents,"auth"), patch.object(agents,"ask",side_effect=review), \
             patch.object(loop,"compile_proof",return_value=dict(passed=True, theorems=["prior","part"])) as compiler:
            result = loop.drive(self.root,"claim",self.record,proof,ml.PIN,lambda:False)
            self.assertEqual(result["status"],"STALLED")
            self.assertEqual(compiler.call_args.kwargs["library"],"test")

    @skipUnless(os.environ.get("PWO_MATHLIB_TEST"),"Requires a registered Mathlib project")
    def test_real_profile(self):
        profile = ml.context(Path(os.environ["PWO_MATHLIB_TEST"]).resolve(), ml.PIN)
        self.assertTrue(profile["library"])
        draft = ml.extend(dict(self.draft, source="import Std\ntheorem part (x : ℝ) (h : 0 ≤ x) : 0 ≤ x+1 := by linarith"),profile)
        result = loop.compile_proof(draft,ml.PIN,library=profile["library"])
        self.assertTrue(result["passed"],result.get("diagnostics"))
        self.assertIn("part",result["theorems"])
        draft["source"] += "\n#eval 40 + 2"
        self.assertFalse(loop.compile_proof(draft,ml.PIN,library=profile["library"])["passed"])
