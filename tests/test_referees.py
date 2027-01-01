from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, provenance, referees as r
from pwo.common import Stop


class Referees(TestCase):
    def test_title_metadata_does_not_identify_the_authors_to_referees(self):
        pub = dict(mode="ai-only", manuscript_id="GTT-QIN-003")
        tex = (r"\hypersetup{pdftitle={Title},pdfauthor={Grand Tensor AI, Aurelien Pelissier}}" + "\n"
               + self.tex.replace(provenance.PROVENANCE_HEADING,provenance.disclosure_heading(pub=pub))
               + "\n" + r"{\normalsize Grand Tensor AI, Aurelien Pelissier}")
        blind = r.scientific_text(tex)
        self.assertNotIn("Aurelien Pelissier",blind)
        self.assertNotIn("Grand Tensor AI",blind)
        self.assertIn("A result.",blind)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.tex = ("\\author{Example}\nA result.\n\\section*{AI generation and scientific provenance}\n"
                    "Prior verdict.\n\\begin{thebibliography}{1}Citation")
        auth = patch.object(agents, "auth")
        auth.start()
        self.addCleanup(auth.stop)

    def test_panel_receipts_and_independence(self):
        prompts = {}
        def call(model, role, context, prompt, cwd, retry):
            prompts[model] = prompt
            return dict(summary="My own summary", assessment="Evidence", major=["Check 70%."],
                        minor=[], recommendation=r.DECISIONS[r.PANEL.index(model)], rationale="See #1.")
        with patch.object(agents, "assigned_call", side_effect=call) as invoke:
            panel = r.review(self.tex, "Quantum", self.root)
            self.assertEqual(panel, r.review(self.tex, "Quantum", self.root))
            self.assertEqual(invoke.call_count, 3)
            self.assertEqual(set(prompts), set(r.PANEL))
            self.assertEqual(len(set(prompts.values())), 1)
            for prompt in prompts.values():
                self.assertNotIn("Prior verdict", prompt)
                self.assertNotIn("Example", prompt)
                self.assertIn("Citation", prompt)
            r.render(panel, "A & B", "v4", self.root)
            report = (self.root/"report.tex").read_text()
            self.assertIn(r"A \& B", report)
            self.assertIn(r"70\%", report)
            for decision in r.DECISIONS[:3]:
                self.assertIn(decision, report)
            r.review(self.tex, "Other", self.root)
            self.assertEqual(invoke.call_count, 6)
            panel["reviewers"]["opus"]["report"]["recommendation"] = "Reject"
            with self.assertRaises(Stop):
                r.render(panel, "A", "v4", self.root)

    def test_missing_review_is_not_a_vote(self):
        with patch.object(agents, "assigned_call", side_effect=Stop("quota")):
            with self.assertRaisesRegex(Stop, "Incomplete referee panel"):
                r.review(self.tex, "Quantum", self.root)
            self.assertFalse((self.root/"report.md").exists())

    def test_partial_requires_explicit_label(self):
        def call(model, *args):
            if model == "neon":
                raise Stop("quota")
            return dict(assessment=["Point one", "Point two"], summary="Result", major=[],
                        minor=["Detail"], recommendation="Major revision", rationale="Reason")
        with patch.object(agents, "assigned_call", side_effect=call):
            panel = r.review(self.tex, "Quantum", self.root, allow_partial=True)
            r.render(panel, "Test", "v4", self.root)
            text = (self.root/"report.md").read_text()
            self.assertIn("Gemini 4 Neon report is pending", text)
            self.assertIn("Point one\n\nPoint two", text)
            self.assertEqual(text.count("Major revision"), 2)
            panel["pending"] = []
            with self.assertRaises(Stop):
                r.render(panel, "Test", "v4", self.root)

    def test_journal_is_distinct_from_profile(self):
        def record(pub, **opts):
            return provenance.build(dict(mode="ai-only", **pub), "Test", [],
                                    profile="CMP", mode="example", **opts)
        self.assertIn(r"Target journal & \emph{Quantum}", provenance.disclosure(
            record({}, target_journal="Quantum")))
        self.assertEqual(record({})["manuscript"]["target_journal"], "CMP")
        item = record({"target_journal":"A & B"}, target_journal="CMP")
        self.assertIn(r"Target journal & \emph{A \& B}", provenance.disclosure(item))
        self.assertEqual(item["orchestrator"]["profile"], "CMP")
