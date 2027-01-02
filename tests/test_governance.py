"""Tests for P0/P1/P2 severity triage, revise --from-draft bridge, and opt-in routing profiles."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from pwo import agents, audience, companions, manuscript_review, policies, revision, severity, team
from pwo.common import read, write
from pwo.mathphys import engine, example, plots, render, research, writing


PLOT_SCENE = dict(
    kind="plot",
    lead="Plot of the invariant.",
    caption="Invariant versus step count.",
    panels=[dict(kind="line", title="Invariant", xlabel="Step", ylabel="Value",
                 series=[dict(label="q", x=[0, 1, 2], y=[1.0, 1.0, 1.0])])],
)


class GovernanceTests(unittest.TestCase):
    def test_severity_classification_and_deduplication(self):
        triaged = severity.triage([
            ("rigor", "Missing boundary condition in Theorem 2."),
            ("exposition", "Clarify the transition into Section 3."),
            ("exposition", "There is a sign error in equation (4)."),
            ("exposition", "Optional stylistic suggestion: shorten sentence 2."),
            ("hygiene-advisory", "Abstract is short (80 words)."),
            ("editorial", "[P2] Consider rewording the title."),
            ("editorial", "[P0] Unproved lemma cited in proof."),
            # Duplicate of P1 item also reported at P0 must keep P0.
            ("rigor", "Clarify the transition into Section 3."),
        ])
        self.assertIn("Missing boundary condition in Theorem 2.", triaged["p0"])
        self.assertIn("There is a sign error in equation (4).", triaged["p0"])
        self.assertIn("Unproved lemma cited in proof.", triaged["p0"])
        self.assertIn("Clarify the transition into Section 3.", triaged["p0"])
        self.assertNotIn("Clarify the transition into Section 3.", triaged["p1"])
        self.assertIn("Optional stylistic suggestion: shorten sentence 2.", triaged["p2"])
        self.assertIn("Abstract is short (80 words).", triaged["p2"])
        self.assertIn("Consider rewording the title.", triaged["p2"])
        self.assertEqual(triaged["blocking"], [*triaged["p0"], *triaged["p1"]])
        self.assertEqual(triaged["advisory"], triaged["p2"])

    def test_unresolved_paywalled_and_out_of_scope_classified_as_p2_while_defects_stay_p0(self):
        triaged = severity.triage([
            ("unresolved", "Missing proof of Lemma 3 in Section 2."),
            ("unresolved", "Proof of Theorem 2 is unavailable."),
            ("unresolved", "Theorem 2 has a sign error; left for future work."),
            ("unresolved", "Published-edition verification for 1978 journal PDF failed with HTTPError (paywalled historical edition, transparently disclosed)."),
            ("unresolved", "1982 historical monograph unavailable for full-text check."),
            ("unresolved", "Extension to infinite-volume dynamics is out of scope and deferred to a companion paper as future work."),
            ("unresolved", "Generalization beyond the scope of the finite-graph theorem."),
        ])
        self.assertEqual(len(triaged["p0"]), 3)
        self.assertEqual(triaged["p1"], [])
        self.assertEqual(len(triaged["p2"]), 4)
        self.assertIn("Missing proof of Lemma 3 in Section 2.", triaged["p0"])
        self.assertIn("Proof of Theorem 2 is unavailable.", triaged["p0"])
        self.assertIn("Theorem 2 has a sign error; left for future work.", triaged["p0"])
        for adv in triaged["p2"]:
            self.assertNotIn(adv, triaged["blocking"])
        editor_md = (Path(__file__).resolve().parents[1] / "profiles/mathematical-physics/editor.md").read_text(encoding="utf8")
        self.assertIn("paywalled", editor_md)
        self.assertIn("out-of-scope", editor_md)

    def test_revise_from_draft_bridge_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            draft_dir = root / "draft-0"
            manuscript = draft_dir / "manuscript"
            paper_dir = manuscript / "paper"
            claims = research.graph(example.CLAIMS)
            write(draft_dir / "graph.json", claims)
            article_data = dict(
                title="Bridge test manuscript",
                keywords=["invariants"],
                abstract="A standalone abstract summarizing the invariant.",
                units=[
                    dict(kind="introduction", heading="Introduction", claims=[],
                         paragraphs=["An observable remains constant under updates."]),
                    dict(kind="mathematics", heading="Main proof", claims=["step", "pair"],
                         paragraphs=["Begin with the first step.", "{{step}}",
                                     "Now combine two steps.", "{{pair}}",
                                     "This completes the argument."]),
                    dict(kind="conclusion", heading="Discussion", claims=[],
                         paragraphs=["The invariant holds along finite orbits."]),
                ],
                figures=[
                    dict(job=dict(section=1, claim="pair", purpose="Show constant value"), scene=PLOT_SCENE),
                ],
            )
            plots.draw(PLOT_SCENE, paper_dir / "figure-1.pdf")
            tex, cited = render.article(article_data, claims, {})
            write(paper_dir / "main.tex", tex)
            write(paper_dir / "citations.json", cited)
            write(manuscript / "article.json", article_data)

            export_dir = root / "revise-ws"
            self.assertEqual(revision.main(["--from-draft", str(draft_dir), str(export_dir)]), 0)
            plan = read(export_dir / "plan.json")
            meta = read(export_dir / "draft-metadata.json")
            self.assertEqual(plan["track"], "mathematical-physics")
            self.assertEqual(plan["venue"], "CMP")
            self.assertEqual(plan["locked"], ["abstract"])
            self.assertIn("figure-1.pdf", plan["artwork"])
            self.assertEqual(plan["artwork"]["figure-1.pdf"], dict(lock="file", vector=True))
            self.assertEqual(plan["claims"]["cl:pair"]["depends"], ["cl:step"])
            self.assertEqual(meta["artwork"], ["figure-1.pdf"])

            # Verify the exported workspace runs cleanly through revision.revise offline.
            plan["changes"] = [dict(
                section="discussion",
                before="The invariant holds along finite orbits.",
                after="The invariant persists along finite orbits.",
            )]
            revised = revision.revise(export_dir / "source/main.tex", root / "revised-out", plan)
            self.assertEqual(revised["status"], "PASS")
            self.assertIn("persists along finite orbits", (root / "revised-out/paper/main.tex").read_text())

    def test_opt_in_lean_external_routing_preserves_two_family_independence(self):
        with tempfile.TemporaryDirectory() as iso, patch.object(agents, "EXTERNAL_LEAN", Path(iso) / "missing"):
            self.assertEqual(agents.routing_profile({}), "full")
            self.assertEqual(agents.routing_profile({"routing": "lean-external"}), "lean-external")
            with patch.dict(os.environ, {"PWO_ROUTING": "lean-external"}):
                self.assertEqual(agents.routing_profile({}), "lean-external")
                self.assertEqual(policies.effective({"profile": "mathematical-physics", "venue": "CMP"}, "mixed")["routing"],
                                 "lean-external")
            with patch.object(agents, "GEMINI_PAUSED", True):
                self.assertEqual(agents.routing_profile({"routing": "lean-external"}), "full")

        # Scientific audit under lean-external keeps 2 distinct model families on EVERY lens.
        def fake_audit(role, task, model=None):
            return dict(verdict="PASS", findings="ok", why="ok", tasks=[], claims={"c": "ok"})

        session = Mock(mode="mixed", cfg={"routing": "lean-external"})
        session.ask.side_effect = fake_audit
        with tempfile.TemporaryDirectory() as tmp:
            reports = research.audit(session, {}, {"c": {}}, Path(tmp), article={"title": "T"})
        for lens, rep in reports.items():
            voters = set(rep["votes"])
            self.assertEqual(len(voters), 2, f"{lens} expected 2 voters, got {voters}")
            self.assertEqual(len({agents.family(m) for m in voters}), 2,
                             f"{lens} must span 2 distinct model families: {voters}")
        self.assertEqual(set(reports["rigor"]["votes"]), {"astra-math", "neon"})
        self.assertEqual(set(reports["novelty"]["votes"]), {"astra", "neon"})
        self.assertEqual(set(reports["physics"]["votes"]), {"opus", "neon"})
        self.assertEqual(set(reports["exposition"]["votes"]), {"opus", "neon"})

        # Coauthor uses single-pass neon under lean-external.
        co_sess = Mock(mode="mixed", cfg={"routing": "lean-external"})
        co_sess.ask.return_value = {"paragraphs": ["Draft"]}
        engine.coauthor(co_sess, "introduction", {})
        co_sess.ask.assert_called_once()
        self.assertEqual(co_sess.ask.call_args.kwargs["model"], "neon")

        # Companions triage uses neon while bridge test keeps astra-math.
        comp_calls = []
        comp_sess = Mock(mode="mixed", cfg={"routing": "lean-external"})
        def comp_ask(role, req, model=None):
            comp_calls.append(model)
            return companions.fixture(req)
        comp_sess.ask.side_effect = comp_ask
        with tempfile.TemporaryDirectory() as tmp:
            req = companions.task("mathematical-physics", {"original": "Q"}, {"counterexample": {"direction": "c"}})
            companions.journal(comp_sess, Path(tmp), req)
        self.assertEqual(comp_calls, ["neon"])

        # Explore keeps external models on counterexample, novelty, and math connection.
        exp_models = {}
        inv_models = {}
        def exp_ask(role, task, model=None):
            if role == "branch":
                exp_models[task["lens"]] = model
                return example.answer("branch", task)
            if role == "investigate":
                inv_models[task["lens"]] = model
                return example.answer("investigate", task)
            return example.answer(role, task)
        exp_sess = Mock(mode="mixed", cfg={"routing": "lean-external"}, tracker=None)
        exp_sess.ask.side_effect = exp_ask
        with tempfile.TemporaryDirectory() as tmp:
            research.explore(exp_sess, dict(question="Q", references={}), Path(tmp), None, [], False)
        self.assertEqual(exp_models["counterexample"], "astra-math")
        self.assertEqual(exp_models["closest prior theorem and novelty"], "astra-math")
        self.assertEqual(exp_models[agents.MATH_CONNECTION], "opus")
        self.assertEqual(exp_models["conjecture"], "neon")
        self.assertEqual(inv_models["counterexample"], "opus")
        self.assertEqual(inv_models["conjecture"], "neon")

        # Manuscript review shifts expansion to neon while keeping opus companion & astra-math coverage.
        mr_calls = []
        def fake_invoke(model, prompt, cwd, retry):
            mr_calls.append(model)
            if "Independent expansion" in prompt:
                return {"k": dict(action="PASS", reason="Covered.")}
            if "Independent companion" in prompt:
                return {"k": dict(action="HOLD", reason="Not separable.")}
            return {"k": dict(action="HOLD", reason="Hold.")}
        with tempfile.TemporaryDirectory() as tmp, patch("pwo.agents.invoke", side_effect=fake_invoke):
            manuscript_review.review(
                Path(tmp),
                r"\begin{document}\section{Intro}Some text.\end{document}",
                {"k": dict(source="s", finding="f", placement="retained", reason="r")},
                "CMP", "mixed", config={"routing": "lean-external"},
            )
        self.assertCountEqual(mr_calls, ["neon", "opus", "astra-math"])

        # Source-reader uses neon under lean-external while staying astra under full routing.
        from pwo.mathphys import literature as lit
        ref = dict(id="doi:10.1234/test", title="Paper Title", authors=["A Author"], year=2022, venue="J")
        pages = {"1": "Paper Title A Author", "2": "Theorem 1. The complete exact bound holds here."}
        ans = dict(results=[dict(page=2, locator="Theorem 1", anchor="The complete exact bound",
                                 hypotheses="Finite.", conclusion="Bound.", comparison="Direct.")],
                   limits="Finite only.")
        receipt = dict(edition="arXiv", url="https://arxiv.org/pdf/2201.00001", sha256="abc")
        with tempfile.TemporaryDirectory() as tmp, patch.object(lit, "acquire", return_value=(receipt, pages)):
            s_lean = Mock(root=Path(tmp), mode="mixed", cfg={"routing": "lean-external"}, contributions=[])
            s_lean.ask.return_value = ans
            lit.collect(s_lean, dict(question="Q", references={"r": ref}), [])
            self.assertEqual(s_lean.ask.call_args.kwargs["model"], "neon")
            s_full = Mock(root=Path(tmp), mode="mixed", cfg={"routing": "full"}, contributions=[])
            s_full.ask.return_value = ans
            lit.collect(s_full, dict(question="Q", references={"r": ref}), [])
            self.assertEqual(s_full.ask.call_args.kwargs["model"], "astra")

    def test_cli_providers_lean_external_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(Path(agents.__file__).parent, root / "pwo", ignore=shutil.ignore_patterns("__pycache__"))
            def run(*args):
                res = subprocess.run([sys.executable, "-B", "-X", "utf8", *args],
                                     cwd=root, text=True, capture_output=True)
                self.assertEqual(res.returncode, 0, res.stderr)
                return res.stdout
            out = run("-m", "pwo", "providers", "--lean-external")
            self.assertIn("lean-external", out)
            run("-c", "from pwo import agents; assert agents.routing_profile() == 'lean-external'")
            out2 = run("-m", "pwo", "providers", "--full-routing")
            self.assertIn("(full)", out2)
            run("-c", "from pwo import agents; assert agents.routing_profile() == 'full'")


if __name__ == "__main__":
    unittest.main()
