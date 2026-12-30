"""No live services. Keep failed reconstructions and superseding revisions separate."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, disputes as d, exploration, lean_loop, team, verification as v
from pwo.common import Stop, read, write


class Recovery(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.issue = dict(status="CONFLICT", remaining="leaked construction")
        self.original = dict(test="original problem", proposal=dict(status="DERIVED", argument="proof"))
        name = "bound"
        digest = exploration._hash([name,self.original,"independent",self.issue])[:16]
        self.base = self.root/d.BASE/name/("independent-"+digest)
        self.record = dict(original=self.original, channel="independent", conflict=self.issue,
                           disputed_check={})
        write(self.base/"input.json", self.record)
        for i in range(1,5):
            lean_loop._save(self.base/str(i)/"objection.json",
                            dict(fingerprint=str(i), check=dict(comparison=self.issue)))
        write(self.base/"status.json",dict(status="STALLED",attempt=4))
        self.calls = []
        for mock in (patch.object(agents,"auth"), patch.object(agents,"ask",side_effect=self.answer),
                     patch.object(v,"findings",return_value={"independent":{}})):
            mock.start()
            self.addCleanup(mock.stop)

    def answer(self,role,folder,task,model,*args):
        self.calls.append(role)
        if role == "conflict-repair":
            self.assertIn("recovery",task)
            return dict(scope="NARROWED", change="assume product",diagnosis="example",
                        test="determine optimum",argument="private "+folder.name,impact="new",limitation="none")
        if role == "conflict-audit":
            return dict(verdict="ACCEPT",scope="NARROWED",argument="robust",impact="new",limitation="none")
        if role == "math-statement":
            self.assertEqual(set(task),{"question","instructions"})
            self.assertNotIn("private",str(task))
            return dict(model="model", assumptions="product",claim="optimum")
        if role == "math-reconstruction":
            self.assertEqual(set(task),{"problem"})
            return dict(status="DERIVED",statement="value",argument="fresh",check="cases",remaining="none")
        self.assertEqual(role,"math-comparison")
        return dict(status="MATCH",scope="product",analysis="checked",remaining="none")

    def resolve(self):
        return d.resolve(self.root,"bound",self.original,"independent",self.issue)

    def test_stalled_upgrade_reconstructs_in_isolation_once(self):
        result = self.resolve()
        self.assertEqual(result["status"],"NARROWED")
        self.assertEqual(result["attempt"],5)
        self.assertEqual(self.calls.count("math-reconstruction"),1)
        self.assertEqual(self.calls.count("conflict-audit"),len(team.TRIO))
        self.assertEqual(self.resolve(),result)
        self.assertEqual(self.calls.count("conflict-repair"),1)
        self.assertTrue((self.base/"4/objection.json").is_file())
        self.assertEqual([key for key,_ in v._results(self.root)],[result["revision"]])

    def test_fresh_reconstruction_still_requires_match_and_is_bounded(self):
        with patch.object(d,"_match",return_value={"comparison":self.issue}):
            result = self.resolve()
            self.assertEqual(result["status"],"STALLED")
            self.assertEqual(result["attempt"],6)
            self.assertEqual(self.resolve(),result)
        self.assertEqual(self.calls.count("conflict-repair"),2)
        self.assertFalse(list(v._results(self.root)))

    def test_sibling_requires_fresh_audit_without_duplicate_proof(self):
        other = self.base.parent/"formalization-abc"
        fix = self.answer("conflict-repair",other,{"recovery":True},"astra")
        self.calls.clear()
        write(other/"input.json",dict(original=self.original))
        lean_loop._save(other/"2/repair.json",fix)
        write(other/"status.json",dict(channel="formalization",attempt=2,revision="sibling"))
        author = dict(status="DERIVED",argument=fix["argument"],impact="new",limitation="none")
        audits = {k:dict(verdict="ACCEPT",scope="NARROWED",limitation="none") for k in team.TRIO}
        d._publish(self.root,"sibling",dict(test=fix["test"],proposal=author),audits,"bound",fix)
        # A receipt alone is insufficient. Neither an unchecked reconstruction
        # nor a split audit can close the independent dispute.
        self.assertIsNone(d._reuse(self.root,self.base,"bound",self.record,{}))
        def findings(root,key,record):
            if key == "sibling":
                return dict(independent=dict(comparison=dict(status="MATCH"),reconstruction=author))
            return dict(independent={})
        with patch.object(v,"findings",side_effect=findings):
            denied = dict(audits,opus=dict(audits["opus"],verdict="REVISE"))
            with patch.object(d,"_challenge",return_value=denied):
                self.assertIsNone(d._reuse(self.root,self.base,"bound",self.record,{}))
            result = self.resolve()
        self.assertTrue(result["reused"])
        self.assertEqual(result["revision"],"sibling")
        self.assertEqual(self.calls,["conflict-audit"]*len(team.TRIO))

    def test_initial_timeout_and_invalid_json_recover_without_sharing_output(self):
        problem = dict(model="finite", assumptions="finite",claim="value")
        timeout = subprocess.TimeoutExpired(["secret"],3600)
        with patch.object(agents,"ask",side_effect=[timeout, Stop("invalid JSON"),problem]) as ask:
            self.assertEqual(v._step(self.root,"claim",self.original,"statement",run=True),problem)
            self.assertNotIn("secret",str(ask.call_args))
        with patch.object(agents,"ask",side_effect=timeout) as ask:
            with self.assertRaises(subprocess.TimeoutExpired):
                v._step(self.root,"other",self.original,"statement",run=True)
            self.assertEqual(ask.call_count,2)
