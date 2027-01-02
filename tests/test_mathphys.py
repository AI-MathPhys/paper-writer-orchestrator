"""Journal profile tests. Models are scripted. The optional toolchain tests run real compilers."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from copy import deepcopy

from pwo import __main__ as cli, cycle, mathphys, editorial, policy
from pwo.common import Stop, read, write
from pwo.mathphys import engine, example, lean, render, research, writing


class Contracts(unittest.TestCase):
    def test_unmarked_projects_keep_ml_defaults(self):
        self.assertFalse(mathphys.selected(cycle.SAMPLE))
        self.assertEqual(editorial.MAIN, ["Introduction","Methods","Experiments","Discussion"])
        self.assertEqual((policy.MIN_PAGES,policy.MAX_PAGES),(9,10))

    def test_graph_edit_invalidates_child(self):
        prior = research.graph(example.CLAIMS)
        update = deepcopy(example.CLAIMS[::-1])
        update[-1]["statement"] += " Additional hypothesis."
        changed = research.graph(update)
        self.assertEqual(list(changed), ["step","pair"])
        self.assertNotEqual(prior["pair"]["revision"],changed["pair"]["revision"])

    def test_unknown_circular_speculative_and_incomplete_claims(self):
        for changes in (dict(depends=["ghost"]),dict(depends=["pair"]),dict(kind="conjecture",proof=""),
                        dict(proof=""),dict(id="pair")):
            with self.subTest(changes=changes), self.assertRaises(Stop):
                research.graph([dict(example.CLAIMS[0],**changes),example.CLAIMS[1]])

    def test_outline_variable_order_and_coverage(self):
        plan = example.answer("outline", {})
        graph = research.graph(example.CLAIMS)
        writing.validate_plan(plan,graph)
        plan["sections"].reverse()
        with self.assertRaises(Stop):
            writing.validate_plan(plan,graph)
        plan.update(sections=[dict(heading="Proof",purpose="Direct",claims=["step","pair"])], conclusion=False)
        writing.validate_plan(plan,graph)
        plan["sections"][0]["claims"].pop()
        with self.assertRaises(Stop):
            writing.validate_plan(plan,graph)

    def test_prompt_isolation(self):
        for venue in engine.VENUES:
            for kind in engine.WRITERS:
                rules = engine.guidelines(venue,"review",kind)
                self.assertIn("How is the flow?", rules)
                self.assertNotIn("NeurIPS",rules)
        self.assertNotEqual(engine.guidelines("CMP","outline"),engine.guidelines("ATMP","outline"))

    def test_injection_and_missing_evidence(self):
        for text in [r"$\input{x}$",r"$x^^41$",r"$x}{z$",r"$\write18{bad}$","$broken", "[@missing]", "[[unknown]]"]:
            with self.assertRaises(Stop):
                render.text(text,{}, {},[])
        self.assertIn(r"\textbackslash", render.text(r"\input{test}",{}, {},[]))
        self.assertEqual(render.text(r"$\nabla f$", {},{},[]), r"$\nabla f$")

    def test_standard_probability_and_rounding_notation(self):
        expr = r"$\Pr(\lfloor X\rfloor \le \lceil y\rceil)$"
        self.assertEqual(render.text(expr,{}, {},[]),expr)
        with self.assertRaisesRegex(Stop,"Unsupported math command.*input"):
            render.text(r"$\Pr(\input{test})$",{}, {},[])

    def test_display_continuation_and_bounded_repair(self):
        import json
        self.assertEqual(render.math_text(r"\phantom{f(x)-9a^2}{}+b"),r"\quad{}+b")
        self.assertEqual(render.math_text(r"\phantom{b-\lambda}{}-a"),r"\quad{}-a")
        with self.assertRaises(Stop):
            render.math_text(r"\phantom{\input{doc}}{}+b")
        repair = dict(previous_invalid_answer={"claims":["a"*90000]}, correction="repair math",
                      references={"ref":"article"}, objections=["retain hypotheses"])
        original = dict(branches="b"*175000,documents={"source":"proof"},**repair)
        self.assertEqual(json.loads(engine.packet_text("synthesis",original)),repair)
        with self.assertRaises(Stop):
            engine.packet_text("synthesis",dict(documents="a"*250000))
        with self.assertRaises(Stop):
            engine.packet_text("audit",original)
        for term in ("by sorry","rfl\n#eval 3","sorryAx --", "native_decide", "rfl /-x-/"):
            with self.assertRaises(Stop):
                lean.expression(term)

    def test_codex_history_allowance_preserves_full_packet(self):
        import json
        task = dict(past_directions=[{"selection":"é"*40000}], previous={"claims":["a"*110000]},
                    branches={"one":{"assessment":"b"*58000}}, documents={"test":"keep"})
        for role in ("branch","investigate","synthesis"):
            self.assertEqual(json.loads(engine.packet_text(role,task,codex_only=True)),task)
            with self.assertRaises(Stop):
                engine.packet_text(role,task)
        for oversized in (dict(task,documents="a"*250000),dict(task,past_directions=["é"*121000])):
            with self.assertRaises(Stop):
                engine.packet_text("synthesis",oversized,codex_only=True)
        with self.assertRaises(Stop):
            engine.packet_text("audit",task,codex_only=True)

    def test_standard_asymptotics_and_hyperbolic_functions(self):
        expr = r"x\asymp \cosh t + \sinh t + \tanh t + \coth t"
        self.assertEqual(render.math_text(expr),expr)
        with self.assertRaises(Stop):
            render.math_text(expr+r"\input{x}")

    def test_geometric_figure(self):
        scene = example.answer("figure",dict(job={"section":2}))
        self.assertIn("controls", render.diagram(scene,1,str))
        scene["paths"][0]["points"][0][0] = "arbitrary code"
        with self.assertRaises(Stop):
            render.diagram(scene,1,str)

    def test_extended_math_commands_and_diagram_bounds(self):
        expr = r"\bm{A} \coloneqq \bigsqcup_{i} X_i \xleftarrow{\phi} \varsubsetneq \coprod_j Y_j"
        self.assertEqual(render.math_text(expr), expr)
        # Math-heavy label (>40 raw chars, <=48 rendered chars), >32 paths, close nodes >0.25.
        scene = dict(
            nodes=[dict(x=1.0, y=2.0, label=r"$\mathcal{L}_{\mathrm{sym}} + \Delta(i\omega)$", style="box"),
                   dict(x=1.4, y=2.0, label=r"$\mathcal{M}(s)$", style="box")],
            edges=[[0, 1, "arrow"]],
            paths=[dict(kind="line", points=[[0, i/10], [1, i/10]]) for i in range(45)],
            lead="Compare operators.", caption="Schematic."
        )
        self.assertIn("tikzpicture", render.diagram(scene, 1, lambda s: render.text(s, {}, {}, [])))
        scene["nodes"][1]["x"] = 1.1
        with self.assertRaisesRegex(Stop, "Node collision"):
            render.diagram(scene, 1, str)

    def test_tikz_dense_math_label_allowed_and_figure_review_notes_budget(self):
        # Dense LaTeX macros: raw_len in (96, 192], visible_len <= 48.
        dense = (r"$\operatorname{Cov}(e^{-sT}, \widehat{\mathcal{P}}_T)"
                 r" + \mathcal{L}_{\mathrm{sym}}(\mathbf{x}) \leqslant \varepsilon$")
        self.assertGreater(len(dense), 96)
        self.assertLessEqual(len(dense), 192)
        self.assertLessEqual(render._label_length(dense), 48)
        scene = dict(
            nodes=[dict(x=1.0, y=2.0, label=dense, style="box"),
                   dict(x=6.0, y=2.0, label=r"$\mathcal{M}(s)$", style="box")],
            edges=[[0, 1, "arrow"]], paths=[],
            lead="Compare operators.", caption="Schematic.",
        )
        self.assertIn("tikzpicture", render.diagram(scene, 1, lambda s: render.text(s, {}, {}, [])))
        # Visible length > 48 remains strictly rejected, and raw_len > 192 is rejected.
        too_wide = dict(scene, nodes=[dict(x=1.0, y=2.0, label="A" * 49, style="box"), scene["nodes"][1]])
        with self.assertRaisesRegex(Stop, "visible_len=49"):
            render.diagram(too_wide, 1, str)
        too_raw = dict(scene, nodes=[dict(x=1.0, y=2.0, label=r"$" + r"\mathrm{x}" * 20 + r"$", style="box"), scene["nodes"][1]])
        self.assertGreater(len(too_raw["nodes"][0]["label"]), 192)
        with self.assertRaisesRegex(Stop, r"need <=192"):
            render.diagram(too_raw, 1, str)
        rules = engine.guidelines("CMP", "figure-review")
        self.assertIn("48 visible characters", rules)

    def test_supervise_validators_for_figure_director_and_layout(self):
        from pwo.mathphys import supervise
        claims = research.graph(example.CLAIMS)
        fig_task = dict(job=dict(section=2, claim="pair", purpose="Show orbit"),
                        claim=claims["pair"],
                        section=dict(paragraphs=["From [[step]] and [@ref1]."]))
        scene = dict(nodes=[dict(x=1, y=2, label="A"), dict(x=5, y=2, label="B")],
                     edges=[[0, 1, "arrow"]], paths=[],
                     lead="Illustrates [[pair]] using [[step]] and [@ref1].",
                     caption="Matches [[step]].")
        supervise.validate_answer("figure", fig_task, scene)
        dir_task = dict(article=dict(units=[
            dict(kind="introduction", claims=[]),
            dict(kind="mathematics", claims=["step"]),
            dict(kind="mathematics", claims=["pair"]),
        ]))
        supervise.validate_answer("director", dir_task, dict(
            reason="Two steps.", figures=[dict(section=2, claim="pair", purpose="Orbit")]))
        with self.assertRaisesRegex(Stop, "Ground each figure"):
            supervise.validate_answer("director", dir_task, dict(
                reason="Wrong section.", figures=[dict(section=1, claim="pair", purpose="Orbit")]))
        supervise.validate_answer("layout", dict(pages={1: ["abstract"]}), dict(pages=[1], issues=[]))
        with self.assertRaises(Stop):
            supervise.validate_answer("layout", dict(pages={1: ["abstract"]}), dict(pages=[2], issues=[]))

    def test_abstract_strips_documents_and_source_reviews(self):
        seen = {}
        original = example.answer
        def respond(role, task):
            if role == "abstract":
                seen["abstract"] = set(task)
                seen["abstract_task"] = task
            elif role == "introduction":
                seen["introduction"] = set(task)
            return original(role, task)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sess = engine.Session(root, dict(venue="CMP", example=True), root/"work")
            packet = dict(
                references={"r1": {"id": "arxiv:0000.0000", "title": "Ref"}},
                documents={"big": "x"*1000},
                source_reviews={"r": {"status": "read"}},
                literature_search={"hits": []},
                challenges={"tasks": ["c"]},
                retrospective={"notes": "old"},
                overflow_context={"overfull": []},
                prior_draft_for_revision={"title": "T", "abstract": "Earlier summary.", "units": [{"paragraphs": ["y"*1000]}]},
            )
            with patch.object(example, "answer", side_effect=respond), patch.object(render, "compile_paper", return_value=[]):
                writing.build(sess, packet, "Question", research.graph(example.CLAIMS), root/"out", [])
        for dropped in ("documents", "source_reviews", "literature_search",
                        "prior_draft_for_revision", "challenges", "retrospective", "overflow_context"):
            self.assertNotIn(dropped, seen["abstract"])
        self.assertIn("references", seen["abstract"])
        self.assertEqual(seen["abstract_task"].get("prior_abstract"), "Earlier summary.")
        self.assertTrue(all("proof" not in c for c in seen["abstract_task"]["claims"].values()))
        self.assertIn("completed", seen["abstract"])
        self.assertIn("documents", seen["introduction"])
        self.assertIn("prior_draft_for_revision", seen["introduction"])

    def test_validate_unit_hard_rejects_abstract_over_200_words(self):
        from pwo import policies
        ok_text = " ".join(["term"] * 195) + " " + " ".join(["$x_k=0$"] * 5) + "."
        writing.validate_unit(dict(kind="abstract", claims=[], paragraphs=[ok_text]))
        over_text = " ".join(["term"] * 195) + " " + " ".join(["$x_k=0$"] * 6) + "."
        with self.assertRaisesRegex(Stop, r"201 words"):
            writing.validate_unit(dict(kind="abstract", claims=[], paragraphs=[over_text]))
        phrase = "Aim for ~150 words (target 110–165); drafts above 175 words require tightening, and drafts above 200 words are rejected."
        self.assertIn(phrase, engine.guidelines("CMP", "abstract"))
        self.assertIn(phrase, policies.guidance("ABSTRACT"))

    def test_abstract_compact_digest_and_polish_drops_completed(self):
        abstract_tasks = []
        original = example.answer
        def respond(role, task):
            if role == "abstract":
                abstract_tasks.append(deepcopy(task))
                return dict(paragraphs=[f"Standalone summary attempt {len(abstract_tasks)}."])
            if role == "review" and task.get("target") == "abstract" and len(abstract_tasks) == 1:
                return dict(verdict="REVISE", assessment="Needs tighter opening.",
                            improvement="State the hypothesis.", edits=["Tighten the opening sentence."])
            return original(role, task)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sess = engine.Session(root, dict(venue="CMP", example=True), root/"work")
            with patch.object(example, "answer", side_effect=respond), patch.object(render, "compile_paper", return_value=[]):
                writing.build(sess, dict(references={}), "Question", research.graph(example.CLAIMS), root/"out", [])
        self.assertEqual(len(abstract_tasks), 2)
        t0, t1 = abstract_tasks
        self.assertIn("completed", t0)
        by_kind = {}
        for item in t0["completed"]:
            by_kind.setdefault(item["kind"], []).append(item)
        self.assertIn("paragraphs", by_kind["introduction"][0])
        self.assertIn("paragraphs", by_kind["conclusion"][0])
        for mid in by_kind["mathematics"]:
            self.assertEqual(set(mid), {"kind", "heading", "purpose", "opening", "closing"})
        # Attempt 1 drops completed while keeping previous, revision, thesis, outline, and proof-stripped claims.
        self.assertNotIn("completed", t1)
        for kept in ("previous", "revision", "thesis", "outline", "claims"):
            self.assertIn(kept, t1)
        self.assertTrue(all("proof" not in c for c in t1["claims"].values()))
        # Existing full-body cache hit on attempt 0 is preserved via session.has_cached.
        cached_tasks = []
        def respond_cached(role, task):
            if role == "abstract":
                cached_tasks.append(deepcopy(task))
            return original(role, task)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sess = engine.Session(root, dict(venue="CMP", example=True), root/"work")
            with patch.object(sess, "has_cached", return_value=True), \
                    patch.object(example, "answer", side_effect=respond_cached), \
                    patch.object(render, "compile_paper", return_value=[]):
                writing.build(sess, dict(references={}), "Question", research.graph(example.CLAIMS), root/"out", [])
        self.assertEqual(len(cached_tasks), 1)
        self.assertTrue(all("paragraphs" in u for u in cached_tasks[0]["completed"]))

    def test_parallel_rejected_figure_regeneration(self):
        original = example.answer
        revise_calls = []
        fig_calls = []
        def respond(role, task):
            if role == "figure":
                fig_calls.append((task["job"]["claim"], "previous" in task))
            if role == "figure-review" and len(revise_calls) < 2:
                revise_calls.append(task["job"]["claim"])
                return dict(verdict="REVISE", assessment="Refine labels.",
                            improvement="Clarify arrow.", edits=["Clarify arrow direction."])
            return original(role, task)
        parallel_calls = []
        orig_parallel = writing.parallel
        def track_parallel(keys, job, **kw):
            parallel_calls.append(list(keys))
            return orig_parallel(keys, job, **kw)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sess = engine.Session(root, dict(venue="CMP", example=True), root/"work")
            dummy_imgs = [root / "f1.png", root / "f2.png"]
            for p in dummy_imgs:
                p.write_bytes(b"png")
            with patch.object(example, "answer", side_effect=respond), \
                    patch.object(writing, "parallel", side_effect=track_parallel), \
                    patch.object(render, "compile_paper", return_value=dummy_imgs):
                writing.build(sess, dict(references={}), "Question", research.graph(example.CLAIMS), root/"out", [])
        self.assertEqual(len(revise_calls), 2)
        self.assertIn([0, 1], parallel_calls)
        self.assertEqual(sum(1 for _, is_repair in fig_calls if is_repair), 2)

    def test_imported_sections(self):
        s = r"\begin{abstract}Summary.\end{abstract}\section{Introduction}Question.\section{Proof}Argument.\section{Outlook}Implication."
        parts = writing.split_existing(s)
        self.assertEqual([p[0] for p in parts],["abstract","introduction","mathematics","conclusion"])
        self.assertNotIn("Question",parts[2][2])


class Journal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "paper"
        argv = ["pwo","init",str(self.root),"--profile","mathematical-physics","--venue","cmp","--example"]
        with patch("sys.argv",argv):
            self.assertEqual(cli.main(),0)

    def journal(self, venue, *options):
        root = self.root.parent / (venue + "-example")
        args = ["pwo", "init", str(root), "--profile", "mathematical-physics",
                "--venue", venue, "--example", *options]
        with patch("sys.argv", args):
            self.assertEqual(cli.main(), 0)
        return root

    def test_journal_defaults_skip_lean_and_keep_scientific_reviews(self):
        with patch.object(lean, "verify", side_effect=AssertionError):
            for root in (self.root, self.journal("ATMP")):
                with self.subTest(root=root):
                    self.assertEqual(read(root/"project.json")["formalization"], "off")
                    result = mathphys.run(root, "consolidate")
                    self.assertEqual(result["verdict"], "CONSOLIDATED")
                    self.assertIn("rigor", read(Path(result["output"])/"referees.json"))
                    self.assertFalse((root/"formalization").exists())

    def test_lean_off_review_and_handoff(self):
        with patch.object(lean,"verify",side_effect=AssertionError), patch.object(cycle,"run",side_effect=AssertionError):
            with patch("sys.argv",["pwo","explore",str(self.root),"--no-lean"]):
                self.assertEqual(cli.main(),0)
            self.assertFalse((self.root/"formalization").exists())
            with patch.object(research,"explore",side_effect=AssertionError):
                handoff = mathphys.run(self.root,"consolidate",no_lean=True)
            self.assertEqual(handoff["verdict"], "CONSOLIDATED")
            self.assertEqual(handoff["formalization"],"off")
            cli.verify(self.root, "0002")

    def test_objection_reopens_research(self):
        called = []
        reviewed = []
        original = example.answer
        def scripted(role,task):
            if role == "synthesis":
                called.append(task["objections"])
            result = original(role,task)
            if role == "audit" and task["lens"] == "physics":
                reviewed.append(task["challenges"])
            if role == "audit" and task["lens"]=="physics" and len(called)==1:
                result.update(verdict="RESEARCH",tasks=["Test the limiting case."])
            return result
        with patch.object(example, "answer", side_effect=scripted):
            status = mathphys.run(self.root,"explore",no_lean=True,rounds=2)
        self.assertEqual(called,[[],["Test the limiting case."]])
        self.assertEqual(reviewed, called)
        self.assertEqual(status["verdict"],"SCREENED")

    def test_unverified_blocks_child(self):
        sess = engine.Session(self.root,read(self.root/"project.json"),self.root/"work")
        original = example.answer
        def mismatch(role,p):
            return dict(exact=False,reason="Missing domain") if role=="equivalence" else original(role,p)
        with patch.object(example,"answer",side_effect=mismatch), patch.object(lean,"compile_terms",return_value={"mp_step":[]}):
            result = lean.verify(sess,research.graph(example.CLAIMS),self.root/"work/check")
        self.assertEqual(result["pending"], ["step","pair"])
        self.assertEqual(result["claims"]["pair"]["status"],"blocked")

    def test_lean_error_keeps_draft_closed(self):
        root = self.journal("CMP", "--formalization", "full")
        with patch.object(lean, "compile_terms",side_effect=Stop("bad type")), patch.object(writing,"build",side_effect=AssertionError):
            self.assertEqual(mathphys.run(root)["verdict"],"LEAN_PENDING")
        with patch.object(lean, "verify", side_effect=AssertionError):
            self.assertEqual(mathphys.run(root, "consolidate", no_lean=True)["formalization"], "off")
        self.assertEqual(read(root/"project.json")["formalization"], "full")

    def test_readers_see_only_opening_and_one_part(self):
        original = example.answer
        seen = []
        def respond(role, task):
            if role == "reader":
                self.assertEqual(set(task), {"title", "abstract", "introduction"})
            if role == "review":
                self.assertNotIn("documents", task)
                self.assertEqual(set(task["claims"]), set(task["section"]["claims"]))
                seen.append(task["target"])
            return original(role, task)
        sess = engine.Session(self.root,read(self.root/"project.json"),self.root/"work")
        with patch.object(example, "answer", side_effect=respond), patch.object(render, "compile_paper",return_value=[]):
            writing.build(sess,dict(references={}),"Question",research.graph(example.CLAIMS),self.root/"work/p",[])
        self.assertEqual(set(seen), {"abstract","introduction","math-1","math-2","conclusion"})

    def test_bad_prerequisite_behind_definition(self):
        assumption = dict(id="guess",kind="heuristic",proof="",statement="An intuition",depends=[])
        definition = dict(id="step",kind="definition",proof="",statement="Conditional object",depends=["guess"])
        with self.assertRaisesRegex(Stop,"Unproved"):
            research.graph([assumption,definition,example.CLAIMS[1]])

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"),"Requires MiKTeX and Poppler")
    def test_atmp_persistent_off_real_render(self):
        cfg = read(self.root/"project.json")
        cfg.update(venue="ATMP",formalization="off")
        write(self.root/"project.json",cfg)
        with patch.object(lean,"verify",side_effect=AssertionError):
            s = mathphys.run(self.root)
        out = Path(s["output"])/"manuscript"
        self.assertEqual(s["verdict"],"EXAMPLE")
        self.assertFalse((self.root/"formalization").exists())
        self.assertTrue((out/"paper/main.pdf").is_file())
        self.assertEqual(len(read(out/"article.json")["figures"]),2)
        self.assertIn("math-2",read(out/"reviews.json"))
        self.assertTrue((out/"paper/figure-2.png").is_file())
        self.assertNotIn("neurips",(out/"paper/main.tex").read_text(encoding="utf8").lower())
        cli.verify(self.root,None)

    @unittest.skipUnless(os.getenv("PWO_MP_LEAN_TEST"), "Requires pinned Lean")
    def test_real_kernel_repair(self):
        root = self.journal("ATMP", "--formalization", "full")
        result = mathphys.run(root,"consolidate")
        ledger = read(Path(result["output"])/"lean/coverage.json")
        self.assertFalse(ledger["pending"])
        self.assertEqual(len(ledger["claims"]["pair"]["attempts"]),1)
        self.assertEqual(ledger["claims"]["pair"]["status"], "verified")
