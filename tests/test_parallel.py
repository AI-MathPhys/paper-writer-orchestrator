"""Offline integration checks of the independent empirical and conflict lanes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, disputes, parallel, review_context, strategy, team, translation as tr, verification as v
from pwo.common import Stop, digest, read, write


class Parallel(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.record = dict(test="quantity",proposal=dict(status="DERIVED",impact="important",argument="proof"))
        self.issue = dict(status="CONFLICT",remaining="counterexample")
        self.result = dict(charter=dict(question="Which question?",cycle="a"))
        self.bet = dict(direction="bound",domain="sensing",test="new claim",falsifier="tie")

    def test_all_lanes_can_start_without_waiting(self):
        gate = Barrier(6, timeout=5)
        def sync(*args,**kwargs):
            gate.wait()
            return "COMPLETE"
        write(self.root/v.BASE/".running","legacy")
        write(self.root/tr.py.CONFIG,{})
        jobs = [(str(i),self.record,"independent",self.issue) for i in range(3)]
        with patch.object(parallel,"_theory",side_effect=sync), patch.object(tr,"run",side_effect=sync), \
                patch.object(disputes,"pending",return_value=jobs), patch.object(disputes,"resolve",side_effect=sync):
            self.assertEqual(parallel.run(self.root,(self.result,self.bet),public=True),[])
        self.assertEqual((self.root/v.BASE/".running").read_text(),"legacy")

    def test_conflict_correction_requires_reconstruction_and_separate_revision(self):
        attempts = []
        def ask(role,folder,packet,model,retry):
            if role=="conflict-repair":
                attempts.append(model)
                return dict(scope="NARROWED",change="require independence",diagnosis="coupling",
                            test="independent case",argument="proof "+str(len(attempts)),impact="conditional",
                            limitation="original withdrawn")
            self.assertEqual(role,"conflict-audit")
            return dict(verdict="ACCEPT",scope="NARROWED",argument="checked",impact="conditional",limitation="none")
        checks = [dict(comparison=dict(status=status),independent=dict(status="DERIVED"))
                  for status in ("CONFLICT","MATCH")]
        with patch.object(agents,"ask",side_effect=ask),patch.object(v,"findings",return_value={"independent":{}}), \
                patch.object(disputes,"_match",side_effect=checks):
            def run():
                return disputes.resolve(self.root,"bound",self.record,"independent",self.issue)
            row = run()
            self.assertEqual(row["status"],"NARROWED")
            self.assertEqual(run(),row)
        self.assertEqual(attempts,["astra-math","astra-math"])
        [(key,record)] = list(v._results(self.root))
        self.assertEqual(key,row["revision"])
        self.assertEqual(record["revises"],"bound")
        self.assertEqual(record["change"],"require independence")
        self.assertEqual(set(record["audits"]),set(team.TRIO))

    def test_repeated_open_proposal_stalls_without_publishing(self):
        fix = dict(scope="OPEN",change="none",diagnosis="unknown",test="claim",
                   argument="gap",impact="unknown",limitation="missing")
        with patch.object(agents,"ask",return_value=fix),patch.object(v,"findings",return_value={"independent":{}}):
            out=disputes.resolve(self.root,"bound",self.record,"independent",self.issue)
        self.assertEqual(out["status"],"STALLED")
        self.assertFalse(list(v._results(self.root)))

    def test_verification_triggers_repair_without_overwriting_conflict(self):
        def check_step(root,name,record,step,*args,**kwargs):
            return self.issue if step=="compare" else {"status":"DERIVED"}
        with patch.object(v,"_step",side_effect=check_step),patch.object(disputes,"resolve",side_effect=Stop("offline")) as repair:
            v._work(self.root,"bound",self.record,"independent")
        repair.assert_called_once()
        self.assertEqual(read(v._folder(self.root,"bound",self.record)/"reconstruction.json")["status"],"CONFLICT")

    def test_flags_and_safeguards(self):
        for state in (None,{},dict(predictions={"0":True}),dict(predictions={"1":0})):
            with self.assertRaises(Stop):
                tr._flags(state,{0})
        rows=[dict(group=i,gain=.2,guard_excess=h,budget_gap=b) for i,(h,b) in
              enumerate(((0,0),(.01,0),(0,-.02)))]
        summary=tr._score({"0":1,"1":1,"2":1},rows,dict(minimum_gain=.01,budget_tolerance=.005))
        self.assertEqual(summary["predicted_gain"]["meaningful_gains"],1)
        self.assertEqual(summary["predicted_gain"]["safeguards_failed"],2)
        self.assertIsNone(summary["predicted_null"]["mean_gain"])

    def test_trial_freezes_predictions_before_any_score_and_reenters_review(self):
        table = self.root/"study-data.json"
        write(table,[[split,g,i] for split in range(2) for g in (0,1) for i in range(4)])
        write(self.root/tr.py.CONFIG,dict(data_sha256=digest(table),brief="task",schema="group,x"))
        science=dict(studies={},provisional_mathematics={})
        def ask(role,folder,packet,provider,retry):
            if role=="theory-to-experiment":
                return dict(decision="TEST",study="check",addresses=["mechanism"],question="question",
                    why="why",protocol="measure",prediction="useful",rival="strong",falsifier="tie",
                    checks="paired",mechanism="gain",assumptions="narrow",diagnostic="rule",
                    negative_control="null",minimum_gain=.01,budget_tolerance=.005,
                    metrics=dict(gain="gain",guard_excess="guard",budget_gap="cost",control_gain="control"))
            self.assertEqual(role,"research-panel")
            return dict(finding="null",limitation="one table",next_test="transfer",anchors=["gain"],
                        recommendation="EXPLORE",oral_case=False)
        def prepare(folder,*args,validate_fit):
            state=dict(predictions={"0":0,"1":1})
            validate_fit(state)
            return 1,dict(source="fixture"),{"pass":True},dict(ok=True,seed=2,state=state)
        def score(*args,**kwargs):
            self.assertEqual(len(list(self.root.rglob("predictions.json"))),1)
            return [dict(group=i,gain=.1,guard_excess=i,budget_gap=0,control_gain=0) for i in (0,1)]
        with patch.object(agents,"ask",side_effect=ask),patch.object(review_context,"build",return_value=science), \
                patch.object(tr.py,"_prepare",side_effect=prepare),patch.object(tr.py.python_guest,"execute",side_effect=score), \
                patch.object(tr.py.python_guest,"engine",return_value="offline"):
            self.assertEqual(tr.run(self.root,self.result,self.bet)["phase"],"COMPLETE")
            self.assertEqual(tr.run(self.root,self.result,self.bet)["phase"],"COMPLETE")
        [(key,item)]=review_context._applications(self.root)[1].items()
        self.assertEqual(item["contrast"]["predicted_gain"]["safeguards_failed"],1)
        strategy._branch(self.root/"research/branches",key)
        write(next(self.root.rglob("predictions.json")),{})
        with self.assertRaises(Stop):
            review_context._applications(self.root)
