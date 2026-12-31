"""Offline contracts for the shared CMP and ATMP article, including real cross-references."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pwo import policy
from pwo.common import Stop, read
from pwo.mathphys import engine, example, render, research, supervise, writing


class Article(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.graph = research.graph(example.CLAIMS)
        self.plan = example.answer("outline", {})

    def test_outline_and_closing(self):
        for bad in ([], "example", ["x;y"], [r"\input{bad}"], [""]):
            with self.subTest(bad=bad), self.assertRaises(Stop):
                writing.validate_plan(dict(self.plan, keywords=bad), self.graph)
        specs = writing.assignments(self.plan, "What changes?")
        self.assertEqual(specs["conclusion"]["heading"], "Interpretation and discussion")
        self.plan.update(conclusion=False, appendices=[dict(heading="Detail", purpose="Scope", claims=[])])
        specs = writing.assignments(self.plan, "What changes?")
        self.assertTrue(specs["math-2"]["integrated_discussion"])
        self.assertNotIn("conclusion", specs)
        self.assertTrue(specs["appendix-guide"]["guide"])
        self.assertEqual(writing.split_existing(r"\section{Interpretation and discussion}Meaning.")[0][0],
                         "conclusion")
        for source in (r"\section{Discussion}Body.\bibliography{refs}\appendix\section{Proof}Details.",
                       "Discussion\nBody.\nReferences\nCitation.\nAppendix A: Proof\nDetails.",
                       "Discussion\nBody.\nReferences\nCitation.\nAppendices\nDetails."):
            imported = writing.split_existing(source)
            self.assertEqual([kind for kind, _, _ in imported], ["conclusion", "appendix"])
            self.assertEqual(imported[-1][-1], "Details.")
            self.assertNotIn("Citation.", str(imported))
        parts = writing.split_existing("Discussion\nMeaning.\nAI use statement\nAdministrative text.")
        self.assertEqual(parts, [("conclusion", "Discussion", "Meaning.")])

    def test_prose_encloses_each_marker_including_on_supervised_runs(self):
        task = dict(assigned=dict(kind="mathematics", claims=["step"]), claims=self.graph, references={})
        head = "{{subsection:What changes}}"
        good = ["Motivation.", head, "Reason.", "{{step}}", "Consequence."]
        supervise.validate_answer("mathematics", task, dict(paragraphs=good))
        for bad in (good[1:], good[:-1], ["{{step}}", "End."], ["Why?", "{{step}}", head, "End."],
                    ["Why?", head, "{{step}}", "End."], [*good, "{{paragraph:Next.}}"],
                    [*good, r"{{subsection:\input{secret}}}", "End."],
                    [*good, "{{subsection: }}", "End."], [*good, "{{unknown:Title}}", "End."],
                    [*good[:-1], "$x$"], [*good[:-1], "[[step]]."]):
            with self.subTest(bad=bad), self.assertRaises(Stop):
                supervise.validate_answer("mathematics", task, dict(paragraphs=bad))
        with self.assertRaises(Stop):
            writing.validate_unit(dict(kind="abstract", claims=[], paragraphs=[head]))

    def test_integrated_discussion_is_written_against_the_actual_introduction(self):
        session = engine.Session(self.root, dict(example=True, venue="CMP"), self.root)
        answer = example.answer
        def respond(role, task):
            if role == "outline":
                return dict(self.plan, conclusion=False)
            if role == "mathematics" and task["assigned"].get("integrated_discussion"):
                self.assertIn("velocity", task["completed"]["introduction"][0])
                self.assertEqual(len(task["completed"]["outcomes"]), 1)
                self.assertIn("before", task["neighbors"])
            return answer(role, task)
        with patch.object(example, "answer", side_effect=respond), \
                patch.object(render, "compile_paper", return_value=[]):
            article, _ = writing.build(session, dict(references={}), "Question", self.graph, self.root, [])
        target = read(self.root/"targets.json")["math-2"]
        self.assertEqual(target["opening"], article["units"][0]["paragraphs"])

    def test_actual_transitions_and_targeted_revision(self):
        config = dict(example=True, venue="CMP",
                      byline=dict(author="Example Author", correspondence="author@example.org"))
        session = engine.Session(self.root, config, self.root)
        answer = example.answer
        events = []
        def respond(role, task):
            self.assertNotIn("author@example.org", json.dumps(task))
            events.append(role)
            if role == "outline":
                return dict(self.plan, appendices=[
                    dict(heading="Local condition", purpose="Locate the hypothesis.", claims=[]),
                    dict(heading="Level sets", purpose="Interpret the conclusion.", claims=[])])
            if role == "appendix":
                if task["assigned"].get("guide"):
                    self.assertEqual(task["completed"][-1]["heading"],"Level sets")
                    self.assertTrue(task["completed"][-1]["closing"])
                return dict(paragraphs=["Supporting material for " + task["assigned"]["heading"] + "."])
            if role == "mathematics" and task["target"] == "math-1":
                self.assertEqual(task["neighbors"]["after"]["heading"], "Conservation over two steps")
                if not task.get("correction"):
                    return dict(paragraphs=["A reason.", "{{step}}"])
                return dict(paragraphs=["A reason.", "{{step}}", "Revised consequence."])
            if role == "conclusion":
                self.assertEqual(task["completed"]["outcomes"][0]["closing"], "Revised consequence.")
                self.assertIn("velocity", task["completed"]["introduction"][0])
            if role == "alignment":
                self.assertEqual(task["transitions"][1]["closing"], "Revised consequence.")
                self.assertIn("intermediate", task["transitions"][1]["opening"])
                self.assertIn("energy", task["discussion"][0])
                self.assertEqual(task["transitions"][-1]["right"], "Level sets")
                return dict(verdict="REVISE", assessment="The connection is missing.",
                            improvement="Explain the substitution.", edits=["Connect the two steps."])
            return answer(role, task)
        with patch.object(example, "answer", side_effect=respond), \
                patch.object(render, "compile_paper", return_value=[]) as compile_paper:
            article, edits = writing.build(session, dict(references={}), "Question", self.graph, self.root, [])
        self.assertEqual(edits, ["Connect the two steps."])
        self.assertLess(events.index("conclusion"), events.index("abstract"))
        self.assertIn("appendix-guide", read(self.root/"reviews.json"))
        self.assertNotIn("byline", article)
        tex, _ = render.article(compile_paper.call_args.args[1], self.graph, {})
        self.assertIn(r"\section*{Guide to the appendices}", tex)
        self.assertLess(tex.index(r"\appendix"), tex.index(r"\section{Local condition}"))
        self.assertEqual(tex.count(r"\appendix"), 1)
        self.assertIn(r"\url{mailto:author@example.org}", tex)

    def sample(self):
        return dict(title="Motion & invariance", abstract="A simple case.", figures=[], keywords=["states", "motion"],
                    byline=dict(author="A & B", correspondence="example_author@example.org"), units=[
                        dict(kind="introduction", heading="Introduction", paragraphs=["An observable [@prior]."]),
                        dict(kind="mathematics", heading="Iteration",
                             paragraphs=["One update.", "{{step}}", "Consider the input.",
                                         "{{subsection:Two updates}}", "Use $$q(Tx)=q(x).$$",
                                         "{{pair}}", "This identifies the value."]),
                        dict(kind="conclusion", heading="Interpretation and discussion",
                             paragraphs=["Return to [[pair]].", "{{paragraph:Scope.}}", "Here it applies."]),
                        dict(kind="appendix", heading="Details", paragraphs=["For [[step]]."])])

    refs = dict(prior=dict(authors=["Example Author"], title="Prior article", venue="Example",
                           year=2025, id="arxiv:2501.00001"))

    def test_layout_and_unchanged_shared_text(self):
        tex, cited = render.article(self.sample(), self.graph, self.refs)
        self.assertEqual(cited, ["prior"])
        for part in (r"\documentclass[11pt]{article}", r"\usepackage[margin=1.02in]{geometry}",
                     r"\usepackage{lmodern}", r"\numberwithin{equation}{section}", r"\title{\textbf{Motion \& invariance}}",
                     r"\date{}", r"\noindent\textbf{Keywords.} states; motion.", r"\subsection{Two updates}",
                     r"\paragraph{Scope.}", r"\begin{equation}q(Tx)=q(x).\end{equation}", r"\Cref{cl:step}"):
            self.assertIn(part, tex)
        self.assertNotIn("%PWO_", tex)
        self.assertIn(r"\url{mailto:example_author@example.org}", tex)
        self.assertNotIn("Formal Verification", tex)
        self.assertNotIn(r"\usepackage{tikz}", tex)
        self.assertLess(tex.index(r"\maketitle"), tex.index(r"\begin{abstract}"))
        self.assertLess(tex.index(policy.AI_USE),tex.index(r"\begin{thebibliography}"))
        self.assertRegex(tex,r"\\end\{thebibliography\}\s*\\clearpage\s*\\appendix")
        self.assertTrue(any(kind=="appendix" and heading=="Details"
                            for kind,heading,_ in writing.split_existing(tex)))
        self.assertEqual(render.text("$$x$$ [[step]]", self.graph, {}, []), r"\[x\] Lemma~\ref{cl:step}")
        with self.assertRaises(Stop):
            render.byline(dict(author="Someone", correspondence=r"x}\input{file}"))

    def test_ai_only_even_with_legacy_note_or_repository(self):
        for appendix in (True, False):
            article = dict(self.sample(), verification_note="Old note.",
                           publication=dict(code_url="https://example.org/source", lean_verified=True))
            if not appendix:
                article["units"].pop()
            tex, _ = render.article(article, self.graph, self.refs)
            self.assertEqual(tex.count(r"\section*{AI use statement}"), 1)
            self.assertEqual(tex.count(policy.AI_USE), 1)
            self.assertIn(r"\url{https://github.com/AI-MathPhys/paper-writer-orchestrator}",tex)
            self.assertNotIn("availability", tex.lower())
            self.assertNotIn("Old note.", tex)
            self.assertNotIn("example.org/source", tex)
            self.assertNotIn(policy.AI_USE, str(writing.split_existing(tex)))
            self.assertLess(tex.index(policy.AI_USE), tex.index(
                r"\appendix" if appendix else r"\begin{thebibliography}"))

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"), "Requires pdfLaTeX and Poppler")
    def test_real_numbering_and_links(self):
        render.compile_paper(self.root, self.sample(), self.graph, self.refs)
        budget = read(self.root / "section-budget.json")
        self.assertLess(budget["main_pages"], budget["sections"]["section-4"]["starts_on"])
        self.assertGreater(budget["sections"]["section-2"]["proof_words"], 0)
        pdf = subprocess.check_output(["pdftotext", str(self.root/"main.pdf"), "-"], encoding="utf8")
        text = " ".join(pdf.split())
        for label in ("Lemma 2.1", "Theorem 2.2", "(2.1)", "References", "[1]", "mailto:example_author@example.org"):
            self.assertIn(label, text)
        self.assertNotIn("??", text)
        self.assertFalse(read(self.root/"layout.json")["overfull"])
