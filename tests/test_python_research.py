"""Closed-loop scheduling, repair, split isolation and evidence reuse with offline reviewers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import decision, python_research as py, research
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
        if role == "experiment-plan":
            return dict(plan="Test", gaps=[])
        if role == "python-design":
            count = len(packet["preceding_studies"])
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
