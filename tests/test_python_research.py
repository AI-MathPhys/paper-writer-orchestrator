"""Closed-loop scheduling, repair, split isolation and evidence reuse with offline reviewers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import applications, continuation, decision, python_research as py, research
from pwo.common import Stop, digest, read, write


class PythonResearch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / ".git").mkdir()
        write(self.root / "project.json", dict(brief="Protocol", metrics={}))
        self.parent = dict(cycle="0001", mode="live", verdict=decision.PIVOT,
                           open={"objection": "Why?"}, tasks=["New comparison."], opportunity=None)
        self.table = self.root / "study-data.json"
        write(self.table, [[0, 1, 2], [0, 1, 4], [1, 1, 101]])
        write(self.root / py.CONFIG, dict(brief="New mechanism", schema="group, value",
                                          data_sha256=digest(self.table)))
        self.calls = []
        self.eval_calls = 0
        self.audits = 0
        for p in [patch("pwo.agents.auth"), patch("pwo.research._parent", return_value=self.parent),
                  patch("pwo.python_guest.engine", return_value={"worker":"trusted"}),
                  patch("pwo.python_guest.execute", side_effect=self.execute),
                  patch("pwo.agents.ask", side_effect=self.ask)]:
            p.start()
            self.addCleanup(p.stop)

    def ask(self, role, folder, packet, provider, *args):
        self.calls.append(role)
        if role in ("applications","application-review"):
            return applications.fixture(role,packet)
        if role == "research-continuation":
            n = packet["completed"]
            if n >= getattr(self,"stop_at",5) or provider != "neon":
                return dict(action="EXHAUSTED",reason="Already tested")
            return dict(action="CONTINUE",direction=f"contrast_{n}",value=5,
                        test=f"next comparison {n}",rival="adaptive",falsifier="Null",
                        reason="Different mechanism")
        if role == "experiment-plan":
            return dict(plan="Test", gaps=[])
        if role == "python-design":
            count = len(packet["preceding_studies"])+len(packet.get("earlier_ids", []))
            if count:
                self.assertIn("next comparison", str(packet["tasks"]))
            return dict(study=f"study{count}", addresses=["objection"], question="Test", why="Reason",
                        prediction="Higher", rival="Raw", protocol="Paired", falsifier="Lower", checks="Test",
                        metrics={"a":"first","b":"second","c":"third"})
        if role == "python-code":
            self.assertEqual(provider,"neon")
            self.assertNotIn("101",str(packet))
            return dict(source="bad" if self.calls.count(role)==1 else "good", notes="code")
        if role == "python-audit":
            self.audits += 1
            return {"pass": self.audits > 1, "findings":"Inspect code",
                    "repairs":["Check baseline"] if self.audits == 1 else []}
        self.assertIn(role, ("research-review", "research-panel"))
        return dict(anchors=["a"], finding="Null", limitation="Small", next_test="next comparison",
                    outcome="REFUTED", recommendation="EXPLORE", oral_case=False)

    def execute(self, source, phase, data, **kwargs):
        if source == "bad":
            raise Stop("pilot error")
        if phase == "fit":
            self.assertTrue(all(r[1] < 100 for r in data))
            return dict(seed=kwargs["seed"])
        if data[0][1] == 101:
            self.assertTrue(self.audits >= 2)
            self.assertTrue(list(self.root.glob("research/python/*/*/freeze.json")))
            self.eval_calls += 1
        return [dict(group=1, a=-2, b=1, c=3)]

    def go(self, **kwargs):
        return research.iterate(self.root, live=True, local_runners=True, allow_agy=True, **kwargs)

    def test_catalogue_falls_through_and_feedback_drives_second_program(self):
        status = self.go(rounds=2)
        self.assertEqual(status["tag"],"python")
        self.assertEqual(status["verdict"],"EXPLORE")
        summary = read(self.root / "research/latest.json")
        self.assertEqual(summary.pop("catalogue")["verdict"], "NEEDS_RUNNER")
        self.assertEqual(summary, status)
        self.assertIn("python/report.md", (self.root / "research/report.md").read_text(encoding="utf8"))
        self.assertEqual(len(status["rounds"]),2)
        self.assertEqual(self.calls.count("python-code"),4)
        self.assertEqual(self.calls.count("research-panel"),18)
        self.assertEqual(self.eval_calls,4)
        data = research.handoff(self.root,self.parent,"live")
        self.assertEqual(data["measurements"]["py2_a"]["raw"],-2)
        self.assertEqual(py.replay(self.root, 2), dict(study="study1", groups=1, metrics=3))
        folder = self.root / "research/python" / status["campaign"] / "001"
        write(folder / "experiment.py", "changed")
        with self.assertRaisesRegex(Stop,"drift"):
            self.go(rounds=1)

    def test_no_implicit_execution_outside_consent_or_budget(self):
        self.assertEqual(self.go(registered_only=True)["verdict"],"NEEDS_RUNNER")
        self.assertFalse(self.calls)
        with self.assertRaises(Stop):
            py.iterate(self.root, live=True,allow_agy=False)
        def completed(*args, **kwargs):
            kwargs["consumed"].append("registered")
            return research._publish(self.root, dict(verdict="NEEDS_RUNNER", reason="Done",
                                     cycle="0001", question="Test", rounds=[], panel={}))
        with patch("pwo.research._registered",side_effect=completed):
            self.assertEqual(self.go(rounds=1)["verdict"],"EXPLORE")
        self.assertEqual(read(self.root / "research/latest.json")["verdict"], "EXPLORE")
        self.assertFalse(self.calls)

    def test_resume_from_two_continues_until_out_of_directions(self):
        first = self.go(rounds=2)
        self.assertNotIn("research-continuation", self.calls)
        write(self.root/"research-update.json", dict(summary="Another archive failed",sources=["A"],suggestions=[]))
        status = self.go()
        self.assertEqual(first["rounds"],status["rounds"][:2])
        self.assertEqual(status["verdict"],"STALLED")
        self.assertEqual(len(status["rounds"]),5)
        self.assertEqual(self.eval_calls,10)
        self.assertEqual(self.calls.count("research-continuation"),12)
        self.assertEqual(self.calls.count("applications"),2)
        self.assertEqual(self.calls.count("application-review"),2)
        survey = read(self.root / "research/applications/latest.json")
        self.assertEqual(survey["measured_domains"],[])
        self.assertTrue(survey["suggestions"])
        self.assertEqual(status["rounds"][-1]["direction"]["model"],"neon")
        self.assertEqual(read(self.root/"research/progress.json")["completed"],5)
        saved = list(self.calls)
        self.assertEqual(self.go(),status)
        self.assertEqual(self.calls,saved)
        self.assertEqual(research.handoff(self.root,self.parent,"live")["measurements"]["py5_b"]["raw"],1)

    def test_pause_preserves_completed_work_and_resumes(self):
        self.go(rounds=1)
        flag=self.root/"research/PAUSE"
        write(flag,"pause")
        self.assertEqual(self.go()["verdict"],"PAUSED")
        self.assertEqual(self.eval_calls,2)
        flag.unlink()
        self.stop_at=2
        self.assertEqual(len(self.go()["rounds"]),2)
        self.assertEqual(self.eval_calls,4)

    def test_strategy_resumes_only_approved_scored_round_without_executing_it_twice(self):
        first=self.go(rounds=1)
        def interrupt(role,*args):
            if role=="research-panel":
                raise Stop("Lost CLI")
            return self.ask(role,*args)
        with patch("pwo.agents.ask",side_effect=interrupt),self.assertRaisesRegex(Stop,"Lost CLI"):
            py.iterate(self.root,live=True,allow_agy=True)
        self.assertEqual(self.eval_calls,4)
        base=self.root/"research/strategy"
        receipt=base/"s1/allocation.json"
        write(receipt,dict(id="s1",campaign=first["campaign"],pending=["contrast_1","other"]))
        write(base/"control.json",dict(id="s1",enabled=True,sha256=digest(receipt)))
        def finish(direction):
            return py.iterate(self.root,live=True,allow_agy=True,rounds=1,
                              strategic=dict(strategy="s1",resume_pending=direction))
        with self.assertRaisesRegex(Stop,"measured pending"):
            finish("other")
        with patch("pwo.python_guest.execute",side_effect=AssertionError):
            result=finish("contrast_1")
            self.assertEqual(result["rounds"][-1]["direction"]["direction"],"contrast_1")
            self.assertEqual(len(result["rounds"]),2)
            with self.assertRaisesRegex(Stop,"measured pending"):
                finish("contrast_1")

    def test_followup_elects_and_replays_another_domain_after_two_primary_rounds(self):
        self.go(rounds=2)
        folder=self.root/"applications/load"
        table=folder/"study-data.json"
        write(table,[[0,1,6],[0,1,8],[1,1,209]])
        write(folder/py.CONFIG,dict(schema="group,power",brief="Different decision",data_sha256=digest(table)))
        write(self.root/"application-branches.json",dict(primary_domain="images",branches=dict(
            load=dict(domain="forecasting",source="Load archive",decision="Choose capacity"))))
        self.stop_at=3
        observed=[]
        def request(role,folder,packet,provider,*args):
            row=self.ask(role,folder,packet,provider,*args)
            if role=="research-continuation" and row["action"]=="CONTINUE":
                self.assertIn("load",packet["alternate_tables"])
                row["application"]="load"
            if role=="python-design":
                self.assertEqual(packet["schema"],"group,power")
            return row
        def guest(source,phase,data,**kw):
            if phase=="score" and data[0][1] >= 100:
                observed.append(data[0][1])
            return self.execute(source,phase,data,**kw)
        with patch("pwo.agents.ask",side_effect=request),patch("pwo.python_guest.execute",side_effect=guest):
            status=self.go()
            self.assertEqual(status["rounds"][-1]["direction"]["application"],"load")
            py.replay(self.root,3)
            self.assertEqual(observed,[209,209,209])
            self.assertEqual(research.handoff(self.root,self.parent,"live")["numbers"]["py3"]["application"],"load")
            write(table,[[0,1,4],[1,1,101]])
            with self.assertRaisesRegex(Stop,"changed"):
                py.replay(self.root,3)

    def test_continuous_run_crosses_the_old_cli_ceiling(self):
        self.stop_at=25
        status=self.go()
        self.assertEqual(status["verdict"],"STALLED")
        self.assertEqual(len(status["rounds"]),25)
        self.assertEqual(self.eval_calls,50)
        self.assertEqual(status["rounds"][-1]["plan"]["study"],"study24")
        self.assertEqual(len(research.handoff(self.root,self.parent,"live")["measurements"]),75)

    def test_repeat_is_not_progress_even_with_a_new_id(self):
        history = [dict(direction="previous",test="Change the budget")]
        vote = dict(direction="renamed",test="Change the budget!",action="CONTINUE",
                    reason="New",value=5,rival="Control",falsifier="Fail")
        self.assertEqual(continuation.select({"neon":vote},history)["action"],"STALLED")
        more = dict(action="NEEDS_EVIDENCE",reason="Missing data")
        self.assertEqual(continuation.select({"neon":vote,"astra":more},history)["action"],"NEEDS_EVIDENCE")
        with self.assertRaises(Stop):
            continuation.select({"neon":dict(vote,falsifier="")},history)

    def test_confirmation_stops_before_another_plan(self):
        def respond(role,*args):
            row = self.ask(role,*args)
            if role=="research-panel":
                row.update(recommendation="CONSOLIDATE",oral_case=True)
            return row
        with patch("pwo.agents.ask",side_effect=respond):
            self.assertEqual(self.go()["verdict"],"PLAN_CONFIRMATION")
            self.assertEqual(self.go()["verdict"],"PLAN_CONFIRMATION")
        self.assertEqual(self.eval_calls,2)
        self.assertNotIn("research-continuation",self.calls)

    def test_archive_requires_data_and_input_drift_blocks(self):
        write(self.table, [[0,1,1]])
        with self.assertRaisesRegex(Stop,"changed"):
            self.go()
        self.assertEqual(read(self.root / "research/latest.json")["verdict"], "INTERRUPTED")
        (self.root / py.CONFIG).unlink()
        self.parent["opportunity"] = {"route":"ARCHIVE"}
        self.assertEqual(self.go()["verdict"],"NEEDS_EVIDENCE")
        self.assertEqual(read(self.root / "research/latest.json")["verdict"], "NEEDS_EVIDENCE")
        self.assertFalse(self.calls)

    def test_missing_duplicate_nonfinite_rows_fail(self):
        labels = {"a":"A"}
        for rows in [[], [dict(group=1, a=1),dict(group=1,a=2)],
                     [dict(group=1,a=float("nan"))], [dict(group=1,a=True)], [dict(group=2,a=1)]]:
            with self.assertRaises(Stop):
                py._summary(rows,labels,[[1,3]])
