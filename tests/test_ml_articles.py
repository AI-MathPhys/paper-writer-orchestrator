"""ML writing and comparison contracts for new drafts, imports and archived protocols."""
from pathlib import Path
import os
import tempfile
import unittest

from pwo import (benchmarks, consolidation, demo, editorial, evidence, intake_review, layout,
                 lengths, manuscript, ml_article, narrative, paper, policy)
from pwo.common import Stop, read
from pwo.cycle import SAMPLE


class MLArticles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.snap = Path(temp.name)
        self.draft = demo.reply("writer")

    def render(self):
        config = read(SAMPLE/"project.json")
        metrics = evidence.extract(SAMPLE/"inputs",config["metrics"])
        paper.render(self.snap/"paper",self.draft,metrics,config["references"],tables=config["tables"])
        return (self.snap/"paper/main.tex").read_text(encoding="utf8")

    def test_all_six_types_round_trip_without_leaking_section_two(self):
        for kind,heading in ml_article.TYPES.items():
            with self.subTest(kind=kind):
                article = ml_article.profile({"ml_article":{"type":kind}})
                self.draft["sections"][1]["heading"] = heading
                self.draft["sections"][1]["paragraphs"] = ["The setup is private to the second section."]
                editorial.validate(self.draft,article=article)
                tex = self.render()
                self.assertIn(heading,manuscript.parse(tex)["blocks"][1])
                intake = intake_review.sections(tex)
                self.assertIn("private",next(p["body"] for p in intake if p["kind"]=="Methods"))
                narrative.save_opening(self.snap,None)
                self.assertNotIn("private",read(self.snap/"narrative/opening.json")["introduction"])
                guide = editorial.guide(article)
                self.assertIn("Article type "+kind,guide["STYLE"])
                self.assertEqual("leakage" in editorial.rubric(guide["RUBRICS"],"Methods"),kind in ml_article.DESIGN)

    def test_named_method_and_benchmark_scope(self):
        raw = {"ml_article":dict(type="auto",heading="Our predictor")}
        profile = ml_article.profile(raw,proposal="objective")
        self.assertEqual(profile["type"],"objective")
        self.assertEqual(ml_article.profile(imported="Benchmark design")["type"],"benchmark")
        self.assertEqual(ml_article.profile()["heading"],"Methods")
        self.draft["sections"][1].update(heading="Our predictor",paragraphs=["Our score is {{gain}}."])
        self.assertIn("methods",editorial.scope_edits({"draft":self.draft}))
        tex = self.render_named_heading()
        self.assertIn("Our predictor",manuscript.parse(tex)["blocks"][1])
        self.assertIn("Our predictor",[p["title"] for p in intake_review.sections(tex)])
        for bad in [dict(heading="Results"),dict(type="unknown"),dict(main_pages=[10,9]),
                    dict(main_pages=[True,3]),dict(main_pages="8")]:
            with self.assertRaises(Stop):
                ml_article.profile({"ml_article":bad})

    def render_named_heading(self):
        self.draft["sections"][1]["paragraphs"] = ["We define a 3D representation."]
        return self.render()

    def test_design_metrics_require_explicit_eligibility(self):
        options = dict(type="benchmark",design_metrics=["eligible"])
        article = ml_article.profile({"ml_article":options})
        self.draft["sections"][1].update(heading="Benchmark design",paragraphs=["Eligibility is {{eligible}}."])
        spec = dict(draft=self.draft,ml_article=article)
        self.assertEqual(editorial.scope_edits(spec),{})
        self.draft["sections"][1]["paragraphs"].append("We also gain {{gain}}.")
        self.assertIn("methods",editorial.scope_edits(spec))
        with self.assertRaises(Stop):
            ml_article.profile({"ml_article":dict(options,type="method")})

    def test_identifiers_and_measurements(self):
        self.draft.update(title="ResNet50 for 3D recognition", abstract="We use L2 normalization.")
        self.assertIn("ResNet50", self.render())
        for s in ("0.15", "7%", "a 4-fold gain", "20ms", "3e-4", "n=100"):
            with self.subTest(value=s):
                self.assertFalse(ml_article.plain(s))
                self.draft["abstract"] = "We observed "+s+"."
                with self.assertRaises(Stop):
                    editorial.validate(self.draft)

    def test_layout_and_polish_reject_quantifier_drift(self):
        before,after = "It works on some inputs.","It works on all inputs."
        with self.assertRaises(Stop):
            intake_review.polish(before,dict(changes=[dict(before=before,after=after)]))
        with self.assertRaises(Stop):
            layout.preserve([before],[after])

    def test_custom_budget(self):
        report = lengths.ml_report(self.draft,dict(main_min=7,main_limit=8,main_pages=8))
        self.assertEqual(report["target_pages"],[7,8])
        self.assertNotIn("page 9",report["guidance"])
        self.assertNotIn("Pages 3–5",editorial.guide(ml_article.profile(
            {"ml_article":dict(main_pages=[7,8])}))["STYLE"])
        edits = {}
        policy.apply_layout_edits(edits,dict(main_min=7,main_limit=8,main_pages=8))
        self.assertEqual(edits,{})
        policy.apply_layout_edits(edits,dict(main_min=7,main_limit=8,main_pages=9))
        self.assertIn("Target 7 or 8",edits["length"][0])

    @unittest.skipUnless(os.environ.get("PWO_TEX_TEST")=="1","Requires TeX")
    def test_custom_budget_reaches_compiler(self):
        self.draft["sections"][1]["heading"] = "Benchmark design"
        self.render()
        paper.compile_pdf(self.snap/"paper",[1,20])
        result = read(self.snap/"paper/layout.json")
        self.assertEqual(result["main_limit"],20)
        self.assertTrue(result["in_range"])


class ComparatorRecords(unittest.TestCase):
    def setUp(self):
        self.plan = read(consolidation.EXAMPLE/"protocol.json")
        comparisons = self.plan["comparisons"] = {}
        for name,item in self.plan["benchmarks"].items():
            rows = comparisons[name] = {}
            for key in benchmarks.methods(self.plan):
                role = "proposed" if key==self.plan["method"] else "matched"
                rows[key] = dict(inputs="Coordinates",supervision="Labels",training_pool="Training fold",
                                 pretraining="None",fine_tuning="None",budget="Fixed",split_unit="Group",
                                 leakage="Separate groups",metric=item["metric"],source="Synthetic",
                                 basis=role,rationale="Hold information constant")
        self.rows = [dict(job=j,scores={"centroid":0.75,"majority":0.5,"without_signal":0.25})
                     for j in benchmarks.grid(self.plan)]

    def test_controlled_and_context_only(self):
        rows = self.plan["comparisons"]["axis"]
        rows["without_signal"].update(inputs="Extra supervision",basis="context")
        result = benchmarks.analyze(self.plan,self.rows)
        self.assertNotIn("without_signal",result["benchmarks"]["axis"]["comparisons"])
        self.assertIn("without_signal",result["benchmarks"]["axis"]["means"])
        numbers, _, _ = benchmarks.measures(self.plan,result)
        self.assertNotIn("confirm_0_2_gain",numbers)
        self.assertIn("context only",str(benchmarks.tables(self.plan,result)))
        rows["majority"]["basis"] = "context"
        with self.assertRaises(Stop):
            benchmarks.validate(self.plan)

    def test_missing_mismatched_and_conflicting_records(self):
        rows = self.plan["comparisons"]["axis"]
        rows["majority"]["budget"] = "Unlimited"
        with self.assertRaises(Stop):
            benchmarks.validate(self.plan)
        rows["majority"]["budget"] = "Fixed"
        del rows["majority"]["pretraining"]
        with self.assertRaises(Stop):
            benchmarks.validate(self.plan)
        rows["majority"]["pretraining"] = "None"
        supplied = self.plan.pop("comparisons")
        self.assertEqual(ml_article.comparisons({"ml_article":{"comparisons":supplied}}),supplied)
        with self.assertRaises(Stop):
            ml_article.comparisons({"ml_article":{"comparisons":supplied}},self.plan)
        # No fields added to historical frozen benchmark matrices.
        self.assertIs(benchmarks.validate(self.plan),self.plan)
