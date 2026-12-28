"""The writing policy must survive planning, isolated review and manuscript decisions."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pwo import agents, applications, automatic, demo, editorial, numerics
from pwo.common import Stop, read, write


class Coverage(unittest.TestCase):
    def setUp(self):
        self.registry = {
            "road": dict(setting="Road routing", application="navigation",
                         outcome="cost", baseline="reference"),
            "agent": dict(setting="Tool selection", application="workflow",
                          outcome="time", baseline="fixed")}
        self.draft = demo.reply("writer")
        self.finding = self.draft["sections"][2]["subsections"][0]
        self.finding["paragraphs"] = ["Compare {{cost}} with {{reference}}."]
        self.spec = dict(draft=self.draft, displays=[dict(finding=1, keys=["time", "fixed"])],
                         application_studies=self.registry)

    def test_main_evidence_and_displays(self):
        self.assertFalse(editorial.scope_edits(self.spec))
        self.spec["displays"][0]["finding"] = 0
        self.assertIn("experiments", editorial.scope_edits(self.spec))
        self.finding["paragraphs"].append("We also observe {{time}}.")
        self.assertIn("experiments", editorial.scope_edits(self.spec))
        self.finding["paragraphs"].append("The comparison is {{fixed}}.")
        self.assertFalse(editorial.scope_edits(self.spec))
        self.registry["agent"]["application"] = "navigation"
        self.assertIn("experiments", editorial.scope_edits(self.spec))

    def test_accepted_groups_distinguish_aliases_and_punctuation(self):
        self.assertEqual(applications.distinct(self.registry), 2)
        self.registry["agent"]["setting"] = "ROAD-routing"
        self.assertEqual(applications.distinct(self.registry), 1)
        self.registry["agent"].update(setting="Urban navigation", application="navigation")
        self.assertEqual(applications.distinct(self.registry), 1)

    def test_do_not_mistake_mathematical_subject_for_results(self):
        methods = self.draft["sections"][1]
        methods["paragraphs"] = ["Experimental design is a decision problem."]
        self.assertFalse(editorial.scope_edits(self.spec))
        methods["paragraphs"].append("We measured {{time}}.")
        with TemporaryDirectory() as d:
            folder = Path(d)
            write(folder / "snapshot/editorial/input.json", self.spec)
            edits = editorial.summarize(folder, {}, dict(takeaway="OK", edits=[]), "test")
            self.assertIn("methods", edits)
            self.assertIn("Move measured results", (folder / "editorial/index.md").read_text("utf8"))

    def test_cumulative_proposals_cannot_recycle_an_earlier_round(self):
        task = dict(results={"joint": 1, "leaf": 2}, catalog={}, previous=None)
        first = applications.fixture("applications", task)
        second = deepcopy(first)
        second["unexpected"]["setting"] = "Another setting"
        task.update(previous=dict(ideas=second),
                    proposed_settings=applications.proposed([dict(applications=dict(ideas=first))], second))
        with self.assertRaisesRegex(Stop, "full history"):
            applications.validate_ideas(first, task)
        third = deepcopy(first)
        third["current"]["setting"] = "Grid dispatch"
        applications.validate_ideas(third, task)

    def test_repeated_tests_and_unlabelled_records_do_not_inflate_counts(self):
        plans = [dict(system="road_map", contrast="cost"),
                 dict(system="road-map", contrast="cost"), dict(system="road_map", contrast="delay"),
                 dict(system="grid", contrast="delay"), dict(study="legacy")]
        b = automatic._breadth([dict(plan=p) for p in plans])
        self.assertEqual((b["systems"], b["comparisons"], b["completed"], b["unclassified"]), (2, 3, 5, 1))
        self.assertEqual(b["goal"], 24)
        with self.assertRaisesRegex(Stop, "seed"):
            automatic._design(dict(study="a", system="road_seed_42", contrast="cost"), {}, breadth=True)

    def test_history_preserves_old_refutations_and_latest_protocol(self):
        log = [dict(plan=dict(study=str(i), protocol="Details", system="test", question="Why?"),
                    review=dict(outcome="REFUTED"), result=dict(metrics={"delta": -i}, details={"n": 10}))
               for i in range(24)]
        history = automatic._design_history(log)
        self.assertEqual(len(history), 24)
        self.assertNotIn("protocol", history[1]["plan"])
        self.assertEqual(history[1]["result"]["metrics"]["delta"], -1)
        self.assertEqual(history[1]["review"]["outcome"], "REFUTED")
        self.assertEqual(history[-1], log[-1])
        self.assertIn("protocol", log[1]["plan"])

    def test_large_panel_retains_every_estimate_but_writer_gets_prespecified_outcomes(self):
        plan = dict(study="test", question="Q", prediction="positive", falsifier="negative",
                    system="grid", contrast="loss", metrics={"gap": "Difference", "flag": "Failure"},
                    protocol="Full protocol", pilot_summary="Short protocol", headline=["gap"])
        rows = [dict(gap=-2, flag=0), dict(gap=-4, flag=1)]
        record = dict(plan=plan, labels=plan["metrics"], result=numerics.summarize(rows, plan, 2),
                      receipt="digest", protocol=plan["protocol"])
        context = dict(breadth=True, breadth_policy="v1", question="Q", objections={}, preceding_studies=[])
        with patch("pwo.automatic._ask", return_value={}) as ask:
            automatic._judge(Path("test"), context, [record] * 24, True, False)
        self.assertEqual(ask.call_count, 3)
        packet = ask.call_args.args[4]
        self.assertEqual(packet["breadth"]["systems"], 1)
        self.assertEqual(len(packet["experiments"]), 24)
        for i, row in enumerate(packet["experiments"], 1):
            self.assertEqual(row["measurements"][f"auto{i}_gap"], ["Difference", -3, 1, None])
            self.assertEqual(row["measurements"][f"auto{i}_flag"][-1], record["result"]["details"]["binary_upper_95"]["flag"])
        short = automatic._observations(record, True)
        self.assertEqual(short["metrics"], {"gap": -3})
        self.assertEqual(short["details"]["mc_se"], {"gap": 1})
        self.assertEqual(short["details"]["binary_upper_95"], {})
        self.assertEqual(short["total_metrics"], 2)
        self.assertEqual(automatic._observations(record, False)["metrics"]["flag"], .5)
        self.assertEqual(short["result_sha256"], "digest")

    def test_assignment_reaches_only_campaign_roles(self):
        with TemporaryDirectory() as d, patch("pwo.agents.invoke", return_value={}) as invoke:
            for role in ("study-design", "research-panel"):
                agents.ask(role, Path(d), {"breadth": {"systems": 2}}, "astra")
                self.assertIn("pilot_summary", invoke.call_args.args[1])
                self.assertIn("breadth_limit", invoke.call_args.args[1])
            agents.ask("research-panel", Path(d), {"question": "Archived protocol"}, "astra")
            self.assertNotIn("breadth_limit", invoke.call_args.args[1])


class Flow(unittest.TestCase):
    def test_every_prose_unit_gets_its_own_question(self):
        rules = editorial.guide()["RUBRICS"]
        for heading in ["Abstract", *editorial.MAIN, "Outlook", *editorial.APPENDIX,
                        "Supplement", "Supplementary narrative"]:
            self.assertIn("How could it be improved?", editorial.rubric(rules, heading))
        for heading in editorial.DISPLAY_KINDS:
            self.assertNotIn("flow.assessment", editorial.rubric(rules, heading))

    def test_live_missing_flow_refreshes_only_prose_and_pass_is_advisory(self):
        with TemporaryDirectory() as d:
            folder = Path(d) / "cycles/0001"
            items = {"finding-1": dict(task=dict(kind="Experiments")),
                     "table": dict(task=dict(kind="Tables"))}
            for key in items:
                write(folder / "editorial" / (key + ".json"),
                      dict(target=key, verdict="PASS", takeaway="Clear", edits=[]))
            old = read(folder / "editorial/finding-1.json")
            editorial.validate_report("finding-1", old)
            with self.assertRaisesRegex(Stop, "flow"):
                editorial.validate_report("finding-1", old, require_flow=True)
            flow = dict(assessment="The cost jump is abrupt.", improvement="Connect cost to delay.")
            with patch("pwo.agents.ask", return_value=dict(old, flow=flow)) as ask:
                reviews = editorial.review_all(folder, "live", "astra", False, True, items=items)
            ask.assert_called_once()
            self.assertFalse(editorial.summarize(folder, reviews, dict(takeaway="OK", edits=[]), "test"))
            prose = (folder / "editorial/index.md").read_text("utf8")
            self.assertIn(flow["assessment"], prose)
            self.assertIn(flow["improvement"], prose)
            self.assertNotIn("flow", reviews["table"])

    def test_ignore_administrative_comments_in_flow(self):
        report = dict(target="abstract", verdict="PASS", edits=[], takeaway="OK",
                      flow=dict(assessment="Gap leads to claim. Change author count.",
                                improvement="Retain the contrast. Add affiliations."))
        clean = editorial.validate_report("abstract", report, require_flow=True)
        self.assertEqual(clean["flow"], dict(assessment="Gap leads to claim.", improvement="Retain the contrast."))
