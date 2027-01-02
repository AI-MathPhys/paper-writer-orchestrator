"""Offline contracts for venue decisions, source data, and the Nature lifecycle."""
import csv
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli, nature, cycle, mathphys, policy
from pwo.common import Stop, read, write
from pwo.nature import selection as s, art, example, style, writing

NCS = "Nature Computational Science"


class Statements(unittest.TestCase):
    def test_nature_statements_require_explicit_facts(self):
        order = []
        fields = writing.statements({}, {}, order)
        self.assertIn(policy.PLACEHOLDER, fields["CODE"])
        self.assertIn(policy.PLACEHOLDER, fields["DATA"])
        self.assertNotIn("Lean", fields["CODE"])
        self.assertNotIn("MIT", fields["CODE"])
        self.assertIn(policy.AI_USE, fields["AI"])
        self.assertIn(r"\url{https://github.com/AI-MathPhys/paper-writer-orchestrator}", fields["AI"])
        meta = dict(data_url="https://doi.org/10.0000/example", code_url="https://example.org/repo",
                    code_licence="an MIT licence", data_details="Some records require permission.",
                    lean_verified=True)
        with self.assertRaisesRegex(Stop, "Lean reference"):
            writing.statements(meta, dict(references={}), order)
        fields = writing.statements(meta, dict(references={"demoura2021lean4": {}}), order)
        self.assertEqual(order, ["demoura2021lean4"])
        self.assertIn(r"Lean~4\cite{demoura2021lean4}", fields["CODE"])
        self.assertIn(r"\texttt{lean/}", fields["CODE"])
        self.assertIn(r"under an MIT licence at \url{https://example.org/repo}", fields["CODE"])
        self.assertIn("Some records require permission.", fields["DATA"])
        self.assertIn(r"\url{https://doi.org/10.0000/example}", fields["DATA"])


def votes(venue=NCS, **kwargs):
    row = example.answer("selection",{})
    row.update(fit=venue,potential=venue,quantum_heavy=venue==s.QUANTUM)
    row.update(kwargs)
    return {role:dict(row) for role in ("editor","specialist","challenger")}


class Decisions(unittest.TestCase):
    def test_two_providers_cannot_count_as_three_to_lower_target(self):
        class Panel:
            mode = "mixed"
            def ask(self, role, task, model):
                if role == "selection":
                    return votes(s.FLOOR, limit="FALSIFIED")[task["lens"]]
                return dict(target=s.FLOOR, why="Restricted scope.", test="Check controls.")
        first = s.decide(votes(), {}, {"f1a":1})
        with tempfile.TemporaryDirectory() as tmp, patch.object(s.agents, "IMPLEMENTER", "astra"):
            decision = s.evaluate(Panel(), {}, first, {"f1a":2}, Path(tmp))
            self.assertEqual(decision["target"], NCS)
            self.assertFalse(decision["ready"])
            self.assertEqual(decision["review_models"],
                             dict(editor="astra", specialist="astra", challenger="opus"))

    def test_results_are_independent_of_figure_count(self):
        outline = example.answer("outline",{})
        style.validate(outline,4)
        outline["results"][-1]["figures"] = [3,4,5,6]
        style.validate(outline,6)
        for ids in ([3,3,4],[3,5],[4,3],[3]):
            outline["results"][-1]["figures"] = ids
            with self.assertRaises(Stop):
                style.validate(outline,4)
        for size in (2,6):
            outline["results"] = [dict(heading=str(i),purpose="Question",figures=[i]) for i in range(1,size+1)]
            with self.assertRaises(Stop):
                style.validate(outline,size)

    def test_section_specific_instructions(self):
        sess = nature.Session(Path("."),dict(example=True),Path("."))
        for role in ("review","write"):
            for key,phrase in (("abstract","drop cap"),("discussion","future conditional"),
                               ("result-2","rival prediction"),("methods-1","leakage"),
                               ("supplementary-1","standalone companion"),("introduction","missing link")):
                self.assertIn(phrase,sess.instructions(role,dict(kind=key)))

    def test_long_supplement_receives_full_scientific_audits(self):
        sections = {"abstract":["Discovery."],"result-1":["Finding."],
                    "supplementary-1":["a"*130000],"supplementary-2":["b"*130000]}
        article = dict(sections=sections,leads={k:[""] for k in sections})
        tasks = nature.audit_packets({},article)
        self.assertEqual(len(tasks),3)
        self.assertEqual({k:v for task in tasks for k,v in task["article"]["sections"].items()},sections)
        reports = [dict(verdict=v,why="Review",tasks=[] if v=="PASS" else [v])
                   for v in ("PASS","RESEARCH","REVISE")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(nature.Session,"ask",side_effect=reports):
            session = nature.Session(Path(tmp),dict(example=True),Path(tmp))
            verdict = nature.audit(session,{},Path(tmp),article)
            self.assertEqual(verdict["verdict"],"RESEARCH")
            self.assertEqual(verdict["tasks"],["RESEARCH","REVISE"])

    def test_nature_import_does_not_discard_supplement(self):
        draft = r"""\begin{document}
\noindent\lettrineabstract{Claim.}
\end{minipage}
Problem.
\section*{Results}
\subsection*{An effect}
Evidence.
\section*{Discussion}
Next test.
\section*{Methods}
Analysis.
\begin{thebibliography}{1}Skip me\end{thebibliography}
\appendix
\section{Further detail}
Theory."""
        parts = list(style.split_existing(draft))
        self.assertEqual([p[0] for p in parts],["abstract","introduction","result","discussion","methods","supplementary"])
        self.assertNotIn("Skip me",str(parts))

    def test_imported_architecture_audit_flags_noncanonical_working_paper(self):
        figs = "\n".join(rf"\begin{{figure}}\caption{{F{i}}}\end{{figure}}" for i in range(1, 8))
        working_paper = (
            r"\documentclass[10pt]{article}" "\n"
            r"\begin{document}" "\n"
            r"\section{Introduction}" "\n"
            "Context for a working paper.\n"
            r"\section{Mechanism and Proofs}" "\n"
            r"\subsection{Sub-result \texorpdfstring{$d=3$}{d=3}}" "\n"
            r"\begin{proof}Detailed derivation.\end{proof}" "\n"
            + figs + "\n"
            r"\section{Benchmark Study}" "\n"
            "Experimental table.\n"
            r"\end{document}" "\n"
        )
        parts = list(style.split_existing(working_paper))
        kinds = [k for k, _, _ in parts]
        self.assertIn("noncanonical", kinds)
        self.assertEqual(kinds.count("introduction"), 1)
        audit = style.audit_imported(working_paper, parts, style.lengths.nature_plan("npj Quantum Information"))
        self.assertFalse(audit["conforms"])
        self.assertTrue(audit["needs_restructure"])
        self.assertFalse(audit["has_structure_tex"])
        self.assertFalse(audit["has_atlas_abstract"])
        self.assertEqual(audit["main_proofs"], 1)
        self.assertEqual(audit["main_figures"], 7)
        self.assertIn("Results", audit["missing_sections"])
        self.assertIn("Methods", audit["missing_sections"])
        self.assertIn("Discussion", audit["missing_sections"])
        self.assertTrue(audit["template_issues"])
        self.assertTrue(audit["structure_issues"])
        self.assertTrue(audit["main_vs_si_issues"])

    def test_imported_architecture_audit_accepts_atlas_four_section_manuscript(self):
        atlas = (
            r"\documentclass[11pt,a4paper]{article}" "\n"
            r"\input{structure.tex}" "\n"
            r"\begin{document}" "\n"
            r"\begin{center}\begin{minipage}{15.2cm}\begin{center}{\large \textbf{\color{DrnBlue}Abstract}}\end{center}" "\n"
            "A concise discovery abstract.\n"
            r"\end{minipage}\end{center}" "\n"
            "Unheaded opening problem and missing link.\n"
            r"\section*{Results}" "\n"
            r"\subsection*{Core mechanism}" "\n"
            "Evidence and theorem statement.\n"
            r"\begin{figure}\caption{Main result.}\end{figure}" "\n"
            r"\section*{Discussion}" "\n"
            "Implications and limitations.\n"
            r"\section*{Methods}" "\n"
            r"\subsection*{Experimental protocol}" "\n"
            "Reproducible procedures.\n"
            r"\section*{Conflicts of Interest}" "\n"
            "None.\n"
            r"\appendix" "\n"
            r"\section{Formal proofs}" "\n"
            r"\begin{proof}Full proof in Supplementary Information.\end{proof}" "\n"
            r"\end{document}" "\n"
        )
        parts = list(style.split_existing(atlas))
        self.assertEqual([k for k, _, _ in parts],
                         ["abstract", "introduction", "result", "discussion", "methods", "supplementary"])
        audit = style.audit_imported(atlas, parts, style.lengths.nature_plan("Nature"))
        self.assertTrue(audit["conforms"])
        self.assertFalse(audit["needs_restructure"])
        self.assertEqual(audit["issues"], [])
        self.assertEqual(audit["main_proofs"], 0)
        self.assertEqual(audit["main_figures"], 1)

    def test_imported_architecture_audit_detects_wrong_section_order(self):
        misordered = (
            r"\documentclass[10pt,a4paper]{article}" "\n"
            r"\input{structure.tex}" "\n"
            r"\begin{document}" "\n"
            r"\noindent\lettrineabstract{Summary.}\end{minipage}" "\n"
            "Opening.\n"
            r"\section*{Methods}" "\n"
            "Protocol before results.\n"
            r"\section*{Results}" "\n"
            "Finding.\n"
            r"\section*{Discussion}" "\n"
            "Interpretation.\n"
            r"\end{document}" "\n"
        )
        parts = list(style.split_existing(misordered))
        audit = style.audit_imported(misordered, parts, style.lengths.nature_plan("Nature Physics"))
        self.assertFalse(audit["conforms"])
        self.assertTrue(any("order violated" in issue for issue in audit["structure_issues"]))

    def test_review_only_runs_architecture_gate_and_balance_on_imported_drafts(self):
        good_tex = (
            r"\documentclass[10pt,a4paper]{article}" "\n"
            r"\input{structure.tex}" "\n"
            r"\begin{document}" "\n"
            r"\noindent\lettrineabstract{Claim.}\end{minipage}" "\n"
            "Opening.\n"
            r"\section*{Results}" "\n"
            r"\subsection*{Finding}" "\n"
            "Evidence.\n"
            r"\section*{Discussion}" "\n"
            "Limits.\n"
            r"\section*{Methods}" "\n"
            "Protocol.\n"
            r"\appendix" "\n"
            r"\section{Proofs}" "\n"
            r"\begin{proof}Proof.\end{proof}" "\n"
            r"\end{document}" "\n"
        )
        bad_tex = (
            r"\documentclass[10pt]{article}" "\n"
            r"\begin{document}" "\n"
            r"\section{Introduction}" "\n"
            "Opening.\n"
            r"\section{Theory}" "\n"
            r"\begin{proof}Main-body proof.\end{proof}" "\n"
            r"\end{document}" "\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name, content, expected_verdict in (("good", good_tex, "REVIEWED"), ("bad", bad_tex, "REVISE")):
                src = base / f"{name}.tex"
                src.write_text(content, encoding="utf8")
                ws = base / f"ws_{name}"
                with patch("sys.argv", ["pwo", "init", str(ws), "--profile", "nature", "--source", str(src), "--goal", "finalize"]):
                    self.assertEqual(cli.main(), 0)
                self.assertTrue((ws / "intake/architecture-audit.json").is_file())
                cfg = read(ws / "project.json")
                cfg["example"] = True
                write(ws / "project.json", cfg)
                roles_seen = []
                def scripted(session, role, task, _seen=roles_seen):
                    _seen.append(role)
                    ans = example.answer(role, task)
                    return dict(ans, anchors=[]) if role == "selection" else ans
                with patch.object(nature.Session, "scripted", scripted):
                    result = nature.run(ws, "run", review_only=True)
                self.assertEqual(result["verdict"], expected_verdict)
                self.assertIn("balance", roles_seen)
                out = Path(result["output"])
                self.assertTrue((out / "architecture-audit.json").is_file())
                self.assertIn("balance", read(out / "section-reviews.json"))
                if expected_verdict == "REVISE":
                    self.assertTrue(result["tasks"])
                else:
                    self.assertEqual(result["tasks"], [])

    def test_callouts_and_abstract(self):
        packet = dict(metrics={},references={})
        focus = dict(figures=[1,2])
        for text in ("[fig:2] then [fig:1]", "[fig:1]", "[fig:1] and [fig:2] and [fig:3]"):
            with self.assertRaises(Stop):
                writing.check_passage("result-1",dict(paragraphs=[text]),focus,packet)
        with self.assertRaises(Stop):
            writing.check_passage("abstract",dict(paragraphs=["One","Two"]),{},packet)
        over_abs = "Result " + " ".join(["term"] * 194) + " " + " ".join(["$x=y$"] * 6) + "."
        with self.assertRaisesRegex(Stop, r"201 words"):
            writing.check_passage("abstract", dict(paragraphs=[over_abs]), {}, packet)
        ok_abs = "Result " + " ".join(["term"] * 194) + " " + " ".join(["$x=y$"] * 5) + "."
        writing.check_passage("abstract", dict(paragraphs=[ok_abs]), {}, packet)
        with self.assertRaisesRegex(Stop, "em dash"):
            writing.check_passage("abstract", dict(paragraphs=["A claim — with em dash."]), {}, packet)
        self.assertIn(r"\ref{fig:2}",writing.prose("Test [fig:2].",packet,[]))

    def test_nature_abstract_digest_and_polish_drops_body(self):
        from copy import deepcopy
        body = {
            "introduction": ["Intro p1.", "Intro p2."],
            "result-1": ["Res1 open.", "Res1 mid.", "Res1 close."],
            "discussion": ["Disc p1.", "Disc p2."],
        }
        digest = writing._abstract_body_digest(body)
        self.assertEqual(digest["introduction"], body["introduction"])
        self.assertEqual(digest["discussion"], body["discussion"])
        self.assertEqual(digest["result-1"], {"opening": "Res1 open.", "closing": "Res1 close."})
        # Also verify passage() strips heavy research blobs, uses digest on attempt 0, and drops body on attempt 1.
        abstract_tasks = []
        original = example.answer
        def respond(role, task):
            if role == "write" and task.get("kind") == "abstract":
                abstract_tasks.append(deepcopy(task))
                return dict(paragraphs=["A concise discovery abstract." if len(abstract_tasks) == 1
                                        else "A sharpened discovery abstract."])
            if role == "review" and task.get("kind") == "abstract" and len(abstract_tasks) == 1:
                return dict(verdict="REVISE", assessment="Tighten opening.",
                            improvement="Sharpen claim.", edits=["Sharpen opening."])
            return original(role, task)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = example.panels()
            packet = dict(
                target="Nature Computational Science",
                metrics={}, references={}, objections=[],
                panels={k: {f: v for f, v in d.items() if f in ("source", "description", "kind")}
                        for k, d in data.items()},
                documents={"big": "x" * 500},
                source_reviews={"r": {"status": "read"}},
                prior_draft_for_revision={"abstract": "Earlier abstract."},
            )
            sess = nature.Session(root, dict(venue="Nature", example=True), root / "work")
            with patch.object(sess, "scripted", side_effect=respond), \
                    patch.object(writing, "render", return_value=[]):
                writing.build(sess, packet, data, root / "out")
        self.assertEqual(len(abstract_tasks), 2)
        t0, t1 = abstract_tasks
        self.assertNotIn("documents", t0)
        self.assertNotIn("source_reviews", t0)
        self.assertNotIn("prior_draft_for_revision", t0)
        self.assertEqual(t0.get("prior_abstract"), "Earlier abstract.")
        self.assertIsInstance(t0["body"]["introduction"], list)
        self.assertIsInstance(t0["body"]["discussion"], list)
        self.assertEqual(set(t0["body"]["result-1"]), {"opening", "closing"})
        self.assertNotIn("body", t1)
        self.assertIn("previous", t1)
        self.assertIn("repair", t1)

    def test_nature_defer_polish_skips_visual_layout_judge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = example.panels()
            packet = dict(
                target="Nature Computational Science",
                metrics={}, references={}, objections=[], documents={},
                panels={k: {f: v for f, v in d.items() if f in ("source", "description", "kind")}
                        for k, d in data.items()},
            )
            sess = nature.Session(root, dict(venue="Nature", example=True), root / "work")
            with patch.object(writing, "render", return_value=[]), \
                    patch("pwo.layout.journal_judge", side_effect=AssertionError("judge must be skipped when defer_polish=True")):
                article, _ = writing.build(sess, packet, data, root / "out", defer_polish=True)
            self.assertTrue(article.get("deferred_polish"))

    def test_plain_pdf_opening_and_results(self):
        draft = ("Abstract\n   A\n    n example.\n\nOpening problem.\nResults\n"
                 "The first finding\nEvidence.\n\nA second application\nComparison.\n"
                 "Discussion\nImplications.\nMethods\nData selection\nAnalysis.\n\n"
                 "A run-in. We collected observations over time\nMore details.\n"
                 "References\nExcluded.\nSupplementary Materials\nProof.")
        parts = list(style.split_existing(draft))
        self.assertEqual([x[0] for x in parts],["abstract","introduction","result","result",
                                                 "discussion","methods","supplementary"])
        self.assertEqual(parts[0][2],"An example.")

    def test_off_list_and_fake_anchors(self):
        for v in (votes("Scientific Reports"), votes(s.QUANTUM,quantum_heavy=False), votes(anchors=["made_up"])):
            with self.assertRaises(Stop):
                s.decide(v,{},{"f1a":3})

    def test_lone_ambitious_dissent_keeps_exploration_open(self):
        v = votes(s.FLOOR)
        v["challenger"]["potential"] = s.FLAGSHIP
        d = s.decide(v,{},{"f1a":4})
        self.assertEqual(d["target"],s.FLAGSHIP)
        self.assertFalse(d["ready"])

    def test_quantum_route_requires_consensus(self):
        v = votes(s.QUANTUM)
        d = s.decide(v,{},{"f1a":1})
        self.assertTrue(d["ready"])
        self.assertEqual(d["target"],s.QUANTUM)
        v["editor"] = votes()["editor"]
        self.assertFalse(s.decide(v,d,{"f1a":1})["ready"])
        self.assertEqual(s.decide(votes(s.FLOOR),d,{"f1a":1})["target"],s.QUANTUM)

    def test_target_lock(self):
        first = s.decide(votes(),{},{"f1a":1})
        down = votes(s.FLOOR,limit="FALSIFIED")
        self.assertEqual(s.decide(down,first,{"f1a":1})["target"],NCS)
        self.assertEqual(s.decide(votes(s.FLOOR),first,{"f1a":2})["target"],NCS)
        self.assertEqual(s.decide(down,first,{"f1a":2},independent=False)["target"],NCS)
        self.assertEqual(s.decide(down,first,{"f1a":2})["target"],s.FLOOR)
        down["editor"]["anchors"] = ["other"]
        self.assertEqual(s.decide(down,first,{"f1a":2,"other":3})["target"],NCS)

    def test_metadata_and_renaming_are_not_new_evidence(self):
        d = example.panels()["f1c"]
        a = nature.observations({"f1a":d},{})[1]
        d.update(description="New title",series=dict(zip(("A","B"),d["series"].values())))
        b = nature.observations({"second":d},{})[1]
        first = s.decide(votes(),{},a)
        down = votes(s.FLOOR,anchors=["second"],limit="SCOPE_BOUNDARY")
        self.assertEqual(s.decide(down,first,b)["target"],NCS)

    def test_no_evidence(self):
        self.assertFalse(s.decide(votes(anchors=[]),{}, {})["ready"])

    def test_scientific_ceiling_can_veto_initial_floor_and_subsequent_drop(self):
        class Panel:
            mode = "mixed"
            def ask(self,role,task,model):
                if role == "selection":
                    return votes(s.FLOOR,limit="FALSIFIED")[task["lens"]]
                assert role=="ceiling"
                return dict(target=NCS,why="An untreated rival remains.",test="Match the controls.")
        with tempfile.TemporaryDirectory() as tmp, patch.object(s.agents, "IMPLEMENTER", "neon"):
            first = s.evaluate(Panel(),{}, {}, {"f1a":1}, Path(tmp))
            second = s.evaluate(Panel(),{}, first, {"f1a":2}, Path(tmp))
            for row in [first,second]:
                self.assertEqual(row["target"],NCS)
                self.assertFalse(row["ready"])
                self.assertEqual(row["next_tests"][0],"Match the controls.")

    def test_unmarked(self):
        self.assertFalse(nature.selected(cycle.SAMPLE))
        self.assertFalse(mathphys.selected(cycle.SAMPLE))

    def test_sections_and_numbers(self):
        packet = dict(references={},metrics={"a":dict(display="2.34")})
        self.assertIn("2.34",writing.prose("Gap {{a}}.",packet,[]))
        for invalid in ("Gap 2.34", "Gap {{b}}", "Test [@wrong]"):
            with self.assertRaises(Stop):
                writing.prose(invalid,packet,[])

    def test_layout_count_and_reuse(self):
        data = art.validate(example.panels())
        jobs = art.layout(example.plan(),data)
        for change in (jobs[:3],jobs*2,[jobs[0]]*4):
            with self.assertRaises(Stop):
                art.layout(dict(figures=change),data)
        jobs[1]["rows"] = [["f2a","f2b","f2c"]]
        with self.assertRaises(Stop):
            art.layout(dict(figures=jobs),data)

    def test_source_data_and_plot_types(self):
        row = dict(description="Outcome",source="test",xlabel="Time",ylabel="Response",
                   x=[1,2,3],series={"A":[1,2,3],"B":[3,2,1]})
        data = dict(a=row,b=row,c=dict(row,uncertainty="range",
                                    bounds={k:[[0,0,0],[4,4,4]] for k in row["series"]}))
        spec = dict(title="Test",panels={k:dict(title="Series",kind=kind,legend="Observation")
                                        for k,kind in zip(data,("scatter","bar","line"))})
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            art.draw(folder,dict(rows=[["a","b"],["c"]]),spec,art.validate(data))
            with (folder/"source-data.csv").open(encoding="utf8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),18)
            self.assertEqual([r["value"] for r in rows[:3]],["1","2","3"])
            self.assertEqual(rows[-1]["upper"],"4")
            self.assertTrue((folder/"figure.svg").is_file())
        data["c"]["bounds"]["A"][0][0] = 3
        with self.assertRaises(Stop):
            art.validate(data)

    def test_five_and_six_with_mixed_rows(self):
        jobs = example.plan()["figures"]
        data = example.panels()
        for n in (5,6):
            keys = [f"extra{n}{i}" for i in range(5)]
            data.update({k:dict(data["f1c"],description=k) for k in keys})
            jobs.append(dict(question=f"Question {n}",heading="Contrast",takeaway="Limit",
                             rows=[[keys[0]],keys[1:3],keys[3:]]))
            self.assertEqual(len(art.layout(dict(figures=jobs),data)),n)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"study"
        with patch("sys.argv",["pwo","init",str(self.root),"--profile","nature","--example"]):
            self.assertEqual(cli.main(),0)

    def test_persistence_and_ambition(self):
        first = nature.run(self.root,"explore")
        self.assertEqual(first["verdict"],"SCREENED")
        def scripted(session,role,task):
            if role=="selection":
                return votes(s.FLOOR)[task["lens"]]
            if role=="companion-scout":
                return example.answer(role,task)
            if role=="direction":
                return dict.fromkeys(("insight","work","test","falsifier","impact"),"test")
            if role=="reconcile":
                return dict(story="story",priority="test rival",protocol="test",deferred="scale",
                            needs_data="archive",computable=False)
            self.fail(role)
        with patch.object(nature.Session,"scripted",scripted):
            outcome = nature.run(self.root,"run",rounds=1)
        self.assertEqual((outcome["target"],outcome["verdict"]),(NCS,"EXPLORE"))
        self.assertTrue((Path(outcome["output"])/"research.json").exists())
        self.assertFalse((Path(outcome["output"])/"manuscript").exists())
        cli.verify(self.root,None)

    def test_no_shortcut_or_state_tamper(self):
        with self.assertRaises(Stop):
            nature.run(self.root,full=True)
        nature.run(self.root,"consolidate")
        state = read(self.root/"state.json")
        state["last"]["selection"]["target"]=s.FLOOR
        write(self.root/"state.json",state)
        with self.assertRaises(Stop):
            nature.run(self.root)

    def test_final_research_objection_reroutes_to_pilot(self):
        def scripted(session,role,task):
            if role=="audit" and task["stage"]=="final":
                return dict(verdict="RESEARCH",why="Unresolved mechanism.",tasks=["Test parity."])
            if role=="direction":
                self.assertIn("Test parity.",task["objections"])
                return dict.fromkeys(("insight","work","test","falsifier","impact"),"test")
            if role=="reconcile":
                return dict(story="test",priority="rival",protocol="ring",deferred="other",
                            needs_data="none",computable=True)
            if role=="experiment":
                return dict(n=8,source="function run({n,rng}){return Array.from({length:n},()=>({x:rng()}))}",
                            metrics={"x":"random diagnostic"})
            return example.answer(role,task)
        with patch.object(nature.Session,"scripted",scripted), patch.object(writing,"build",return_value=({"title":"draft"},[])), \
                patch("pwo.mathphys.research.numerical",return_value={"result":"replayed"}) as pilot:
            result = nature.run(self.root,autonomous=True,rounds=1)
        pilot.assert_called_once()
        self.assertEqual(result["verdict"],"EXPLORE")
        self.assertEqual(result["history"][0]["diagnostic"]["result"],"replayed")

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"),"needs pdflatex")
    def test_complete_article(self):
        result = nature.run(self.root)
        out = Path(result["output"])/"manuscript"
        self.assertEqual(result["verdict"],"EXAMPLE")
        self.assertEqual(len(read(out/"reviews.json")),17)
        article = read(out/"article.json")
        self.assertGreater(article["words"]["results"],article["words"]["discussion"])
        budget = read(out/"paper/section-budget.json")
        self.assertEqual(budget["totals"], article["words"])
        self.assertEqual(budget, read(out/"targets.json")["balance"]["section_budget"])
        self.assertEqual(budget["body_words"], sum(article["words"][k] for k in
                                                   ("introduction","results","discussion")))
        self.assertGreater(len(article["sections"]["discussion"]),2)
        self.assertEqual((out/"paper/structure.tex").read_bytes(),(style.PROFILE/"structure.tex").read_bytes())
        tex = (out/"paper/main.tex").read_text(encoding="utf8")
        self.assertIn(r"\lettrineabstract",tex)
        self.assertNotIn(r"\section*{Introduction}",tex)
        self.assertIn(r"\tableofcontents",tex)
        self.assertEqual(tex.count(r"\label{fig:"),4)
        self.assertEqual(tex.count(r"\ref{fig:"),4)
        self.assertEqual(tex.split(r"\section*{Discussion}")[0].count(r"\subsection*{"),3)
        self.assertLess(tex.index(r"\section*{Discussion}"),tex.index(r"\section*{Methods}"))
        self.assertLess(tex.index(r"\section*{Methods}"),tex.index(r"\appendix"))
        self.assertEqual(tex.count(policy.AI_USE), 1)
        for heading in policy.STATEMENTS:
            marker = r"\section*{" + heading + "}"
            self.assertEqual(tex.count(marker), 1)
            self.assertLess(tex.index(r"\section*{Methods}"), tex.index(marker))
            self.assertLess(tex.index(marker), tex.index(r"\appendix"))
        self.assertNotIn("@@",tex)
        self.assertEqual(len(list(out.glob("paper/figure-*/figure.pdf"))),4)
        data = read(self.root/"inputs/panels.json")
        count = 0
        for path in (out/"paper").glob("figure-*/source-data.csv"):
            with path.open(encoding="utf8") as f:
                for r in csv.DictReader(f):
                    d = data[r["key"]]
                    column = d["x"].index(float(r["x"]))
                    if "grid" in d:
                        values = d["grid"][d["y"].index(float(r["y"]))]
                    else:
                        values = d["series"][r["series"]]
                    self.assertEqual(float(r["value"]),values[column])
                    count += 1
        self.assertEqual(count,sum(len(d["x"])*len(d.get("grid") or d["series"]) for d in data.values()))
        self.assertTrue((out/"paper/main.pdf").is_file())
        cli.verify(self.root,None)
        with patch("sys.argv",["pwo","feedback",str(self.root),"--section","figure-2"]):
            self.assertEqual(cli.main(),0)
