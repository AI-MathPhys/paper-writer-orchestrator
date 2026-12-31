"""Consolidation gates and the transition back into scientific review."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from pwo import benchmarks, consolidation, demo, evidence, exploration, paper
from pwo.common import Stop, read, write
from pwo.cycle import initialize, run

EXAMPLE = consolidation.EXAMPLE


class Statistics(unittest.TestCase):
    def setUp(self):
        self.plan = read(EXAMPLE / "protocol.json")
        self.jobs = list(benchmarks.grid(self.plan))
        self.rows = [dict(job=j, scores=dict(centroid=0.75, majority=0.5, without_signal=0.25))
                     for j in self.jobs]

    def test_paired_units_and_holm_include_all_comparisons(self):
        result = benchmarks.analyze(self.plan, self.rows)
        self.assertFalse(result["issues"])
        self.assertEqual(result["jobs"], 60)
        b = result["benchmarks"]["axis"]
        self.assertEqual(b["units"], 10)
        c = b["comparisons"]["majority"]
        self.assertEqual(c["gain"], 0.25)
        self.assertEqual(c["sd"], 0)
        self.assertEqual(c["wins"], 10)
        self.assertAlmostEqual(c["p"], 2 / 1024)
        self.assertAlmostEqual(c["holm"], 8 / 1024)
        self.plan["benchmarks"]["axis"]["direction"] = "lower"
        result = benchmarks.analyze(self.plan, self.rows)
        self.assertTrue(result["issues"])
        self.assertEqual(result["benchmarks"]["axis"]["comparisons"]["majority"]["losses"], 10)

    def test_average_within_draw_before_counting_signs(self):
        for row in self.rows:
            row["scores"]["centroid"] = 0 if row["job"]["seed"] == 11 else 0.75
        b = benchmarks.analyze(self.plan, self.rows)["benchmarks"]["axis"]["comparisons"]["majority"]
        self.assertEqual((b["ties"], b["p"]), (10, 1))
        self.plan.update(unit="seed", inference="descriptive")
        result = benchmarks.analyze(self.plan, self.rows)["benchmarks"]["axis"]
        self.assertEqual(result["units"], 3)
        self.assertNotIn("holm", result["comparisons"]["majority"])

    def test_insufficient_directional_support_is_not_a_pass(self):
        for row in self.rows[:9]:
            row["scores"]["centroid"] = 0.49
        result = benchmarks.analyze(self.plan, self.rows)
        self.assertGreater(result["benchmarks"]["axis"]["comparisons"]["majority"]["gain"], 0.1)
        self.assertIn("directional", result["issues"][0])

    def test_every_observation_must_be_matched_unique_and_finite(self):
        for rows in [self.rows[:-1], [self.rows[1], *self.rows[1:]]]:
            with self.assertRaises(Stop):
                benchmarks.analyze(self.plan, rows)
        for scores in [dict(centroid=1, majority=0.5), dict(self.rows[0]["scores"], majority=float("nan")),
                       dict(self.rows[0]["scores"], extra=4), dict(self.rows[0]["scores"], centroid=True)]:
            with self.assertRaises(Stop):
                benchmarks.validate_result(dict(job=self.jobs[0], scores=scores), self.jobs[0], self.plan)

    def test_no_silent_protocol_omissions(self):
        for change in [dict(seeds=[1, 1]), dict(splits=["same", "same"]), dict(ablations=[]),
                       dict(baselines=[]), dict(ablations=["centroid"]), dict(splits=["one"]),
                       dict(benchmarks={}), dict(rationale=""), dict(unit="row")]:
            with self.assertRaises(Stop):
                benchmarks.validate(dict(self.plan, **change))

    def test_check_statistical_resolution_before_running(self):
        self.assertTrue(benchmarks.attainable(self.plan))
        self.plan.update(unit="seed")
        self.assertFalse(benchmarks.attainable(self.plan))
        self.plan.update(inference="descriptive")
        self.assertTrue(benchmarks.attainable(self.plan))


class Study(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "pilot"
        initialize(self.root)
        self.cfg = read(self.root / "project.json")
        self.plan = read(EXAMPLE / "protocol.json")
        self.cfg["consolidation"] = dict(
            protocol=self.plan, sources=["runner.py"], runner=[sys.executable, "runner.py"],
            real_world={"axis": "Example decision A", "diagonal": "Example decision B"})
        write(self.root / "runner.py", (EXAMPLE / "runner.py").read_text(encoding="utf8"))
        self.save()
        self.calls = []
        self.review = "SUPPORT"
        self.code = "READY"
        self.proposals = {}
        self.received = []
        panel = patch("pwo.retrospective.call", side_effect=lambda directory, model, prompt, keys, chair=False:
                      dict(brief="Preserve the registered comparison.", reviews={
                          k: dict(finding="comparison", placement="retained", reason="Registered test.")
                          for k in keys}))
        panel.start()
        self.addCleanup(panel.stop)
        for name in ("pwo.agents.auth", "pwo.agents.preflight"):
            mock = patch(name)
            mock.start()
            self.addCleanup(mock.stop)
        mock = patch("pwo.agents.ask", side_effect=self.reply)
        mock.start()
        self.addCleanup(mock.stop)

    def save(self):
        write(self.root / "project.json", self.cfg)

    def reply(self, role, folder, task, model, *args, **kwargs):
        self.calls.append((role, model))
        if role == "experiment-plan":
            self.assertEqual(task["stage"], "consolidation")
            return dict(plan="Match the split and costs.", gaps=[])
        if role == "benchmark-code":
            self.assertNotIn(sys.executable, str(task))
            self.assertIn("runner.py", task["sources"])
            return dict(status=self.code, files=self.proposals, protocol=deepcopy(self.plan),
                        rationale="Paired suite.", reproduction="Reproduce the full grid.")
        if role == "confirmation-review":
            self.assertEqual(set(task["replay"]), set(self.plan["benchmarks"]))
            return dict(verdict=self.review, reason="Assess the common baseline.", tasks=["Inspect the failure."])
        if role == "branch" and "consolidation" in task:
            self.received.append(task)
        return exploration.fixture(role, task)

    def call(self, **options):
        return run(self.root, live=True, allow_agy=True, **options)

    def start(self):
        self.call(explore_only=True, rounds=1)
        return self.call(consolidate_only=True)

    def folder(self, state):
        return consolidation.location(self.root, self.cfg, "live") / state["study"]

    def test_code_proposal_is_organized_and_never_executed(self):
        self.code = "REVISE"
        self.proposals = {"src/train.py": "raise RuntimeError('proposal')", "tests/test_train.py": "assert True"}
        result = self.start()
        self.assertEqual(result["verdict"], "NEEDS_CODE")
        self.assertTrue((self.folder(result) / "package/proposed/src/train.py").exists())
        self.assertFalse((self.root / "src/train.py").exists())
        self.assertFalse((self.folder(result) / "jobs").exists())
        self.assertFalse((self.root / "cycles").exists())

    def test_untrusted_paths_and_wrong_profiles_do_not_execute(self):
        self.proposals = {"../runner.py": "raise AssertionError()"}
        with self.assertRaisesRegex(Stop, "proposed source"):
            self.start()
        with self.assertRaises(Stop):
            self.call(consolidate_only=True, codex_only=True)
        with self.assertRaises(Stop):
            consolidation.sources(self.root, {"sources": ["../runner.py"]})

    def test_resumes_exact_grid_and_fails_closed_on_drift(self):
        self.assertEqual(self.start()["verdict"], "READY_TO_RUN")
        with patch("pwo.consolidation._execute", side_effect=self.compute) as jobs:
            partial = self.call(consolidate_only=True, experiments=True, batch_size=7)
            self.assertEqual(partial["completed"], 7)
            self.assertNotIn(("confirmation-review", "opus"), self.calls)
            final = self.call(consolidate_only=True, experiments=True)
            self.assertEqual(final["verdict"], "REASSESS")
            self.assertEqual(self.call(consolidate_only=True, experiments=True), final)
            self.assertEqual(jobs.call_count, 62)  # two independent replay jobs
        self.assertEqual(self.calls.count(("benchmark-code", "neon")), 1)
        self.assertCountEqual([m for role, m in self.calls if role == "confirmation-review"],
                              ["astra", "neon", "opus"])
        self.assertCountEqual([model for role, model in self.calls if role == "experiment-plan"],
                              ["astra", "neon", "opus"])
        path = self.folder(final) / "jobs/job-00001.json"
        write(path, {})
        with self.assertRaisesRegex(Stop, "drift"):
            self.call(explore_only=True, rounds=1)

    @staticmethod
    def compute(root, cfg, mode, plan, job):
        return dict(job=job, scores=dict(centroid=0.75, majority=0.5, without_signal=0.25))

    def test_real_trusted_argv_runner_and_frozen_protocol(self):
        self.start()
        result = self.call(consolidate_only=True, experiments=True, batch_size=2)
        self.assertEqual(result["completed"], 2)
        folder = self.folder(result)
        self.assertGreater(read(folder / "jobs/job-00000.json")["result"]["scores"]["centroid"], 0.5)
        write(folder / "package/protocol.json", {})
        with self.assertRaisesRegex(Stop, "Frozen"):
            self.call(consolidate_only=True, experiments=True)

    def test_code_change_starts_a_distinct_study(self):
        first = self.start()
        path = self.root / "runner.py"
        write(path, path.read_text(encoding="utf8") + "\n# corrected\n")
        second = self.call(consolidate_only=True)
        self.assertNotEqual(first["study"], second["study"])
        self.assertEqual(second["completed"], 0)

    def test_poor_results_override_support_and_reenter_exploration(self):
        self.plan["benchmarks"]["axis"]["margin"] = 0.3
        self.save()
        with patch("pwo.consolidation._execute", side_effect=self.compute):
            result = self.call(rounds=5, experiments=True)
        self.assertEqual(result["verdict"], "RETURN_TO_EXPLORATION")
        fresh = self.call(rounds=1)
        self.assertEqual(fresh["verdict"], "EXPLORE")
        self.assertEqual(len(self.received), 3)
        self.assertEqual(self.received[0]["consolidation"]["verdict"], result["verdict"])
        self.assertIn("confirm_0_1_gain", self.received[0]["fresh"])
        self.assertIn("blockers", str(fresh["guards"]))
        self.assertFalse((self.root / "cycles").exists())

    def test_explicit_review_repair_or_reopening_blocks_drafting(self):
        self.start()
        self.review = "REOPEN"
        with patch("pwo.consolidation._execute", side_effect=self.compute):
            result = self.call(consolidate_only=True, experiments=True)
        self.assertEqual(result["verdict"], "RETURN_TO_EXPLORATION")
        self.assertFalse(result["summary"]["issues"])

    def test_replay_disagreement_demands_repair(self):
        self.start()
        seen = set()
        def inconsistent(*args):
            row = self.compute(*args)
            key = row["job"]["id"]
            if key in seen:
                row["scores"]["majority"] = 0.8
            seen.add(key)
            return row
        with patch("pwo.consolidation._execute", side_effect=inconsistent):
            result = self.call(consolidate_only=True, experiments=True)
        self.assertEqual(result["verdict"], "REPAIR")
        self.assertNotIn(("confirmation-review", "opus"), self.calls)

    def test_positive_results_return_to_panel_and_bind_to_manuscript_registry(self):
        self.start()
        with patch("pwo.consolidation._execute", side_effect=self.compute):
            result = self.call(consolidate_only=True, experiments=True)
        self.assertEqual(result["verdict"], "REASSESS")
        panel = self.call(explore_only=True, rounds=1)
        self.assertTrue(panel["applications"]["ready"])
        context, frozen = consolidation.feedback(self.root, self.cfg, result)
        snapshot = self.root / "snapshot"
        metrics, _ = evidence.capture(self.root, snapshot, self.cfg, "0001", False, frozen)
        self.assertEqual(metrics["confirm_0_1_gain"], context["measurements"]["confirm_0_1_gain"])
        self.assertEqual(len(read(snapshot / "consolidation/records.json")["records"]), 60)
        paper.render(snapshot / "paper", demo.reply("writer"), metrics, self.cfg["references"],
                     tables=self.cfg["tables"])
        paper.verify_inputs(snapshot, dict(self.cfg, metrics={**self.cfg["metrics"], **frozen["specs"]}))
        text = (snapshot / "paper/main.tex").read_text(encoding="utf-8")
        self.assertLess(text.index("PWO-MAIN-PAGES"), text.index("Complete benchmark comparisons"))
        self.assertIn("Holm p", text)
        if os.environ.get("PWO_TEX_TEST") == "1":
            warnings = paper.compile_pdf(snapshot / "paper")
            self.assertEqual(len(warnings), 1)
            self.assertIn("Target 9 or 10", warnings[0])
        self.assertFalse((self.root / "cycles").exists())

    def test_advance_requires_confirmation_and_second_panel_before_writing(self):
        self.call(explore_only=True, rounds=1)
        advance = read(self.root / "exploration/latest.json")
        advance["verdict"] = "ADVANCE"

        def adjudicate(root, cfg, mode, providers, prior, *args, **kwargs):
            return dict(advance, fingerprint=exploration.fingerprint(root, cfg, mode, prior))

        with patch("pwo.exploration.screen", side_effect=adjudicate), \
                patch("pwo.consolidation._execute", side_effect=self.compute):
            self.assertEqual(self.call()["verdict"], "READY_TO_RUN")
            self.assertEqual(self.call(experiments=True)["verdict"], "REASSESS")
            self.assertFalse((self.root / "cycles").exists())

            def draft(role, folder, context, *args):
                if role == "math":
                    return dict(results=[], open=[])
                if role == "writer":
                    self.assertEqual(context["confirmation_protocol"], self.plan)
                    self.assertIn("confirm_0_1_gain", read(folder / "evidence/metrics.json"))
                    raise Stop("Reached the writer")
                return demo.reply(role)
            with patch("pwo.agents.ask", side_effect=draft), self.assertRaisesRegex(Stop, "Reached the writer"):
                self.call()
        self.assertTrue((self.root / "cycles/0001/snapshot/consolidation/records.json").is_file())

    def test_failure_does_not_drop_a_job_or_send_a_partial_grid_to_review(self):
        self.start()
        def fail_one(*args):
            if args[-1]["id"] == "job-00003":
                raise Stop("timeout")
            return self.compute(*args)
        with patch("pwo.consolidation._execute", side_effect=fail_one):
            with self.assertRaisesRegex(Stop, "timeout"):
                self.call(consolidate_only=True, experiments=True)
        status = read(self.root / "consolidation/latest.json")
        self.assertEqual((status["verdict"], status["completed"]), ("BLOCKED", 3))
        self.assertNotIn(("confirmation-review", "opus"), self.calls)
        with patch("pwo.consolidation._execute", side_effect=self.compute) as resumed:
            self.call(consolidate_only=True, experiments=True, batch_size=1)
            self.assertEqual(resumed.call_args.args[-1]["id"], "job-00003")

    def test_no_retrying_an_unfavorable_methodology_review(self):
        self.start()
        self.review = "REPAIR"
        with patch("pwo.consolidation._execute", side_effect=self.compute) as jobs:
            result = self.call(consolidate_only=True, experiments=True)
            self.assertEqual(result["verdict"], "REPAIR")
            self.review = "SUPPORT"
            self.assertEqual(result, self.call(consolidate_only=True, experiments=True))
            self.assertEqual(jobs.call_count, 62)
        self.assertEqual(self.calls.count(("confirmation-review", "opus")), 1)
