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

    def test_tagged_edits_and_p2_advisories_preserve_untouched_sections_and_figures(self):
        d0 = self.root / "draft-0-tags"
        article = self._build_draft0(d0, with_figure_images=True)
        # Anonymous section/figure edits tagged by writing.build() stay strictly local in repair_scope().
        scope = compact.repair_scope(
            self.claims, self.claims, article, self.plan, example.QUESTION,
            [
                "[math-2] Paragraph 3, sentence 2 is abrupt.",
                "[figure-1] panel (a): boundary stroke clipped.",
                "Published-edition verification for 1978 journal PDF failed with HTTPError (paywalled historical edition).",
                "Extension to infinite graphs is out of scope (companion paper).",
                compact.POLISH_REQUIRED,
            ],
        )
        self.assertEqual(scope["unmatched_issues"], [])
        self.assertEqual(scope["affected_sections"], ["math-2"])
        self.assertIn("math-1", scope["preserved_sections"])
        self.assertIn("introduction", scope["preserved_sections"])
        self.assertIn("abstract", scope["preserved_sections"])
        self.assertEqual(scope["affected_figures"], [0])
        self.assertEqual(scope["preserved_figures"], [1])

        # Verify writing.build() emits [target_key]-tagged edits for anonymous review feedback.
        d_tag = self.root / "draft-tag-emit"
        sess = engine.Session(self.root, dict(venue="CMP", example=True), self.root / "work-tag")
        orig = example.answer
        def rev_math2(role, task):
            if role == "review" and task.get("target") == "math-2":
                return dict(verdict="REVISE", assessment="Abrupt.", improvement="Bridge.",
                            edits=["Paragraph 3, sentence 2 is abrupt."])
            return orig(role, task)
        with patch.object(example, "answer", side_effect=rev_math2), \
                patch.object(render, "compile_paper", return_value=[]):
            _, edits = writing.build(sess, dict(references={"base": REF_EXISTING}),
                                     example.QUESTION, self.claims, d_tag, [])
        self.assertIn("[math-2] Paragraph 3, sentence 2 is abrupt.", edits)

    def test_writing_build_defer_polish_skips_figures_transitions_and_layout(self):
        d0 = self.root / "draft-defer"
        sess = engine.Session(self.root, dict(venue="CMP", example=True), self.root / "work-defer")
        called = []
        orig = example.answer
        def track(role, task):
            called.append(role)
            return orig(role, task)
        with patch.object(example, "answer", side_effect=track), \
                patch.object(render, "compile_paper", return_value=[]) as comp, \
                patch("pwo.layout.refine", side_effect=AssertionError("layout.refine must be deferred")):
            article, edits = writing.build(sess, dict(references={"base": REF_EXISTING}),
                                           example.QUESTION, self.claims, d0, [], defer_polish=True)
        self.assertTrue(article.get("deferred_polish"))
        self.assertEqual(article["figures"], [])
        self.assertEqual(comp.call_count, 1)
        for skipped in ("transitions", "director", "figure", "figure-review"):
            self.assertNotIn(skipped, called)
        self.assertIn("reader", called)
        self.assertIn("alignment", called)

    def test_precheck_repairs_claims_and_fetches_citations_before_drafting_and_skips_core_repair_when_math_passes(self):
        # 1. Precheck clears a rigor defect + novelty citation gap before writing.build() ever runs.
        snap = self.root / "snap"
        write(snap / "sources.json", dict(question=example.QUESTION, references={"base": REF_EXISTING}))
        raw = {c["id"]: copy.deepcopy(c) for c in example.CLAIMS}
        pre_dir = self.root / "cons"
        base_work = self.root / "work-pre"
        audit_round = [0]
        core_calls = []

        def fake_audit(sess, pkt, graph, folder, article=None):
            audit_round[0] += 1
            if audit_round[0] == 1:
                return dict(
                    rigor=dict(verdict="RESEARCH", why="Gap", tasks=["Tighten hypothesis in [[pair]]."], claims={k: "Check" for k in graph}),
                    physics=dict(verdict="PASS", why="Ok", tasks=[], claims={k: "Ok" for k in graph}),
                    novelty=dict(verdict="RESEARCH", why="Missing ref", tasks=["Compare with arXiv:2301.12345v1."], claims={k: "Check" for k in graph}),
                )
            return {l: dict(verdict="PASS", why="Ok", tasks=[], claims={k: "Ok" for k in graph})
                    for l in ("rigor", "physics", "novelty")}

        def fake_ask(role, task, **kw):
            if role == "core-repair":
                core_calls.append(task)
                updated = copy.deepcopy(task["claims"]["pair"])
                updated["statement"] += " Under finite-orbit hypothesis."
                return dict(response="Tightened pair.", changes=[dict(id="pair", statement=updated["statement"], proof=updated["proof"])], unresolved=[])
            raise AssertionError(f"Unexpected role {role}")

        sess = Mock(root=self.root, work=base_work, mode="codex-only", cfg=dict(venue="CMP"), tracker=Mock(), contributions=[])
        sess.ask.side_effect = fake_ask
        packet = dict(question=example.QUESTION, references={"base": REF_EXISTING})
        with patch.object(research, "audit", side_effect=fake_audit), \
                patch("pwo.evidence.resolve", return_value=REF_FETCHED):
            repaired_raw, math_unres, rem = compact._precheck(sess, packet, raw, pre_dir, base_work)
        self.assertFalse(math_unres)
        self.assertEqual(rem, [])
        self.assertEqual(len(core_calls), 1)
        self.assertIn("Under finite-orbit hypothesis.", repaired_raw["pair"]["statement"])
        self.assertEqual(len(packet["references"]), 2)
        self.assertTrue((pre_dir / "precheck/decision.json").is_file())

        # 2. When rigor & physics pass and only novelty has a citation gap, precheck skips core-repair completely.
        pre_dir2 = self.root / "cons2"
        base_work2 = self.root / "work-pre2"
        nov_calls = [0]
        def fake_audit_nov(sess, pkt, graph, folder, article=None):
            nov_calls[0] += 1
            if nov_calls[0] == 1:
                return dict(
                    rigor=dict(verdict="PASS", why="Ok", tasks=[], claims={k: "Ok" for k in graph}),
                    physics=dict(verdict="PASS", why="Ok", tasks=[], claims={k: "Ok" for k in graph}),
                    novelty=dict(verdict="RESEARCH", why="Missing ref", tasks=["Compare with arXiv:2301.12345v1."], claims={k: "Check" for k in graph}),
                )
            return {l: dict(verdict="PASS", why="Ok", tasks=[], claims={k: "Ok" for k in graph})
                    for l in ("rigor", "physics", "novelty")}
        sess2 = Mock(root=self.root, work=base_work2, mode="codex-only", cfg=dict(venue="CMP"), tracker=Mock(), contributions=[])
        sess2.ask.side_effect = AssertionError("core-repair must be skipped when rigor & physics pass")
        packet2 = dict(question=example.QUESTION, references={"base": REF_EXISTING})
        with patch.object(research, "audit", side_effect=fake_audit_nov), \
                patch("pwo.evidence.resolve", return_value=REF_FETCHED):
            _, math_unres2, rem2 = compact._precheck(sess2, packet2, raw, pre_dir2, base_work2)
        self.assertFalse(math_unres2)
        self.assertEqual(rem2, [])
        self.assertEqual(nov_calls[0], 2)
        self.assertEqual(len(packet2["references"]), 2)

    def test_compact_draft_skips_core_repair_when_rigor_and_physics_pass(self):
        snap = self.root / "snap-skip"
        write(snap / "sources.json", dict(question=example.QUESTION, references={"base": REF_EXISTING}))
        last = dict(cycle="0001", synthesis=dict(claims=example.CLAIMS), tasks=[], retrospective=None)
        decision = dict(selected=["step", "pair"], thesis=example.QUESTION, audience="Physicists",
                        recommended="CMP", fit_reason="Strong fit.")
        directory = self.root / "cons-skip"
        base_work = self.root / "work-skip"
        sess = engine.Session(self.root, dict(venue="CMP", formalization="off", example=True), base_work)
        sess.mode = "codex-only"
        sess.tracker = Mock()
        core_repair_called = []
        audit_calls = [0]

        def fake_audit(s, pkt, graph, folder, article=None):
            audit_calls[0] += 1
            if article is None:
                res = {l: dict(verdict="PASS", why="Ok", tasks=[], claims={k: "Ok" for k in graph})
                       for l in ("rigor", "physics", "novelty")}
            elif audit_calls[0] == 2:
                # draft-0 final audit: rigor & physics PASS, only exposition REVISE!
                res = dict(
                    rigor=dict(verdict="PASS", findings="Ok", tasks=[], claims={k: "Ok" for k in graph}),
                    physics=dict(verdict="PASS", findings="Ok", tasks=[], claims={k: "Ok" for k in graph}),
                    novelty=dict(verdict="PASS", findings="Ok", tasks=[], claims={k: "Ok" for k in graph}),
                    exposition=dict(verdict="REVISE", findings="Opening", tasks=["[introduction] Clarify opening motivation."], claims={k: "Ok" for k in graph}),
                )
            else:
                res = {l: dict(verdict="PASS", findings="Ok", tasks=[], claims={k: "Ok" for k in graph})
                       for l in ("rigor", "physics", "novelty", "exposition")}
            write(folder / "referees.json", res)
            return res

        def fake_build(s, pkt, thesis, graph, out, issues, *, repair=None, defer_polish=False):
            art = dict(title="Test", keywords=["k"], abstract="Standalone.", units=[
                dict(kind="introduction", heading="Introduction", claims=[], paragraphs=["Opening."]),
                dict(kind="mathematics", heading="Step", claims=["step"], paragraphs=["Pre.", "{{step}}", "Post."]),
                dict(kind="mathematics", heading="Pair", claims=["pair"], paragraphs=["Pre.", "{{pair}}", "Post."]),
                dict(kind="conclusion", heading="Discussion", claims=[], paragraphs=["Closing."]),
            ], figures=[])
            if defer_polish:
                art["deferred_polish"] = True
            write(out / "article.json", art)
            write(out / "outline.json", self.plan)
            write(out / "reviews.json", {})
            write(out / "targets.json", {})
            write(out / "paper/layout.json", dict(overfull=[]))
            write(out / "paper/citations.json", ["base"])
            write(out / "paper/main.tex", r"\begin{document}Test.\end{document}")
            return art, []

        with patch.object(research, "audit", side_effect=fake_audit), \
                patch.object(writing, "build", side_effect=fake_build) as m_build, \
                patch.object(compact, "ask_checked", side_effect=lambda *a, **kw: core_repair_called.append(a)), \
                patch.object(compact.telemetry, "report"), \
                patch("pwo.manuscript_review.gate", return_value=[]):
            result = compact.draft(sess, snap, last, decision, directory, {})
        self.assertEqual(result["verdict"], "ADVISORY_ONLY")
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(core_repair_called, [])
        self.assertTrue(read(directory / "draft-1/response.json")["skipped"])
        self.assertEqual(m_build.call_count, 2)
        self.assertEqual(read(directory / "draft-1/repair-scope.json")["affected_sections"], ["introduction"])

    def test_deferred_polish_draft_forces_final_polish_pass_without_core_repair(self):
        snap = self.root / "snap-def"
        write(snap / "sources.json", dict(question=example.QUESTION, references={"base": REF_EXISTING}))
        last = dict(cycle="0001", synthesis=dict(claims=example.CLAIMS), tasks=[], retrospective=None)
        decision = dict(selected=["step", "pair"], thesis=example.QUESTION, audience="Physicists",
                        recommended="CMP", fit_reason="Strong fit.")
        directory = self.root / "cons-def"
        base_work = self.root / "work-def"
        sess = engine.Session(self.root, dict(venue="CMP", formalization="off", example=True), base_work)
        sess.mode = "codex-only"
        sess.tracker = Mock()
        build_calls = []

        def fake_audit(s, pkt, graph, folder, article=None):
            res = {l: dict(verdict="PASS", findings="Ok", tasks=[], claims={k: "Ok" for k in graph})
                   for l in ("rigor", "physics", "novelty", "exposition")}
            write(folder / "referees.json", res)
            return res

        def fake_build(s, pkt, thesis, graph, out, issues, *, repair=None, defer_polish=False):
            build_calls.append(dict(defer_polish=defer_polish, replan=bool(repair and repair.get("replan_figures")),
                                    affected=None if not repair else repair.get("affected_sections")))
            art = dict(title="Test", keywords=["k"], abstract="Standalone.", units=[
                dict(kind="introduction", heading="Introduction", claims=[], paragraphs=["Opening."]),
                dict(kind="mathematics", heading="Step", claims=["step"], paragraphs=["Pre.", "{{step}}", "Post."]),
                dict(kind="mathematics", heading="Pair", claims=["pair"], paragraphs=["Pre.", "{{pair}}", "Post."]),
                dict(kind="conclusion", heading="Discussion", claims=[], paragraphs=["Closing."]),
            ], figures=[])
            if defer_polish:
                art["deferred_polish"] = True
            write(out / "article.json", art)
            write(out / "outline.json", self.plan)
            write(out / "reviews.json", {})
            write(out / "targets.json", {})
            write(out / "paper/layout.json", dict(overfull=[]))
            write(out / "paper/citations.json", ["base"])
            write(out / "paper/main.tex", r"\begin{document}Test.\end{document}")
            return art, []

        # Simulate precheck ending with math_unresolved=True so draft-0 runs with defer_polish=True;
        # when draft-0 passes audit cleanly, draft-1 MUST run final polish (defer_polish=False,
        # replan_figures=True, core-repair skipped, 0 sections needlessly rewritten).
        raw_map = {c["id"]: copy.deepcopy(c) for c in example.CLAIMS}
        with patch.object(compact, "_precheck", return_value=(raw_map, True, ["Tighten bound."])), \
                patch.object(research, "audit", side_effect=fake_audit), \
                patch.object(writing, "build", side_effect=fake_build), \
                patch.object(compact, "ask_checked", side_effect=AssertionError("core-repair must be skipped")), \
                patch.object(compact.telemetry, "report"), \
                patch("pwo.manuscript_review.gate", return_value=[]):
            result = compact.draft(sess, snap, last, decision, directory, {})
        self.assertEqual(result["verdict"], "ADVISORY_ONLY")
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(build_calls, [
            dict(defer_polish=True, replan=False, affected=None),
            dict(defer_polish=False, replan=True, affected=[]),
        ])
        self.assertEqual(read(directory / "draft-0/decision.json")["issues"], [compact.POLISH_REQUIRED])
        self.assertTrue(read(directory / "draft-1/response.json")["skipped"])


if __name__ == "__main__":
    unittest.main()
