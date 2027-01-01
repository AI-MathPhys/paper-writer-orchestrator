import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, editorial, evidence, manuscript, narrative, paper, review_tex
from pwo.common import Stop, digest, manifest, read, write
from pwo.cycle import SAMPLE, initialize, run

ARTICLE = r"""
\title{A study of \emph{signals}}
\begin{document}
\begin{abstract}
Can one signal support a reliable choice?
\end{abstract}
\section{Introduction}
Why is the choice hard? % PRIVATE COMMENT
\begin{table}[t]\caption{HIDDEN TABLE}\end{table}
\section{Methods}
SECRET_METHODS
\begin{theorem}\label{thm:main}Only under assumptions.\end{theorem}
\section{Results}
Shared setup.
\subsection{First finding}
SECRET_RESULT
\begin{figure}\includegraphics[width=\linewidth]{figures/first.pdf}
\caption{First \textbf{visible} panel}\end{figure}
\subsection{Second finding}
SECRET_SECOND
\begin{figure}\includegraphics{figures/second.pdf}\caption{SECOND IMAGE}\end{figure}
\section{Discussion}
SECRET_LIMITATION
\section*{Software}
Availability.
\begin{thebibliography}{1}
\bibitem[Author et al.(2020)]{sample}Author. Example.
\end{thebibliography}
\appendix
\section{Proof of Theorem~\ref{thm:main}}SECRET_PROOF
\section{Dataset provenance}Quality checks.
\end{document}
"""


def reader(figure=True):
    return dict({k: "A first impression" for k in narrative.AXES},
                figure_seen=figure, uncertainties=[])


def aligned():
    return dict(axes={k: dict(status="MATCH", reason="Both identify the question")
                      for k in narrative.AXES}, takeaway="The message is clear", edits=[])


class Narrative(unittest.TestCase):
    def test_membership_from_live_writer_keeps_formula_checks(self):
        result = paper.formula("V(a) = max {v(t) | t ∈ T(a)}")
        self.assertIn(r"\max\{", result)
        self.assertIn(r"\in ", result)
        with self.assertRaises(Stop):
            paper.formula(r"V(t) ∈ \input{secret}")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.snap = self.root / "snapshot"
        self.article = manuscript.parse(ARTICLE)
        write(self.snap / "narrative/opening.json", self.article["opening"])
        write(self.snap / "narrative/storyline.json", dict(demo.reply("storyline"), gap="HIDDEN_INTENT"))
        write(self.snap / "evidence/raw/data.txt", "SECRET_EVIDENCE")
        write(self.snap / "paper/main.tex", ARTICLE)
        write(self.snap / "narrative/figure.png", "FIRST_ONLY")

    def test_import_isolates_the_first_impression(self):
        opening = self.article["opening"]
        self.assertEqual(opening["figure_caption"], r"First \textbf{visible} panel")
        self.assertEqual(self.article["bibliography"], ["sample"])
        self.assertEqual(self.article["proofs"], ["thm:main"])
        self.assertEqual(len(self.article["appendix"]), 2)
        self.assertEqual(len(self.article["blocks"]), 5)
        self.assertEqual(len(self.article["figures"]), 2)
        self.assertNotIn("PRIVATE", str(opening))
        self.assertNotIn("TABLE", str(opening))
        self.assertNotIn("SECOND", str(opening))
        self.assertNotIn("SECRET", str(opening))

    def test_reader_isolation_and_comparison_order(self):
        calls = []

        def invoke(provider, prompt, cwd, retry):
            names = {p.name for p in cwd.iterdir()}
            task = read(cwd / "task.json")
            if not calls:
                self.assertEqual(set(task), agents.READER_FIELDS)
                self.assertEqual(names, {"page-001.png", "task.json"})
                self.assertEqual((cwd / "page-001.png").read_text(), "FIRST_ONLY")
                self.assertNotIn("HIDDEN_INTENT", prompt)
                self.assertNotIn("SECRET_", prompt)
                calls.append("reader")
                return reader()
            self.assertEqual(names, {"task.json"})
            self.assertEqual(task["storyline"]["gap"], "HIDDEN_INTENT")
            self.assertEqual(task["reader"], reader())
            self.assertNotIn("SECRET_", prompt)
            calls.append("alignment")
            return aligned()

        routes = dict(reader="codex", alignment="codex")
        with patch("pwo.agents.invoke", side_effect=invoke):
            result = narrative.compare(self.root, "codex-only", routes)
            self.assertEqual(result["verdict"], "PASS")
            narrative.compare(self.root, "codex-only", routes, resume=True)
        self.assertEqual(calls, ["reader", "alignment"])

    def test_reader_refuses_plans_and_missing_image(self):
        for extra in [{}, {"storyline": {}}, {"evidence": "secret"}]:
            with self.assertRaises(Stop):
                agents.ask("reader", self.snap, {**self.article["opening"], **extra}, "codex")
        with self.assertRaises(Stop):
            narrative.validate("reader", reader(False), figure=True)

    def test_replaced_reader_invalidates_cached_comparison(self):
        routes = {"reader": "codex", "alignment": "codex"}
        write(self.root / "narrative/reader.json", reader(False))
        write(self.root / "narrative/alignment.json", aligned())
        with patch("pwo.agents.ask", side_effect=[reader(), aligned()]) as call:
            narrative.compare(self.root, "codex-only", routes, resume=True)
        self.assertEqual([c.args[0] for c in call.call_args_list], ["reader", "alignment"])

    def test_fail_closed_on_missing_evidence_or_alignment(self):
        with self.assertRaises(Stop):
            narrative.validate("storyline", demo.reply("storyline"), anchors=["unknown"])
        bad = aligned()
        del bad["axes"]["scope"]
        with self.assertRaises(Stop):
            narrative.validate("alignment", bad)
        bad = aligned()
        bad["axes"]["scope"]["status"] = "CONFLICT"
        with self.assertRaises(Stop):
            narrative.validate("alignment", bad)
        bad["edits"] = [dict(location="abstract", problem="missing limit", action="state the assumption")]
        self.assertEqual(narrative.validate("alignment", bad)["verdict"], "REVISE")

    def test_unsupported_source_and_reference_boundary(self):
        with self.assertRaisesRegex(Stop, "flattened"):
            manuscript.parse(ARTICLE.replace("SECRET_METHODS", r"\input{private}"))
        with self.assertRaisesRegex(Stop, "references"):
            manuscript.page_info("No headings")
        layout = manuscript.page_info("Main\nFigure 1: Legend\fHeader\nDiscussion continues\nR EFERENCES\n")
        self.assertEqual(layout["main_pages"], 2)
        self.assertEqual(layout["first_figure_page"], 1)
        self.assertEqual(manuscript.page_info("Main\fHeader\n\nReferences\n")["main_pages"], 1)

    def test_imported_section_packets_and_selected_evidence(self):
        write(self.snap / "manuscript.json", self.article)
        write(self.snap / "guide.json", editorial.guide())
        write(self.snap / "sources.json", {"config": {"scope": "test",
              "target_evidence": {"finding-1": ["specific"]}}})
        write(self.snap / "evidence/metrics.json", {"specific": 7, "unrelated": 8})
        items, images = manuscript.tasks(self.snap, demo.reply("storyline"))
        self.assertEqual(set(images), {"figure-1", "figure-2"})
        self.assertIn("intended_visual", items["figure-1"]["task"]["content"])
        self.assertNotIn("intended_visual", str(items["figure-2"]))
        self.assertNotIn("story", items["figure-2"]["task"])
        self.assertEqual(items["figure-2"]["task"]["kind"], "Supporting figure")
        self.assertIn("SECRET_RESULT", str(items["finding-1"]))
        self.assertNotIn("SECRET_SECOND", str(items["finding-1"]))
        self.assertEqual(items["finding-1"]["task"]["measurements"], {"specific": 7})
        self.assertNotIn("SECRET_PROOF", str(items["methods"]))
        self.assertEqual(items["appendix-1"]["task"]["kind"], "Extended theory")
        self.assertEqual(items["appendix-2"]["task"]["kind"], "Reproducibility")

    def test_flag_uniform_maximal_reviews(self):
        rows = {str(i): {"edits": ["one", "two", "three"], "verdict": "REVISE"}
                for i in range(8)}
        self.assertTrue(editorial.review_warning(rows))
        rows["3"] = {"edits": [], "verdict": "PASS"}
        self.assertFalse(editorial.review_warning(rows))

    def test_three_call_import_then_full_review(self):
        self.import_then_review(reduced=True)

    def test_mixed_import_sends_pages_to_all_three_reviewers(self):
        self.import_then_review(reduced=False)
        status = read(self.root / "continuation.json")
        self.assertEqual(status["verdict"], "NEEDS_EVIDENCE")
        self.assertTrue((self.root / status["report"]).is_file())

    def test_resume_pivot_runs_local_study_and_preserves_the_panel(self):
        self.import_then_review(reduced=False, stop=True)
        self.assertFalse((self.root / "continuation.json").exists())
        config = self.root / "review.json"
        before = digest(self.root / "decision.json")
        work = self.root / "research-workspace"
        write(work / "studies/probe.py", """
import json, sys
from pathlib import Path
assert json.loads(Path(sys.argv[1]).read_text())['study'] == 'probe'
Path(sys.argv[2]).write_text(json.dumps(dict(metrics=dict(gain=2), details=dict(n=5))))
""")
        write(work / "research.json", dict(question="Does it transfer?", studies=dict(
            probe=dict(addresses=["import-oral-1"], runner="studies/probe.py",
                       protocol="Test transfer", metrics=dict(gain="Mean difference")))))

        def ask(role, folder, packet, provider, *args):
            if role == "experiment-plan":
                return dict(plan="Compare.", gaps=[])
            if role == "research-plan":
                return dict(study="probe", why="Gap", prediction="Higher", rival="Null", falsifier="Lower")
            self.assertIn(role, ("research-review", "research-panel"))
            self.assertIn("gain", str(packet))
            return dict(anchors=["gain"], outcome="SUPPORTED", recommendation="EXPLORE", oral_case=False,
                        limitation="Small", finding="Higher", next_test="Scale up")

        def resume():
            return review_tex.run(config, self.root, live=True, resume=True, allow_agy=True,
                                  local_runners=True, rounds=1)

        with patch("pwo.research.iterate", side_effect=Stop("interrupted")):
            with self.assertRaisesRegex(Stop, "interrupted"):
                resume()
        self.assertEqual(read(self.root / "continuation.json")["verdict"], "INTERRUPTED")
        with self.assertRaisesRegex(Stop, "profile"):
            review_tex.run(config, self.root, live=True, resume=True, codex_only=True, local_runners=True)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            result = resume()
        self.assertEqual(result["rounds"][0]["result"]["metrics"], {"gain": 2})
        self.assertEqual(len(result["panel"]), 3)
        self.assertEqual(digest(self.root / "decision.json"), before)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=AssertionError), \
                patch("pwo.research.subprocess.run", side_effect=AssertionError):
            # The first invocation used its sole round on the registered study.
            # Its verified receipt costs no round on resume, so the Python stage
            # now runs its archive preflight without repeating any measurement.
            self.assertEqual(result["verdict"], "EXPLORE")
            resumed = resume()
            self.assertEqual(resumed["rounds"], result["rounds"])
            self.assertEqual(resumed["panel"], result["panel"])
            self.assertEqual(resumed["verdict"], "NEEDS_EVIDENCE")
            write(self.root / "decision.json", dict(read(self.root / "decision.json"), tasks=["Other"]))
            with self.assertRaisesRegex(Stop, "Imported review changed"):
                resume()

    def import_then_review(self, reduced, stop=False):
        config = self.root / "review.json"
        write(config, {"author_intent": "AUTHOR_ONLY", "scope": "sample", "tex":"snapshot/paper/main.tex"})
        write(self.snap / "sources.json", {"config": read(config), "sha256": {},
                                          "layout": {"main_pages": 20, "main_limit": 9}})
        write(self.snap / "manuscript.json", self.article)
        write(self.snap / "guide.json", editorial.guide())
        write(self.snap / "evidence/metrics.json", {"joint": 1, "leaf": 2, "dag": 3})
        write(self.snap / "evidence/references.json", {"dag": "Source"})
        write(self.snap / "paper/obligations.json", [])
        page = self.snap / "pages/page-01.png"
        write(page, "Rendered page")
        (self.snap / "narrative/storyline.json").unlink()
        write(self.root / "inputs.json", {"config": digest(config), "snapshot": manifest(self.snap)})
        roles = []

        def ask(role, snap, context, provider, *args, **kwargs):
            roles.append(role)
            if role == "storyline":
                self.assertEqual(context["brief"], "AUTHOR_ONLY")
                self.assertIn("SECRET_METHODS", context["body"])
                self.assertNotIn(self.article["opening"]["abstract"], context["body"])
            if role == "reader":
                self.assertNotIn("AUTHOR_ONLY", str(context))
                return reader()
            if role == "alignment":
                return aligned()
            if role == "section":
                return dict(target=context["task"]["target"], verdict="PASS", edits=[], takeaway="OK",
                            flow=dict(assessment="Clear.", improvement="Keep the transition."))
            if role in agents.PANEL:
                self.assertIsNone(context)
            if role == "empirical":
                self.assertEqual(kwargs["images"], [page])
            if role == "risk":
                return dict(assessment="Bounded claims.", desk=[], reviewer=[], blockers=[])
            return demo.reply(role)

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            review_tex.run(config, self.root, live=True, resume=True, story_only=True, codex_only=reduced)
            self.assertEqual(roles, ["storyline", "reader", "alignment"])
            self.assertFalse((self.root / "decision.json").exists())
            review_tex.run(config, self.root, live=True, resume=True, codex_only=reduced,
                           allow_agy=not reduced, stop_after_review=stop)
            for role in (*agents.PANEL, "chair"):
                self.assertEqual(roles.count(role), 1 if reduced else 3)
            self.assertEqual(roles.count("risk"), 0 if reduced else 3)
            self.assertEqual(roles.count("oral-opportunity"), 1)
            self.assertEqual(read(self.root / "reviews/oral-opportunity.json")["route"], "ARCHIVE")
            self.assertIn("import-oral-1", read(self.root / "decision.json")["open"])
            if not reduced:
                votes = read(self.root / "decision.json")["votes"]
                self.assertEqual(set(votes["chair"]), {"astra", "neon", "opus"})
            self.assertEqual(roles.count("reader"), 1)
            self.assertEqual(roles.count("storyline"), 1)
            self.assertEqual(roles[-1], "chair")
            self.assertIn("length", read(self.root / "decision.json")["editorial"])
            with self.assertRaisesRegex(Stop, "complete"):
                review_tex.run(config, self.root, live=True, resume=True)

    def test_normal_cycle_uses_story_and_feeds_back_reader_mismatch(self):
        # No public-source requests or unrelated release calls in the reader simulation.
        for module in ("publications.audit", "framing.gate", "prose.review", "scientific_inventory._review", "skim.audit"):
            self.enterContext(patch("pwo."+module, return_value=[]))
        self.enterContext(patch("pwo.audience.audit",return_value=dict(status="PASS",route="KEEP",tasks=[])))
        project = self.root / "isolated"
        initialize(project)
        observed = []

        def ask(role, snap, context, provider, retry=False, **options):
            observed.append(role)
            if role in ("outline", "writer"):
                self.assertEqual(context["storyline"], demo.reply("storyline"))
            if role == "reader":
                self.assertEqual(set(context), agents.READER_FIELDS)
                self.assertNotIn("storyline", context)
                return reader(True)
            if role == "alignment":
                data = aligned()
                data["axes"]["gap"]["status"] = "PARTIAL"
                data["edits"] = [dict(location="Introduction", problem="gap", action="explain")]
                return data
            if role == "section":
                return dict(target=context["task"]["target"], verdict="PASS", edits=[], takeaway="OK",
                            flow=dict(assessment="Clear.", improvement="Keep the transition."))
            if role.startswith("figure-"):
                from pwo import figures
                return figures.scripted(role, context)
            if role == "math":
                return dict(results=[], open=[])
            if role == "writer" and observed.count("writer") > 1:
                self.assertIn("alignment", context["section_feedback"])
            if role == "formalizer":
                return dict(kind="blocked", declarations=[], source="", correspondence="Fixture",
                            remaining="Need assumptions")
            return demo.reply(role)

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask), \
                patch("pwo.agents.invoke", side_effect=lambda model,prompt,cwd,retry: {
                      k:dict(action="PASS" if "Independent expansion" in prompt else "HOLD",
                             reason="Fixture only.") for k in json.loads(prompt.splitlines()[-1])["candidates"]}), \
                patch("pwo.retrospective.call", side_effect=lambda directory, model, prompt, keys, chair=False:
                      dict(brief="Keep the original question.", reviews={
                          k: dict(finding="comparison", placement="retained", reason="Registered test.")
                          for k in keys})), patch("pwo.paper.compile_pdf", return_value=[]):
            decision = run(project, live=True, codex_only=True, full=True)
            self.assertIn("alignment", decision["editorial"])
            self.assertLess(observed.index("storyline"), observed.index("outline"))
            self.assertLess(observed.index("writer"), observed.index("reader"))
            self.assertNotIn("formalizer", observed)
            self.assertLess(observed.index("writer"), observed.index("figure-director"))
            self.assertLess(observed.index("reader"), observed.index("alignment"))
            run(project, live=True, codex_only=True, full=True)

    @unittest.skipUnless(os.environ.get("PWO_TEX_TEST") == "1", "Requires TeX and Poppler")
    def test_detached_plot_and_real_pdf_import(self):
        snap = self.root / "render"
        cfg = read(SAMPLE / "project.json")
        metrics = evidence.extract(SAMPLE / "inputs", cfg["metrics"])
        draft = demo.reply("writer")
        chart = {"keys": ["joint", "leaf"], "caption": "Evaluation cost."}
        draft["sections"][2]["subsections"][0]["paragraphs"].append("See [[figure]].")
        paper.render(snap / "paper", draft, metrics, cfg["references"], chart, cfg["tables"])
        paper.compile_pdf(snap / "paper")
        narrative.save_opening(snap, chart)
        self.assertTrue((snap / "narrative/figure.png").read_bytes().startswith(b"\x89PNG"))
        self.assertNotIn("Restricted mean cost", read(snap / "narrative/opening.json")["introduction"])
        # Single-file import uses standalone figure PDFs, so exercise its no-figure branch here.
        paper.render(snap / "paper", demo.reply("writer"), metrics, cfg["references"], None,
                     cfg["tables"])
        paper.compile_pdf(snap / "paper")
        config = self.root / "input.json"
        write(config, {"tex": "render/paper/main.tex", "pdf": "render/paper/main.pdf",
                       "scope": "test", "evidence": {"sample": {"file": "source.txt"}}})
        write(self.root / "source.txt", "sample")
        output = self.root / "review"
        before = manifest(snap)
        review_tex.run(config, output)
        self.assertEqual(before, manifest(snap))
        write(self.root / "source.txt", "changed")
        with self.assertRaisesRegex(Stop, "Source changed"):
            review_tex.run(config, output, resume=True)
