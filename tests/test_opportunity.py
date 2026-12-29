"""Ambition is a routing decision, including for a seemingly complete article."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, cycle, decision, demo, exploration, opportunity
from pwo.common import Stop, read, write


def proposal(**changes):
    # A constructed advantage coexists with two legitimate but indirect applications.
    return dict(demo.reply("oral-opportunity"), **changes)


def advance():
    return dict(verdict="ADVANCE", oral_case=True, guards=[], stop="DISPERSION", selected=None)


class Opportunity(unittest.TestCase):
    def test_cannot_invent_support_or_access(self):
        packet = dict(results={"joint": 1}, available={"extra": "Contrast"})
        for row in (proposal(anchors=["missing"]), proposal(anchors=[]), proposal(route="TABLE"),
                    proposal(route="LEAD", lead="joint"), proposal(lead="extra"), proposal(support="PROVEN")):
            with self.assertRaises(Stop):
                opportunity.validate(row, packet)
        opportunity.validate(proposal(route="LEAD", lead="extra"), packet)

    def test_two_applications_and_changed_prose_cannot_close_a_real_world_gap(self):
        previous = proposal(support="THEORY")
        packet = dict(available={}, fresh=["simulation"], round=3,
                      comparisons={"a": dict(outcome="joint", baseline="separate"),
                                   "b": dict(outcome="transfer", baseline="fixed")})
        result = advance()
        opportunity.guard(result, proposal(route="NONE", support="DIRECT", anchors=["simulation"]), packet, previous)
        self.assertEqual(result["verdict"], "EXPLORE")
        self.assertFalse(result["oral_case"])
        self.assertEqual(result["selected"]["test"], previous["test"])
        self.assertIsNone(result["stop"])
        self.assertEqual(result["opportunity"], previous)
        packet.update(fresh=["joint"], pilot=dict(route="SIMULATION", test=previous["test"], outcome="SUPPORTED"))
        result = advance()
        opportunity.guard(result, proposal(route="NONE", support="DIRECT"), packet, previous)
        self.assertEqual(result["verdict"], "EXPLORE")
        for support in ("DIRECT", "NEGATIVE"):
            result = advance()
            opportunity.guard(result, proposal(route="NONE", support=support, anchors=["joint","separate"]),
                              packet, previous)
            self.assertEqual(result["verdict"], "ADVANCE")

    def test_archive_is_a_data_request_after_two_targeted_attempts(self):
        result = advance()
        attempt = dict(target="oral", status="NEEDS_DATA")
        packet = dict(available={}, fresh=[], round=4, probes=[attempt], probe=attempt)
        opportunity.guard(result, proposal(route="NONE"), packet, proposal())
        self.assertEqual(result["verdict"], "NEEDS_EVIDENCE")
        self.assertEqual(result["selected"]["route"], "ARCHIVE")
        self.assertIsNone(result["stop"])

    def test_actionable_high_upside_test_beats_unanimous_acceptance(self):
        reviews = {k: dict(verdict="PASS", score=10, blockers=[]) for k in agents.PANEL}
        chair = dict(verdict=decision.ACCEPT, tasks=[], resolved={}, reason="Strong paper")
        def decide(prospect):
            return decision.decide(reviews, chair, {}, {}, "0003", "live", {}, verified=True, prospect=prospect)
        row = decide(proposal())
        self.assertEqual(row["verdict"], decision.PIVOT)
        self.assertEqual(row["open"]["0003-oral-1"], row["tasks"][0])
        for field in ("rival", "test", "source", "falsifier"):
            self.assertIn(proposal()[field], row["tasks"][0])
        self.assertEqual(decide(proposal(route="NONE"))["verdict"], decision.ACCEPT)
        chair.update(verdict=decision.PIVOT, tasks=["A", "B", "C"])
        row = decide(proposal())
        self.assertEqual(row["tasks"][1:], ["A", "B"])
        self.assertIn("C", row["open"].values())

    def test_normal_run_does_not_start_consolidation_on_an_open_opportunity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "test"
            cycle.initialize(root)
            cfg = read(root / "project.json")
            write(root / "project.json", dict(cfg, consolidation={}))
            def ask(role, folder, packet, provider, retry):
                if role == opportunity.ROLE:
                    self.assertEqual(provider, "astra")
                    self.assertNotIn("candidates", packet)
                    return proposal() if packet["round"] == 1 else proposal(route="NONE")
                return exploration.fixture(role, packet)
            with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask), \
                    patch("pwo.consolidation.study", side_effect=AssertionError):
                first = cycle.run(root, live=True, allow_agy=True, rounds=1)
                self.assertEqual(first["verdict"], "EXPLORE")
                self.assertIn(first["lead"], cfg["exploration"]["leads"])
                self.assertEqual(first["opportunity"], proposal())
                result = cycle.run(root, live=True, allow_agy=True, rounds=5)
                self.assertEqual(result["verdict"], "NEEDS_EVIDENCE")
                self.assertEqual(result["selected_id"], "oral")
                self.assertEqual(result["opportunity"], read(root/"exploration/oral-opportunity.json"))
                self.assertEqual(cycle.run(root, live=True, allow_agy=True, consolidate_only=True), result)
                self.assertIn(proposal()["test"], (root/"exploration/brief.md").read_text(encoding="utf8"))
                self.assertFalse((root/"cycles").exists())
                self.assertNotIn("opportunity", exploration.handoff(result, cfg["metrics"]))
