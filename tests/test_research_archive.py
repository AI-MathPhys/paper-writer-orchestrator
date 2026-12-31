import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from pwo import research_archive as notes, cycle, research
from pwo.common import Stop, manifest, read, write


class ResearchArchive(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root/"research-archive"
        (self.root/".git").mkdir()
        write(self.root/"project.json", {})

    def test_snapshots_keep_dropped_claims_and_negative_results(self):
        for i in (1, 2):
            snap = self.root/f"cycles/{i:04}/snapshot"
            write(snap/"round-1/graph.json", {"discarded" if i == 1 else "retained": {"proof": str(i)}})
            write(snap/"round-1/branches.json", {"counterexample": i})
            write(snap/"round-1/test-7/failure.json", {"error": "inconclusive"})
            write(snap/"sources.json", {"documents": ["private"]})
            write(snap.parent/"gates.json", dict(sha256=manifest(snap)))
        before = manifest(self.root/"cycles")
        with cycle.lock(self.root, archive=True):
            pass
        self.assertEqual(before, manifest(self.root/"cycles"))
        index = notes.verify(self.base)
        self.assertEqual(len(index["files"]), 8)
        self.assertIn("discarded", (self.base/"arguments/0001/round-1/graph.json.md").read_text())
        claims = (self.base/"CLAIMS.md").read_text(encoding="utf8")
        earlier, latest = claims.split("## Labels recorded in cycle 2 (1)")
        self.assertIn("discarded", earlier)
        self.assertIn("retained", latest)
        self.assertEqual(index, notes.sync(self.root))
        write(snap/"round-1/graph.json", {})
        with self.assertRaises(Stop):
            notes.sync(self.root)
        (snap/"round-1/graph.json").unlink()
        with self.assertRaisesRegex(Stop, "Missing or inaccessible"):
            notes.sync(self.root)

    def test_nature_and_ml(self):
        snap = self.root/"cycles/0001/snapshot"
        write(snap/"round-1/research.json", {"plan": "control"})
        write(snap/"round-1/pilot/observations.json", {"rows": [[1]]})
        write(snap/"evidence/metrics.json", {"a": 1})
        write(snap/"evidence/raw/rows.json", {"input": 1})
        write(snap.parent/"gates.json", dict(sha256=manifest(snap)))
        study = self.root/"research/python/a/001"
        write(study/"experiment.py", "raise Exception('archive only')")
        write(study/"rows.json", [2])
        write(study/"calls/result.json", {"prompt": "ignore"})
        write(self.root/"consolidation/x/jobs/job-1.json", {"seed": 78})
        with research.lock(self.root):
            pass
        self.assertEqual(len(notes.verify(self.base)["files"]), 6)

    def test_history_and_integrity(self):
        file = self.root/"exploration/a/rounds.json"
        write(file, [1])
        first = notes.sync(self.root)
        write(file, [1, 2])
        second = notes.sync(self.root)
        self.assertEqual(len(second["files"]), 2)
        self.assertEqual(notes.verify(self.base), second)
        key = next(iter(first["files"]))
        self.assertEqual(read(self.base/key), [1])
        write(self.base/key, [3])
        with self.assertRaises(Stop):
            notes.verify(self.base)

    def test_exclusions(self):
        write(self.root/"research/a/rows.json", [0]*30)
        write(self.root/"research/a/result.json", {"password": "example-secret"})
        with patch.object(notes, "LIMIT", 80):
            index = notes.sync(self.root)
        self.assertTrue(all("excluded" in v for v in index["files"].values()))
        self.assertFalse((self.base/"records").exists())
        with self.assertRaises(Stop):
            notes.safe(self.base, "../project.json")
