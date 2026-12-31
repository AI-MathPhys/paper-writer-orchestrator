import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import manuscript_review as m
from pwo.common import read, write, Stop

TEXT = "A readout at the last deadline is insufficient."


class ManuscriptReview(unittest.TestCase):
    def test_evidence_after_disclosure_and_bibliography(self):
        for label in ("AI generation and scientific provenance","AI use statement"):
            tex = (r"\section{Discussion}Original." + r"\section*{" + label + r"}Private metadata."
                   r"\begin{thebibliography}{1}Listed entry.\end{thebibliography}"
                   r"\clearpage\appendix\section*{Guide to the appendices}Guide."
                   r"\section{Proof}Proof only in the appendix.")
            scientific=m.body(tex)
            self.assertIn("Original.",scientific)
            self.assertIn("Proof only in the appendix.",scientific)
            self.assertNotIn("Listed entry",scientific)
            self.assertNotIn("Private metadata",scientific)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        row = dict(finding="reset", reason="improves interpretation", placement="main")
        self.record = dict(signature="abc",sources={"1":"early result"}, votes={"opus":{"1":row}},
                           decisions={"1":dict(row,placement="companion")})
        self.items = m.inventory(self.record)
        self.calls = []

    def invoke(self, model, prompt, cwd, retry):
        self.calls.append(model)
        packet = json.loads(prompt.splitlines()[-1])
        if "Independent expansion" in prompt:
            row = dict(action="RESTORE", reason="Show time dependence")
        elif "Independent companion" in prompt:
            row = dict(action="FOLD", reason="Both answer the same question")
        else:
            row = dict(action="REVISE", reason="Add bound in appendix")
        return dict.fromkeys(packet["candidates"], row)

    def test_all_tracks_cache_and_binding(self):
        path = self.root/"work/retrospective/abc/retrospective.json"
        write(path,self.record)
        handoff = dict(sources=1,reviewed_parts=1,signature="abc",review_hash=m.fingerprint(self.record))
        write(self.root/"paper/main.tex",TEXT)
        with patch.object(m.agents,"invoke",side_effect=self.invoke):
            for track,mode in [("CMP","mixed"),("Nature","mixed"),("machine-learning","live")]:
                for _ in range(2):
                    tasks = m.gate(self.root,self.root,handoff,track,mode)
                    self.assertEqual(len(tasks),2)
                    self.assertEqual(read(self.root/"coverage.json")["status"],"REVISE")
            self.assertEqual(len(self.calls),9)
            write(self.root/"paper/main.tex",TEXT+" More.")
            m.gate(self.root,self.root,handoff,"CMP","mixed")
            self.assertEqual(len(self.calls),12)
            write(path,dict(self.record,votes={}))
            with self.assertRaises(Stop):
                m.gate(self.root,self.root,handoff,"CMP","mixed")

    def test_unsupported_split_missing_rows_and_silent_omissions(self):
        def check(row,role="coverage"):
            readers = {"expansion":{"a":{"action":"RESTORE"}},"companion":{"a":{"action":"FOLD"}}}
            m.validate(role,{"a":dict(row,reason="specific")},{"a":{}},TEXT,readers)
        for action in ("SPLIT","HOLD","OMIT"):
            with self.assertRaises(Stop):
                check(dict(action=action))
        with self.assertRaises(Stop):
            check(dict(action="SPLIT"),"companion")
        with self.assertRaises(Stop):
            m.validate("coverage",{},self.items,TEXT,{})
        check(dict(action="INCLUDE",quote=TEXT))
        check(dict(action="OMIT",rebuttal="The bound assumes full access."))
        check(dict(action="SPLIT",question="Q",claim="A",evidence="B",independence="C"),"companion")

    def test_strategic_plan_retains_dissent(self):
        plan = dict(plan=dict(placements={"s1":["EXCLUDE","incomplete controls"]}),
                    sources={"s1":"trial"},retained={},
                    dissent={"s1":{"opus":["SUPPLEMENT","show the null result"]}})
        items = m.inventory(self.record,plan)
        self.assertEqual(set(items),{"1-chair","1-opus","plan-s1","vote-s1-opus"})
        self.assertEqual(items["vote-s1-opus"]["reason"],"show the null result")

    def test_dead_text_cannot_be_evidence(self):
        tex = "Body\n% "+TEXT+"\n"+r"\iffalse "+TEXT+r"\fi \end{document} "+TEXT
        with self.assertRaises(Stop):
            m.validate("coverage",{"a":dict(action="INCLUDE",quote=TEXT,reason="covered")},{"a":{}},
                       m.body(tex),{r:{"a":{"action":"FOLD"}} for r in ("expansion","companion")})

    def test_modes_and_batching(self):
        with patch.object(m.agents,"invoke",side_effect=self.invoke):
            for mode in ("example","fixture"):
                self.assertEqual(m.review(self.root,TEXT,self.items,"ML",mode)["status"],"EXAMPLE")
            self.assertEqual(m.review(self.root,TEXT,{},"ML","live")["status"],"NO_HISTORY")
            self.assertFalse(self.calls)
            items = {str(i):dict(source=str(i)) for i in range(21)}
            report = m.review(self.root,TEXT,items,"ML","codex-only")
            self.assertEqual(len(report["tasks"]),21)
            self.assertEqual(len(self.calls),6)
            self.assertNotIn("opus",self.calls)
