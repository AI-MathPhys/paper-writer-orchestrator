from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import synthesis as syn, unification as u, translation
from pwo.common import Stop, read, write


class Unification(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        write(self.root/"project.json",{})
        self.snapshot = dict(campaign="test",charter={},evidence={
            "positive":dict(finding="Frontier"),"other":dict(finding="Classification"),
            "guard":dict(finding="Failed control")},current_science={"id":"snapshot"})
        self.base = dict(thesis="Existing question",alternative="Alternative",connections="Distinct",
                         sections=["Opening"],recommendation="Study",blockers=[],
                         placements=dict(F001=["SUPPLEMENT","Negative result"],F002=["COMPANION","Test"],
                                         F003=["MAIN","Theorem"]))
        self.stages = []
        self.pass_after = 1
        self.calls = 0
        self.choice = "UNIFY"
        self.ids = ["F002","F003"]
        for p in [patch.object(syn.strategy,"snapshot",return_value=self.snapshot),
                  patch.object(syn.team,"MILESTONE_PANEL",("astra","neon","opus")),
                  patch.object(syn,"_send",side_effect=self.send)]:
            p.start()
            self.addCleanup(p.stop)

    def send(self,model,text):
        self.calls+=1
        if u.MISSION not in text:
            return self.base
        self.assertIn("Failed control",text)
        if u.FORM in text:
            self.stages.append("specialist")
            return dict(analysis="Model",prediction="Check",limitation="Finite",sources=self.ids,
                        test="Matched",rival="Baseline",falsifier="Tie",why="Mechanism")
        if u.DERIVE in text:
            if "derive" in self.stages:
                self.assertIn("Fix the gap",text)
            self.stages.append("derive")
            return dict(status="BRIDGE",claim="Unified",argument="Proof",scope="Finite",
                        prediction="Check",sources=self.ids)
        if u.CHECK in text:
            ok = self.stages.count("derive")>=self.pass_after
            return dict(status="PASS" if ok else "REPAIR",analysis="Checked",
                        correction="Fix the gap",progress=False)
        self.assertIn(u.VOTE,text)
        self.stages.append(model)
        return dict(decision=self.choice,reason="Scientific reason",thesis="One question",
                    new_insight="Mechanism",risk="Uncertain",next_test="Counterexample",
                    basis="SHARED" if self.choice=="UNIFY" else "INDEPENDENT", progress=False,
                    sections=["Unified"],sources=self.ids,changes={"F002":["SUPPLEMENT","Boundary"]})

    def test_unify_repair_reuse_and_signed_handoff(self):
        self.pass_after = 2
        folder = syn.run(self.root,live=True)
        self.assertEqual(6,self.stages.count("specialist"))
        self.assertEqual(2,self.stages.count("neon"))
        result=read(folder/"review.json")
        self.assertEqual("UNIFY",result["unification"]["decision"])
        self.assertTrue((self.root/result["unification"]["path"]/"report.md").is_file())
        plan=syn.writing_plan(self.root)
        self.assertEqual("One question",plan["plan"]["thesis"])
        self.assertEqual({"F001","F002","F003"},set(plan["retained"]))
        self.assertEqual("PASS",plan["unification"]["final_review"]["audit"]["status"])
        count=self.calls
        syn.run(self.root,live=True)
        self.assertEqual(count,self.calls)
        write(self.root/u.CONFIG,dict(question="A",groups={"a":["campaign/positive"],"b":["campaign/other"]}))
        with self.assertRaisesRegex(Stop,"Changed unification"):
            syn.writing_plan(self.root)

    def test_quota_is_an_absence_not_a_vote(self):
        calls=[]
        def send(model,text):
            if model=="neon":
                calls.append(model)
                raise Stop("agy stopped (quota exceeded)")
            return self.send(model,text)
        with patch.object(syn,"_send",side_effect=send):
            result=read(syn.run(self.root,live=True)/"review.json")
            self.assertEqual(["neon"],calls)
            self.assertEqual(result["skipped"],{"neon":"quota"})
            self.assertEqual(list(result["votes"]),["astra","opus"])
            wave=syn.writing_plan(self.root)["unification"]["final_review"]
            self.assertEqual(wave["skipped"],result["skipped"])
            self.assertEqual(list(wave["votes"]),["astra","opus"])
        self.assertFalse(u.team.matches(u.team.FULL_PANEL,wave["votes"],{}))
        self.assertFalse(u.team.matches(u.team.FULL_PANEL,wave["votes"],{"neon":"timeout"}))

    def test_errors_and_single_reviewer_are_not_clearance(self):
        with self.assertRaisesRegex(Stop,"quota exceeded"):
            u.agents._agy_result(b'{"event":"result","result":{"status":"ERROR","error":"RESOURCE_EXHAUSTED"}}')
        self.assertEqual("quota exceeded",u.agents._agy_result(
            b'{"event":"result","result":{"status":"SUCCESS","response":"quota exceeded"}}'))
        def fail(model):
            if model!="astra":
                raise Stop(u.agents.family(model)+" stopped (quota exceeded)")
            return "UNIFY"
        with self.assertRaisesRegex(Stop,"Insufficient independent"):
            u.team.independent(u.team.FULL_PANEL,fail)
        with self.assertRaisesRegex(Stop,"invalid JSON"):
            u.team.independent(u.team.FULL_PANEL,lambda m: self.invalid() if m=="neon" else {})

    def invalid(self):
        raise Stop("agy returned invalid JSON")

    def test_failed_audit_cannot_be_outvoted(self):
        self.pass_after=10
        result = read(syn.run(self.root,live=True)/"review.json")
        self.assertEqual("UNIFICATION_UNRESOLVED",result["status"])
        self.assertEqual(2,len(result["unification"]["waves"]))
        with self.assertRaises(Stop):
            syn.writing_plan(self.root)

    def test_split_preserves_research_and_original_placement(self):
        self.choice="SPLIT"
        syn.run(self.root,live=True)
        plan=syn.writing_plan(self.root)
        self.assertEqual("SPLIT",plan["unification"]["decision"])
        self.assertEqual("COMPANION",plan["plan"]["placements"]["F002"][0])
        self.assertIn("F001",plan["retained"])

    def test_new_followup_reaches_review_and_invalidates_clearance(self):
        spec=dict(question="Shared mechanism?",groups={"a":["campaign/positive"],"b":["campaign/other"]},
                  followups={"matched":dict(source="frozen study",finding="1/20 paired",scope="Exploratory")})
        write(self.root/u.CONFIG,spec)
        def send(model,text):
            if u.DERIVE in text or u.VOTE in text or u.CHECK in text:
                self.assertIn("1/20 paired",text)
            return self.send(model,text)
        with patch.object(syn,"_send",side_effect=send):
            syn.run(self.root,live=True)
        self.assertEqual(spec["followups"],syn.writing_plan(self.root)["unification"]["followups"])
        spec["followups"]["matched"]["finding"]="No eligible comparisons"
        write(self.root/u.CONFIG,spec)
        with self.assertRaisesRegex(Stop,"Changed unification"):
            syn.writing_plan(self.root)

    def test_group_integrity(self):
        data=syn.inventory(self.root,self.snapshot)
        with self.assertRaises(Stop):
            u.brief(data,dict(groups={"a":["missing"]}))
        packet=u.brief(data,{},self.base)
        for keys in (["F002"],["F001","F999"],self.ids+["manuscript"]):
            with self.assertRaises(Stop):
                u._support(keys,packet)
        self.assertFalse(u.needed({},dict(placements={"F001":["MAIN","Result"]})))

    def test_only_registered_diagnostic_and_explicit_execution(self):
        data=syn.inventory(self.root,self.snapshot)
        job=dict(test="test",rival="rival",falsifier="null",why="test")
        with patch.object(translation,"run",return_value=dict(phase="INFEASIBLE")) as invoke:
            self.assertEqual("DESIGN_ONLY",u.diagnostic(self.root,data,{},job)["phase"])
            spec={"diagnostic":True}
            self.assertEqual("INFEASIBLE",u.diagnostic(self.root,data,spec,job)["phase"])
            invoke.assert_not_called()
            write(self.root/"python-study.json",{})
            write(self.root/"study-data.json",{})
            u.diagnostic(self.root,data,spec,job)
            self.assertEqual({"bridge":True},invoke.call_args.kwargs)
            invoke.side_effect=[dict(phase="ACTIVE"),dict(phase="INFEASIBLE",reason="missing feature")]
            with patch.object(u.time,"sleep") as wait:
                result=u.diagnostic(self.root,data,spec,job)
                wait.assert_called_once_with(10)
                self.assertEqual("missing feature",result["reason"])

    def test_long_review_keeps_theorems_and_diagnostic_in_full(self):
        docs={"F001":"λ"*300000,"F002":"anchored calculation","diagnostic":"control failures"}
        packet=dict(evidence=docs,groups={"one":["F002"],"two":["F001"]})
        def send(model,prompt):
            if "Required page_id " in prompt:
                receipt=prompt.split("Required page_id ")[-1].split(".")[0]
                keys=prompt.split("Required notes keys ")[-1].split(", ")
                return dict(page_id=receipt,notes={k:"note" for k in keys})
            self.assertIn("anchored calculation",prompt)
            self.assertIn("control failures",prompt)
            self.assertIn("note",prompt)
            self.assertLessEqual(len(prompt.encode()),syn.review_packet.LIMIT)
            return {"read":True}
        with patch.object(syn,"_send",side_effect=send):
            row=u.resolution._call(self.root/"synthesis/decision.json","astra",u.VOTE,packet,
                                   lambda value:self.assertTrue(value["read"]))
            self.assertTrue(row["read"])
