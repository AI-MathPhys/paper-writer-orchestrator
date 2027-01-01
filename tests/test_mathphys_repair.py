"""Scoped Draft-1/2 repairs and referee-requested public citation auto-fetch."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from pwo.common import read, write
from pwo.mathphys import compact, engine, example, literature as lit, render, research, writing


REF_EXISTING = dict(id="doi:10.1234/existing", title="Existing baseline paper",
                    authors=["Alice Smith"], year=2020, venue="J. Math. Phys.")
REF_FETCHED = dict(id="arxiv:2301.12345v1", title="Spectral geometry of Markov dynamics",
                   authors=["Bob Jones"], year=2023, venue="arXiv")
PAGES = {"1": "Spectral geometry of Markov dynamics Bob Jones",
         "2": "Theorem 1. The symmetric generator determines the spectral triple."}
READER_ANSWER = dict(results=[dict(page=2, locator="Theorem 1", anchor="The symmetric generator determines",
                                   hypotheses="Finite graph.", conclusion="Spectral triple.",
                                   comparison="Exact match.")],
                     limits="Stationary case only.")


class ScopedRepairAndCitationFetch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.plan = example.answer("outline", {})
        self.claims = research.graph(example.CLAIMS)

    def _build_draft0(self, folder, *, with_figure_images=False):
        sess = engine.Session(self.root, dict(venue="CMP", example=True), self.root/"work-0")
        def fake_compile(paper_dir, article, claims, refs):
            if not with_figure_images:
                return []
            imgs = []
            for idx in range(1, len(article["figures"]) + 1):
                p = paper_dir / f"figure-{idx}.png"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"\x89PNG\r\n\x1a\n")
                imgs.append(p)
            return imgs
        with patch.object(render, "compile_paper", side_effect=fake_compile):
            article, _ = writing.build(sess, dict(references={"base": REF_EXISTING}),
                                       example.QUESTION, self.claims, folder, [])
        return article

    def test_repair_scope_isolates_local_section_and_figure_issues(self):
        d0 = self.root/"draft-0"
        article = self._build_draft0(d0)
        # Opening-only issue preserves math sections, conclusion, abstract, and both figures.
        scope = compact.repair_scope(self.claims, self.claims, article, self.plan,
                                     example.QUESTION, ["Clarify the opening motivation."])
        self.assertEqual(scope["affected_sections"], ["introduction"])
        self.assertEqual(scope["affected_figures"], [])
        self.assertIn("math-1", scope["preserved_sections"])
        self.assertIn("abstract", scope["preserved_sections"])
        self.assertEqual(scope["preserved_figures"], [0, 1])

        # Changing central claim "pair" touches math-2, abstract, and figure-2, preserving math-1 & figure-1.
        updated_raw = copy.deepcopy(example.CLAIMS)
        updated_raw[1]["statement"] += " Refined bound."
        new_graph = research.graph(updated_raw)
        scope2 = compact.repair_scope(self.claims, new_graph, article, self.plan,
                                      example.QUESTION, ["Tighten [[pair]]."])
        self.assertIn("math-2", scope2["affected_sections"])
        self.assertIn("abstract", scope2["affected_sections"])
        self.assertNotIn("math-1", scope2["affected_sections"])
        self.assertEqual(scope2["affected_figures"], [1])
        self.assertEqual(scope2["preserved_figures"], [0])

        # Figure-1 only issue touches only figure 0 and preserves all prose sections.
        scope3 = compact.repair_scope(self.claims, self.claims, article, self.plan,
                                      example.QUESTION, ["Improve label spacing in figure-1."])
        self.assertEqual(scope3["affected_sections"], [])
        self.assertEqual(scope3["affected_figures"], [0])
        self.assertEqual(scope3["preserved_figures"], [1])

        # Unmatched global objection falls back conservatively to main sections + abstract.
        scope4 = compact.repair_scope(self.claims, self.claims, article, self.plan,
                                      example.QUESTION, ["Check the limit."])
        self.assertEqual(scope4["unmatched_issues"], ["Check the limit."])
        self.assertTrue({"introduction", "math-1", "math-2", "conclusion", "abstract"} <= set(scope4["affected_sections"]))

    def test_writing_build_scoped_repair_skips_untouched_writers_and_figures(self):
        d0 = self.root/"draft-0"
        d1 = self.root/"draft-1"
        article0 = self._build_draft0(d0, with_figure_images=True)
        called = []
        original = example.answer

        def track(role, task):
            called.append((role, task.get("target")))
            return original(role, task)

        sess = engine.Session(self.root, dict(venue="CMP", example=True), self.root/"work-1")
        repair = dict(
            article=article0,
            reviews=read(d0/"reviews.json"),
            targets=read(d0/"targets.json"),
            director=read(d0/"figures.json"),
            affected_sections=["introduction"],
            affected_figures=[],
        )
        def fake_compile(paper_dir, article, claims, refs):
            imgs = []
            for idx in range(1, len(article["figures"]) + 1):
                p = paper_dir / f"figure-{idx}.png"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"\x89PNG\r\n\x1a\n")
                imgs.append(p)
            return imgs
        with patch.object(example, "answer", side_effect=track), \
                patch.object(render, "compile_paper", side_effect=fake_compile):
            article1, edits = writing.build(sess, dict(references={"base": REF_EXISTING}),
                                            example.QUESTION, self.claims, d1, ["Clarify opening"], repair=repair)
        self.assertEqual(edits, [])
        roles = [r for r, _ in called]
        self.assertIn("introduction", roles)
        self.assertIn("reader", roles)
        self.assertIn("alignment", roles)
        for skipped in ("mathematics", "conclusion", "abstract", "director", "figure", "figure-review"):
            self.assertNotIn(skipped, roles)
        self.assertEqual(article1["abstract"], article0["abstract"])
        self.assertEqual(article1["units"][1:], article0["units"][1:])
        self.assertEqual(article1["figures"], article0["figures"])
        self.assertTrue(read(d1/"reviews.json")["math-1"]["preserved"])
        self.assertTrue(read(d1/"reviews.json")["figure-1"]["preserved"])

    def test_extract_and_fetch_requested_citations_during_repair(self):
        existing = {"base": REF_EXISTING, "dup": dict(REF_FETCHED, id="doi:10.48550/arXiv.2301.12345")}
        texts = [
            "Compare with arXiv:2301.12345v1 and arXiv:2402.09876.",
            "Also check doi:10.1007/s00220-020-03800-z, and hal:hal-01234567v1; ignore duplicate arxiv:2402.09876.",
        ]
        ids = lit.extract_requested_identifiers(texts, existing)
        self.assertEqual(ids, ["arxiv:2402.09876", "doi:10.1007/s00220-020-03800-z", "hal:hal-01234567v1"])

        # Live fetch resolves one paper, records one failure gracefully, and reads the resolved PDF.
        session = Mock(root=self.root, work=self.root/"work", mode="codex-only",
                       cfg=dict(public_literature=True), tracker=Mock(), contributions=[])
        session.ask.return_value = READER_ANSWER
        packet = dict(question="Test question", references={"base": REF_EXISTING}, source_reviews={})
        receipt = dict(edition="arXiv 2301.12345v1", url="https://arxiv.org/pdf/2301.12345v1", sha256="abc123")

        def fake_resolve(ident):
            if ident.startswith("arxiv:2301.12345"):
                return REF_FETCHED
            raise OSError("network offline")

        with patch("pwo.evidence.resolve", side_effect=fake_resolve), \
                patch.object(lit, "acquire", return_value=(receipt, PAGES)):
            added, failed = lit.fetch_requested(
                session, packet, ["Compare with arXiv:2301.12345v1 and doi:10.9999/missing."]
            )
        self.assertEqual(len(added), 1)
        new_key = added[0]
        self.assertIn(new_key, packet["references"])
        self.assertEqual(packet["references"][new_key]["id"], "arxiv:2301.12345v1")
        self.assertEqual(packet["source_reviews"][new_key]["status"], "read")
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["identifier"], "doi:10.9999/missing")
        self.assertTrue((self.root/"work/fetched-citations.json").is_file())


if __name__ == "__main__":
    unittest.main()
