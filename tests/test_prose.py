import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import prose
from pwo.common import Stop, read, write
from pwo.formal import fingerprint


class Prose(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_math_and_attribution_stay_locked(self):
        s = (r"\begin{theorem}For $d>1$, the cost grows.\end{theorem}"
             r"By \cite{proof} this gives \[x=y\] and $r=1$.")
        masked, spans = prose.protect(s)
        self.assertEqual(len(spans),4)
        self.assertEqual(prose.restore(s,masked),s)
        for wrong in (masked.replace("@1@",""),masked+"@2@",masked.replace("@2@","@3@"),
                      masked+r"\input{bad}",masked+" Why now?",masked+" $d$"):
            with self.assertRaises(Stop):
                prose.restore(s,wrong)
        with self.assertRaises(Stop):
            prose.restore(r"\noindent Text","@1@Text")

    def test_rewrite_receipt(self):
        data = {"a":"The cap is $n$."}
        with patch.object(prose.agents,"assigned_call",return_value={"a":"We cap the sample at @1@."}) as call:
            for _ in range(2):
                _, edits, key = prose.propose(self.root,"methods",{},data)
                self.assertEqual(prose.restore(data["a"],edits["a"]),"We cap the sample at $n$.")
            call.assert_called_once()
            receipt = self.root/"work/prose"/(key+".json")
            write(receipt,dict(read(receipt),edits={}))
            with self.assertRaises(Stop):
                prose.propose(self.root,"methods",{},data)

    def test_nature_opening_and_supplement(self):
        tex = (r"\begin{document}\lettrineabstract{Summary}\end{minipage}\normalsize Opening."
               r"\section*{Results}Comparison.\section*{Discussion}Meaning.\section*{Methods}Samples."
               r"\begin{thebibliography}{1}Prior study\end{thebibliography}\appendix"
               r"\section{Checks}Sensitivity.\section*{AI generation and scientific provenance}Records.")
        parts = prose.sections(tex)
        self.assertEqual(parts["abstract"],"Summary")
        self.assertEqual(parts["introduction"],"Opening.")
        self.assertIn("Sensitivity.",parts["4. Checks"])
        self.assertNotIn("Prior study",str(parts))
        self.assertNotIn("Records.",str(parts))

    def test_material_gap_and_neighbor_invalidation(self):
        tex = (r"\begin{abstract}A claim.\end{abstract}\section{Introduction}A motivation."
               r"\section{Results}First. Second.\caption{A contrast.}\section{Outlook}Implication."
               r"\appendix\section{Details}\begin{proof}A derivation.\end{proof}")
        def respond(model,role,task,prompt,cwd,retry):
            packet = json.loads(prompt.splitlines()[-1])
            assigned = packet["assigned"]
            if "First." in assigned:
                self.assertIn("motivation",packet["previous"])
                self.assertIn("Implication",packet["following"])
                self.assertIn(r"\caption",assigned)
            return dict(quote=assigned,assessment="Checks the argument.",
                        task="Motivate step two." if "First." in assigned else "")
        with patch.object(prose.agents,"assigned_call",side_effect=respond) as call:
            for _ in range(2):
                tasks = prose.review(self.root,self.root,tex,"machine-learning","mixed")
                self.assertIn("2. Results",tasks[0])
                report = read(self.root/"prose-review.json")
                self.assertEqual(report["manuscript"],fingerprint(tex))
                self.assertEqual(report["status"],"REVISE")
            self.assertEqual(call.call_count,5)
            revised = tex.replace("First. Second.","The first step enables the second.")
            self.assertEqual(prose.review(self.root,self.root,revised,"machine-learning","mixed"),[])
            self.assertEqual(call.call_count,8)
            self.assertEqual(read(self.root/"prose-review.json")["status"],"PASS")

    def test_review_requires_evidence(self):
        with patch.object(prose.agents,"assigned_call",return_value=dict(quote="Absent",assessment="Fine",task="")) as call:
            for mode in ("example","fixture"):
                self.assertEqual(prose.review(self.root,self.root,"Text","CMP",mode),[])
            call.assert_not_called()
            with self.assertRaises(Stop):
                prose.review(self.root,self.root,"Text","CMP","codex-only")
            self.assertFalse((self.root/"prose-review.json").exists())
