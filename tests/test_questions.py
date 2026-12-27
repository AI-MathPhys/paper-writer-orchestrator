"""Creative breadth, bounded investigation and evidence-based changes of focus."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import branches, exploration, questions
from pwo.common import Stop, read, write
from pwo.cycle import initialize, run


class Questions(unittest.TestCase):
    def setUp(self):
        self.task = dict(questions.context([], "Why this gap?"), round=1, fresh=["joint"],
                         results=dict.fromkeys(("joint", "leaf", "completed_joint", "completed_leaf")))
        self.ideas = questions.fixture("questioner", self.task)
        self.review = questions.fixture("investigator", self.task)

    def test_distinct_questions_grounded_in_real_observations(self):
        questions.validate_ideas(self.ideas, self.task)
        with self.assertRaisesRegex(Stop, "new research"):
            questions.validate_ideas(self.ideas, dict(self.task, recent=[q["question"] for q in self.ideas.values()]))
        with self.assertRaisesRegex(Stop, "Repeated"):
            questions.validate_ideas(dict(self.ideas, wildcard=self.ideas["deepen"]), self.task)
        self.ideas["wildcard"]["anchors"] = ["future"]
        with self.assertRaisesRegex(Stop, "evidence"):
            questions.validate_ideas(self.ideas, self.task)

    def test_total_order_and_substantive_comparison(self):
        questions.validate_review(self.review, self.task)
        for change in [dict(action="PIVOT"), dict(evidence=["leaf"]), dict(order=["deepen"] * 3),
                       dict(analysis={}), dict(comparison="")]:
            with self.assertRaises(Stop):
                questions.validate_review(dict(self.review, **change), self.task)
        self.review["analysis"]["deepen"]["work"] = self.review["analysis"]["reframe"]["work"]
        with self.assertRaisesRegex(Stop, "separately"):
            questions.validate_review(self.review, self.task)

    def test_wildcard_can_win_but_three_contenders_do_not_fan_out(self):
        self.review["analysis"]["wildcard"]["fit"] = "COMPETE"
        self.review["order"].reverse()
        batch = questions.choose(self.task, self.ideas, self.review)
        self.assertEqual(batch["focus"]["working"]["id"], "r1-wildcard")
        self.assertEqual(batch["focus"]["challenger"]["id"], "r1-reframe")
        report = questions.report([dict(round=1, questions=batch)])
        self.assertIn("r1-deepen · DEFERRED", report)
        self.assertIn(self.review["analysis"]["deepen"]["work"], report)

    def test_no_unexamined_or_evidenceless_pivot(self):
        task = dict(self.task, working=dict(question="Current?", id="old"), round=4, fresh=[])
        review = dict(self.review, action="PIVOT")
        with self.assertRaisesRegex(Stop, "assigned"):
            questions.validate_review(review, task)
        task["challenger"] = dict(id="r3-wildcard", question="Alternative?")
        questions.validate_review(review, task)
        focus = questions.choose(task, self.ideas, review)["focus"]
        self.assertEqual(focus["working"], task["working"])
        self.assertEqual(focus["challenger"], task["challenger"])
        self.assertTrue(focus["guard"])
        self.assertEqual(focus["action"], "RETEST")
        review["evidence"] = ["joint"]
        with self.assertRaisesRegex(Stop, "changed"):
            questions.validate_review(review, task)
        task["fresh"] = ["joint"]
        questions.validate_review(review, task)
        focus = questions.choose(task, self.ideas, review)["focus"]
        self.assertEqual(focus["working"], task["challenger"])
        self.assertEqual(focus["challenger"]["id"], "r4-deepen")

    def test_preexisting_thesis_is_preserved(self):
        old = dict(synthesis=dict(question="Why this policy?", thesis="Discovery matters."))
        context = questions.context([old], "Original question")
        self.assertEqual(context["question"], "Why this policy?")
        self.assertIsNone(context["challenger"])

    def test_synthesis_cannot_silently_change_the_working_question(self):
        reports = dict.fromkeys(branches.NAMES)
        story = branches.fixture("synthesis", dict(branches=reports))
        with self.assertRaisesRegex(Stop, "working question"):
            branches.validate_story(story, reports, self.task["results"], "Unrelated?")

    def test_analytical_reframing_needs_independent_check_and_changes_no_measurement(self):
        reports = {"mechanism": {}, "rival": dict(tested_id="r1-wildcard", work="No common element.")}
        task = dict(self.task, fresh=[], working=dict(question="Original?", id="original"),
                    challenger=dict(id="r1-wildcard", question="Alternative?"), branches=reports)
        request = dict(self.review, action="REFRAME", evidence=[])
        questions.validate_review(request, task)
        focus = questions.choose(task, self.ideas, request)["focus"]
        self.assertEqual(focus["working"], task["working"])
        story = branches.fixture("synthesis", dict(branches=reports, question="Original?"))

        def validate():
            branches.validate_story(story, reports, task["results"], "Original?", "Alternative?")

        with self.assertRaises(Stop):
            validate()
        story["counterexample"] = dict(verdict="CONFIRM", work=reports["rival"]["work"])
        with self.assertRaisesRegex(Stop, "independently"):
            validate()
        story["counterexample"] = dict(verdict="REJECT", work="The premise requires nested sets.")
        validate()
        rejected = questions.reconcile(focus, story)
        self.assertEqual(rejected["action"], "RETEST")
        self.assertEqual(rejected["working"], task["working"])
        self.assertEqual(rejected["challenger"], task["challenger"])
        story["counterexample"] = dict(verdict="CONFIRM", work="AB intersect AC gives A, absent from BC.")
        with self.assertRaisesRegex(Stop, "working question"):
            validate()
        story["question"] = "Alternative?"
        validate()
        revised = questions.reconcile(focus, story)
        self.assertEqual(revised["working"], task["challenger"])
        self.assertIsNone(revised["challenger"])
        self.assertFalse(revised["evidence"])

    def test_new_challenge_gets_an_attempt_before_waiting_for_measurements(self):
        reports = {name:dict(status="NEEDS_DATA") for name in branches.NAMES}
        story = branches.fixture("synthesis", dict(branches=reports))
        for action, expected in [("HOLD", "EXPLORE"), ("RETEST", "NEEDS_EVIDENCE")]:
            focus = dict(action=action, challenger={"id": "r3-reframe"})
            packet = dict(round=3, branches=reports, synthesis=story, focus=focus)
            decision = dict(verdict="NEEDS_EVIDENCE", stop=None, guards=[], selected=None)
            branches.guard(packet, decision)
            self.assertEqual(decision["verdict"], expected)

    def test_no_consolidation_with_untested_alternative_or_new_focus(self):
        reports = {name:dict(status="EXHAUSTED") for name in branches.NAMES}
        story = branches.fixture("synthesis", dict(branches=reports))
        for focus in [dict(action="PIVOT"), dict(action="REFRAME"),
                      dict(action="HOLD", challenger={"id": "r3-reframe"})]:
            packet = dict(round=3, branches=reports, synthesis=story, focus=focus)
            decision = dict(verdict="ADVANCE", stop="DISPERSION", guards=[], selected=None)
            branches.guard(packet, decision)
            self.assertEqual(decision["verdict"], "EXPLORE")
            self.assertIsNone(decision["stop"])


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "paper"
        initialize(self.root)

    def test_challenger_gets_one_independent_investigation_and_can_win(self):
        calls, assignments, active = [], [], {}

        def ask(role, folder, task, provider, retry):
            if role == "questioner":
                self.assertNotIn("branches", task)
                self.assertNotIn("proposals", task)
                calls.append((role, provider))
            if role == "investigator":
                self.assertEqual(set(task["proposals"]), set(questions.ANGLES))
                self.assertIn("rival", task["branches"])
                calls.append((role, provider))
            if role == "branch":
                if "assignment" in task:
                    assignments.append((task["round"], task["branch"], task["assignment"]["id"]))
                active[task["round"]] = task["question"]
            if role in ("synthesis", "applications", "explorer", "triage") and task["round"] == 2:
                self.assertEqual(task["question"], first["questions"]["focus"]["challenger"]["question"])
            return exploration.fixture(role, task)

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            first = run(self.root, live=True, allow_agy=True, rounds=1)
            second = run(self.root, live=True, allow_agy=True, rounds=1)
            third = run(self.root, live=True, allow_agy=True, rounds=1)
        self.assertEqual(calls, [("questioner", "astra"), ("investigator", "fable")] * 3)
        self.assertEqual(assignments, [(2, "rival", "r1-reframe")])
        self.assertEqual(active[2], first["synthesis"]["question"])
        self.assertEqual(active[3], second["synthesis"]["question"])
        self.assertNotEqual(active[2], active[3])
        self.assertEqual(second["questions"]["focus"]["action"], "PIVOT")
        self.assertEqual(third["questions"]["focus"]["action"], "HOLD")
        self.assertEqual(second["branches"]["rival"]["tested_id"], "r1-reframe")
        report = (self.root / "exploration/questions.md").read_text(encoding="utf8")
        self.assertIn("marginal = 2", report)
        self.assertIn("r1-wildcard · PARK", report)
        handoff = exploration.handoff(second, second["results"])
        self.assertEqual(handoff["question"], active[3])
        self.assertNotIn("questions", handoff)
        self.assertNotIn("edge-disjoint", str(handoff))

    def test_wrong_rival_id_blocks_round_and_successful_creative_call_is_cached(self):
        creative = []

        def ask(role, folder, task, provider, retry):
            if role == "questioner":
                creative.append(task["round"])
            if role == "investigator" and fail:
                raise Stop("offline")
            row = exploration.fixture(role, task)
            if role == "branch" and "assignment" in task:
                row["tested_id"] = "different"
            return row

        cfg = read(self.root / "project.json")
        cfg["exploration"]["branches"] = 2
        write(self.root / "project.json", cfg)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            fail = True
            with self.assertRaisesRegex(Stop, "offline"):
                run(self.root, live=True, codex_only=True, rounds=1)
            fail = False
            run(self.root, live=True, codex_only=True, rounds=1)
            with self.assertRaisesRegex(Stop, "assigned alternative"):
                run(self.root, live=True, codex_only=True, rounds=1)
        self.assertEqual(creative, [1, 2])
        self.assertEqual(read(self.root / "exploration/latest.json")["rounds"], 1)

    def test_seed_without_a_competitor_turns_the_brief_into_a_question_once(self):
        def ask(role, folder, task, provider, retry):
            row = exploration.fixture(role, task)
            if role == "investigator":
                for item in row["analysis"].values():
                    item["fit"] = "PARK"
            if role == "synthesis":
                if task["round"] == 1:
                    self.assertTrue(task["infer_question"])
                    row["question"] = "What determines the cost of a decision?"
                else:
                    self.assertNotIn("infer_question", task)
                    self.assertEqual(task["question"], "What determines the cost of a decision?")
            return row

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            result = run(self.root, live=True, codex_only=True, rounds=2)
        self.assertIsNone(result["questions"]["focus"]["challenger"])
        self.assertEqual(result["synthesis"]["question"], "What determines the cost of a decision?")

    def test_confirmed_reframing_reaches_synthesis_and_review_without_new_measurements(self):
        cfg = read(self.root / "project.json")
        cfg["exploration"]["leads"] = {}
        write(self.root / "project.json", cfg)

        def ask(role, folder, task, provider, retry):
            row = exploration.fixture(role, task)
            if task["round"] == 2:
                if role == "investigator":
                    self.assertFalse(task["fresh"])
                    row.update(action="REFRAME", comparison="Equal discovery cannot guarantee completion.")
                if role == "synthesis":
                    self.assertEqual(task["focus"]["action"], "REFRAME")
                    row.update(question=task["focus"]["challenger"]["question"],
                               counterexample=dict(verdict="CONFIRM", work="A policy can find a winning "
                                                   "leaf immediately yet never exclude its rivals."))
                if role in ("applications", "triage"):
                    self.assertEqual(task["question"], "Which search policies can reliably certify a first move?")
            return row

        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            result = run(self.root, live=True, codex_only=True, rounds=2)
        self.assertEqual(result["questions"]["focus"]["working"]["id"], "r1-reframe")
        self.assertEqual(result["verdict"], "EXPLORE")
        self.assertNotIn("counterexample", exploration.handoff(result, result["results"]))
