"""Check scientific stops independently of generated prose and any live account."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import ambition, exploration, team
from pwo.__main__ import main
from pwo.common import Stop, read, write
from pwo.cycle import initialize, run


def proposal(fit="DISPERSION", **changes):
    p = dict(fit=fit, show="A change in placement could reverse the ranking.",
             payoff="Choose the search strategy before running it.",
             test="Relocate the winner.", falsifier="No reversal.", anchors=["a", "b"],
             why="Extending to other objectives would require a separate question.",
             oral_case=True, lead="")
    return dict(p, **changes)


class StopRules(unittest.TestCase):
    def setUp(self):
        self.packet = dict(round=3, results={"a": 1, "b": 2}, available={}, backlog={}, fresh=["b"],
                           new="b", previous={}, tested=[dict(key="a", test="Swap the winner."),
                                                        dict(key="b", test="Hold discovery fixed.")])
        self.panel = {k: proposal() for k in ambition.LENSES}
        self.judge = dict(reason="A different objective needs its own study.",
                          rescue=proposal(), pick="", close={}, dismiss={}, data_barrier="")

    def decide(self, **kw):
        return ambition.decide(self.packet, self.panel, self.judge, **kw)

    def test_mathematical_pitch_survives_redirected_windows_output(self):
        display = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        self.addCleanup(display.close)
        result = dict(tag="exploration", mode="fixture", verdict="EXPLORE", stop=None,
                      synthesis=dict(thesis="A mathematical direction"),
                      selected=dict(test="Compare A⁵B⁵ with A⁵C⁵ at fixed Δ."))
        with patch("sys.stdout", display), patch("sys.argv", ["pwo", "explore", "example"]), \
                patch("pwo.__main__.run", return_value=result):
            self.assertEqual(main(), 0)
        display.flush()
        self.assertIn(result["selected"]["test"], display.buffer.getvalue().decode("utf-8"))

    def test_even_unanimous_enthusiasm_cannot_end_the_first_round(self):
        self.packet.update(round=1, tested=[], new="")
        result = self.decide()
        self.assertEqual(result["verdict"], "EXPLORE")
        self.assertIsNone(result["stop"])
        self.assertEqual(result["selected"], self.judge["rescue"])

    def test_only_coherent_stop_and_supported_oral_case_advance(self):
        self.assertEqual(self.decide()["verdict"], "ADVANCE")
        self.assertEqual(self.decide()["stop"], "DISPERSION")
        self.panel["impact"]["oral_case"] = False
        self.assertEqual(self.decide()["verdict"], "PAUSE")
        self.panel["impact"]["fit"] = "MODEL_LIMIT"
        self.assertEqual(self.decide()["verdict"], "EXPLORE")

    def test_ambitious_dissent_or_a_rescue_is_enough_to_keep_going(self):
        for lens in ("impact", "novelty", "rescue"):
            with self.subTest(lens=lens):
                reviews = self.judge if lens == "rescue" else self.panel
                reviews[lens] = proposal("PURSUE")
                result = self.decide()
                self.assertEqual(result["selected_id"], "r3-" + lens)
                self.assertEqual(result["verdict"], "EXPLORE")
                reviews[lens] = proposal()

    def test_no_silent_retirement_or_unexamined_measurement(self):
        self.packet["available"] = {"x": "another observation"}
        self.assertEqual(self.decide()["verdict"], "EXPLORE")
        self.judge["dismiss"] = {"x": "Different decision problem."}
        self.assertEqual(self.decide()["verdict"], "ADVANCE")
        self.packet["backlog"]["r1-impact"] = proposal("PURSUE")
        self.assertEqual(self.decide()["verdict"], "EXPLORE")
        self.judge["close"]["r1-impact"] = dict(why="Already sufficient.", anchors=["a"])
        with self.assertRaisesRegex(Stop, "fresh evidence"):
            self.decide()
        self.judge["close"]["r1-impact"] = dict(why="The relocation had no effect.", anchors=["b"])
        self.assertEqual(self.decide()["verdict"], "ADVANCE")
        self.assertEqual(self.decide(unchanged=True)["verdict"], "EXPLORE")

    def test_model_limit_requires_distinct_work_and_two_observations(self):
        for p in [*self.panel.values(), self.judge["rescue"]]:
            p.update(fit="MODEL_LIMIT", why="Both approaches left placement unidentified.")
        self.assertEqual(self.decide()["verdict"], "ADVANCE")
        self.packet["tested"][0]["test"] = "  HOLD discovery fixed. "
        self.assertEqual(self.decide()["verdict"], "EXPLORE")
        self.packet["tested"][0]["test"] = "An alternative."
        self.judge["rescue"]["anchors"] = ["a"]
        self.assertEqual(self.decide()["verdict"], "EXPLORE")
        self.packet.update(tested=[], probe=dict(status="BLOCKED"), probes=[dict(status="BLOCKED")])
        self.assertEqual(self.decide()["verdict"], "PAUSE")

    def test_newly_measured_intervention_counts_when_it_answers_the_pitch(self):
        self.packet.update(tested=[], previous=dict(selected_id="r2-novelty"),
                           backlog={"r2-novelty": proposal("PURSUE")}, new="")
        self.judge["close"] = {"r2-novelty": dict(why="No reversal.", anchors=["b"])}
        self.assertEqual(self.decide()["tested"], [dict(key="b", test="Relocate the winner.")])
        self.packet["previous"]["selected_id"] = "other"
        self.assertEqual(self.decide()["verdict"], "EXPLORE")

    def test_wait_is_reversible_and_never_licenses_consolidation(self):
        self.panel["novelty"] = proposal("PURSUE")
        self.packet.update(new="", fresh=[], probe=dict(status="NEEDS_DATA"))
        self.assertEqual(self.decide()["verdict"], "EXPLORE")
        self.packet.update(probes=[dict(status="NEEDS_DATA")])
        self.assertEqual(self.decide()["verdict"], "EXPLORE")
        self.judge["data_barrier"] = "Both ideas need matched traces."
        wait = self.decide()
        self.assertEqual(wait["verdict"], "NEEDS_EVIDENCE")
        self.assertIsNone(wait["stop"])
        self.assertTrue(wait["pending"])
        self.packet["available"] = {"c": "new study"}
        self.panel["impact"] = proposal("PURSUE", lead="c")
        self.assertEqual(self.decide()["lead"], "c")
        self.assertEqual(self.decide()["verdict"], "EXPLORE")

    def test_hypotheses_and_unbound_claims_cannot_reach_the_writer(self):
        screened = dict(brief=dict(question="Q", claim="claim", insight="I", update="probe",
                                   rival="rival", adverse="limit", anchors=["a", "b"]),
                        results={"a": 1, "b": 2}, panel={"impact": "pitch"}, selected="proposal")
        self.assertEqual(exploration.handoff(screened, {"a": {}}), dict(question="Q", results={"a": 1}))
        packet = exploration.handoff(screened, screened["results"])
        self.assertEqual(packet["claim"], "claim")
        self.assertFalse({"panel", "update", "selected"}.intersection(packet))


class Integration(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "project"
        initialize(self.root)
        self.cfg = read(self.root / "project.json")

    def test_checkpoint_route_and_fresh_evidence_after_wait(self):
        calls = []

        def respond(role, folder, packet, provider, retry):
            calls.append((role, provider, packet.get("lens"), packet.get("approach")))
            if role == "story-pitch":
                self.assertNotIn("candidates", packet)
            return exploration.fixture(role, packet)

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=respond):
            result = run(self.root, live=True, allow_agy=True, rounds=3)
            self.assertEqual(result["verdict"], "EXPLORE")
            self.assertIn(("story-pitch", "neon", "impact", None), calls)
            self.assertIn(("story-pitch", "astra", "novelty", None), calls)
            self.assertIn(("triage", "opus", None, None), calls)
            wait = run(self.root, live=True, allow_agy=True, rounds=2)
            self.assertEqual(wait["verdict"], "NEEDS_EVIDENCE")
            self.assertEqual([(p, a) for r, p, _, a in calls if r == "story-probe"],
                             [("astra-math", "construct"), ("astra-math", "attack")])
            target = exploration.next_test(self.root, self.cfg, "live")
            self.assertIn("PRIMARY", target.pop("applications")["selected"])
            self.assertEqual(target, wait["selected"])
            self.assertIsNone(exploration.next_test(self.root, self.cfg, "codex-only"))
            self.cfg["exploration"]["headline"].append("joint_lo")
            write(self.root / "project.json", self.cfg)
            resumed = run(self.root, live=True, allow_agy=True, rounds=1)
            self.assertEqual(resumed["rounds"], 6)
            self.assertEqual(resumed["verdict"], "EXPLORE")
            self.assertIn("joint_lo", resumed["results"])
            self.assertFalse((self.root / "cycles").exists())

    def test_selected_study_reaches_planners_and_implementer(self):
        self.cfg.update(experiment_commands=[["trusted", "job"]], experiment_descriptions=["Relocate"])
        target = proposal("PURSUE")
        with patch("pwo.team.consult", return_value={"plan": "measure"}) as plans, patch(
                "pwo.agents.ask", return_value=dict(implementation="", rationale="Decisive", run=[0])) as impl:
            cfg = team.plan_execution(self.root, self.cfg, target=target)
        self.assertEqual(plans.call_args.args[2]["selected_story_test"], target)
        self.assertEqual(impl.call_args.args[2]["selected_story_test"], target)
        self.assertEqual(cfg["experiment_commands"], [["trusted", "job"]])

    def test_final_challenger_can_reopen_a_unanimous_decision(self):
        challenges = []

        def respond(role, folder, packet, provider, retry):
            if role == "branch":
                return dict(exploration.fixture(role, packet), status="EXHAUSTED")
            if role in ("questioner", "investigator", "synthesis", "explorer", "applications", "application-review",
                        "oral-opportunity", "companion-scout"):
                return exploration.fixture(role, packet)
            idea = proposal(anchors=["joint"])
            if packet["round"] == 1:
                idea.update(fit="PURSUE", lead="marginal")
            if role == "story-pitch":
                if packet["lens"] == "challenge":
                    self.assertNotIn("candidates", packet)
                    challenges.append(provider)
                    if reopen:
                        idea.update(fit="PURSUE", test="Derive the crossover.")
                return idea
            return dict(reason="Assess the rival.", rescue=idea, data_barrier="",
                        pick="novelty" if packet["round"] == 1 else "",
                        close={k: dict(why="Different completion.", anchors=["marginal"])
                               for k in packet["backlog"]},
                        dismiss={"gp": "Cannot distinguish the rival."})

        self.cfg["application_studies"] = {
            "one": dict(setting="A", source="Fixture A", decision="Compare costs",
                        outcome="joint", baseline="leaf"),
            "two": dict(setting="B", source="Fixture B", decision="Compare completion",
                        outcome="completed_joint", baseline="completed_leaf")}
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=respond):
            for reopen, expected in [(False, "ADVANCE"), (True, "EXPLORE")]:
                self.cfg["exploration"]["question"] = f"Separate trial {reopen}"
                write(self.root / "project.json", self.cfg)
                result = run(self.root, live=True, allow_agy=True, explore_only=True, rounds=2)
                self.assertEqual(result["verdict"], expected)
                if reopen:
                    self.assertEqual(result["selected_id"], "r2-challenge")
                    self.assertIsNone(result["stop"])
            self.assertEqual(challenges, ["astra-math", "astra-math"])
            self.assertFalse((self.root / "cycles").exists())

    def test_failed_call_preserves_last_successful_round_without_a_stop(self):
        def respond(role, folder, packet, provider, retry):
            if packet["round"] > 1:
                raise Stop("quota exceeded")
            return exploration.fixture(role, packet)

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=respond):
            with self.assertRaisesRegex(Stop, "quota exceeded"):
                run(self.root, live=True, allow_agy=True)
        saved = read(self.root / "exploration/latest.json")
        self.assertEqual(saved["rounds"], 1)
        self.assertEqual(saved["verdict"], "EXPLORE")
        self.assertIsNone(saved["stop"])
        self.assertFalse((self.root / "cycles").exists())
