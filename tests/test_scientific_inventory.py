import hashlib
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from pwo import manuscript_review as review, scientific_inventory as inventory
from pwo.common import Stop, read, write


TABLE = r"\begin{table}\caption{Series}\begin{tabular}{cc}0.1 & 0.2\\0.3 & 0.4\\0.5 & 0.6\end{tabular}\end{table}"
TEXT = "The bound holds for every distribution."
TEX = (r"\section{Introduction}"+TEXT+TABLE+r"\section*{AI use statement}"+TABLE+
       r"\appendix\section{Proofs}The proof assumes a common distribution."
       r"\subsection{Sensitivity}A repeated comparison."+TABLE.replace("Series","New title"))


class ScientificInventory(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        write(self.root/"paper/main.tex",TEX)
        self.calls = []

    def answer(self, model, role, task, prompt, cwd, retry):
        packet = json.loads(prompt.splitlines()[-1])
        self.calls.append((model,packet))
        self.assertLess(len(prompt.encode()), 210_000)
        if "alerts" in packet:
            issues = []
            if "S001" in packet["sections"] and "S002" in packet["sections"]:
                issues = [dict(sections=["S001","S002"],task="State the common law assumption.")]
            return dict(issues=issues,alerts={k:dict(reason="Identical comparison.",
                        task="Use a single table.") for k in packet["alerts"]})
        return {k:dict(quote=v["text"].strip()[:22], task="", reason="Necessary derivation.",
                       assumptions="Common law", limits="Finite support", evidence="Proof",
                       claim="Sharp bound", contribution="Scope of main result", target_words=v["source_words"])
                for k,v in packet["sections"].items()}

    def test_offline_never_uses_a_provider_or_treats_a_match_as_a_verdict(self):
        with patch("pwo.agents.invoke",side_effect=AssertionError):
            data = inventory.inspect(TEX,"CMP")
            self.assertEqual(data["alerts"]["A001"]["objects"], ["table-1","table-2"])
            self.assertEqual(list(data["supplement"]["sections"]), ["S002","S003"])
            self.assertEqual(data["status"], "OFFLINE")
            self.assertEqual(data["manuscript"],hashlib.sha256(TEX.encode()).hexdigest())
            self.assertEqual(review.gate(self.root,self.root,None,"CMP","example",references={}),[])
            saved = read(self.root/"scientific-inventory.json")
            self.assertEqual(saved,dict(data,decisions={}))
            changed = TEX.replace("0.6","0.7",1)
            self.assertFalse(inventory.inspect(changed,"CMP")["alerts"])

    def test_mixed_and_codex_only_block_unresolved_findings_on_all_tracks(self):
        with patch("pwo.agents.assigned_call",side_effect=self.answer), \
                patch("pwo.publications.audit",return_value=[]), \
                patch("pwo.framing.gate",return_value=[]), patch("pwo.prose.review",return_value=[]):
            for track,mode in [("machine-learning","live"),("nature-portfolio","mixed"),
                               ("ATMP","mixed"),("CMP","codex-only")]:
                for _ in range(2):
                    tasks = review.gate(self.root,self.root,None,track,mode,references={})
                    self.assertIn("single table",tasks[0])
                    self.assertIn("common law",tasks[1])
                    self.assertEqual(read(self.root/"coverage.json")["status"],"REVISE")
                    data = read(self.root/"scientific-inventory.json")
                    self.assertEqual(data["supplement"]["sections"],data["supplement"]["targets"])
                    self.assertEqual(data["status"],"REVISE")
            self.assertEqual(len(self.calls),8)
            self.assertEqual([m for m,_ in self.calls][-2:],["astra-math","astra-math"])
            self.assertEqual((self.root/"paper/main.tex").read_text(),TEX)

    def test_tamper_detection_and_binding(self):
        coverage = review.review(self.root,TEX,{},"CMP","mixed")
        with patch("pwo.agents.assigned_call",side_effect=self.answer):
            inventory.audit(self.root,self.root,TEX,coverage,semantic=True)
            path = next((self.root/"work/scientific-inventory").glob("*.json"))
            write(path,dict(read(path),rows={}))
            with self.assertRaisesRegex(Stop,"Changed"):
                inventory.audit(self.root,self.root,TEX,coverage,semantic=True)
            with self.assertRaisesRegex(Stop,"different manuscript"):
                inventory.audit(self.root,self.root,TEX+" changed",coverage,semantic=False)

    def test_merge_requires_one_canonical_included_record(self):
        rows = dict(a=dict(action="INCLUDE",quote=TEXT,reason="Same result"),
                    b=dict(action="MERGE",canonical="a",reason="Same experiment and split"))
        items = {k:dict(finding="same",source=k) for k in rows}
        readers = {role:dict.fromkeys(rows,dict(action="PASS")) for role in ("expansion","companion")}
        review.validate("coverage",rows,items,TEX,readers)
        catalog, texts = inventory._catalog(TEX,"CMP")
        data = inventory._dispositions(dict(candidates=items,coverage=rows),texts,catalog["entries"])
        self.assertEqual(data["b"]["canonical"],"a")
        self.assertEqual(data["a"]["disposition"],"MAIN")
        for target in ("b","invented"):
            rows["b"]["canonical"] = target
            with self.assertRaises(Stop):
                review.validate("coverage",rows,items,TEX,readers)

    def test_budget_and_objections_require_source_evidence(self):
        text = dict(a=dict(text="A bound",disposition="SUPPLEMENT",source_words=2))
        reply = dict(claim="bound",assumptions="finite",limits="binary",quote="A bound",contribution="limit",
                     task="",reason="Repetition.",target_words=1,evidence="Proof")
        with self.assertRaises(Stop):
            inventory._validate_notes(dict(a=reply),text)
        reply["task"]="Refer to the first proof."
        inventory._validate_notes(dict(a=reply),text)
        with self.assertRaises(Stop):
            inventory._validate_notes(dict(a=dict(reply,quote="Invented")),text)
        with self.assertRaises(Stop):
            inventory._validate_review(dict(alerts={},issues=[]),{},{"A":{}})
        with self.assertRaises(Stop):
            inventory._validate_review(dict(alerts={},issues=[dict(sections=["fake"],task="Revise")]),text,{})

    def test_supplement_maps_only_explicit_proof_dependencies(self):
        tex = (r"\section{Bound}\begin{theorem}\label{t}Bound.\end{theorem}"
               r"\appendix\section{Proof}\begin{proof}Proof of \ref{t}.\end{proof}")
        record = inventory.inspect(tex,"ATMP")
        self.assertEqual(record["entries"]["S002"]["references"],["t"])
        self.assertEqual(record["objects"]["theorem-1"]["labels"],["t"])
        self.assertEqual(record["entries"]["S002"]["objects"],["proof-1"])

    def test_long_articles_compare_distant_sections(self):
        tex = "".join(r"\section{Result}Evidence " + str(i) for i in range(203))
        with patch("pwo.agents.assigned_call",side_effect=self.answer):
            data, texts = inventory._catalog(tex,"nature-portfolio")
            inventory._review(self.root,data,texts,"mixed")
        self.assertEqual(len(data["notes"]),203)
        self.assertTrue(any("alerts" in p and {"S001","S203"} <= p["sections"].keys() for _,p in self.calls))

    def test_paged_review_preserves_verbatim_evidence(self):
        article = "Background evidence.\n"*13000 + TEXT
        seen = []
        def invoke(model,prompt,cwd,retry):
            packet = json.loads(prompt.splitlines()[-1])
            self.assertNotIn(article,prompt)
            if "page_id" in packet:
                seen.append(model)
                return dict(page_id=packet["page_id"],notes="Read.",concerns=[],passages=[packet["text"][-50:]])
            self.assertIn(TEXT,packet["manuscript"])
            if "Independent expansion" in prompt:
                return dict(a=dict(action="COVERED",reason="Text included."))
            if "Independent companion" in prompt:
                return dict(a=dict(action="HOLD",reason="Shared evidence."))
            return dict(a=dict(action="INCLUDE",reason="Clear.",quote=TEXT))
        with patch("pwo.agents.invoke",side_effect=invoke):
            data = review.review(self.root,article,dict(a=dict(source="trial")),"CMP","mixed")
        self.assertEqual(data["status"],"PASS")
        self.assertEqual(set(seen),{"astra","opus","astra-math"})
