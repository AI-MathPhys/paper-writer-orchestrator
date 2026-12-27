"""Scientific narrative, page allocation and standalone supplement review."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import demo, editorial, evidence, figures, intake_review, manuscript, paper, policy
from pwo.common import Stop, read, write
from pwo.cycle import SAMPLE


class StoryFormat(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.snap = Path(temp.name)
        self.cfg = read(SAMPLE / "project.json")
        self.metrics = evidence.extract(SAMPLE / "inputs", self.cfg["metrics"])
        self.draft = demo.reply("writer")
        self.plan = figures.scripted("figure-director", {})
        self.tables = paper.display_plan(self.metrics, tables=self.cfg["tables"])
        self.findings = self.draft["sections"][2]["subsections"]

    def render(self, visuals=None, cfg=None):
        cfg = cfg or self.cfg
        out = self.snap / "paper"
        paper.render(out, self.draft, self.metrics, cfg["references"], tables=cfg["tables"], visuals=visuals)
        return (out / "main.tex").read_text(encoding="utf-8")

    def test_contribution_outlook_and_qualitative_abstract(self):
        self.draft["sections"][3]["outlook"].append("That would isolate the role of shared outcomes.")
        tex = self.render()
        self.assertLess(tex.index(r"\paragraph{Our contribution.}"), tex.index(r"\section{Methods}"))
        self.assertLess(tex.index(r"\section{Discussion}"), tex.index(r"\paragraph{Outlook.}"))
        self.assertLess(tex.index(r"\paragraph{Outlook.}"), tex.index("PWO-MAIN-PAGES"))
        self.assertTrue(130 <= len(self.draft["abstract"].split()) <= 170)
        self.assertIn("Outlook", [s["kind"] for s in intake_review.sections(tex)])
        for change in (lambda d: d.update(abstract="It used {{joint}} trials."),
                       lambda d: d.update(abstract="The error was 5%."),
                       lambda d: d["sections"][0].pop("contribution"),
                       lambda d: d["sections"][3].update(outlook=[]),
                       lambda d: d["sections"][3].update(outlook=["A", "B", "C"]),
                       lambda d: d["sections"][3].update(outlook=["A\n\nB\n\nC"])):
            draft = deepcopy(self.draft)
            change(draft)
            with self.assertRaises(Stop):
                editorial.validate(draft)

    def test_motivate_each_theorem_before_its_statement(self):
        block = self.draft["appendix"][1]
        block["proofs"] = [dict(id=key, kind="lemma", statement="Identity.", formula="x = x",
                                proof="By reflexivity.") for key in ("base", "step")]
        with self.assertRaisesRegex(Stop, "Connect"):
            self.render()
        for proof in block["proofs"]:
            proof["motivation"] = "We need the " + proof["id"] + " case."
        tex = self.render()
        self.assertLess(tex.index("need the base case"), tex.index("proof:base"))
        self.assertLess(tex.index("proof:base"), tex.index("need the step case"))
        self.assertLess(tex.index("need the step case"), tex.index("proof:step"))

    def test_main_table_can_accompany_but_cannot_replace_experiment_figure(self):
        choice = dict(id="table-1", finding=1, reason="Readers need the exact limits.",
                      callout="The limits in [[table-1]] describe separate estimates.")
        self.plan["main_tables"] = [choice]
        layout = figures.placement(self.plan, self.tables, self.findings)
        self.assertEqual(layout["supplementary"], [])
        for specs in ([], [dict(self.plan["figures"][0], placement="supplement")]):
            with self.assertRaisesRegex(Stop, "numbered main experiment figure"):
                figures.jobs(dict(self.plan, figures=specs), self.metrics, self.findings)
        jobs = figures.jobs(self.plan, self.metrics, self.findings)
        self.findings[0]["paragraphs"][0] = "Both policies finished every campaign."
        result = figures.attach(self.draft, [dict(job=jobs[0], layout=layout), dict(job=jobs[1])])
        paragraphs = result["sections"][2]["subsections"][0]["paragraphs"]
        self.assertIn("[[table-1]]", paragraphs[1])
        self.assertIn("[[figure-1]]", paragraphs[-1])
        self.assertNotIn(choice["callout"], paragraphs)
        self.plan["main_tables"].append(choice)
        with self.assertRaisesRegex(Stop, "duplicate"):
            figures.placement(self.plan, self.tables, self.findings)

    def test_director_repairs_a_missing_main_figure_before_production(self):
        calls = []

        def ask(role, folder, context, model, retry=False, *, images=()):
            calls.append(role)
            if role == "figure-director":
                if len(calls) == 1:
                    return dict(self.plan, figures=[])
                self.assertIn("numbered main experiment figure", context["correction"])
                self.assertEqual(context["prior_plan"]["figures"], [])
            return figures.scripted(role, context)

        with patch("pwo.agents.ask", side_effect=ask):
            rows = figures.produce(self.snap / "visuals", self.draft, self.metrics, {},
                                   live=True, tables=self.tables)
        self.assertEqual(calls[:3], ["figure-director", "figure-director", "figure-maker"])
        self.assertEqual([row["job"]["id"] for row in rows], ["opening", "figure-1"])
        with self.assertRaisesRegex(Stop, "numbered main experiment figure"):
            self.render(rows[:1])

    def test_layout_flags_figureless_reviews_and_preserves_other_feedback(self):
        edits = {"figures": ["Explain the units."]}
        policy.apply_layout_edits(edits, dict(main_pages=9, main_figures=0))
        self.assertEqual(edits["figures"][0], "Explain the units.")
        self.assertEqual(edits["figures"][1]["location"], "Experiments")
        for layout in (dict(main_pages=9, main_figures=1), dict(main_pages=9)):
            edits = {}
            policy.apply_layout_edits(edits, layout)
            self.assertEqual(edits, {})

    def test_two_main_figures_require_one_row_each(self):
        plans = self.plan["figures"]
        plans.append(deepcopy(plans[0]))
        self.assertEqual(len(figures.jobs(self.plan, self.metrics, self.findings)), 3)
        plans[-1]["panels"].append("Extra")
        plans[-1]["caption"] += " (c) A control."
        with self.assertRaisesRegex(Stop, "one row"):
            figures.jobs(self.plan, self.metrics, self.findings)
        plans[-1]["placement"] = "supplement"
        self.assertEqual(len(figures.jobs(self.plan, self.metrics, self.findings)), 3)
        plans[-1]["why_visual"] = ""
        with self.assertRaisesRegex(Stop, "beyond a table"):
            figures.jobs(self.plan, self.metrics, self.findings)

    def test_question_groups_reorder_without_losing_evidence(self):
        tables = [dict(self.tables[0], id=f"table-{i}") for i in range(1, 4)]
        with self.assertRaisesRegex(Stop, "Group"):
            figures.placement(self.plan, tables, self.findings)
        groups = [dict(displays=["table-2", "table-3"], heading="Completion", paragraph="Why did search stop?"),
                  dict(displays=["table-1"], heading="Cost", paragraph="How much work did that require?")]
        self.plan["supplement_groups"] = groups
        layout = figures.placement(self.plan, tables, self.findings)
        self.assertEqual([row["id"] for row in paper.arrange(tables, [dict(layout=layout)])],
                         ["table-2", "table-3", "table-1"])
        groups[-1]["displays"] = ["table-2"]
        with self.assertRaisesRegex(Stop, "exactly once"):
            figures.placement(self.plan, tables, self.findings)

    def test_render_supplementary_evidence_and_review_it_in_isolation(self):
        self.plan["figures"].append(dict(self.plan["figures"][0], placement="supplement"))
        self.draft["sections"][1]["paragraphs"].append("HIDDEN METHODS.")
        def respond(role, context):
            return self.plan if role == "figure-director" else scripted(role, context)
        scripted = figures.scripted
        with patch("pwo.figures.scripted", side_effect=respond):
            rows = figures.produce(self.snap / "visuals", self.draft, self.metrics, {}, tables=self.tables)
        self.draft = figures.attach(self.draft, rows)
        tex = self.render(rows)
        main, extra = tex.split(r"\appendix")
        self.assertNotIn(r"\begin{table}", main)
        self.assertEqual(main.count(r"\begin{figure}"), 1)
        self.assertIn(r"\pwoGraphic{opening}", main)
        experiments = main.split(r"\section{Experiments}")[1].split(r"\section{Discussion}")[0]
        self.assertIn(r"\pwoGraphic{figure-1}", experiments)
        self.assertIn(r"\pwoGraphic{figure-2}", extra)
        self.assertIn(r"\label{table-1}", extra)
        self.assertIn(self.plan["supplement_lead"], extra)
        if os.environ.get("PWO_TEX_TEST") == "1":
            paper.compile_pdf(self.snap / "paper")
            self.assertEqual(read(self.snap / "paper/layout.json")["main_figures"], 1)
        evidence.copy_inputs(SAMPLE, self.snap / "evidence/raw", self.cfg)
        write(self.snap / "evidence/metrics.json", self.metrics)
        paper.verify_inputs(self.snap, self.cfg)
        displays = paper.arrange(self.tables, rows)
        editorial.save_inputs(self.snap, self.draft, demo.reply("outline"), displays, editorial.guide())
        write(self.snap / "evidence/references.json", self.cfg["references"])
        write(self.snap / "evidence/scope.json", {})
        items = editorial.targets(self.snap)
        self.assertNotIn("story", items["supplement-flow"]["task"])
        self.assertNotIn("HIDDEN METHODS", str(items["supplement-flow"]))
        self.assertIn("Extended theory", str(items["supplement-flow"]))
        self.assertIn("Supporting comparisons", str(items["supplement-flow"]))
        self.assertNotIn("will tell you later", str(items["supplement-flow"]["task"]))
        finding = items["finding-1"]["task"]["content"]
        self.assertEqual([d["id"] for d in finding["displays"]], ["figure-1"])
        self.assertNotIn("outlook", items["discussion"]["task"]["content"])
        self.assertIn("outlook", items)
        self.assertEqual(len(manuscript.parse(tex)["figures"]), 1)
