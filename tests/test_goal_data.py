"""No live providers, outside network or external trial data."""
from io import BytesIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pwo import branches, companions, goal_data, intake, nature
from pwo.common import read, write
from pwo.mathphys import example, research

PUBLIC = dict(terms=["condition"], ids=[42], criterion="Compare held-out site means")
SOURCE = dict(id="uci_42", url="https://archive.ics.uci.edu/static/public/42/example.zip",
              terms="CC BY 4.0", citation="Test", description="Independent sites")
AUDIT = dict(status="REFUTED", finding="Lower in the second site", next="check selection")


class PublicDiagnostics(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.session = SimpleNamespace(mode="codex-only", cfg={}, retry=False, contributions=[], root=self.root)

    def test_native_study_replays_and_only_sends_aggregates(self):
        payload = b"site,loss\n1,444333\n2,1\n"
        response = BytesIO(payload)
        response.headers = {"Content-Length":str(len(payload))}
        response.status = 200
        code = "function run({n,data}){let t=data.public_sample;return Array(n).fill({m:(t[0].v1+t[1].v1)/2})}"
        replies = [dict(id=SOURCE["id"], reason="distinct sites", split="by site"),
                   dict(index=0,reason="both sites"),
                   dict(method="numerical", design="two sites", n=2, source=code, metrics=dict(m="mean")), AUDIT]
        with patch("pwo.datasets.CACHE", self.root/"cache"), patch("pwo.datasets._open", return_value=response), \
                patch("pwo.public_index.search",return_value=[SOURCE]), \
                patch("pwo.agents.assigned_call",side_effect=replies) as calls:
            result = goal_data.native(self.root, {}, "codex-only", self.root/"study", "Test", PUBLIC)
        self.assertEqual(result["status"], "REFUTED")
        self.assertEqual(result["public_rows"], 2)
        self.assertEqual(result, read(self.root/"study/summary.json")["audit"])
        self.assertTrue(all(c.args[0]=="astra" and "444333" not in c.args[3] for c in calls.call_args_list))
        self.assertIn("222167", calls.call_args.args[3])

    def test_nature_public_failure_cannot_become_a_simulation(self):
        def ask(role, task, model=None):
            if role=="direction":
                return dict.fromkeys(["insight","work","test","falsifier","impact"],"pilot")
            if role==companions.ROLE:
                return companions.fixture(task)
            self.assertEqual(role,"reconcile")
            return dict(story="one",priority="rival",deferred="transfer",protocol="pilot",
                        needs_data="sites",computable=True,public=PUBLIC)
        self.session.ask = ask
        with patch("pwo.public_index.search",return_value=[]) as search, patch("pwo.datasets._open") as fetch:
            entry = nature.research(self.session,dict(target="Nature"),self.root,True)
            self.assertEqual(entry["public_failure"]["status"],"BLOCKED")
            self.assertNotIn("diagnostic",entry)
            nature.research(self.session,dict(target="Nature"),self.root,False)
            search.assert_called_once()
            fetch.assert_not_called()

    def test_empirical_percentiles_reach_review_without_replicate_rows(self):
        from pwo import goal_studies, numerics
        rows = [dict(point=2, draw=i-50) for i in range(101)]
        self.assertEqual(numerics.draw_summary(rows[:99]), {})
        job = dict(method="numerical", design="Illustrative draws", n=len(rows),
                   source="fixture", metrics=dict(point="estimate", draw="resampled statistic"))

        def ask(model, role, prompt, packet):
            if role=="study-code":
                return job
            obs = packet["work"]["aggregates"]
            self.assertNotIn("rows", obs)
            info = obs["result"]["details"]
            self.assertEqual(info["draw_summary"], dict(draw=dict(
                p025=-47.5,median=0,p975=47.5,fraction_positive=50/101)))
            self.assertNotEqual(info["approximate_95"]["draw"], [-47.5, 47.5])
            return AUDIT
        with patch("pwo.numerics.execute", return_value=rows):
            goal_studies.investigate(ask, {}, dict(method="public"), self.root, {}, "opus", "machine-learning")
        self.assertEqual(read(self.root/"attempt-1/observations.json")["rows"],rows)

    def test_math_only_computational_branch_can_request_data(self):
        def ask(role, task, model=None):
            reply = example.answer(role,task)
            if role=="branch":
                self.assertEqual("public_catalogue" in task,task["lens"]==research.LENSES[7])
                reply["public"] = PUBLIC
            return reply
        self.session.ask = ask
        with patch("pwo.goal_data.native",return_value=AUDIT) as probe:
            result, _ = research.explore(self.session,dict(question="Q"),self.root,None,[],True)
            probe.assert_called_once()
            self.assertEqual(result["diagnostics"][research.LENSES[7]]["public_study"],AUDIT)

    def test_ml_plan_only_explicit_research_and_active_branches(self):
        write(self.root/"project.json",{})
        row = dict(stage="IDEA",question="Which sites?",sources=[])
        packet = dict(measurements={})
        with patch("pwo.agents.ask",return_value=dict(plan="pilot",gaps=[],public=PUBLIC)), \
                patch("pwo.goal_data.native",return_value=AUDIT) as study:
            intake._plan(self.root,self.root,dict(row,goal="plan"),packet,"codex-only")
            study.assert_not_called()
            intake._plan(self.root,self.root,dict(row,goal="auto"),packet,"codex-only")
            self.assertEqual(read(self.root/"plan.json")["public_study"], AUDIT)
            branch = dict(status="NEEDS_DATA",test="Which sites?",falsifier="no effect",
                          data=dict(kind="PUBLIC",source="condition",id=""))
            for mode, cfg in [("fixture",{}),("live",dict(public_query=False))]:
                self.assertIsNone(branches.public_diagnostic(self.root,cfg,mode,dict(a=branch),{},self.root,False))
            study.assert_called_once()
            result = branches.public_diagnostic(self.root,{},"live",dict(a=branch,b=branch),{},self.root,False)
            self.assertEqual(result["audit"],AUDIT)
            self.assertEqual(study.call_count,2)
