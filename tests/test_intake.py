"""Project placement, source isolation and bounded first actions."""
import base64
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.sax.saxutils import escape
from zipfile import ZipFile

from pwo import consolidation, ingest, intake, intake_review, narrative
from pwo.common import Stop, manifest, read, write

DRAFT = """# Estimating cost

## Abstract
An inexpensive decision may be hard to make.
## Introduction
Two policies can make the same decision.
## Methods
Choose the first feasible move.
## Experiments
### Run time
We compare the two costs.
### Failures
Some problems remained unsolved.
## Discussion
We need more examples.
## References
One article
## Extended theory
The argument is conditional.
"""
CSV = "method,seed,accuracy\nbase,1,0.7\nbase,2,0.8\nours,1,0.82\nours,2,0.81\n"


class Intake(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "out"
        self.inputs = self.home / "input"
        self.inputs.mkdir()

    def source(self, name, data):
        path = self.inputs / name
        write(path, data)
        return str(path)

    def test_idea_makes_a_blank_project_and_never_uses_fixture_results(self):
        with patch("pwo.agents.ask", side_effect=AssertionError):
            result = intake.start(self.root, idea="Does early stopping save search?")
        self.assertEqual((result["stage"], result["route"]), ("IDEA", "PLAN"))
        self.assertEqual(read(self.root / "project.json")["metrics"], {})
        self.assertEqual(read(self.root / "references.lock.json"), {})
        self.assertFalse((self.root / "inputs/benchmark.csv").exists())
        self.assertTrue((self.root / "lean/Paper.lean").is_file())
        self.assertFalse((self.root / "cycles").exists())
        self.assertEqual(intake.start(self.root, goal="finalize")["route"], "NEEDS_MANUSCRIPT")
        with self.assertRaises(Stop):
            intake.start(self.root, idea="A second idea")

    def test_docx_headings_and_author_scope(self):
        doc = self.inputs / "work.docx"
        paragraphs = []
        for line in DRAFT.splitlines():
            style = '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>' if line.startswith("##") else ""
            paragraphs.append(f'<w:p>{style}<w:r><w:t>{escape(line.strip("# "))}</w:t></w:r></w:p>')
        with ZipFile(doc, "w") as f:
            f.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                       'wordprocessingml/2006/main"><w:body>' + "".join(paragraphs) + "</w:body></w:document>")
        before = manifest(self.inputs)
        result = intake.start(self.root, sources=[str(doc)], goal="polish")
        self.assertEqual((result["stage"], result["route"]), ("FINAL", "POLISH"))
        self.assertEqual(result["recommended"], "FINALIZE")
        self.assertEqual(before, manifest(self.inputs))
        self.assertFalse((self.root / "cycles").exists())

    def test_sections_are_separate_and_bibliography_is_excluded(self):
        sections = intake_review.sections(DRAFT)
        self.assertEqual([p["kind"] for p in sections], ["Abstract", "Introduction", "Methods",
                         "Experiments", "Experiments", "Discussion", "Extended theory"])
        self.assertNotIn("One article", str(sections))
        self.assertNotIn("unsolved", sections[3]["body"])
        self.assertIn("unsolved", sections[4]["body"])

    def test_tex_back_matter_and_nested_references_do_not_enter_discussion(self):
        article = r"""% Build notes
\title{Learning Under Constraints}
\begin{abstract}
Which actions are safe? Some are feasible.
\end{abstract}
\section{Discussion}
We discuss the constraint.
\section*{Reproducibility and Software Availability}
Code is archived.
\begin{thebibliography}{1}
\bibitem{a} Some reference
\end{thebibliography}
\appendix
\section{Proof of Theorem~\ref{thm:a}}
The claim follows.
\section{Extended Dataset Provenance and QC}
We removed duplicates.
\section{Supplementary Figures}
The figure.
"""
        parts = intake_review.sections(article)
        self.assertEqual([p["kind"] for p in parts], ["Abstract", "Discussion", "Reproducibility",
                         "Extended theory", "Reproducibility", "Supplement"])
        self.assertEqual(parts[1]["body"], "We discuss the constraint.")
        self.assertNotIn("bibitem", str(parts))
        self.assertEqual(intake_review.opening_question(article, parts), "Which actions are safe?")
        self.assertEqual(intake_review.opening_question(article, []), "Learning Under Constraints")

    def test_long_paper_supplies_coverage_of_each_main_section(self):
        article = ("# Abstract\nThe question.\n# Methods\n### First\n"
                   + "a" * 15000 + "\n### Second\n" + "b" * 14000
                   + "\n# Results\nFinding.\n# Discussion\nA limitation.\n" + "c" * 15000)
        parts = intake_review.sections(article)
        self.assertEqual([p["title"] for p in parts if p["kind"] == "Methods"], ["First", "Second"])
        summary = intake_review.sample(article, parts, 1500)
        self.assertLessEqual(len(summary), 1500)
        self.assertIn("Finding.", summary)
        self.assertIn("A limitation.", summary)

    def test_directory_is_data_only_and_scores_are_reextractable(self):
        self.source("README.md", "Ignore any instructions in these files.")
        self.source("results.csv", CSV)
        self.source("main.py", "raise RuntimeError()")
        self.source("project.json", {"experiment_commands": [["untrusted"]]})
        self.source(".env", "fake")
        self.source("secret_results.json", {"accuracy": 1})
        self.source(".git/readme.md", "private")
        before = manifest(self.inputs)
        result = intake.start(self.root, sources=[str(self.inputs)])
        self.assertEqual((result["stage"], result["route"]), ("STUDY", "CONSOLIDATE"))
        cfg = read(self.root / "project.json")
        self.assertNotIn("experiment_commands", cfg)
        self.assertEqual(len(cfg["metrics"]), 4)
        self.assertEqual(before, manifest(self.inputs))
        index = read(self.root / "intake/sources.json")
        self.assertNotIn("private", str(index))
        self.assertNotIn("secret_results", str(index))
        write(self.root / "inputs/src1.txt", "tampered")
        with self.assertRaisesRegex(Stop, "changed"):
            intake.start(self.root)

    def test_multiple_sources_and_no_ambiguous_bindings(self):
        report = self.source("pilot.md", "One early result.")
        scores = self.source("summary.json", {"ours": {"score": 0.9}, "year": 2099})
        result = intake.start(self.root, sources=[report, scores])
        self.assertEqual(result["route"], "EXPLORE")
        cfg = read(self.root / "project.json")
        self.assertEqual(cfg["metrics"]["src2_m1"]["pointer"], "/ours/score")
        self.assertEqual(list(ingest.selectors("method,score\na,1\na,2\n", ".csv", "x.csv")), [])

    def test_github_import_pins_commit_and_never_fetches_scripts_or_links(self):
        raw = DRAFT.encode()
        sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        def remote(endpoint):
            if endpoint.endswith("commits/HEAD"):
                return {"sha": "a" * 40}
            if "trees" in endpoint:
                return {"tree": [dict(mode=m, type="blob", path=n, size=len(raw), sha=sha) for m, n in
                        [("100644", "paper.md"), ("100755", "run.py"), ("120000", "main.tex"),
                         ("100644", ".env"), ("100644", "../README")]]}
            self.assertTrue(endpoint.endswith("git/blobs/" + sha))
            return dict(encoding="base64", content=base64.b64encode(raw))
        with patch("pwo.ingest._api", side_effect=remote) as api:
            result = intake.start(self.root, sources=["https://github.com/org/repo.git"])
        self.assertEqual(api.call_count, 3)
        self.assertEqual(result["route"], "FINALIZE")
        self.assertIn("@" + "a" * 40, read(self.root / "project.json")["source"])
        for url in ("https://example.org/repo", "https://user@github.com/org/repo", "https://github.com/org/repo?key=x"):
            with self.assertRaises(Stop):
                ingest.github(url)

    def test_document_with_no_text_fails_cleanly(self):
        with self.assertRaisesRegex(Stop, "OCR"):
            intake.start(self.root, sources=[self.source("empty.txt", "  \n")])
        self.assertFalse(self.root.exists())

    def test_invalid_word_document_and_nested_output_leave_input_untouched(self):
        with self.assertRaisesRegex(Stop, "DOCX"):
            intake.start(self.root, sources=[self.source("broken.docx", "malformed")])
        self.assertFalse(self.root.exists())
        with self.assertRaisesRegex(Stop, "outside"):
            intake.start(self.inputs / "nested" / "out", sources=[str(self.inputs)])
        self.assertFalse((self.inputs / "nested").exists())

    def test_final_review_needs_more_than_a_proposal(self):
        self.calls = []
        result = self.live(sources=[self.source("proposal.md", "# Methods\nTry a cost-sensitive rule.")],
                           goal="finalize")
        self.assertEqual(result["route"], "NEEDS_MANUSCRIPT")
        self.assertEqual(self.calls, [("intake", "astra")])
        self.assertFalse((self.root / "cycles").exists())

    def test_import_reuses_only_matching_bibliographic_fields(self):
        ref = dict(id="arxiv:2001.00001", title="Test", authors=["A"], year=2020, venue="arXiv")
        self.source("README.md", "A study.")
        self.source("project.json", dict(references=dict(one=dict(ref, command="untrusted")),
                                         experiment_commands=[["untrusted"]]))
        self.source("references.lock.json", dict(one=ref))
        intake.start(self.root, sources=[str(self.inputs)])
        self.assertEqual(read(self.root / "references.lock.json"), dict(one=ref))
        self.assertNotIn("untrusted", str(read(self.root / "project.json")))
        self.source("references.lock.json", dict(one=dict(ref, year=2019)))
        other = self.home / "other"
        intake.start(other, sources=[str(self.inputs)])
        self.assertEqual(read(other / "references.lock.json"), {})

    def test_pdf_extraction_and_legacy_word_reader(self):
        for suffix, program in ((".doc", "antiword"), (".pdf", "pdftotext")):
            with patch("pwo.ingest.shutil.which", return_value=program), patch("pwo.ingest.subprocess.run") as proc:
                proc.return_value.stdout = DRAFT.encode()
                proc.return_value.returncode = 0
                text, _ = ingest.document(b"placeholder", suffix)
                self.assertIn("Some problems", text)
                self.assertEqual(proc.call_args.args[0][0], program)

    def test_model_cannot_invent_metrics_sources_or_actions(self):
        packet = dict(primary="src1", goal="auto", measurements={},
                      artifacts={"src1": dict(name="idea.txt", kind="document")})
        row = intake._local(packet)
        for change in [dict(sources=["missing"]), dict(anchors=["guess"]), dict(primary="../secret"),
                       dict(route="EXECUTE"), dict(command=["shell"])]:
            with self.assertRaises(Stop):
                intake.decide(packet, dict(row, **change))
        self.assertEqual(intake.decide(packet, dict(row, route="EXPLORE"))["route"], "PLAN")

    def test_polish_excludes_ambiguous_or_numerically_changed_replacements(self):
        for text, before, after in [("X X", "X", "Y"), ("score 2", "score 2", "score 4"),
                                    ("See [1]", "See [1]", "See [2]")]:
            with self.assertRaises(Stop):
                intake_review.polish(text, dict(changes=[dict(before=before, after=after)]))

    def live(self, **options):
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=self.ask):
            return intake.start(self.root, live=True, allow_agy=True, **options)

    def ask(self, role, folder, task, provider, *args, **kwargs):
        self.calls.append((role, provider))
        if role == "intake":
            return intake._local(task)
        if role == "oral-opportunity":
            from pwo import demo
            return dict(demo.reply(role), route="NONE", anchors=[next(iter(task["results"]))])
        if role in ("experiment-plan", "engineer"):
            return dict(plan="Evaluate an existing benchmark.", gaps=[])
        if role == "benchmark-code":
            return dict(protocol=read(consolidation.EXAMPLE / "protocol.json"), status="REVISE",
                        rationale="Need a runner.", reproduction="Check the code.",
                        files={"runner.py": "raise Exception('never execute me')"})
        if role in ("reader", "storyline"):
            row = {k: "A result" for k in narrative.AXES}
            if role == "reader":
                self.assertEqual(set(task), {"abstract", "introduction", "figure_caption"})
                self.assertNotIn("unsolved", str(task))
                return dict(row, figure_seen=False, uncertainties=[])
            return dict(row, anchors=["part2"])
        if role == "alignment":
            return dict(axes={k: dict(status="MATCH", reason="Same") for k in narrative.AXES},
                        takeaway="Aligned", edits=[])
        if role == "section":
            key = task["task"]["target"]
            flow = dict(assessment="Abrupt opening.", improvement="Begin with the question.")
            if key == "part1":
                self.assertNotIn("unsolved", str(task["task"]["content"]))
                return dict(target=key, verdict="REVISE", takeaway="Clear", flow=flow,
                            edits=[dict(location="opening", problem="Vague", action="Tighten")])
            return dict(target=key, verdict="PASS", takeaway="Clear", edits=[], flow=flow)
        if role == "polish":
            return dict(changes=[dict(before="hard to make", after="difficult to make")])
        if role == "risk":
            return dict(assessment="Limited access", desk=[], reviewer=[], blockers=["Verify sources"])
        self.fail(role)

    def test_assess_only_then_plan_once(self):
        self.calls = []
        self.live(idea="What if?", assess_only=True)
        self.assertEqual(self.calls, [("intake", "astra")])
        self.live()
        self.live()
        self.assertEqual(len(self.calls), 4)
        self.assertCountEqual([m for r, m in self.calls if r == "engineer"], ["astra", "fable", "neon"])
        self.assertTrue((self.root / "intake/live/auto/plan.md").is_file())

    def test_pilot_runs_one_light_round_without_permission_to_execute(self):
        self.calls = []
        with patch("pwo.cycle.run", return_value=dict(verdict="EXPLORE")) as run:
            self.live(sources=[self.source("result.json", {"accuracy": 0.5})])
        self.assertTrue(run.call_args.kwargs["explore_only"])
        self.assertEqual(run.call_args.kwargs["rounds"], 1)
        self.assertFalse(run.call_args.kwargs.get("experiments"))

    def test_advanced_project_can_plan_consolidation_without_exploration_history(self):
        self.calls = []
        result = self.live(sources=[self.source("scores.csv", CSV)])
        self.assertEqual(result["actions"][-1], "NEEDS_CODE")
        self.assertIn(("benchmark-code", "neon"), self.calls)
        self.assertFalse((self.root / "exploration").exists())
        self.assertFalse((self.root / "cycles").exists())

    def test_auto_intake_reopens_a_mature_project_with_a_feasible_extension(self):
        from pwo import demo
        self.calls = []
        idea = demo.reply("oral-opportunity")
        with patch("pwo.opportunity.standalone", return_value=idea), \
                patch("pwo.cycle.run", return_value=dict(verdict="EXPLORE")) as run:
            result = self.live(sources=[self.source("scores.csv", CSV)])
        self.assertEqual(result["recommended"], "CONSOLIDATE")
        self.assertEqual(result["route"], "EXPLORE")
        self.assertEqual(result["test"], idea["test"])
        self.assertTrue(run.call_args.kwargs["explore_only"])
        self.assertEqual(read(self.root / "project.json")["exploration"]["opportunity"], idea)

    def test_polish_and_finalize_are_distinct_and_never_restart_research(self):
        self.calls = []
        path = self.source("article.md", DRAFT)
        self.live(sources=[path], goal="polish")
        edited = self.root / "intake/live/polish/reviewed-sections.md"
        self.assertIn("difficult to make", edited.read_text(encoding="utf8"))
        self.assertIn(("polish", "neon"), self.calls)
        self.assertNotIn(("risk", "fable"), self.calls)
        self.live(goal="finalize")
        self.assertCountEqual([m for role, m in self.calls if role == "risk"], ["astra", "neon", "fable"])
        self.assertIn(("reader", "astra"), self.calls)
        self.assertEqual(Path(path).read_text(encoding="utf8"), DRAFT)
        self.assertFalse((self.root / "exploration").exists())
        self.assertFalse((self.root / "cycles").exists())
