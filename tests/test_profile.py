"""NeurIPS two-file source, length and scientific review scope."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, editorial, embedded, evidence, figures, manuscript, paper, policy, team
from pwo.common import Stop, read, write
from pwo.cycle import SAMPLE
from pwo.decision import ACCEPT, REVISE, decide


class Profile(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cfg = read(SAMPLE / "project.json")
        self.metrics = evidence.extract(SAMPLE / "inputs", self.cfg["metrics"])
        self.draft = demo.reply("writer")
        self.out = self.root / "paper"

    def render(self, visuals=None):
        paper.render(self.out, self.draft, self.metrics, self.cfg["references"],
                     tables=self.cfg["tables"], visuals=visuals)
        return (self.out / "main.tex").read_text(encoding="utf-8")

    def test_order_of_first_use_includes_supplement_and_repeated_citations(self):
        ref = self.cfg["references"]["dag"]
        self.cfg["references"] = dict(last=dict(ref, title="Appendix only"), dag=ref,
                                      first=dict(ref, title="Prior research"))
        self.draft["sections"][0]["paragraphs"].insert(0, "Prior evidence [@first].")
        self.draft["appendix"][0]["paragraphs"].append("See [@last] and [@first].")
        tex = self.render()
        self.assertEqual(re.findall(r"\\bibitem\{([^}]+)\}", tex), ["first", "dag", "last"])
        self.assertLess(tex.index(r"\end{thebibliography}"), tex.index(r"\appendix"))
        self.assertLess(tex.index(policy.AI_USE),tex.index(r"\begin{thebibliography}"))
        self.assertRegex(tex,r"\\end\{thebibliography\}\s*\\clearpage\s*\\appendix\s*\\section\*\{Guide to the appendices\}")
        self.assertIn(self.draft["appendix_intro"],tex)
        self.assertIn(r"\usepackage[preprint,nonatbib]{neurips_2026}", tex)
        self.assertNotRegex(tex, r"\\(?:input|include|bibliography)\b|(?i:checklist)")
        self.assertEqual(tex.count(policy.PLACEHOLDER), 1)
        self.assertIn(paper.code_line({}), tex.split(r"\begin{abstract}")[0])
        self.assertEqual(tex.count(paper.ai_use_statement({})), 1)
        self.assertIn(r"\url{https://github.com/AI-MathPhys/paper-writer-orchestrator}",tex)
        for heading in ("Code availability", "Data availability", "Reproducibility", "Reproducibility statement"):
            self.assertNotIn("{" + heading + "}", tex)
        self.assertIn(r"\section{Data and experimental details}", tex)
        reviewed = manuscript.parse(tex)
        self.assertNotIn("will tell you later", str(reviewed))
        self.assertNotIn("Gemini 4 Carbon", str(reviewed))
        self.assertIn("Quality control", str(reviewed))

    def test_writer_cannot_inject_fixed_sections(self):
        for heading in ("NeurIPS Paper Checklist", "Reproducibility statement", *policy.STATEMENTS):
            self.draft["appendix"].append(dict(heading=heading, paragraphs=["Replace this."]))
            with self.assertRaisesRegex(Stop, "fixed statements"):
                self.render()
            self.draft["appendix"].pop()

    def test_publication_fields(self):
        publication = dict(code_url="https://github.com/Example/analysis_code", ai_use="Models A & B.")
        line = paper.code_line(publication)
        self.assertIn(r"\url{https://github.com/Example/analysis_code}", line)
        self.assertNotIn("github.com", policy.review_text(line + "\n"))
        self.assertIn(r"Models A \& B.", paper.ai_use_statement(publication))
        for invalid in ("file:///secret", "https://example.org/a?token=secret", "https://example.org/evil}"):
            with self.assertRaises(Stop):
                paper.code_line(dict(code_url=invalid))

    def test_review_scope_keeps_substantive_reproducibility_and_science(self):
        ignored = ["Only one author listed", "Missing affiliations", "Add email addresses",
                   "AI use statement is blank", "Missing data availability statement",
                   "Code availability not specified", "Missing checklist", "Add a code link",
                   "Missing reproducibility statement", policy.PLACEHOLDER]
        real = ["No split provenance.", "Seed independence is unclear.", "The code leaks labels."]
        proposed = dict(assessment="Missing author affiliations. The baseline is weak.",
                        desk=ignored, reviewer=ignored + real, blockers=ignored + real)
        self.render()
        write(self.out / "layout.json", dict(main_pages=9))
        with patch("pwo.agents.ask", return_value=proposed) as call:
            retained = team.risk(self.root, self.root)
        self.assertNotIn(policy.PLACEHOLDER, call.call_args.args[2]["manuscript"])
        self.assertEqual(retained["assessment"], "The baseline is weak.")
        self.assertEqual(retained["desk"], [])
        self.assertEqual(retained["reviewer"], real)
        self.assertEqual(retained["blockers"], real)
        self.assertEqual(policy.clean(["Missing data availability. The split leaks labels."]),
                         ["The split leaks labels."])

    def test_ignored_only_edits_cannot_force_polish_or_a_research_pivot(self):
        admin = dict(location="Author block", problem="Missing emails", action="Add email addresses")
        science = dict(location="Results", problem="Leakage risk", action="Report held-out analysis")
        row = dict(target="abstract", verdict="REVISE", edits=[admin], takeaway="Check.")
        self.assertEqual(editorial.validate_report("abstract", row)["verdict"], "PASS")
        self.assertEqual(editorial.validate_report("abstract", dict(row, edits=[admin, science]))["edits"],
                         [science])
        panel = {role: dict(verdict="PASS", score=9, blockers=["Missing affiliations"]) for role in agents.PANEL}
        chair = dict(verdict=ACCEPT, reason="Strong advance.", tasks=[], resolved={})
        past = {"open": {"old": "Missing AI use declaration."}}
        for pages in (8, 9, 10, 11):
            length = policy.length_edit(pages)
            edits = {"front": [admin], "length": [length] if length else []}
            decision = decide(panel, chair, past, {}, "1", "live", {}, True, edits)
            self.assertEqual(decision["verdict"], ACCEPT if pages in (9, 10) else REVISE)
            self.assertEqual(decision["open"], {})

    def test_scores_are_reassessed_if_a_reviewer_uses_author_metadata(self):
        first = dict(score=1, verdict="REJECT", blockers=["Too many authors"])
        second = dict(score=8, verdict="PASS", blockers=[])
        with patch("pwo.agents.invoke", side_effect=[first, second]) as model:
            result = agents.ask("theory", self.root, None, "astra")
        self.assertEqual(result, second)
        self.assertEqual(model.call_count, 2)
        self.assertIn("ICLR, ICML and NeurIPS", model.call_args.args[1])
        self.assertIn("spotlight or oral", model.call_args.args[1])

    def test_embedded_graphic_rejects_external_resources(self):
        for bad in (r"\input{hidden}", "/external Do", "BT (text) Tj ET"):
            with self.assertRaises(Stop):
                embedded.checked(bad)

    @unittest.skipUnless(os.environ.get("PWO_TEX_TEST") == "1", "Requires TeX and Poppler")
    def test_nine_and_ten_pages_with_known_page_breaks(self):
        # Test-only TeX controls the page boundaries independently of font and OS.
        tex = self.render()
        head, rest = tex.split(r"\begin{document}", 1)
        tail = rest[rest.index(r"\clearpage"):]
        for count in (9, 10):
            body = r"\newpage{}".join(f"Test page {i}. " for i in range(1, count + 1))
            write(self.out / "main.tex", head + r"\begin{document}" + body + tail)
            paper.compile_pdf(self.out)
            layout = read(self.out / "layout.json")
            self.assertEqual(layout["main_pages"], count)
            self.assertTrue(layout["in_range"])

    @unittest.skipUnless(os.environ.get("PWO_TEX_TEST") == "1", "Requires TeX and Poppler")
    def test_two_files_compile_alone_and_support_blind_reimport(self):
        rows = figures.produce(self.root / "visuals", self.draft, self.metrics, {})
        self.draft = figures.attach(self.draft, rows)
        tex = self.render(rows)
        self.assertNotIn(r"\includegraphics", tex)
        self.assertNotIn(r"\pwoAsset{opening}", embedded.prose(tex))
        isolated = self.root / "isolated"
        isolated.mkdir()
        for filename in ("main.tex", paper.STYLE.name):
            shutil.copyfile(self.out / filename, isolated / filename)
        paper.compile_pdf(isolated)
        layout_report = read(isolated / "layout.json")
        # The supplementary theory boundary measures length but must never
        # become a main-text section for page ownership and visual review.
        self.assertGreater(layout_report["theory_pages"], 0)
        self.assertNotIn("theory-end", layout_report["starts"])
        starts = layout_report["section_pages"]
        self.assertEqual(set(starts), {"introduction", "methods", "experiments", "discussion", "outlook"})
        self.assertLessEqual(starts["experiments"], starts["outlook"])
        first = subprocess.check_output(["pdftotext", "-f", "1", "-l", "1",
                                         str(isolated/"main.pdf"), "-"], encoding="utf8")
        self.assertIn("Code:", first)
        self.assertEqual({p.name for p in isolated.iterdir()},
                         {"main.tex", "neurips_2026.sty", "main.pdf", "layout.json"})
        write(self.root / "sample.txt", "Public example.")
        config = self.root / "import.json"
        write(config, dict(tex="isolated/main.tex", pdf="isolated/main.pdf", scope="Reimport",
                           evidence=dict(sample=dict(file="sample.txt"))))
        layout = manuscript.prepare(config, self.root / "review")
        self.assertEqual(layout["main_figures"], 1)
        self.assertEqual(layout["main_pages"], read(isolated / "layout.json")["main_pages"])
        snap = self.root / "review/snapshot"
        self.assertTrue((snap / "narrative/opening.png").is_file())
        self.assertTrue((snap / "narrative/figure.png").is_file())
        with patch("pwo.agents.invoke", return_value={}) as model:
            agents.ask("theory", self.root, None, "astra")
        prompt = model.call_args.args[1]
        self.assertNotIn("DeviceRGB", prompt)
        self.assertIn("Introduction", prompt)
