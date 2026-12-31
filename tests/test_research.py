from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, exploration, formal
from pwo.common import Stop, read, write
from pwo.cycle import initialize, run

ARTICLE = r"""
\begin{document}
% \begin{lemma}comment\end{lemma}
\begin{theorem}\label{t:one}An assertion \[x=x\]\end{theorem}
\[a=b\]
\appendix
\begin{corollary}\label{c:two}An implication\end{corollary}
\end{document}
"""


class Research(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "paper"
        initialize(self.root)
        self.cfg = read(self.root / "project.json")
        self.tex = self.root / "article.tex"
        write(self.tex, ARTICLE)
        self.out = self.root / "formal"

    def test_more_evidence_before_writing(self):
        with patch("pwo.paper.compile_pdf", side_effect=AssertionError):
            first = run(self.root, rounds=1)
            self.assertEqual(first["verdict"], "EXPLORE")
            self.assertNotIn("marginal", first["results"])
            second = run(self.root, explore_only=True, rounds=4)
            self.assertEqual(second["rounds"], 5)
            self.assertEqual(second["results"]["marginal"][1], "2")
            self.assertEqual(second["results"]["gp"][1], "2")
            self.assertEqual(second["verdict"], "NEEDS_EVIDENCE")
            self.assertIsNone(second["stop"])
            with patch("pwo.exploration.fixture", side_effect=AssertionError):
                self.assertEqual(second, run(self.root, explore_only=True))
        self.assertFalse((self.root / "cycles").exists())

    def test_high_level_only_no_stalling(self):
        roles = []

        def ask(role, folder, packet, provider, retry):
            roles.append(role)
            evidence = packet["question"] if role == "companion-scout" else packet
            self.assertNotIn("joint_lo", evidence["results"])
            self.assertNotIn("prior_draft", packet)
            return exploration.fixture(role, packet)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            result = run(self.root, live=True, allow_agy=True, rounds=5)
            self.assertEqual(result["verdict"], "NEEDS_EVIDENCE")
            self.assertEqual(result, run(self.root, live=True, allow_agy=True))
            panel = ["explorer", "oral-opportunity", "story-pitch", "story-pitch", "triage"]
            for turn in range(5):
                self.assertCountEqual(roles[:4], ["branch"] * 3 + ["questioner"])
                after = ["investigator", "companion-scout", "synthesis", "applications", "application-review"]
                after += (["story-probe"] if turn >= 3 else []) + panel
                self.assertEqual(roles[4:4+len(after)], after)
                roles = roles[4+len(after):]
            self.assertFalse(roles)
            write(self.root / "inputs/new.json", {"observation": 1})
            self.assertNotEqual(result["fingerprint"], run(self.root, live=True, allow_agy=True)["fingerprint"])

    def test_disallow_invented_or_repeated_measurement(self):
        data = exploration.fixture("explorer", {"new": ""})
        data["anchors"] = ["unknown"]
        def respond(role, folder, packet, provider, retry):
            if role == "explorer":
                return data
            return exploration.fixture(role, packet)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=respond):
            with self.assertRaisesRegex(Stop, "Ungrounded"):
                run(self.root, live=True, allow_agy=True)
        self.cfg["exploration"]["leads"]["marginal"] = self.cfg["metrics"]["joint"]
        with self.assertRaisesRegex(Stop, "Repeated evidence"):
            exploration.screen(self.root, self.cfg, "fixture", {}, {})

    def test_unchanged_research_pivot_cannot_trigger_another_full_review(self):
        def respond(role, folder, packet, provider, retry):
            return exploration.fixture(role, packet)

        with patch("pwo.agents.ask", side_effect=respond):
            screened = exploration.screen(self.root, self.cfg, "live",
                                          dict.fromkeys(("explorer", "novelty", "impact", "triage", "probe",
                                                         "mechanism", "rival", "transfer", "synthesis",
                                                         "applications", "application-review", "questioner",
                                                         "investigator", "oral-opportunity"), "codex"),
                                          {"unchanged": True, "tasks": ["Study relocation"]}, rounds=5)
        self.assertEqual(screened["verdict"], "NEEDS_EVIDENCE")
        self.assertIn("open blockers", " ".join(screened["guards"]))

    def test_inventory_appendix_display_and_guard(self):
        ledger = formal.run(self.tex, self.out)
        self.assertEqual(ledger["pending"], ["t:one", "display-2", "c:two"])
        decision = dict(guards=[], verdict="ACCEPT_FOR_SUBMISSION", tasks=[])
        formal.guard(decision, ledger)
        self.assertEqual(decision["verdict"], "REVISE_MANUSCRIPT")
        self.assertTrue(decision["tasks"])
        write(self.tex, ARTICLE.replace("c:two", "t:one"))
        with self.assertRaisesRegex(Stop, "Duplicate"):
            formal.inventory(self.tex)

    def test_proof_and_source_match_are_separate(self):
        items = formal.inventory(self.tex)
        binding = dict(scope="partial", declarations=["Paper.foo"],
                       statement_sha256=items["t:one"]["sha256"])
        cfg = {"imports": ["Paper"], "bindings": {"t:one": binding}}

        def row(tree="tree", checked=True):
            axioms = {"Paper.foo": []} if checked else {}
            return formal.coverage(items, cfg, tree, axioms)["results"]["t:one"]

        self.assertEqual(row()["status"], "partial")
        binding.update(scope="exact", reason="Identical quantifiers", reviewer="operator")
        self.assertEqual(row()["status"], "needs-review")
        binding["reviewed_sha256"] = row()["review_sha256"]
        self.assertEqual(row()["status"], "verified")
        self.assertEqual(row(checked=False)["status"], "unchecked")
        self.assertEqual(row("changed")["status"], "needs-review")
        binding["statement_sha256"] = "old"
        self.assertEqual(row()["status"], "stale")
        binding.update(scope="notation", declarations=[], statement_sha256=items["t:one"]["sha256"])
        with self.assertRaisesRegex(Stop, "Named results"):
            row()

    def test_axioms_and_identifiers(self):
        names = ["A.a", "B.b"]
        self.assertEqual(formal.parse_axioms(names, "'A.a' depends on axioms: [propext,\n Quot.sound]\n"
                                             "'B.b' does not depend on any axioms")["B.b"], [])
        for bad in ["sorryAx", "Lean.ofReduceBool", "MyOracle", ""]:
            with self.assertRaises(Stop):
                formal.parse_axioms(["A.a"], f"'A.a' depends on axioms: [{bad}]" if bad else "")
        with self.assertRaises(Stop):
            formal.probe({"imports": ["Foo\n#eval IO.println 1"]})

    def test_isolated_proposals_sync_and_resume(self):
        lean = self.root / "lean"
        cfg = self.cfg["lean"]
        proposal = dict(kind="proof", source="theorem demo : True := True.intro",
                        declarations=["demo"], correspondence="Only an example", remaining="Unverified")
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", return_value=proposal) as ask:
            for index in (1, 2):
                ledger = formal.run(self.tex, self.out, cfg, self.root, live=True, limit=1, sync=True)
                self.assertEqual(ask.call_count, index)
                self.assertEqual(len(ledger["pending"]), 3)
                self.assertEqual(ask.call_args.args[0], "formalizer")
            self.assertEqual(read(lean / "pwo/coverage.json"), ledger)
            self.assertEqual(len(list(lean.glob("*.lean"))), 1)
            proposal.update(source="theorem demo : True := by sorry")
            with self.assertRaisesRegex(Stop, "unsafe"):
                formal.run(self.tex, self.out, cfg, self.root, live=True)
        self.assertIn("formalizer", agents.FOCUSED)

    def test_adopt_only_reviewed_new_module_and_no_execution(self):
        config = self.root / "project.json"
        proposal = self.out / "reviewed.json"
        write(proposal, dict(target="t:one", statement_sha256=formal.inventory(self.tex)["t:one"]["sha256"],
                             proposal=dict(kind="proof", declarations=["Paper.demo"],
                                           correspondence="Example", source="theorem demo : True := True.intro")))
        with patch("pwo.formal.verify", side_effect=AssertionError):
            target = formal.adopt(self.tex, config, proposal, "Paper.Demo")
            self.assertTrue(target.exists())
            self.assertEqual(read(config)["lean"]["bindings"]["t:one"]["scope"], "partial")
            with self.assertRaises(Stop):
                formal.adopt(self.tex, config, proposal, "Paper.Demo")
            write(self.tex, ARTICLE.replace("assertion", "revision"))
            with self.assertRaisesRegex(Stop, "no longer matches"):
                formal.adopt(self.tex, config, proposal, "Paper.New")

    def test_check_runs_build_and_probe_before_credit(self):
        cfg = self.cfg["lean"]
        cfg["bindings"] = {"t:one": dict(scope="partial", declarations=["Paper.demo"],
                                         statement_sha256=formal.inventory(self.tex)["t:one"]["sha256"])}
        with patch("pwo.formal.subprocess.run") as invoke:
            invoke.return_value.returncode = 0
            invoke.return_value.stdout = "'Paper.demo' depends on axioms: [propext]"
            self.assertIn("Paper.demo", formal.verify(self.root / "lean", cfg))
            self.assertEqual(invoke.call_args_list[0].args[0], ["lake", "build", "Paper"])
            self.assertEqual(invoke.call_args_list[1].args[0][:3], ["lake", "env", "lean"])
            invoke.return_value.returncode = 1
            invoke.return_value.stderr = "failure"
            with self.assertRaises(Stop):
                formal.verify(self.root / "lean", cfg)
