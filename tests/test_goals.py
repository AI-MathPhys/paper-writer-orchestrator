"""Goal contracts use scripted providers. Nothing here needs accounts or network."""
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli, goals, goal_studies, policies
from pwo.common import Stop, digest, git, read, write

TEXT = r"""\documentclass{article}
\begin{document}
\begin{abstract}
The detector keeps a record of past events.
\end{abstract}
\section{Results}
The response remains stable after the update.
\end{document}"""
PLAN = dict(action="EXPLORE", reason="could change the claim", headline="persistence",
            question="Does the limit commute?", criterion="equal limits", method="analysis")
READY = dict(PLAN, action="CONSOLIDATE")
PROOF = dict(argument="Evaluate both limits separately.", limitations="fixed size", conclusion="equal")
AUDIT = dict(status="SUPPORTED", finding="equal at fixed size", next="stop")
OK = dict(verdict="PASS", reason="ready", scope="fixed size", next="edit")
PASS = dict(verdict="PASS", reason="resolved", edits=[])
REV = dict(verdict="REVISE", reason="specificity", edits=["clarify the abstract"])
GAP = dict(verdict="EVIDENCE", reason="the limit may not commute", edits=["prove equality"])
EDIT = [dict(sections=["abstract"], reason="clarify"),
        dict(changes=[dict(before="keeps a record of", after="records")])]


class Goals(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.temp = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.answer = stack.enter_context(patch("pwo.agents.assigned_call"))
        stack.enter_context(patch("pwo.agents.auth"))
        stack.enter_context(patch("pwo.agents.GEMINI_PAUSED", True))
        self.structure = stack.enter_context(patch("pwo.nature.style.audit_imported", return_value={}))
        self.retro = stack.enter_context(patch("pwo.retrospective.gate", return_value={"sources": 1}))

    def project(self, track="nature-portfolio"):
        self.root = self.temp/track
        self.path = self.root/"inputs/doc.tex"
        write(self.path, TEXT)
        write(self.root/"project.json", dict(profile=track))
        write(self.root/"intake/sources.json", dict(artifacts=dict(
            src1=dict(kind="document", file="doc.tex", sha256=digest(self.path)))))
        git(self.root, "init")
        git(self.root, "add", ".")
        git(self.root, "commit", "-m", "fixture")

    def go(self, goal, replies, **opts):
        self.answer.reset_mock()
        self.answer.side_effect = replies
        return goals.run(self.root, self.path, goal=goal, **opts)["outcome"]

    def test_all_tracks_resume_after_study_and_rereview_changed_text(self):
        for track in policies.TRACKS:
            with self.subTest(track=track):
                self.project(track)
                self.assertEqual(self.go("auto", [PLAN, PROOF, AUDIT], rounds=1), "PLAN")
                self.assertEqual(self.go("auto", [READY, OK, REV, *EDIT, PASS]), "TEXT_REVIEWED")
                rows, _ = goals.history(self.root)
                self.assertEqual([r["stage"] for r in rows],
                                 ["EXPLORE", "CONSOLIDATE", "REVIEW", "REVISE", "REVIEW"])
                self.assertEqual(rows[-1]["text_hash"], rows[-2]["text_hash"])
                self.assertNotEqual(rows[-1]["text_hash"], rows[0]["text_hash"])
                self.assertIn("detector records past", self.answer.call_args.args[3])
                self.assertEqual(self.path.read_text(), TEXT)
                self.assertEqual(self.go("auto", []), "TEXT_REVIEWED")
                self.answer.assert_not_called()
        self.assertEqual(self.retro.call_count, 3)

    def test_goals_bound_research_and_writing(self):
        self.project()
        self.assertEqual(self.go("explore", [PLAN, PROOF, AUDIT, READY]), "READY_TO_CONSOLIDATE")
        self.retro.assert_not_called()
        self.assertEqual(self.go("consolidate", [PLAN, OK]), "CONSOLIDATED")
        self.assertEqual(self.go("finalize", [GAP]), "NEEDS_EVIDENCE")
        self.assertEqual(self.answer.call_count, 1)
        self.assertEqual(self.go("review-only", [REV]), "REVIEWED")
        self.assertEqual(self.answer.call_count, 1)

    def test_auto_returns_to_repair_but_consolidate_cannot_expand(self):
        self.project()
        self.assertEqual(self.go("auto", [READY, OK, GAP, dict(PLAN, action="REPAIR"), PROOF, AUDIT,
                                         READY, OK, PASS]), "TEXT_REVIEWED")
        self.assertEqual(self.go("consolidate", [dict(PLAN, action="REPAIR",question="Other limit?"),
                                                PROOF, AUDIT, READY, OK]), "CONSOLIDATED")

    def test_no_progress_or_tampering(self):
        self.project()
        self.assertEqual(self.go("auto", [PLAN, PROOF, AUDIT, PLAN]), "STALLED")
        self.assertEqual(self.go("finalize", [REV, EDIT[0], dict(changes=[])]), "STALLED")
        write(self.root/"research/goals/0001/candidate.tex", "tampered")
        with self.assertRaisesRegex(Stop, "Changed goal checkpoint"):
            self.go("auto", [])
        self.answer.assert_not_called()

    def test_scientific_handoff_preserves_results_and_requested_evidence(self):
        paper = {"results":"a"*20000+"critical finding"+"b"*20000,
                 "supplement/proof":"c"*5000+"assumption"+"d"*5000, "!front":"closed"}
        self.assertIn("critical finding", goals.briefing(paper)["results"])
        self.assertEqual(goals.briefing(paper, ["supplement/proof"])["supplement/proof"],
                         paper["supplement/proof"])
        with self.assertRaises(Stop):
            goals.briefing(paper, ["!front"])
        self.project()
        self.assertEqual(self.go("auto", [PLAN, PROOF, AUDIT, READY, OK, PASS]), "TEXT_REVIEWED")
        confirmation = next(c.args[3] for c in self.answer.call_args_list if c.args[1]=="confirmation-review")
        self.assertIn(PROOF["argument"], confirmation)

    def test_isolated_study_only_sends_schema_and_aggregates(self):
        self.project()
        path = self.temp/"data.json"
        write(path, {"cohort":{"description":"anonymous values", "rows":[{"x":3141592}, {"x":2}]}})
        code = "function run({n,data}) {return Array(n).fill({m:(data.cohort[0].x+data.cohort[1].x)/2})}"
        job = dict(method="numerical", design="paired mean", source=code, n=2, metrics=dict(m="average"))
        self.assertEqual(self.go("explore", [dict(PLAN, method="numerical"), job, AUDIT, READY],
                                 study_data=path), "READY_TO_CONSOLIDATE")
        sent = [c.args[3] for c in self.answer.call_args_list]
        self.assertTrue(all("3141592" not in text for text in sent))
        self.assertIn("1570797", sent[2])
        write(path, {"cohort":{"description":"anonymous", "rows":[{"x":"secret"}]}})
        with self.assertRaises(Stop):
            goal_studies.load(path)

    def test_protection_rejects_numbers(self):
        self.project()
        bad = dict(changes=[dict(before="keeps a record of", after="records 100")])
        self.assertEqual(self.go("finalize", [REV, EDIT[0], bad, bad]), "STALLED")
        self.assertEqual(self.path.read_text(), TEXT)

    def test_public_collection_reaches_numeric_worker_and_remains_local(self):
        source = dict(id="uci_42", url="https://archive.ics.uci.edu/static/public/42/example.zip",
                      terms="CC BY 4.0", citation="Study", description="Matched data")
        payload = b"site,loss\n1,444333\n2,1\n"
        def response(url):
            self.assertEqual(url, source["url"])
            result = BytesIO(payload)
            result.headers = {"Content-Length":str(len(payload))}
            result.status = 200
            return result
        plan = dict(PLAN, method="public", terms=["independent sites"], ids=[42])
        choice = dict(id="uci_42", reason="independent comparison", split="by site")
        code = "function run({n,data}){let t=data.public_sample;return Array(n).fill({m:(t[0].v1+t[1].v1)/2})}"
        job = dict(method="numerical", design="two sites", n=2, source=code, metrics=dict(m="mean"))
        with patch("pwo.datasets.CACHE", self.temp/"cache"), patch("pwo.datasets._open", side_effect=response) as get, \
                patch("pwo.public_index.search", return_value=[source]) as find:
            for track in policies.TRACKS:
                self.project(track)
                self.assertEqual(self.go("auto",[plan, choice, dict(index=0,reason="both sites"),
                                                job, AUDIT, READY, OK, PASS]), "TEXT_REVIEWED")
                record = goals.history(self.root)[0][0]
                self.assertEqual(record["audit"]["public_source"]["bytes"], len(payload))
                self.assertEqual(record["audit"]["public_rows"], 2)
                sent = [c.args[3] for c in self.answer.call_args_list]
                self.assertTrue(all("444333" not in p for p in sent))
                self.assertTrue(any("222167" in p for p in sent))
            self.assertEqual(find.call_count, 3)
            get.assert_called_once_with(source["url"])

    def test_public_data_privacy_and_authority(self):
        self.project()
        with patch("pwo.datasets._open") as get, patch("pwo.public_index.search") as find:
            self.assertEqual(self.go("finalize", [GAP]), "NEEDS_EVIDENCE")
            self.assertEqual(self.go("review-only", [GAP]), "REVIEWED")
            write(self.root/"project.json", dict(profile="nature-portfolio",public_query=False))
            plan = dict(PLAN, method="public", terms=["sites"], ids=[24], url="https://invalid.invalid")
            self.assertEqual(self.go("explore", [plan], rounds=1), "PLAN")
            self.assertEqual(goals.history(self.root)[0][-1]["audit"]["status"], "BLOCKED")
            find.assert_not_called()
            get.assert_not_called()

    def test_cli_existing_workspace_explicit_and_review_only(self):
        self.project()
        self.answer.side_effect = [REV, GAP]
        for argv in (["--goal","finalize","--review-only"], ["--goal","finalize"]):
            with patch.object(sys, "argv", ["pwo", "run", str(self.root), "--live", *argv]):
                self.assertEqual(cli.main(), 0)
        self.assertEqual(self.answer.call_count, 2)
        with patch.object(sys,"argv", ["pwo","run",str(self.root),"--live","--goal","auto","--review-only"]):
            self.assertEqual(cli.main(), 1)

    def test_structure_blocks_false_pass_and_plain_review_stays_native(self):
        self.project()
        self.structure.return_value = dict(needs_restructure=True, issues=["Missing methods"])
        self.assertEqual(self.go("finalize", [PASS]), "BLOCKED")
        with patch("pwo.nature.run", return_value=dict(verdict="REVIEWED", target="Nature", output="x")) as native:
            with patch.object(sys,"argv", ["pwo","run",str(self.root),"--live","--review-only"]):
                self.assertEqual(cli.main(), 0)
            self.assertTrue(native.call_args.kwargs["review_only"])

    def test_cli_intake_for_all_tracks(self):
        path = self.temp/"paper.tex"
        write(path, TEXT+"\n")
        self.answer.side_effect = [PASS]*3
        for track in policies.TRACKS:
            options = ["--venue","ATMP"] if track == "mathematical-physics" else []
            root = self.temp/track
            with patch.object(sys,"argv", ["pwo","intake",str(root),"--profile",track,
                                "--live","--goal","finalize","--source",str(path),*options]):
                self.assertEqual(cli.main(), 0)
                self.assertEqual(goals.history(root)[0][-1]["outcome"], "TEXT_REVIEWED")
