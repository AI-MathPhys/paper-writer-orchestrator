"""Real local experiment processes and frozen workspaces, with offline model responses."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import decision, evidence, exploration, research
from pwo.common import Stop, git, manifest, read, write
from pwo.cycle import commit, initialize


RUNNER = """
from pathlib import Path
import json, sys
src, dst = map(Path, sys.argv[1:])
req=json.loads(src.read_text())
assert set(req) == {"study","parameters"}
key = req["study"]
with Path("calls.log").open("a") as f:
    print(key, file=f)
dst.write_text(json.dumps({"metrics":{key:req["parameters"]["value"]},"details":{"n":20}}))
"""


class Feedback(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "paper"
        initialize(self.root)
        self.snapshot = self.root / "cycles/0001/snapshot"
        write(self.snapshot / "paper/main.tex", r"\begin{document}A frozen scientific question.\end{document}")
        head = commit(self.root, "Freeze", "cycles")
        git(self.root, "tag", "cycle-0001-rc1")
        self.parent = dict(cycle="0001", mode="codex-only", tag="cycle-0001-rc1", commit=head,
                           hashes=manifest(self.snapshot), verdict=decision.PIVOT,
                           open={"0001-theory-1": "Is the improvement genuine?"},
                           tasks=["Compare against the cheaper method."])
        write(self.root / "cycles/0001/decision.json", self.parent)
        write(self.root / "state.json", dict(last=self.parent))
        commit(self.root, "Record review", "cycles", "state.json")
        write(self.root / "studies/run.py", RUNNER)
        self.cfg = dict(question="Can observing a reference prevent a wrong decision?",
                        studies=dict(first=self.spec("first", -2)))
        self.requests = []
        self.fail = False
        auth = patch("pwo.agents.auth")
        auth.start()
        self.addCleanup(auth.stop)
        model = patch("pwo.agents.ask", side_effect=self.respond)
        model.start()
        self.addCleanup(model.stop)
        self.model = model

    def spec(self, key, value, after=()):
        return dict(protocol="Use the same 20 seeds.", runner="studies/run.py",
                    metrics={key: "Paired decrease in errors"}, addresses=["0001-theory-1"],
                    after=list(after), parameters={"value": value})

    def respond(self, role, where, task, provider, retry):
        self.requests.append((role, task))
        if role == "research-plan":
            return dict(study=next(iter(task["available"])), prediction="Decrease",
                        why="Compare", rival="Selection", falsifier="Increase", runner="ignored")
        review = dict(finding="Negative result", limitation="Few data", next_test="Check another split")
        self.assertIn("frozen scientific question",task["current_science"]["manuscript"]["text"])
        if role == "research-review":
            if self.fail:
                raise Stop("review interrupted")
            return dict(review, anchors=[task["study"]["plan"]["study"]], outcome="REFUTED")
        self.assertNotIn("previous", task)
        self.assertNotIn("review", task["experiments"][0])
        return dict(review, anchors=["first"], recommendation="EXPLORE", oral_case=False)

    def go(self, **kwargs):
        write(self.root / "research.json", self.cfg)
        return research.iterate(self.root, live=True, local_runners=True, codex_only=True, **kwargs)

    def test_negative_evidence_guides_next_experiment_and_handoff(self):
        self.cfg["studies"].update(
            follow=dict(self.spec("follow", 3, ["first"]), when=[["first", "lt", 0]]),
            skipped=dict(self.spec("skipped", 1, ["first"]), when=[["first", "ge", 0]]))
        result = self.go()
        self.assertEqual((self.root / "calls.log").read_text().splitlines(), ["first", "follow"])
        self.assertEqual(result["verdict"], "NEEDS_RUNNER")
        self.assertEqual(result["skipped"], ["skipped"])
        self.assertEqual(self.requests[2][1]["previous"][0]["review"]["outcome"], "REFUTED")
        handoff = research.handoff(self.root, self.parent, "codex-only")
        self.assertEqual(handoff["measurements"]["first"]["raw"], -2)
        self.assertIsNone(research.handoff(self.root, self.parent, "live"))
        cfg = read(self.root / "project.json")
        snapshot = self.root / "new"
        evidence.capture(self.root, snapshot, cfg, "0002", False, reopened=handoff)
        self.assertEqual(read(snapshot / "evidence/raw/review-tests.json")["first"]["metrics"], {"first": -2})
        packet, _ = exploration._round(self.root, cfg, [], list(cfg["metrics"]), {}, {"research": handoff})
        self.assertIn("follow", packet["fresh"])
        self.assertEqual(read(self.root / "state.json")["last"], self.parent)
        self.assertEqual(manifest(self.snapshot), self.parent["hashes"])

    def test_interrupted_review_does_not_repeat_experiment(self):
        self.fail = True
        with self.assertRaisesRegex(Stop, "review interrupted"):
            self.go()
        self.fail = False
        self.go()
        self.requests.clear()
        self.go()
        self.assertFalse(self.requests)
        self.assertEqual((self.root / "calls.log").read_text().splitlines(), ["first"])

    def test_budget_and_dependency_only_extension_keep_original_predictions(self):
        self.cfg["studies"]["follow"] = self.spec("follow", 3, ["first"])
        self.assertEqual(self.go(rounds=1)["verdict"], "EXPLORE")
        self.assertEqual(self.go(rounds=1)["verdict"], "NEEDS_RUNNER")
        self.cfg["studies"]["further"] = self.spec("further", 7, ["first", "follow"])
        result = self.go(rounds=1)
        self.assertEqual(len(result["rounds"]), 3)
        self.assertIn("follow_up", [t for k, t in self.requests if k == "research-plan"][-1])
        self.assertEqual((self.root / "calls.log").read_text().splitlines(), ["first", "follow", "further"])

    def test_no_free_form_model_execution(self):
        with patch("pwo.agents.ask", return_value={"study":"../bad.py"}), self.assertRaises(Stop):
            self.go()
        self.cfg["studies"]["first"]["runner"] = "../run.py"
        with self.assertRaises(Stop):
            self.go()
        self.assertFalse((self.root / "calls.log").exists())

    def test_future_findings_and_unreceipted_results(self):
        self.cfg["studies"]["first"]["addresses"] = ["theory"]
        spec = research._catalog(self.root, self.parent, self.cfg)["first"]
        self.assertEqual(spec["addresses"], ["0001-theory-1"])
        folder = self.root / "scratch"
        write(folder / "experiment/result.json", {"metrics": {"first": 999}})
        result = research._measure(self.root, folder, "first", spec, 30)
        self.assertEqual(result["metrics"]["first"], -2)
        self.assertTrue((folder / "attempt-2/result.json").is_file())
        self.assertEqual(research._measure(self.root, folder, "first", spec, 30), result)

    def test_all_positive_advisory_panel_cannot_approve_submission(self):
        def panel(role, where, packet, provider, retry):
            answer = self.respond(role, where, packet, provider, retry)
            if role == "research-panel":
                answer.update(oral_case=True, recommendation="CONSOLIDATE")
            return answer
        with patch("pwo.agents.ask", side_effect=panel):
            result = self.go()
        self.assertEqual(result["verdict"], "ADVISORY_ONLY")
        self.assertEqual(read(self.root / "state.json")["last"]["verdict"], decision.PIVOT)

    def test_no_pivot_or_executable_consent_no_work(self):
        with self.assertRaises(Stop):
            research.iterate(self.root, live=True, codex_only=True, local_runners=False)
        with patch("pwo.research._parent", return_value=dict(self.parent, verdict=decision.REVISE)):
            with self.assertRaisesRegex(Stop, "scientific pivot"):
                self.go()
        self.cfg["studies"]["first"]["addresses"]=["other"]
        self.assertEqual(self.go()["verdict"], "NEEDS_RUNNER")
        self.assertFalse(self.requests)

    def test_study_or_snapshot_drift_never_silent(self):
        status = self.go()
        report = self.root / "research" / status["campaign"] / "001/experiment/result.json"
        write(report, {"metrics": {"first": 99}, "details": {"n": 20}})
        with self.assertRaisesRegex(Stop, "drift"):
            self.go()
        with self.assertRaisesRegex(Stop, "drift"):
            research.handoff(self.root, self.parent, "codex-only")
        write(self.snapshot / "paper/main.tex","replaced")
        with self.assertRaisesRegex(Stop, "changed"):
            self.go()

    def test_preflight_rejects_unreachable_or_undeclared_test(self):
        self.cfg["studies"]["first"]["after"]=["unknown"]
        with self.assertRaises(Stop):
            self.go()
        self.cfg["studies"]["first"].update(after=[],when=[["unseen","lt",0]])
        with self.assertRaises(Stop):
            self.go()
        self.assertFalse(self.requests)

    def test_missing_invalid_and_duplicate_outcomes(self):
        for invalid in (True, "2", float("nan"), float("inf")):
            with self.assertRaises(Stop):
                research._check_result({"metrics":{"error":invalid},"details":{"n":2}}, {"error":"label"})
        with self.assertRaises(Stop):
            research._review(dict(outcome="SUPPORTED", finding="A", limitation="B",
                                  anchors=["unseen"], next_test="C"), {"seen":0}, False)
        self.cfg["studies"]["duplicate"] = self.spec("first", 7)
        with self.assertRaisesRegex(Stop, "Repeated"):
            self.go()
