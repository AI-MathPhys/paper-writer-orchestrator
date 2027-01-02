"""Soft editorial allocations must not become scientific or submission gates."""
import unittest

from pwo import demo, editorial, lengths, policy
from pwo.common import Stop
from pwo.mathphys import engine, example, research, writing
from pwo.nature import selection


class Lengths(unittest.TestCase):
    def test_ml_uses_shared_space_and_counts_each_passage_once(self):
        draft = demo.reply("writer")
        counts = lengths.ml_counts(draft)
        draft["sections"][0]["contribution"] += " New insight."
        draft["sections"][2]["subsections"][0]["paragraphs"].append("Clear evidence [@key].")
        draft["sections"][3]["outlook"].append("Test this.")
        report = lengths.ml_report(draft, dict(main_pages=9, section_pages={"methods": 5, "outlook": 9}))
        for k in ("introduction", "experiments", "finding-1", "outlook"):
            self.assertEqual(report["sections"][k]["words"], counts[k]+2)
        self.assertEqual(report["sections"]["discussion"]["words"], counts["discussion"])
        self.assertNotIn("target_words", report["sections"]["finding-1"])
        self.assertTrue(report["observations"])
        changes = {}
        policy.apply_layout_edits(changes, report)
        self.assertFalse(changes)
        self.assertIn("Pages 3–5", editorial.guide()["STYLE"])

    def test_markers_are_invisible_to_readers(self):
        self.assertEqual(lengths.pages("PWO-SECTION:section-2:12\nPWO-SECTION:body-end:20"),
                         {"section-2":12, "body-end":20})
        self.assertEqual(policy.review_text("Text" + lengths.marker("outlook")), "Text")
        self.assertEqual(lengths.words("One {{metric_a}} [@x] two [fig:1] [[key]] $$a=b$$."), 3)

    def test_all_journals_and_print_allowance(self):
        self.assertEqual(set(lengths.NATURE_TARGETS) | {"Nature"}, set(selection.VENUES))
        for target, count in (("Nature Communications",5000), ("Nature Computational Science",3500),
                              ("Nature Physics",3000), ("npj Quantum Information",4500)):
            self.assertEqual(lengths.nature_plan(target)["body_target"], count)
        self.assertEqual(lengths.nature_plan("Nature",4)["body_target"],2300)
        self.assertEqual(lengths.nature_plan("Nature",6)["body_target"],4100)
        self.assertEqual(lengths.nature_plan("npj Quantum Information")["basis"], "house")

    def test_methods_and_supplement_never_consume_results_space(self):
        plan = lengths.nature_plan("Nature Machine Intelligence")
        outline = dict(results=[{}, {}, {}], methods=[{}])
        sections = {"abstract":["A " * 150], "introduction":["A " * 420], "discussion":["A " * 560],
                    "result-1":["A " * 840], "result-2":["A " * 840], "result-3":["A " * 840],
                    "methods-1":["A " * 6100], "supplementary-1":["A " * 10000], "supplementary":["Guide."]}
        leads = {k:[] for k in sections}
        def measure():
            return lengths.nature_report(plan, outline, sections, leads)
        report = measure()
        self.assertEqual(report["counted_words"],3500)
        self.assertEqual(report["observations"],[])
        self.assertEqual(report["totals"]["methods"],6100)
        self.assertIn("across 3", report["units"]["result-1"]["guidance"])
        leads["result-2"] = ["A " * 175]
        self.assertIn("Slightly", measure()["observations"][0])
        leads["result-1"] = ["Evidence"]
        self.assertIn("Above", measure()["observations"][0])
        plan = lengths.nature_plan("Nature",6)
        self.assertEqual(measure()["counted_words"], 3676+150)

    def test_proof_placement_and_ledger_words(self):
        plan = example.answer("outline", {})
        claims = research.graph(example.CLAIMS)
        plan["appendices"].append(plan["sections"].pop())
        with self.assertRaisesRegex(Stop, "central claim"):
            writing.validate_plan(plan,claims)
        unit = dict(kind="mathematics", paragraphs=["An obstacle.", "{{pair}}", "A consequence."],
                    claims=["pair"])
        counts = lengths.math_counts(unit,claims)
        self.assertEqual(counts["exposition_words"],4)
        self.assertEqual(counts["proof_words"],lengths.words(claims["pair"]["proof"]))
        for venue in ("CMP","ATMP"):
            self.assertIn("18–32",engine.guidelines(venue,"outline"))
            self.assertIn("850–1500",engine.guidelines(venue,"review","introduction"))
            self.assertNotIn("18–32",engine.guidelines(venue,"investigate"))

    def test_abstract_words_counts_math_spans_and_band_exempts_over_175(self):
        self.assertEqual(lengths.MATH["abstract"], [110, 165])
        self.assertEqual(lengths.abstract_words("We prove $a = b + c$ for all $n \\ge 2$."), 6)
        self.assertEqual(lengths.abstract_words("Plain prose only."), 3)
        self.assertEqual(lengths.abstract_words(""), 0)
        self.assertIn("except abstracts exceeding 175 words", lengths.ADVICE)
        unit = dict(kind="abstract", paragraphs=["We prove $x^2 + y^2 = z^2$ holds."], claims=[])
        self.assertEqual(lengths.math_counts(unit, {})["words"], 4)
