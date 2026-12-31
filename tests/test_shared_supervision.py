"""Cross-track decisions, including compatibility with pre-supervision records."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli
from pwo import agents, decision, demo, formal, mathphys, nature, strategic_policy, supervision as s, team
from pwo.common import read
from pwo.mathphys import agenda
from pwo.nature import example
from test_strategy import bet, packet, vote, votes


class Decisions(unittest.TestCase):
    def test_common_filter(self):
        def classify(**attrs):
            return s.investment("test", "consequence", "falsifier", **attrs)
        self.assertEqual(classify()["disposition"], "DEFER")
        self.assertEqual(classify(separate=True, headline=True)["disposition"], "ARCHIVE")
        self.assertEqual(classify(blocker=True, separate=True, remaining=0)["disposition"], "REPAIR")
        self.assertEqual(classify(blocker=True, repeated=True)["disposition"], "CHANGE_TEST")
        self.assertEqual(classify(headline=True, feasible=False)["disposition"], "NEEDS_EVIDENCE")
        self.assertTrue(s.actionable(classify(discovery=True)))
        self.assertFalse(s.actionable(classify(headline=True, remaining=0)))
        self.assertFalse(s.no_progress([dict(progress=False), dict(status="TIMEOUT")], 2))
        self.assertEqual(s.lines(None), [])

    def test_passing_submission_is_not_an_impact_vote(self):
        reviews = {role: dict(score=6, blockers=[], verdict="PASS") for role in agents.PANEL}
        chair = dict(verdict=decision.ACCEPT, reason="Supported.", tasks=[], resolved={})
        result = decision.decide(reviews, chair, {}, {}, "0001", "live", {}, verified=True)
        row = result["supervision"]
        self.assertEqual((row["validity"], row["readiness"], row["ambition"]),
                         ("PANEL_PASS", decision.ACCEPT, "UNASSESSED"))
        formal.guard(result, dict(pending=["theorem"]))
        self.assertEqual((row["validity"], row["readiness"], row["action"]),
                         ("OPEN_ISSUES", "REVISIONS_REQUIRED", decision.REVISE))
        self.assertEqual(row["next_round"]["kind"], "CORE_REPAIR")
        self.assertIn("Scientific ambition", "\n".join(s.lines(row)))

    def test_advisory_mode_cannot_certify_a_paper(self):
        for track in (s.ML, s.MATH, s.NATURE):
            for mode in ("fixture", "example", "codex-only"):
                result = s.assessment(track, decision.ACCEPT, mode=mode, reviewed=True, tier="ORAL")
                self.assertNotEqual(result["readiness"], decision.ACCEPT)
                self.assertNotEqual(result["validity"], "PANEL_PASS")
                self.assertNotEqual(result["ambition"], "TARGET_SUPPORTED")
        fit = s.assessment(s.MATH, "READY_FOR_AUTHOR_REVIEW", mode="mixed", reviewed=True,
                           target="ATMP", recommended="Quantum")
        self.assertEqual(fit["ambition"], "ALTERNATIVE_VENUE")
        self.assertEqual(fit["target"], "ATMP")

    def test_independent_chair_ratings_are_manifest_specific(self):
        model_names = ("astra", "opus")
        chair = dict(verdict=decision.ACCEPT, reason="Supported.", tasks=[], resolved={},
                     coherence=dict(takeaway="One story", edits=[]))
        first = dict(chair, tier="ORAL")
        # Legacy rows cannot inherit a vote from the other chair.
        self.assertNotIn("tier", team._chair([first, chair], model_names))
        current = team._chair([first,dict(chair,tier="STRONG_ACCEPTANCE")], model_names)
        reviews = {role: dict(score=9, blockers=[], verdict="PASS") for role in agents.PANEL}
        result = decision.decide(reviews, current, {}, {}, "0001", "live", {}, verified=True)
        row = result["supervision"]
        self.assertEqual(row["tier_votes"]["astra"], "ORAL")
        self.assertEqual(row["ambition"], "BELOW_TARGET")
        self.assertEqual(row["validity"], "PANEL_PASS")
        reviews["theory"].update(verdict="REJECT", blockers=["Restore the missing hypothesis."])
        result = decision.decide(reviews, current, {}, {}, "0001", "live", {}, verified=True,
                                 prospect=demo.reply("oral-opportunity"))
        self.assertEqual(result["tasks"][0], "Restore the missing hypothesis.")
        self.assertIn("0001-oral-1", result["open"])

    def test_repair_precedes_headline_and_saturation(self):
        hearing = packet({"a": bet(), "b": bet("scope", "theory", value=3)})
        hearing["previous_diminishing"] = True
        panel = votes(vote(fund=["a","b"]))
        result = strategic_policy.decide(hearing, panel)
        self.assertEqual(result["funded"], ["b"])
        self.assertEqual(result["investments"]["a"]["disposition"], "DEFER")
        self.assertEqual(result["supervision"]["validity"], "OPEN_ISSUES")
        self.assertEqual(result["supervision"]["next_round"]["kind"], "CORE_REPAIR")
        self.assertFalse(result["close_exploration"])
        hearing["challenge"] = dict(started=True, spent=strategic_policy.LIMIT)
        result = strategic_policy.decide(hearing, panel)
        self.assertEqual(result["action"], "WAIT")
        self.assertFalse(result["funded"])
        self.assertEqual(result["supervision"]["next_round"]["disposition"], "HOLD")

    def test_optional_work_requires_a_material_gain(self):
        request = packet({"a": bet("low",value=2), "b": bet("side",scope="SPINOFF")})
        result = strategic_policy.decide(request, votes(vote("ACCEPTANCE", fund=["a","b"])))
        self.assertFalse(result["funded"])
        self.assertEqual(result["investments"]["b"]["disposition"], "ARCHIVE")
        self.assertEqual(result["supervision"]["ambition"], "BELOW_TARGET")
        self.assertEqual(result["supervision"]["validity"], "UNASSESSED")

    def test_journal_one_shot_challenge(self):
        old = dict(active=None, completed=None, follow_ups=[])
        proposal = dict(change="title", feasible=True, untested=True, coherent=True, question="Reach",
                        after="Uniform bound.", test="Vary the dimension.", criterion="Uniform constant.",
                        falsifier="Growth.")
        critique = dict(reason="Done.", blockers=[])
        first, action, _ = agenda.decide(old, dict(ready=True), critique, proposal, "1")
        self.assertEqual((action, first["investment"]["kind"]), ("focus", "HEADLINE"))
        critique.update(result="met", assessment="Proved.", support=["core"])
        final, action, _ = agenda.decide(first, dict(ready=True), critique, proposal, "2")
        self.assertEqual((action, final["investment"]["disposition"]), ("consolidate", "DEFER"))
        self.assertEqual(len(final["follow_ups"]), 1)

    def test_journal_writing_edits_do_not_fund_research(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/"journal"
            with patch("sys.argv", ["pwo", "init", str(root), "--profile", "mathematical-physics",
                                    "--venue", "CMP", "--example"]):
                cli.main()
            edits = dict(verdict="REVISE", tasks=["Introduce the notation."])
            with patch("pwo.mathphys.research.audit", return_value={"rigor":edits}) as review:
                result = mathphys.run(root, "consolidate", rounds=3)
            self.assertEqual(result["verdict"], "REVISE")
            self.assertEqual(result["supervision"]["readiness"], "REVISIONS_REQUIRED")
            review.assert_called_once()


class NaturePilot(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder)/"study"
        self.purpose = "HEADLINE"
        with patch("sys.argv", ["pwo", "init", str(self.root), "--profile", "nature", "--example"]):
            cli.main()

        def scripted(session, role, task):
            if role == "selection":
                return dict(example.answer(role, task), ready=False)
            if role == "direction":
                return dict.fromkeys(("insight","work","test","falsifier","impact"),"test")
            if role == "reconcile":
                return dict(story="story", priority="Test the mechanism.", protocol="Vary parity.",
                            deferred="Scale", needs_data="none", computable=True, purpose=self.purpose,
                            stop_when="Falsify the crossing.", gain="Explain the crossing.")
            if role == "experiment":
                return {}
            return example.answer(role, task)

        self.enterContext(patch.object(nature.Session, "scripted", scripted))
        self.run_pilot = self.enterContext(patch("pwo.mathphys.research.numerical", return_value={"x":1}))

    def test_repeated_diagnostic_cannot_renew_itself(self):
        first = nature.run(self.root, autonomous=True, rounds=1)
        self.assertEqual(first["verdict"], "EXPLORE")
        self.assertEqual(first["supervision"]["next_round"]["disposition"], "REVIEW_DIAGNOSTIC")
        result = nature.run(self.root, autonomous=True, rounds=3)
        self.assertEqual(result["verdict"], "PAUSED")
        self.assertEqual(result["target"], first["target"])
        self.assertEqual(result["supervision"]["next_round"]["disposition"], "CHANGE_TEST")
        self.assertEqual(read(self.root/"state.json")["last"]["supervision"], result["supervision"])
        self.run_pilot.assert_called_once()
        cli.verify(self.root, None)

    def test_independent_direction_cannot_fund_itself(self):
        self.purpose = "INDEPENDENT"
        result = nature.run(self.root, autonomous=True, rounds=3)
        self.assertEqual(result["verdict"], "PAUSED")
        self.assertEqual(result["supervision"]["next_round"]["disposition"], "ARCHIVE")
        self.run_pilot.assert_not_called()

    def test_nature_prose_goes_to_writer_and_then_final_audit(self):
        def scripted(session, role, task):
            return example.answer(role,task)

        edits = dict(verdict="REVISE", tasks=["Clarify the opening."])
        final = dict(verdict="PASS", tasks=[])
        with patch.object(nature.Session,"scripted",scripted), \
                patch.object(nature,"audit",side_effect=[edits,final]) as audit, \
                patch("pwo.nature.writing.build",return_value=({"title":"test"},[])) as writer, \
                patch("pwo.manuscript_review.gate",return_value=[]):
            result = nature.run(self.root, autonomous=True, rounds=2)
        self.assertEqual(result["verdict"], "EXAMPLE")
        self.assertIn("Clarify the opening.", writer.call_args.args[1]["objections"])
        self.assertEqual(audit.call_count, 2)
        self.run_pilot.assert_not_called()
