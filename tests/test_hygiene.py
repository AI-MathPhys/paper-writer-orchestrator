"""Tests for deterministic pre-audit hygiene, self-containment and figure font checks."""
from pathlib import Path
import tempfile
import unittest

from pwo import finalization as qa, hygiene
from pwo.common import write
from pwo.mathphys import plots


CLEAN_TEX = r"""\documentclass{article}
\begin{document}
\begin{abstract}
A concise standalone summary of the theorem, its hypotheses, proof mechanism, and implications.
\end{abstract}
\section{Introduction}
We analyze stationary fluxes on finite graphs.
\section{Code availability}
Archived scripts are available at \url{https://example.org/repo} and in summary.json.
\begin{thebibliography}{1}
\bibitem{ref1} Author, Phase 1 report, https://example.org/paper.
\end{thebibliography}
\end{document}
"""


class HygieneChecks(unittest.TestCase):
    def test_clean_manuscript_ignores_availability_and_bibliography(self):
        report = hygiene.audit(CLEAN_TEX)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["blockers"], [])
        self.assertEqual(report["advisories"], [])

    def test_detects_artifact_leakage_and_raw_urls_in_body_prose(self):
        dirty = CLEAN_TEX.replace(
            "We analyze stationary fluxes on finite graphs.",
            "In Phase 2 we ran sweep_grid.py producing metrics.csv as a FLAGSHIP RESULT; see https://raw.example.org/run."
        )
        report = hygiene.audit(dirty)
        self.assertEqual(report["status"], "FAIL")
        kinds = {item["kind"] for item in report["artifacts"]}
        self.assertEqual(kinds, {"internal-file", "workflow-label", "raw-url"})
        self.assertGreaterEqual(len(report["blockers"]), 4)

    def test_detects_stylistic_tics_and_abstract_length(self):
        need_not_prose = " ".join(["This operator need not commute with the generator."] * 6)
        tex = CLEAN_TEX.replace(
            r"\section{Introduction}",
            r"\section{Can geometry alone decide phase order?}"
        ).replace("We analyze stationary fluxes on finite graphs.", need_not_prose)
        report = hygiene.audit(tex, abstract="Short abstract.")
        self.assertEqual(report["status"], "WARN")
        self.assertEqual(report["blockers"], [])
        joined = " ".join(report["advisories"])
        self.assertIn("need not", joined)
        self.assertIn("question mark", joined)
        self.assertIn("Abstract is short", joined)

    def test_abstract_conciseness_tiers_and_p1_tightening_blocker(self):
        from pwo import severity
        ok_abs = " ".join(["word"] * 145) + " $a=b$ $c=d$."
        ok_rep = hygiene.audit(CLEAN_TEX, abstract=ok_abs)
        self.assertEqual(ok_rep["status"], "PASS")
        self.assertEqual(ok_rep["metrics"]["abstract"]["words"], 147)

        warn_abs = " ".join(["word"] * 168) + " $x=1$ $y=2$."
        warn_rep = hygiene.audit(CLEAN_TEX, abstract=warn_abs)
        self.assertEqual(warn_rep["status"], "WARN")
        self.assertEqual(warn_rep["blockers"], [])
        self.assertEqual(warn_rep["metrics"]["abstract"]["words"], 170)

        # 176–200 words (including math spans): flagged as P1 tightening blocker.
        p1_abs = " ".join(["word"] * 170) + " " + " ".join(["$x_i=1$"] * 12) + "."
        p1_rep = hygiene.audit(CLEAN_TEX, abstract=p1_abs)
        self.assertEqual(p1_rep["status"], "FAIL")
        self.assertEqual(p1_rep["metrics"]["abstract"]["words"], 182)
        self.assertEqual(p1_rep["metrics"]["abstract"]["severity"], "P1")
        self.assertEqual(len(p1_rep["blockers"]), 1)
        triaged = severity.triage([("hygiene", b) for b in p1_rep["blockers"]])
        self.assertEqual(triaged["p0"], [])
        self.assertEqual(len(triaged["p1"]), 1)
        self.assertEqual(len(triaged["blocking"]), 1)

        # > 200 words: hard P0 blocker.
        p0_abs = " ".join(["word"] * 201) + "."
        p0_rep = hygiene.audit(CLEAN_TEX, abstract=p0_abs)
        self.assertEqual(p0_rep["status"], "FAIL")
        self.assertEqual(p0_rep["metrics"]["abstract"]["severity"], "P0")
        triaged_p0 = severity.triage([("hygiene", b) for b in p0_rep["blockers"]])
        self.assertEqual(len(triaged_p0["p0"]), 1)

    def test_detects_appendix_placed_definition_used_in_body(self):
        plan = dict(
            sections=[dict(heading="Main", purpose="Prove theorem.", claims=["main_thm"])],
            appendices=[dict(heading="Notation", purpose="Define norm.", claims=["core_def"])],
        )
        claims = {
            "core_def": dict(id="core_def", kind="definition", depends=[], statement="Define X.", proof=""),
            "main_thm": dict(id="main_thm", kind="theorem", depends=["core_def"],
                             statement="Using [[core_def]], X is positive.", proof="Direct."),
        }
        issues = hygiene.check_appendix_definitions(plan, claims)
        self.assertEqual(len(issues), 1)
        self.assertIn("core_def", issues[0])
        self.assertIn("main_thm", issues[0])

    def test_pdf_figure_font_check_passes_readable_plot_and_flags_tiny_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = dict(
                kind="plot",
                lead="Instability threshold curve.",
                caption="Critical coupling as a function of hidden circulation.",
                panels=[dict(
                    kind="line",
                    title="Instability threshold",
                    xlabel="Hidden circulation",
                    ylabel="Critical gain",
                    series=[dict(label="Exact", x=[0.0, 0.25, 0.5], y=[14.0, 14.07, 14.29])],
                )],
            )
            pdf = plots.draw(scene, root / "figure-1.pdf")
            row = hygiene.check_pdf_figure_fonts(pdf)
            self.assertIn(row["status"], ("PASS", "NOT CHECKED"))
            if row["status"] == "PASS":
                self.assertGreaterEqual(row["min_pt"], 6.0)

            # Synthetic PDF stream with unreadable 3.5 pt glyphs must fail.
            tiny_pdf = root / "tiny.pdf"
            tiny_pdf.write_bytes(
                b"%PDF-1.4\n1 0 obj\n<< /Length 42 >>\nstream\nBT /F1 3.5 Tf 1 0 0 1 10 10 Tm (tiny) Tj ET\nendstream\nendobj\n"
            )
            bad = hygiene.check_pdf_figure_fonts(tiny_pdf)
            self.assertEqual(bad["status"], "FAIL")
            self.assertLess(bad["min_pt"], 4.0)

    def test_finalization_reports_hygiene_failure_on_leaked_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "draft/main.tex"
            dirty = CLEAN_TEX.replace("We analyze stationary fluxes on finite graphs.", "Generated by run_all.py in Phase 3.")
            write(src, dirty)
            record = qa.finalize(src, root / "handoff")
            self.assertEqual(record["checks"]["hygiene"]["status"], "FAIL")
            self.assertEqual(record["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
