"""Check delivered prompts and the editorial handoff without calling providers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, editorial, figures, manuscript_review, nature, tone
from pwo.common import read, write
from pwo.mathphys import engine, example
from pwo.nature import example as ring


class AcademicTone(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_ml_prompts_and_section_edit(self):
        guide = editorial.guide()
        self.assertNotIn("Open with a concrete question", guide["STYLE"])
        item = dict(style=guide["STYLE"], rubric=editorial.rubric(guide["RUBRICS"], "Discussion"),
                    task=dict(target="discussion", kind="Discussion", content="Does the bound survive dependence?"))
        edit = dict(location=item["task"]["content"], problem="Rhetorical question.",
                    action="It remains unknown whether the bound holds under dependence.")
        reply = dict(target="discussion", verdict="REVISE", takeaway="State the open problem.",
                     flow=dict(assessment="Abrupt transition.", improvement=edit["action"]), edits=[edit])
        with patch.object(agents, "invoke", return_value=reply) as invoke:
            for role in ("outline", "writer", "polish", "layout-writer", "figure-director", "figure-maker",
                         "figure-reviewer", "display-maker", "display-reviewer", "layout"):
                model = "astra-max" if role.endswith("-maker") else "astra"
                kwargs = {}
                if role == "figure-reviewer":
                    page = self.root/"figure.png"
                    page.write_bytes(b"image")
                    kwargs["images"] = (page,)
                agents.ask(role, self.root, dict(guide=guide), model, **kwargs)
                self.assertIn("do not use rhetorical questions anywhere", invoke.call_args.args[1], role)
                self.assertIn("Preserve the role of the passage", invoke.call_args.args[1], role)
            folder = self.root/"cycles/0001"
            reports = editorial.review_all(folder, "live", "astra", False, False, items={"discussion":item})
            prompt = invoke.call_args.args[1]
            self.assertIn("Require REVISE for rhetorical questions", prompt)
            self.assertIn("declarative replacement", prompt)
            self.assertIn("cited titles", prompt)
        changes = editorial.summarize(folder, reports, dict(takeaway="Local edit.", edits=[]), "live")
        self.assertEqual(changes["discussion"], [edit])

    def test_journal_drafting_and_review_prompts(self):
        with patch.object(agents, "auth"), patch.object(agents, "invoke", return_value={}) as invoke:
            for venue in ("CMP", "ATMP", "Nature"):
                cls = nature.Session if venue == "Nature" else engine.Session
                session = cls(self.root, dict(venue=venue), self.root/venue, live=True, codex_only=True)
                roles = ("write", "balance") if venue == "Nature" else (*engine.WRITERS, "synthesis", "alignment")
                for role in (*roles, "outline", "review", "figure", "figure-review", "display-maker", "display-reviewer"):
                    model = "astra-max" if role == "display-maker" else None
                    session.ask(role, dict(kind="introduction", imported=role=="review"), model=model)
                    prompt = invoke.call_args.args[1]
                    self.assertIn("do not use rhetorical questions anywhere", prompt, (venue,role))
                    self.assertIn("graphical abstract, panel titles", prompt)
                    self.assertIn("Preserve the role of the passage", prompt)
                    self.assertIn("requires support from the literature", prompt)
                    if role in ("review", "figure-review", "display-reviewer"):
                        self.assertIn("REVISE", prompt)
                        self.assertIn("declarative replacement", prompt)

    def test_examples_keep_questions_in_planning(self):
        for role in ("questioner", "investigator", "branch", "challenge", "reader"):
            self.assertEqual(agents.manuscript_tone(role), "")
        self.assertIn("?", demo.reply("outline")["question"])
        self.assertIn("?", example.QUESTION)
        self.assertIn("?", ring.plan()["figures"][0]["question"])
        self.assertNotIn("?", str(demo.reply("writer")))
        self.assertNotIn("?", figures.scripted("figure-director", {})["supplement_lead"])
        self.assertNotIn("?", str(example.answer("introduction", {})))
        self.assertNotIn("?", str(ring.PASSAGES))

    def test_frozen_manuscript_even_without_research_history(self):
        sample = "How much radiation must the observer retain, and for how long?"
        tex = r"""\title{How much memory is needed?}
\begin{document}
\begin{abstract}""" + sample + r"""\end{abstract}
\section{Introduction}
We bound the cost. Can the register shrink? And must it persist?
\begin{proof}Why does this suffice?\end{proof}
\node[font=\small] (v1) at (1,1) {What survives?};
\caption{Does memory decay?}
Time & Which observer wins? \\
\begin{thebibliography}{1}\bibitem{a} Does it work?\end{thebibliography}
\appendix
\subsection{When is equality attained?}
\end{document}"""
        write(self.root/"paper/main.tex", tex)
        with patch.object(agents, "invoke", side_effect=AssertionError):
            for track in ("machine-learning", "CMP", "ATMP", "nature-portfolio"):
                tasks = manuscript_review.gate(self.root,self.root,None,track,"live")
                self.assertEqual(len(tasks), 9, tasks)
                self.assertIn("main.tex line 3", tasks[1])
                self.assertIn(sample, tasks[1])
                self.assertIn("gap or open problem", tasks[1])
                self.assertIn("remove a redundant lead-in", tasks[1])
                self.assertEqual(read(self.root/"coverage.json")["tone"],tasks)
                self.assertEqual(read(self.root/"coverage.json")["status"], "REVISE")
        self.assertEqual((self.root/"paper/main.tex").read_text(encoding="utf8"), tex)

    def test_final_figure_text_excludes_planning_and_old_attempts(self):
        write(self.root/"visuals/opening.json",dict(panels=[dict(title="Why wait?",note="Who wins?")]))
        write(self.root/"visuals/figure-1.json",dict(panels=[dict(rows=[dict(label="Is it robust?")])]))
        write(self.root/"visuals/plan.json",dict(question="Does noise matter?"))
        write(self.root/"paper/figure-2/scene.json",dict(panels=dict(a=dict(title="What changes?"))))
        write(self.root/"paper/figure-2/history/scene.json",dict(title="Who wins?"))
        edits = tone.revisions(self.root,"The error decreases.")
        self.assertEqual(len(edits),4)
        self.assertIn("opening.json", edits[0])
        self.assertIn("figure-1.json", edits[2])
        self.assertIn("figure-2/scene.json", edits[3])

    def test_literal_material_is_preserved(self):
        tex = r"""\title{Retention times}
\begin{document}
The peak memory bound leaves open how long the detector must retain that memory.
It remains unknown whether the bound is sharp. % What is next?
\begin{quote}What is the response?\end{quote}
“How long did you wait?” \texttt{Can you finish?} \verb|What next?|
\url{https://example.org/?task=1} \(\text{What?}\) $x\stackrel{?}{=}y$
\begin{align}a &\overset{?}{=} b\end{align}
\iffalse How long does the effect persist? \fi
\begin{thebibliography}{1}\bibitem{a} Is this a result?\end{thebibliography}
\end{document}"""
        self.assertEqual(tone.revisions(self.root, tex), [])
        self.assertEqual(list(tone.questions("Answer unknown (?) and label ?.")), [])
        self.assertEqual(list(tone.questions(r"\noindent Why?")), [(1, "Why?")])

    def test_em_dashes_forbidden_everywhere_but_en_dashes_allowed(self):
        from pwo import hygiene, prose
        from pwo.mathphys import writing as mp_writing
        from pwo.common import Stop
        # En dashes and hyphens are allowed.
        clean = "Hodge–Dirac geometry on 10–20 sites (pages 1--4) with non-local coupling."
        self.assertFalse(tone.has_em_dash(clean))
        self.assertEqual(list(tone.em_dashes(clean)), [])
        # Unicode em dash, LaTeX ---, and \textemdash are all caught.
        for bad in ("A theorem — proved here.", "A theorem---proved here.", r"A theorem\textemdash proved here."):
            self.assertTrue(tone.has_em_dash(bad), bad)
        # Comments, math, URLs, and bibliography are ignored by tone.em_dashes.
        safe_tex = (r"\begin{document}" "\n"
                    r"Hodge--Dirac geometry. % note — comment" "\n"
                    r"\url{https://example.org/a---b} $a --- b$" "\n"
                    r"\begin{thebibliography}{1}\bibitem{a} Title — subtitle.\end{thebibliography}" "\n"
                    r"\end{document}")
        self.assertEqual(tone.revisions(self.root, safe_tex), [])
        # Manuscript body and figure scene em dashes produce editorial revisions and hygiene blockers.
        bad_tex = r"\begin{document}" "\n" r"A result — unexpected." "\n" r"\end{document}"
        write(self.root / "visuals/figure-1.json", dict(panels=[dict(title="Rate — scaling")]))
        edits = tone.revisions(self.root, bad_tex)
        self.assertEqual(len(edits), 2)
        self.assertIn("em dash", edits[0].lower())
        self.assertIn("figure-1.json", edits[1])
        report = hygiene.audit(bad_tex, abstract="A summary --- concise.")
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["metrics"]["em_dash_count"], 2)
        # Validators reject em dashes across mathphys and prose.
        with self.assertRaisesRegex(Stop, "em dash"):
            mp_writing.validate_unit(dict(kind="mathematics", claims=[], paragraphs=["A claim — rejected."]))
        with self.assertRaisesRegex(Stop, "em dash"):
            prose.restore("Original sentence.", "Rewritten — sentence.")
        # TONE.md delivers the rule to writers and transitions.
        self.assertIn("Do not use em dashes", agents.manuscript_tone("writer"))
        self.assertIn("Do not use em dashes", agents.manuscript_tone("transitions"))
