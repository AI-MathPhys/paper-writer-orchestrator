"""Exercise mixed routing, conservative decisions and saved CLI sessions offline."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from pwo import agents, decision, demo, nature, research, team
from pwo.common import Stop, read, write
from pwo.mathphys import engine, research as physics


class Logins(unittest.TestCase):
    def test_status_does_not_login_or_expose_identity(self):
        result = subprocess.CompletedProcess([], 0, b"private identity", b"")
        with patch("pwo.agents.executable", return_value="agy.exe"), \
                patch("pwo.agents.subprocess.run", return_value=result) as call:
            self.assertEqual(agents.auth("neon"), "account login detected")
            result.returncode = 1
            with self.assertRaisesRegex(Stop, "Run agy login") as error:
                agents.auth("agy")
            self.assertNotIn("private", str(error.exception))
            for invocation in call.call_args_list:
                self.assertEqual(invocation.args[0], ["agy.exe", "login", "--status"])
                self.assertEqual(invocation.kwargs["stdin"], subprocess.DEVNULL)

    def test_claude_requires_account_login(self):
        result = subprocess.CompletedProcess([], 0, b'{"loggedIn":true,"authMethod":"claude.ai"}', b"")
        with patch("pwo.agents.executable", return_value="claude"), \
                patch("pwo.agents.subprocess.run", return_value=result) as call:
            agents.auth("opus")
            self.assertEqual(call.call_args.args[0], ["claude", "auth", "status"])
            result.stdout = b'{"loggedIn":false}'
            with self.assertRaisesRegex(Stop, "Run claude auth login"):
                agents.auth("opus")

    def test_windows_process_with_stale_path(self):
        with tempfile.TemporaryDirectory() as tmp, patch("pwo.agents.shutil.which", return_value=None), \
                patch("pwo.agents.os") as windows:
            windows.name = "nt"
            windows.environ = {"LOCALAPPDATA": tmp}
            with self.assertRaisesRegex(Stop, "Missing CLI agy"):
                agents.executable("agy")
            path = Path(tmp) / "agy/bin/agy.exe"
            write(path, "fixture")
            self.assertEqual(agents.executable("agy"), str(path))

    def test_check_each_provider_once_and_require_permission(self):
        routes = team.schedule()
        self.assertEqual(routes["writer"], ["neon", "astra"])
        with patch("pwo.agents.auth") as auth:
            with self.assertRaisesRegex(Stop, "allow-agy"):
                agents.preflight(routes, False)
            auth.assert_not_called()
            agents.preflight(routes, True)
            self.assertCountEqual([c.args[0] for c in auth.call_args_list], ["codex", "claude", "agy"])
            with self.assertRaisesRegex(Stop, "outside"):
                agents.preflight(dict(routes, theory=routes["writer"]), True)


class Decisions(unittest.TestCase):
    def test_saved_recommendations_keep_the_panel_that_cast_the_votes(self):
        from pwo import cycle
        record = dict(verdict="REVISE", reason="Check assumptions.", cycle="0001",
                      mode="live", score=24, guards=[], tasks=[], open={}, editorial=[])
        for original, current in ((team.FULL_PANEL, team.DUAL_PANEL),
                                  (team.DUAL_PANEL, team.FULL_PANEL)):
            with patch.object(team, "TRIO", current):
                votes = dict(theory={k:"PASS" for k in original})
                report = cycle.report(dict(record, votes=votes))
                self.assertEqual("Neon" in report, "neon" in original)
                self.assertEqual(report.count("PASS"), len(original))
                votes["chair"] = dict.fromkeys(current, "ACCEPT")
                with self.assertRaises(Stop):
                    cycle.report(dict(record, votes=votes))
                if original == team.FULL_PANEL:
                    text = cycle.report(dict(record, votes=votes, selective_gemini=True))
                    self.assertIn("| chair | ACCEPT | — | ACCEPT |", text)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_theory_keeps_dissent_and_resumes_missing_votes(self):
        def reply(role, snap, context, model, retry):
            self.assertIsNone(context)
            proof = dict(status="invalid" if model == "neon" else "valid", test="Try a singular map.")
            return dict(demo.reply(role), proofs={"p": proof}, score=5 if model == "astra" else 9)

        def review():
            return team.consult("theory", self.root, None, self.root, proofs={"p": {}}, resume=True)

        with patch("pwo.agents.ask", side_effect=reply) as call:
            result = review()
            self.assertEqual(result["score"], 5)
            self.assertEqual(result["verdict"], "REJECT")
            self.assertEqual(result["proofs"]["p"]["status"], "invalid")
            self.assertTrue(result["blockers"])
            self.assertEqual(result, review())
            self.assertEqual(call.call_count, 3)
            path = self.root / "consultations/theory/neon.json"
            write(path, dict(read(path), blockers=[]))
            self.assertEqual(result, review())
            self.assertEqual(call.call_count, 4)
            self.assertEqual(call.call_args.args[3], "neon")

    def test_empirical_review_sends_same_pages_and_requires_all_checks(self):
        pages = [self.root / "page-1.png"]
        def reply(role, snap, context, model, retry, images):
            self.assertIsNone(context)
            self.assertEqual(images, pages)
            visual = dict(pdf_checked=model != "opus", findings=[model], pages_inspected=[1])
            return dict(demo.reply(role), verdict="PASS", blockers=[], visual=visual)
        with patch("pwo.agents.ask", side_effect=reply):
            result = team.consult("empirical", self.root, None, self.root, images=pages)
        self.assertEqual(result["verdict"], "REJECT")
        self.assertFalse(result["pdf_checked"])
        self.assertEqual(set(result["pages"]), set(team.TRIO))

    def test_decision_requires_three_votes_and_agreement_on_evidence(self):
        path = "evidence/raw/contrast.csv"
        previous = {"open": {"old": "Check the contrast."}}
        votes = {m: dict(verdict=decision.ACCEPT, tasks=[], reason=m,
                         resolved={"old": dict(path=path, why="Matched comparison.")},
                         coherence=dict(takeaway="Clear.", edits=[])) for m in team.TRIO}
        def chair():
            return team.consult("chair", self.root, dict(previous=previous), self.root)
        with patch("pwo.agents.ask", side_effect=lambda role, snap, task, m, retry: votes[m]):
            unanimous = chair()
            self.assertEqual(unanimous["verdict"], decision.ACCEPT)
            self.assertIn("old", unanimous["resolved"])
            votes["astra"]["resolved"]["old"]["path"] = "evidence/raw/other.csv"
            self.assertFalse(chair()["resolved"])
            votes["neon"].update(verdict=decision.PIVOT, tasks=["A", "B", "C"])
            votes["opus"].update(verdict=decision.PIVOT, tasks=["D"])
            decision_row = chair()
            self.assertEqual(decision_row["verdict"], decision.PIVOT)
            self.assertEqual(decision_row["tasks"], ["A", "D", "B"])
            votes["neon"]["tasks"] = []
            with self.assertRaisesRegex(Stop, "pivot needs a task"):
                chair()

    def test_research_votes_preserve_breadth_objection(self):
        def ask(lens, model, receipt):
            return dict(finding=lens, limitation="Scope", next_test=receipt, anchors=["a"],
                        oral_case=True, recommendation="EXPLORE" if model=="astra" else "CONSOLIDATE",
                        breadth_limit="" if model=="neon" else "No other domain.")
        panel = research.scientific_panel(False, ask)
        for lens, row in panel.items():
            self.assertEqual(set(row["votes"]), set(team.TRIO))
            self.assertEqual(row["recommendation"], "EXPLORE")
            self.assertNotIn("breadth_limit", row)
            self.assertIn(lens + "-opus", row["next_test"])

    def test_repair_blocks_confirmation_even_when_others_support(self):
        def reply(role, snap, context, model, retry):
            if model == "neon":
                return dict(verdict="REPAIR", reason="Leakage", tasks=["Split by study."])
            return dict(verdict="SUPPORT", reason="Matched", tasks=[])
        with patch("pwo.agents.ask", side_effect=reply):
            result = team.consult("confirmation-review", self.root, {}, self.root)
        self.assertEqual(result["verdict"], "REPAIR")
        self.assertEqual(result["tasks"], ["Split by study."])

    def test_journal_coauthors_and_reduced_mode(self):
        for lead in team.WRITERS:
            session = Mock(mode="mixed")
            session.ask.side_effect = [{"paragraphs": ["First"]}, {"paragraphs": ["Second"]}]
            answer = engine.coauthor(session, "write", {"kind": "abstract"}, lead=lead)
            self.assertEqual(answer["paragraphs"], ["Second"])
            first, second = session.ask.call_args_list
            self.assertEqual(first.kwargs["model"], lead)
            self.assertNotEqual(lead, second.kwargs["model"])
            self.assertEqual(second.args[1]["draft_to_revise"]["paragraphs"], ["First"])
        session = Mock(mode="codex-only")
        engine.coauthor(session, "abstract", {})
        session.ask.assert_called_once()

    def test_scientific_votes_cover_journal_evidence_and_final_article(self):
        def reply(role, task, model):
            verdict = "RESEARCH" if model == "neon" else "PASS"
            return dict(verdict=verdict, why=model, findings=model, claims={"c": model},
                        tasks=[] if verdict == "PASS" else ["Check rival."])
        session = Mock(mode="mixed")
        session.ask.side_effect = reply
        for article in (None, {"title": "Paper"}):
            result = nature.audit(session, {}, self.root, article)
            self.assertEqual(set(result["votes"]), set(team.TRIO))
            self.assertEqual(result["verdict"], "RESEARCH")
            reports = physics.audit(session, {}, {"c": {}}, self.root, article)
            self.assertEqual(set(reports["rigor"]["votes"]), {"astra-math", "neon", "opus"})
            for report in reports.values():
                self.assertEqual(report["tasks"], ["Check rival."])
                self.assertIn("opus", report["claims"]["c"])
