import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import prose
from pwo.common import Stop, read, write
from pwo.formal import fingerprint


class Prose(unittest.TestCase):
    def test_abstract_guidance_for_drafting_and_final_reading(self):
        guidance = prose.agents.abstract_guidance()
        for phrase in ("150 words","scientific topic","unresolved question","concrete implication",
                       "one continuous argument","one step beyond the finding",
                       "what is still unknown","For a tradeoff","details specific to one example"):
            self.assertIn(phrase,guidance)
        for role in ("abstract","writer","write","polish","layout-writer"):
            self.assertIn(guidance,prose.agents.manuscript_tone(role))
        for track in ("CMP","ATMP","nature-portfolio","machine-learning"):
            text = "An opening sentence about the field."
            with patch.object(prose.agents,"assigned_call",return_value=dict(
                    quote=text,assessment="Missing gap",task="Explain what remains unresolved.")) as call:
                issues = prose.review(self.root,self.root,r"\begin{abstract}"+text+r"\end{abstract}",track,"mixed")
                prompt = call.call_args.args[3]
                self.assertIn(guidance,prompt)
                self.assertIn("forward-looking implication",prompt)
                self.assertIn("state the gap from the opening alone",prompt)
                self.assertIn("the example obscures the principle",prompt)
                self.assertIn("request a concrete rewrite",prompt)
                self.assertEqual(json.loads(prompt.splitlines()[-1])["word_count"],len(text.split()))
                self.assertIn("Explain what remains unresolved",issues[0])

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

    def test_opening_and_close_follow_final_abstract_across_tracks(self):
        guide = prose.agents.framing_guidance()
        for role in ("writer","write","introduction","conclusion","abstract","alignment"):
            self.assertIn(guide,prose.agents.manuscript_tone(role))
        for track,template in (
                ("CMP",r"\begin{abstract}Claim.\end{abstract}\section{Introduction}Gap.\section{Bound}Scope."),
                ("ATMP",r"\begin{abstract}Claim.\end{abstract}\section{Introduction}Gap.\section{Interpretation and discussion}Scope."),
                ("nature-portfolio",r"\lettrineabstract{Claim.}\end{minipage}\normalsize Gap.\section*{Results}Data.\section*{Discussion}Scope.\section*{Methods}Setup."),
                ("machine-learning",r"\begin{abstract}Claim.\end{abstract}\section{Introduction}Gap.\section{Discussion}Scope.")):
            def respond(model,role,task,prompt,cwd,retry):
                data=json.loads(prompt.splitlines()[-1])
                return dict(quote=data["assigned"],assessment="Aligned.",task="")
            with patch.object(prose.agents,"assigned_call",side_effect=respond) as call:
                self.assertFalse(prose.review(self.root,self.root,template,track,"mixed"))
                packets=[json.loads(c.args[3].splitlines()[-1]) for c in call.call_args_list]
                assigned={p["assigned"]:p["framing_context"] for p in packets if "framing_context" in p}
                self.assertEqual(len(assigned),2)
                self.assertTrue(all(ctx["abstract"]=="Claim." for ctx in assigned.values()))
                self.assertIn("Gap.",next(v for k,v in assigned.items() if "Scope." in k)["opening"])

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

    def test_nature_supplementary_guide_is_reviewed_after_metadata(self):
        tex = (r"\section*{Results}Results text.\section*{AI use statement}Metadata."
               r"\begin{thebibliography}{1}Refs.\end{thebibliography}\clearpage\appendix"
               r"\write16{PWO-SECTION:supplementary:\thepage}Reason for the extra comparisons."
               r"\makeatletter\tableofcontents\clearpage\section{Controls}Check the assumptions.")
        parts = prose.sections(tex)
        self.assertIn("Reason for the extra comparisons.",parts["2. Guide to the appendices"])
        self.assertIn("Check the assumptions.",parts["3. Controls"])
        self.assertNotIn("Metadata",str(parts))

    def test_appendix_introduction_gets_standalone_review(self):
        tex = (r"\section{Discussion}Main argument.\clearpage\appendix"
               r"\section*{Guide to the appendices}The argument begins with the special case."
               r"\section{Case}The parameters are fixed in this case.")
        def respond(model,role,task,prompt,cwd,retry):
            packet=json.loads(prompt.splitlines()[-1])
            if "Guide to" in packet["section"]:
                self.assertFalse(packet["previous"])
                self.assertIn("parameters",packet["supporting_sections"][0]["opening"])
                self.assertIn("standalone introduction",prompt)
                return dict(quote="The argument begins with the special case.",assessment="No link.",task="Recall the result.")
            return dict(quote=packet["assigned"],assessment="Connected.",task="")
        with patch.object(prose.agents,"assigned_call",side_effect=respond):
            tasks=prose.review(self.root,self.root,tex,"CMP","mixed")
            self.assertIn("Recall the result.",tasks[0])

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
