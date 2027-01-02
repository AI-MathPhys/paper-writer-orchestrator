import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, editorial, evidence, paper
from pwo.common import Stop, read, write
from pwo.cycle import SAMPLE
from pwo.decision import ACCEPT, REVISE, decide


class Sections(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "cycles/0001"
        self.snap = self.folder / "snapshot"
        self.cfg = read(SAMPLE / "project.json")
        self.metrics = evidence.extract(SAMPLE / "inputs", self.cfg["metrics"])
        self.plan = paper.display_plan(self.metrics, self.cfg.get("chart"), self.cfg["tables"])
        self.draft = demo.reply("writer")
        write(self.snap / "evidence/metrics.json", self.metrics)
        write(self.snap / "evidence/references.json", self.cfg["references"])
        write(self.snap / "evidence/scope.json", {"limitations": self.cfg["limitations"]})
        editorial.save_inputs(self.snap, self.draft, demo.reply("outline"), self.plan,
                              editorial.guide())

    def test_required_structure(self):
        for change in [lambda d: d["sections"].reverse(),
                       lambda d: d["sections"][2].pop("subsections"),
                       lambda d: d["appendix"].pop(0),
                       lambda d: d["appendix"][2]["subsections"].pop(1),
                       lambda d: d["sections"][0].update(paragraphs=[])]:
            with self.subTest(change=change), self.assertRaises(Stop):
                draft = demo.reply("writer")
                change(draft)
                editorial.validate(draft)

    def test_ml_abstract_hard_cap_and_p1_tightening_scope_edit(self):
        draft = demo.reply("writer")
        draft["abstract"] = " ".join(["word"] * 195) + " " + " ".join(["$x=y$"] * 6) + "."
        with self.assertRaisesRegex(Stop, r"201 words"):
            editorial.validate(draft)
        # Historical archived snapshots remain readable.
        editorial.validate(draft, historical=True)
        # 176–200 words passes validate() but triggers a P1 tightening scope_edit.
        draft["abstract"] = " ".join(["word"] * 174) + " " + " ".join(["$x=y$"] * 6) + "."
        editorial.validate(draft)
        items = editorial.targets(self.snap, draft)
        self.assertEqual(items["abstract"]["task"]["content"]["words"], 180)
        edits = editorial.scope_edits(dict(draft=draft, displays=[]))
        self.assertIn("abstract", edits)
        self.assertIn("[P1]", edits["abstract"][0]["problem"])
        self.assertIn("180 words", edits["abstract"][0]["problem"])
        # Em dashes rejected in ML drafts too.
        bad_dash = demo.reply("writer")
        bad_dash["abstract"] = "A method — with an em dash — fails validation."
        with self.assertRaisesRegex(Stop, "em dash"):
            editorial.validate(bad_dash)

    def test_target_order_and_isolation(self):
        children = self.draft["sections"][2]["subsections"]
        children.append({"heading": "A second result", "paragraphs": ["UNRELATED"]})
        self.draft["appendix"].append({"heading": "More data", "paragraphs": ["SUPPLEMENT"]})
        items = editorial.targets(self.snap, self.draft)
        self.assertEqual(list(items), ["abstract", "introduction", "methods", "finding-1",
                                       "finding-2", "discussion", "outlook", "related-work", "theory",
                                       "reproducibility", "supplement-1", "supplement-flow", "figures", "table-1"])
        write(self.snap / "paper/main.tex", "WHOLE_PAPER")
        write(self.snap / "evidence/raw/source.md", "RAW_DOCUMENT")

        def examine(provider, prompt, cwd, retry):
            self.assertEqual([x.name for x in cwd.iterdir()], ["task.json"])
            self.assertIn(children[0]["heading"], prompt)
            self.assertIn(items["finding-1"]["rubric"], prompt)
            for forbidden in ["UNRELATED", "WHOLE_PAPER", "RAW_DOCUMENT", "SUPPLEMENT",
                              items["introduction"]["rubric"], self.draft["abstract"][:60]]:
                self.assertNotIn(forbidden, prompt)
            return {}

        with patch("pwo.agents.invoke", side_effect=examine):
            agents.ask("section", self.snap, items["finding-1"], "codex")
        self.assertNotIn("measurements", items["methods"]["task"])
        self.assertIn("references", items["related-work"]["task"])
        self.assertEqual(items["discussion"]["task"]["references"],items["introduction"]["task"]["references"])
        self.assertEqual(items["discussion"]["task"]["opening"],self.draft["sections"][0])
        for section in ("introduction", "discussion"):
            self.assertEqual(items[section]["task"]["abstract"], self.draft["abstract"])
        self.assertEqual(items["finding-2"]["task"]["content"]["displays"], [])

    def test_chair_can_drop_derived_indexes_but_preserves_raw_data_and_reviews(self):
        write(self.snap / "paper/main.tex", "Manuscript")
        write(self.snap / "paper/bindings.json", [{"display": "a" * 241000}])
        write(self.snap / "evidence/raw/data.txt", "Original observations")
        context = {"reports": ["objection"], "editorial": {"intro": "edit"}}

        def examine(provider, prompt, cwd, retry):
            self.assertEqual(read(cwd / "task.json"), context)
            self.assertEqual(read(cwd / "evidence/metric-labels.json"),
                             {k: v["label"] for k, v in self.metrics.items()})
            self.assertIn("Original observations", prompt)
            self.assertIn("Manuscript", prompt)
            self.assertFalse((cwd / "paper/bindings.json").exists())
            return {}

        with patch("pwo.agents.invoke", side_effect=examine) as model:
            agents.ask("chair", self.snap, context, "astra")
            self.assertTrue((self.snap / "paper/bindings.json").exists())
            self.assertEqual(read(self.snap / "evidence/metrics.json"), self.metrics)
            write(self.snap / "evidence/raw/data.txt", "x" * 240001)
            with self.assertRaisesRegex(Stop, "240 kB"):
                agents.ask("chair", self.snap, context, "astra")
            model.assert_called_once()

    def test_missing_edits_and_target_mismatch(self):
        report = dict(target="abstract", takeaway="The cost differs.", verdict="REVISE", edits=[])
        with self.assertRaises(Stop):
            editorial.validate_report("abstract", report)
        report["edits"].append({"location": "opening", "problem": "scope", "action": "name domain"})
        with self.assertRaises(Stop):
            editorial.validate_report("methods", report)
        self.assertEqual(editorial.validate_report("abstract", report), report)

    def test_resume_repeats_only_missing_or_invalid_reports(self):
        reports = editorial.review_all(self.folder, "fixture", "codex", False, False)
        write(self.folder / "editorial/abstract.json", reports["methods"])
        (self.folder / "editorial/figures.json").unlink()
        with patch("pwo.agents.ask", side_effect=lambda role, snap, context, *args:
                   reports[context["task"]["target"]]) as ask:
            self.assertEqual(editorial.review_all(self.folder, "live", "codex", False, True), reports)
        self.assertEqual(ask.call_count, 2)

    def test_editorial_revision_is_not_a_permanent_evidence_blocker(self):
        panel = {role: dict(score=8, verdict="PASS", blockers=[]) for role in agents.PANEL}
        chair = dict(verdict=ACCEPT, reason="Supported", tasks=[], resolved={})
        edits = {"abstract": [{"location": "opening", "problem": "scope", "action": "name domain"}]}
        result = decide(panel, chair, {}, {}, "01", "live", {}, True, edits)
        self.assertEqual(result["verdict"], REVISE)
        self.assertFalse(result["open"])
        self.assertEqual(decide(panel, chair, result, {}, "02", "live", {}, True)["verdict"], ACCEPT)

    def test_coherence_and_suggestions(self):
        reports = editorial.review_all(self.folder, "fixture", "codex", False, False)
        reports["methods"]["edits"] = [{"location": "p1", "problem": "dense", "action": "split"}]
        reports["methods"]["verdict"] = "REVISE"
        coherence = {"takeaway": "A descriptive cost difference", "edits": ["Align policy names"]}
        edits = editorial.summarize(self.folder, reports, coherence, "fixture")
        self.assertEqual(set(edits), {"methods", "coherence"})
        self.assertIn("Align policy names", (self.folder / "editorial/index.md").read_text(encoding="utf-8"))

    def test_main_limit_excludes_appendix(self):
        self.assertEqual(paper.main_pages("PWO-MAIN-PAGES:9\nOutput written (17 pages)"), 9)
        self.assertEqual(paper.main_pages("PWO-MAIN-PAGES:10"), 10)
        for bad in ["PWO-MAIN-PAGES:0", "", "PWO-MAIN-PAGES:1\nPWO-MAIN-PAGES:2"]:
            with self.assertRaises(Stop):
                paper.main_pages(bad)

    def test_unicode_minus_keeps_math_allowlist(self):
        statement = r"r(a;\Delta)\le\epsilon\quad\Rightarrow\quad a\in S"
        self.assertEqual(paper.formula(statement), r"\[" + statement + r"\]")
        self.assertEqual(paper.formula("D = B − J"), r"\[D = B - J\]")
        with self.assertRaises(Stop):
            paper.formula(r"D = B − \input{secret}")

    def test_split_preserves_comparison_labels_and_values(self):
        keys = list(self.metrics)
        spec = {"caption": "Comparison", "columns": ["Method", "A", "B", "C", "D", "E"],
                "rows": {"Policy A": keys[:5], "Policy B": keys[5:]}}
        tables = paper.display_plan(self.metrics, tables=[spec])
        self.assertEqual([len(t["columns"]) for t in tables], [5, 2])
        self.assertEqual(tables[1]["rows"]["Policy B"], [keys[-1]])
        self.assertEqual(tables[1]["columns"], ["Method", "E"])
        self.assertIn("Policy A", paper.tabular(self.metrics, tables[1]))
        spec["rows"]["Policy B"].pop()
        with self.assertRaises(Stop):
            paper.display_plan(self.metrics, tables=[spec])

    def test_compact_cell_validity(self):
        self.assertEqual(paper.cell_text(self.metrics, {"ratio": ["completed_joint", "runs_joint"]}),
                         "30/30")
        with self.assertRaisesRegex(Stop, "Reversed"):
            paper.cell_text(self.metrics, {"interval": ["joint_hi", "joint_lo"]})
        with self.assertRaises(Stop):
            paper.cell_text(self.metrics, {"interval": ["joint_lo"]})
        self.metrics["runs"]["display"] = "0"
        with self.assertRaisesRegex(Stop, "denominator"):
            paper.cell_text(self.metrics, {"ratio": ["completed_leaf", "runs"]})

    def test_optional_figure_and_plot_drift(self):
        self.cfg["chart"] = {"caption": "Restricted means in evaluations.", "keys": ["joint", "leaf"]}
        self.draft["sections"][2]["subsections"][0]["paragraphs"].append(
            "The costs in [[figure]] differ at equal completion.")
        out = self.snap / "paper"
        paper.render(out, self.draft, self.metrics, self.cfg["references"],
                     self.cfg["chart"], self.cfg["tables"])
        evidence.copy_inputs(SAMPLE, self.snap / "evidence/raw", self.cfg)
        paper.verify_inputs(self.snap, self.cfg)
        tex = (out / "main.tex").read_text()
        self.assertIn(paper.plot(self.metrics, ["joint", "leaf"]), tex)
        self.assertFalse((out / "plot.tex").exists())
        if os.environ.get("PWO_TEX_TEST") == "1":
            paper.compile_pdf(out)
        write(out / "main.tex", tex.replace(r"\rule", r"\fake"))
        with self.assertRaisesRegex(Stop, "Plot drift"):
            paper.verify_inputs(self.snap, self.cfg)

    def test_typesetting_and_missing_display(self):
        out = self.snap / "paper"

        def render():
            paper.render(out, self.draft, self.metrics, self.cfg["references"],
                         self.cfg.get("chart"), self.cfg["tables"])

        render()
        tex = (out / "main.tex").read_text(encoding="utf-8")
        self.assertLess(tex.index(r"\clearpage"), tex.index("PWO-MAIN-PAGES"))
        self.assertLess(tex.index("PWO-MAIN-PAGES"), tex.index(r"\begin{thebibliography}"))
        self.assertLess(tex.index(r"\end{thebibliography}"), tex.index(r"\appendix"))
        self.assertIn(r"\fontsize{10}{12}", tex)
        self.assertIn(r"\resizebox{\linewidth}", tex)
        self.assertIn("30/30 & 181.20 & [156.83, 207.60]", tex)
        self.draft["sections"][2]["subsections"][0]["paragraphs"] = ["{{joint}} evaluations."]
        with self.assertRaisesRegex(Stop, "Interpret"):
            render()

    @unittest.skipUnless(os.environ.get("PWO_TEX_TEST") == "1", "set PWO_TEX_TEST=1 for real TeX")
    def test_real_long_supplement_allowed_and_long_body_blocked(self):
        out = self.snap / "paper"

        def render():
            paper.render(out, self.draft, self.metrics, self.cfg["references"],
                         self.cfg.get("chart"), self.cfg["tables"])
            paper.compile_pdf(out)

        paras = ["Consider an additional hypothesis about the first move. " * 8] * 145
        self.draft["appendix"].append(dict(heading="Supplement", paragraphs=paras))
        render()
        self.assertLess(read(out / "layout.json")["main_pages"], 9)
        self.draft["sections"][3]["paragraphs"] = self.draft["appendix"].pop()["paragraphs"]
        with self.assertRaisesRegex(Stop, "Main text occupies"):
            render()
