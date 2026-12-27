from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, evidence, paper
from pwo.__main__ import verify
from pwo.common import Stop, clean_env, git, read, write
from pwo.cycle import initialize, lock, run
from pwo.decision import ACCEPT, PIVOT, audit, decide


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "paper"
        initialize(self.root)
        self.cfg = read(self.root / "project.json")
        self.snap = self.root / "snapshot"
        self.metrics = evidence.extract(self.root / "inputs", self.cfg["metrics"])
        self.refs = self.cfg["references"]

    def test_csv_uniqueness(self):
        self.assertEqual(self.metrics["joint"]["display"], "181.20")
        self.cfg["metrics"]["joint"]["where"] = {"depth": 10}
        with self.assertRaisesRegex(Stop, "4 rows"):
            evidence.extract(self.root / "inputs", self.cfg["metrics"])

    def test_json_pointer_rounding_and_finite(self):
        path = self.root / "sample.json"
        write(path, {"a/b": [0.0138539]})
        self.assertEqual(evidence.number(evidence.select(path, {"pointer": "/a~1b/0"}), 5),
                         "0.01385")
        for bad in ["NaN", "Infinity", False, "invalid"]:
            with self.assertRaises(Stop):
                evidence.number(bad, 2)

    def test_no_access_outside_declared_inputs(self):
        self.cfg["support_files"].append("../project.json")
        with self.assertRaisesRegex(Stop, "Bad input"):
            evidence.copy_inputs(self.root, self.snap, self.cfg)

    def test_wrong_metadata_blocks(self):
        self.cfg["references"]["dag"]["year"] = 2000
        with self.assertRaisesRegex(Stop, "year"):
            evidence.references(self.refs, read(self.root / "references.lock.json"))

    def test_identifier_mismatch(self):
        reply = b"<feed><entry><id>https://arxiv.org/abs/1234.00001v1</id></entry></feed>"
        with patch("pwo.evidence.fetch", return_value=reply), self.assertRaises(Stop):
            evidence.resolve("arxiv:2612.02877")

    def test_unbound_number_or_citation(self):
        for bad in ["p = 0.145", "The gain was {{ghost}}", "[@absent]", "Error {{joint"]:
            draft = demo.reply("writer")
            draft["sections"][0]["paragraphs"].append(bad)
            with self.assertRaises(Stop):
                paper.render(self.snap, draft, self.metrics, self.refs, self.cfg.get("chart"))

    def test_tex_data_and_proof_ledger(self):
        draft = demo.reply("writer")
        draft["sections"][0]["proofs"] = [
            {"kind": "lemma", "id": "test", "statement": "Identity",
             "formula": r"x \le x", "proof": r"Reflexivity \input{hidden}"}]
        self.assertEqual(paper.render(self.snap, draft, self.metrics, self.refs, self.cfg.get("chart")), ["test"])
        self.assertNotIn(r"\input{hidden}", (self.snap / "main.tex").read_text())
        with self.assertRaises(Stop):
            paper.formula(r"\input{hidden}")

    def test_table_or_raw_drift(self):
        evidence.capture(self.root, self.snap, self.cfg, "0001", False)
        out = self.snap / "paper"
        paper.render(out, demo.reply("writer"), self.metrics, self.refs, self.cfg.get("chart"),
                     self.cfg["tables"])
        paper.verify_inputs(self.snap, self.cfg)
        file = out / "main.tex"
        write(file, file.read_text().replace(" & 30", " & 31"))
        with self.assertRaisesRegex(Stop, "Table"):
            paper.verify_inputs(self.snap, self.cfg)
        path = self.snap / "evidence/raw/benchmark.csv"
        write(path, path.read_text() + "\n")
        with self.assertRaisesRegex(Stop, "drift"):
            paper.verify_inputs(self.snap, self.cfg)

    def test_blind_copies_and_mutation_detection(self):
        write(self.snap / "paper/main.tex", "raw")
        write(self.snap / "work/writer.txt", "DO NOT SHARE")
        locations = []

        def reader(provider, prompt, cwd, retry):
            locations.append(cwd)
            self.assertNotIn("DO NOT SHARE", prompt)
            self.assertFalse((cwd / "task.json").exists())
            self.assertIn("raw", prompt)
            return {}

        with patch("pwo.agents.invoke", side_effect=reader):
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(lambda r: agents.ask(r, self.snap, None, "codex"),
                              ["novelty", "theory"]))
            self.assertEqual(len(set(locations)), 2)
            with self.assertRaisesRegex(Stop, "blind"):
                agents.ask("theory", self.snap, {"summary": "persuasive"}, "codex")

        def mutate(provider, prompt, cwd, retry):
            write(cwd / "paper/main.tex", "changed")
            return {}

        with patch("pwo.agents.invoke", side_effect=mutate), self.assertRaisesRegex(Stop, "modified"):
            agents.ask("novelty", self.snap, None, "codex")
        self.assertEqual((self.snap / "paper/main.tex").read_text(), "raw")

    def test_same_project_locked(self):
        with lock(self.root), self.assertRaisesRegex(Stop, "already running"):
            run(self.root, full=True)

    def test_resume_saved_panel_only(self):
        original = demo.reply

        def stop_at_chair(role):
            if role == "chair":
                raise Stop("quota")
            return original(role)

        with patch("pwo.paper.compile_pdf", return_value=[]), \
                patch("pwo.demo.reply", side_effect=stop_at_chair), self.assertRaises(Stop):
            run(self.root, full=True)
        with patch("pwo.demo.reply", side_effect=original) as calls:
            self.assertEqual(run(self.root, resume=True)["verdict"], PIVOT)
            calls.assert_called_once_with("chair")
        self.assertEqual(len(git(self.root, "tag").splitlines()), 1)
        self.assertEqual(len((self.root / "ledger.jsonl").read_text().splitlines()), 1)
        with self.assertRaises(Stop):
            run(self.root, resume=True)

    def test_broken_gate_prevents_review(self):
        with patch("pwo.cycle.paper.compile_pdf", side_effect=Stop("broken TeX")), \
                patch("pwo.cycle.audit") as review, self.assertRaisesRegex(Stop, "broken TeX"):
            run(self.root, full=True)
        review.assert_not_called()
        self.assertFalse((self.root / "state.json").exists())
        self.assertTrue((self.root / "cycles/0001/blocked.json").exists())

    @unittest.skipUnless(os.environ.get("PWO_TEX_TEST") == "1", "set PWO_TEX_TEST=1 for real TeX")
    def test_real_cycle_and_tamper(self):
        first = run(self.root, full=True)
        self.assertIn("length", first["editorial"])
        second = run(self.root, full=True)
        self.assertEqual(second["verdict"], PIVOT)
        self.assertEqual(first["open"], second["open"])
        self.assertEqual(len((self.root / "ledger.jsonl").read_text().splitlines()), 2)
        self.assertEqual(len(git(self.root, "tag").splitlines()), 2)
        verify(self.root, "0001")
        verify(self.root, "0002")
        write(self.root / "cycles/0002/snapshot/paper/main.tex", "changed")
        with self.assertRaises(Stop):
            verify(self.root, "0002")


class Review(unittest.TestCase):
    def setUp(self):
        self.panel = {role: {"score": 8, "verdict": "PASS", "blockers": []}
                      for role in agents.PANEL}
        self.chair = {"verdict": ACCEPT, "tasks": [], "reason": "Evidence holds", "resolved": {}}

    def test_independent_review_required(self):
        for mode in ["codex-only", "fixture"]:
            self.assertEqual(decide(self.panel, self.chair, {}, {}, "01", mode, {})["verdict"],
                             PIVOT)
        self.assertEqual(decide(self.panel, self.chair, {}, {}, "01", "live", {})["verdict"],
                         PIVOT)
        self.assertEqual(decide(self.panel, self.chair, {}, {}, "01", "live", {}, True)["verdict"],
                         ACCEPT)

    def test_unsupported_citation_or_incomplete_proof(self):
        review = demo.reply("novelty")
        review["citations"]["dag"]["status"] = "unclear"
        self.assertEqual(audit("novelty", review, ["dag"], [])["verdict"], "REJECT")
        with self.assertRaisesRegex(Stop, "Incomplete proof"):
            audit("theory", demo.reply("theory"), [], ["lemma"])

    def test_visual_variants(self):
        review = demo.reply("empirical")
        review.update(verdict="PASS", blockers=[], visual={
            "pdf_checked": True, "findings": ["Page one checked"], "pages_inspected": [1]})
        self.assertEqual(audit("empirical", review, [], [])["verdict"], "PASS")
        review["visual"]["pdf_checked"] = False
        self.assertEqual(audit("empirical", review, [], [])["verdict"], "REJECT")

    def test_chair_cannot_override_blocker_or_regression(self):
        self.panel["theory"]["blockers"] = ["Show the missing argument"]
        res = decide(self.panel, self.chair, {}, {}, "01", "live", {})
        self.assertEqual(res["verdict"], PIVOT)
        self.panel["theory"]["blockers"] = []
        res = decide(self.panel, self.chair, {}, {}, "02", "live", {"score": 25})
        self.assertTrue(res["regression"])
        self.assertEqual(res["verdict"], PIVOT)

    def test_closure_requires_changed_evidence(self):
        key = "evidence/raw/data.json"
        previous = {"open": {"A": "test it"}, "hashes": {key: "unchanged"}}
        self.chair["resolved"] = {"A": {"path": key, "why": "changed result"}}
        for hashes, status in [({key: "unchanged"}, PIVOT), ({"paper/main.tex": "new"}, PIVOT),
                               ({key: "new"}, ACCEPT)]:
            self.assertEqual(decide(self.panel, self.chair, previous, hashes,
                                    "02", "live", {}, True)["verdict"], status)

    def test_key_removal_is_process_local(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "dummy", "ANTHROPIC_API_KEY": "dummy",
                                    "GEMINI_API_KEY": "dummy", "GOOGLE_API_KEY": "dummy"}):
            self.assertNotIn("dummy", clean_env().values())
            self.assertEqual(os.environ["OPENAI_API_KEY"], "dummy")

    def test_rate_limit_retries_once(self):
        failure = subprocess.CompletedProcess([], 1, b"", b"429")
        with patch("pwo.agents.executable", return_value="codex"), \
                patch("pwo.agents.subprocess.run", return_value=failure) as cli, \
                patch("pwo.agents.time.sleep") as sleep, self.assertRaisesRegex(Stop, "quota"):
            agents.invoke("codex", "query", Path.cwd(), retry=True)
        self.assertEqual(cli.call_count, 2)
        self.assertTrue(900 <= sleep.call_args.args[0] <= 1800)
        sleep.assert_called_once()
