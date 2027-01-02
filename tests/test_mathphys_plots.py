"""Tests for two-track mathphys matplotlib vector plots and math-locked transition smoothing."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock

from pwo.common import Stop, read
from pwo.mathphys import example, plots, render, research, supervise, writing


PLOT_SCENE = dict(
    kind="plot",
    lead="The critical gain rises quadratically with hidden circulation.",
    caption="Critical coupling $g_c$ versus circulation amplitude $\\epsilon$.",
    panels=[
        dict(
            kind="line",
            title="Stability boundary",
            xlabel="Hidden circulation",
            ylabel="Critical gain",
            series=[
                dict(label="Exact", x=[0.0, 0.25, 0.5, 0.75], y=[14.0, 14.071, 14.286, 14.643],
                     band=[[13.9, 13.97, 14.18, 14.54], [14.1, 14.17, 14.39, 14.74]]),
                dict(label="Reference", x=[0.0, 0.25, 0.5, 0.75], y=[14.0, 14.0, 14.0, 14.0], style="--"),
            ],
            vlines=[dict(value=0.5, label="Tested point")],
            annotations=[dict(x=0.5, y=14.286, text="Stable at g=14.1")],
        ),
        dict(
            kind="phase",
            title="Phase map",
            xlabel="Coupling g",
            ylabel="Circulation",
            x=[13.8, 14.1, 14.4],
            y=[0.0, 0.25, 0.5],
            grid=[[0, 1, 1], [0, 0, 1], [0, 0, 0]],
            phases=["Stable", "Unstable"],
        ),
    ],
)


class MathphysPlotsAndTransitions(unittest.TestCase):
    def test_plot_validation_and_vector_pdf_rendering(self):
        plots.validate(PLOT_SCENE)
        bad = copy.deepcopy(PLOT_SCENE)
        bad["panels"][0]["yscale"] = "log"
        bad["panels"][0]["series"][0]["y"] = [-1.0, 1.0, 2.0, 3.0]
        with self.assertRaisesRegex(Stop, "positive for log scale"):
            plots.validate(bad)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "figure-1.pdf"
            plots.draw(PLOT_SCENE, out)
            self.assertTrue(out.is_file())
            self.assertTrue(out.read_bytes().startswith(b"%PDF-"))
            self.assertGreater(out.stat().st_size, 1500)

    def test_supervise_and_render_support_both_tikz_and_plot_figures(self):
        claims = research.graph(example.CLAIMS)
        fig_task = dict(job=dict(section=2, claim="pair", purpose="Show threshold curve"),
                        claim=claims["pair"], section=dict(paragraphs=["See [[step]]."]))
        supervise.validate_answer("figure", fig_task, PLOT_SCENE)
        tikz_scene = example.answer("figure", dict(job={"section": 1}))
        article_data = dict(
            title="Two-track figures test",
            keywords=["spectral geometry", "collective stability"],
            abstract="A standalone summary of the two-track figure renderer.",
            units=[
                dict(kind="introduction", heading="Introduction", claims=[],
                     paragraphs=["We examine conserved observables."]),
                dict(kind="mathematics", heading="Intermediate step", claims=["step"],
                     paragraphs=["First evaluate one step.", "{{step}}", "Next combine two steps."]),
                dict(kind="mathematics", heading="Composition", claims=["pair"],
                     paragraphs=["Combining the equalities gives the theorem.", "{{pair}}", "This closes the proof."]),
            ],
            figures=[
                dict(job=dict(section=1, claim="step", purpose="Schematic"), scene=tikz_scene),
                dict(job=dict(section=2, claim="pair", purpose="Threshold"), scene=PLOT_SCENE),
            ],
        )
        tex, _ = render.article(article_data, claims, {})
        self.assertIn(r"\usepackage{tikz}", tex)
        self.assertIn(r"\usepackage{graphicx}", tex)
        self.assertIn(r"\begin{tikzpicture}", tex)
        self.assertIn(r"\includegraphics[width=0.96\linewidth]{figure-2.pdf}", tex)

        if shutil.which("pdflatex") and shutil.which("pdftoppm"):
            with tempfile.TemporaryDirectory() as tmp:
                paper_dir = Path(tmp) / "paper"
                imgs = render.compile_paper(paper_dir, article_data, claims, {})
                self.assertEqual(len(imgs), 2)
                self.assertTrue((paper_dir / "figure-2.pdf").is_file())
                self.assertTrue((paper_dir / "main.pdf").is_file())

    def test_smooth_transitions_locks_math_and_quantifiers(self):
        claims = research.graph(example.CLAIMS)
        body = [
            dict(kind="introduction", heading="Introduction", claims=[],
                 paragraphs=["Every state satisfies the hypothesis on $X$."]),
            dict(kind="mathematics", heading="Step one", claims=["step"],
                 paragraphs=["Evaluate $q(Tx)$ at the first step.", "{{step}}", "This fixes $q(Tx)$."]),
            dict(kind="mathematics", heading="Step two", claims=["pair"],
                 paragraphs=["Now apply [[step]] to reach $q(x)$.", "{{pair}}", "Done."]),
        ]
        keys = ["introduction", "math-1", "math-2"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            session = Mock(mode="mixed", cfg={})
            # Join 1 is safe (preserves $X$, every, $q(Tx)$).
            # Join 2 attempts to mutate math ($q(x)$ -> $q(y)$) and must be rejected without touching join 1.
            session.ask.return_value = dict(edits=[
                dict(index=1,
                     closing="Every state satisfies the hypothesis on $X$, setting up the first iterate.",
                     opening="To track that iterate, evaluate $q(Tx)$ at the first step."),
                dict(index=2,
                     closing="This fixes $q(Tx)$.",
                     opening="Now apply [[step]] to reach $q(y)$."),
            ])
            result = writing.smooth_transitions(session, body, keys, claims, {}, folder)
            self.assertEqual(len(result["applied"]), 1)
            self.assertEqual(result["applied"][0]["index"], 1)
            self.assertEqual(len(result["rejected"]), 1)
            self.assertEqual(result["rejected"][0]["index"], 2)
            # Join 1 updated; join 2 rolled back cleanly.
            self.assertIn("setting up the first iterate", body[0]["paragraphs"][-1])
            self.assertEqual(body[2]["paragraphs"][0], "Now apply [[step]] to reach $q(x)$.")
            self.assertTrue((folder / "transitions.json").is_file())

    def test_plot_normalizes_latex_mathtext_aliases_and_rejects_bad_math(self):
        aliased = copy.deepcopy(PLOT_SCENE)
        aliased["panels"][0]["title"] = "(a) Gap $\\ge (4/3)m$ and $|k|\\le m$"
        aliased["panels"][0]["annotations"][0]["text"] = "Bound $\\lvert\\Delta\\rvert\\ge 1, \\text{ok}$"
        aliased["panels"][0]["vlines"][0]["label"] = "$x\\to 0$, $y\\ne 1$"
        plots.validate(aliased)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "aliased.pdf"
            plots.draw(aliased, out)
            self.assertTrue(out.is_file() and out.read_bytes().startswith(b"%PDF-"))

        broken = copy.deepcopy(PLOT_SCENE)
        broken["panels"][0]["annotations"][0]["text"] = "$\\nonexistentmacro{x}$"
        with self.assertRaisesRegex(Stop, "unsupported Matplotlib mathtext"):
            plots.validate(broken)

    def test_long_figure_caption_avoids_tex_maxdimen_overflow(self):
        if not (shutil.which("pdflatex") and shutil.which("pdftoppm")):
            self.skipTest("pdflatex/pdftoppm required")
        claims = research.graph(example.CLAIMS)
        long_plot = copy.deepcopy(PLOT_SCENE)
        long_plot["caption"] = "Detailed multi-panel analysis. " + ("Panel explanation text with bound $x \\ge 0$. " * 120)
        article_data = dict(
            title="Long caption test",
            keywords=["captions"],
            abstract="Verifies long figure captions compile without TeX maxdimen overflow.",
            units=[
                dict(kind="introduction", heading="Introduction", claims=[],
                     paragraphs=["We examine conserved observables."]),
                dict(kind="mathematics", heading="Intermediate step", claims=["step"],
                     paragraphs=["First evaluate one step.", "{{step}}", "Next combine two steps."]),
                dict(kind="mathematics", heading="Composition", claims=["pair"],
                     paragraphs=["Combining the equalities gives the theorem.", "{{pair}}", "This closes the proof."]),
            ],
            figures=[dict(job=dict(section=2, claim="pair", purpose="Long caption"), scene=long_plot)],
        )
        with tempfile.TemporaryDirectory() as tmp:
            paper_dir = Path(tmp) / "paper"
            imgs = render.compile_paper(paper_dir, article_data, claims, {})
            self.assertEqual(len(imgs), 1)
            self.assertTrue((paper_dir / "main.pdf").is_file())


if __name__ == "__main__":
    unittest.main()
