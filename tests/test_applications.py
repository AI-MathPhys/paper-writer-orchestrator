from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pwo import applications, exploration
from pwo.common import Stop, read, write
from pwo.cycle import initialize, run


class Applications(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name) / "paper"
        initialize(self.root)
        self.cfg = read(self.root / "project.json")
        self.registry = {
            "first": dict(setting="A", source="Fixture", decision="Cost",
                          outcome="joint", baseline="leaf"),
            "second": dict(setting="B", source="Fixture", decision="Completion",
                           outcome="completed_joint", baseline="completed_leaf")}
        self.base = {"previous": None, "results": {"joint": 1, "leaf": 2}, "catalog": {}}

    def test_new_domains_and_no_unchecked_sources(self):
        examples = applications.fixture("applications", self.base)
        applications.validate_ideas(examples, self.base)
        for field, val in [("setting", examples["current"]["setting"]),
                           ("anchors", ["imaginary"]),
                           ("data", dict(kind="PUBLIC", source="Demo", use="Study", id="new"))]:
            changed = deepcopy(examples)
            changed["immediate"][field] = val
            with self.assertRaises(Stop):
                applications.validate_ideas(changed, self.base)
        with self.assertRaisesRegex(Stop, "new application"):
            applications.validate_ideas(examples, dict(self.base, previous=dict(ideas=examples)))

    def test_require_full_review_and_one_primary_at_most(self):
        review = applications.fixture("application-review", {"studies": self.registry})
        applications.validate_review(review, self.registry)
        with self.assertRaisesRegex(Stop, "registered"):
            applications.validate_review(review, {})
        review["choices"]["unexpected"]["role"] = "PRIMARY"
        with self.assertRaisesRegex(Stop, "one primary"):
            applications.validate_review(review, self.registry)

    def test_no_theory_only_advance_and_no_speculative_writing(self):
        app = run(self.root, rounds=1)["applications"]
        decision = dict(verdict="ADVANCE", guards=[], stop="DISPERSION")
        applications.guard(app, decision)
        self.assertIsNone(decision["stop"])
        self.assertEqual(decision["verdict"], "NEEDS_EVIDENCE")
        self.assertEqual(decision["selected"]["test"], app["selected"]["PRIMARY"]["replay"])
        app["selected"] = {}
        decision.update(verdict="ADVANCE")
        applications.guard(app, decision)
        self.assertEqual(decision["verdict"], "EXPLORE")
        app["accepted"] = self.registry
        screened = dict(brief=dict(question="Q", anchors=["unbound"]), results=self.base["results"],
                        applications=app)
        output = exploration.handoff(screened, self.cfg["metrics"])
        self.assertEqual(set(output["application_studies"]), {"first"})
        self.assertNotIn("ideas", str(output))

    def test_declared_evidence_and_distinct_baselines(self):
        cfg = dict(self.cfg, application_studies=self.registry)
        self.assertEqual(applications.studies(cfg, cfg["metrics"]), self.registry)
        with self.assertRaises(Stop):
            applications.studies(cfg, self.base["results"])
        self.registry["second"].update(outcome="leaf", baseline="joint")
        with self.assertRaisesRegex(Stop, "Repeated"):
            applications.studies(cfg, cfg["metrics"])

    def test_focused_review_preserves_decision_and_informs_next_round(self):
        calls = []
        transfer = []
        def ask(role, folder, task, provider, retry):
            calls.append((role, provider))
            if role == "branch" and task["branch"] == "transfer":
                transfer.append(task.get("application_leads"))
            if role in ("applications", "application-review"):
                self.assertNotIn("manuscript", task)
                self.assertNotIn("prior_draft", task)
            return exploration.fixture(role, task)
        mixed = dict(live=True, allow_agy=True, rounds=1)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            with self.assertRaisesRegex(Stop, "Explore at least"):
                run(self.root, **mixed, applications_only=True)
            first = run(self.root, **mixed)
            self.assertIn(("applications", "astra"), calls)
            self.assertIn(("application-review", "neon"), calls)
            calls.clear()
            self.cfg["application_studies"] = self.registry
            write(self.root/"project.json", self.cfg)
            focused = run(self.root, **mixed, applications_only=True)
            repeated = run(self.root, **mixed, applications_only=True)
            self.assertEqual(focused, repeated)
            self.assertEqual(len(calls), 2)
            self.assertEqual(read(self.root/"exploration/latest.json"), first)
            self.assertTrue(focused["applications"]["ready"])
            target = exploration.next_test(self.root, self.cfg, "live")
            self.assertTrue(target["applications"]["ready"])
            self.assertIsNone(exploration.next_test(self.root, self.cfg, "codex-only"))
            self.assertFalse((self.root/"cycles").exists())
            run(self.root, **mixed)
            self.assertEqual(transfer, [None, focused["applications"]["selected"]])

    def test_two_branch_configuration_cannot_skip_application_search(self):
        self.cfg["exploration"]["branches"] = 2
        result = exploration.screen(self.root, self.cfg, "fixture", {}, {}, rounds=1)
        self.assertNotIn("transfer", result["branches"])
        self.assertEqual(set(result["applications"]["ideas"]), set(applications.IDEAS))
        self.assertIn("Contrast", (self.root/"exploration/applications.md").read_text(encoding="utf8"))
