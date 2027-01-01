import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from pwo import agents, audience, skim
from pwo.common import Stop, digest, manifest, read, write


TEX = r"""\title{Two routes to a common endpoint}
\author{PRIVATE_BYLINE}
\begin{document}
\begin{abstract}The abstract reports two feasible routes.\end{abstract}
\includegraphics{opening.png}
\section{Introduction}The opening explains the uncertainty.
\section{Results}The longer route requires less information.
\begin{theorem}Both routes terminate on finite maps.\end{theorem}
\begin{proof}PROOF_ONLY. \begin{lemma}DERIVED_ONLY.\end{lemma}\end{proof}
\textit{Proof.} INLINE_PROOF_ONLY.\par
\begin{figure}\includegraphics{map.png}
\caption{One route requires fewer measurements.}\end{figure}
\section{Discussion}The discussion limits the result to finite maps.
% PRIVATE_COMMENT
\iffalse PRIVATE_DRAFT \fi
\appendix
\section{Details}SUPPLEMENT_ONLY.
\begin{figure}\includegraphics{more.png}\caption{More routes.}\end{figure}
\end{document}PRIVATE_AFTER"""
ANCHOR = "The longer route requires less information."


def account(quote):
    return dict(before="A route required complete information.",result="A shortcut for finite maps.",
                consequence="Fewer measurements.",limits="Only finite maps.",confidence="MEDIUM",
                recall="Reach an endpoint without knowing the entire map.",quote=quote)


def picture(path, color):
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.new("RGB",(6,6),color).save(path)


class Audience(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.paper = self.root/"paper/main.tex"
        self.out = self.root/"review"
        write(self.paper,TEX)
        for name,color in zip(("opening","map","more","page-1"),("red","blue","green","black")):
            picture(self.paper.parent/(name+".png"),color)
        self.calls = {}
        self.diagnosis = "CLEAR"
        self.enterContext(patch.object(agents,"assigned_call",side_effect=self.answer))

    def answer(self, model, role, task, prompt, cwd, retry):
        name = task["stage"].removeprefix("audience-")
        data = json.loads(prompt.splitlines()[-1])
        self.assertNotIn("PRIVATE",prompt)
        self.calls[name] = (model,data,manifest(cwd))
        if name=="chair":
            self.assertEqual(role,"alignment")
            self.assertEqual(manifest(cwd),{})
            changes = self.diagnosis in ("COMMUNICATION","UNDERUSED")
            return dict(account(ANCHOR),diagnosis=self.diagnosis,distinction="Only one route saves information.",
                        reason="The reader has enough context.",recommendation="Check scope.",
                        tasks=["Clarify the Results comparison."] if changes else [],
                        comparisons={k:dict(status="LOSS" if changes else "MATCH",
                                            reason="The specific comparison.",quote=ANCHOR)
                                     for k in data["readers"]})
        self.assertEqual(role,"reader")
        self.assertEqual(set(data),{"track","text","images","unavailable"})
        self.assertEqual(list(manifest(cwd).values()),list(data["images"].values()))
        self.assertTrue(all(f.startswith("page-") and f.endswith(".png") for f in manifest(cwd)))
        return dict(account(data["text"].splitlines()[0]),images_seen=list(data["images"]))

    def audit(self, mode="codex-only"):
        return audience.audit(self.root,self.out,self.paper.read_bytes().decode(),"machine-learning",mode,
            dict(thesis="A scientific intent",history="PRIVATE_HISTORY",writing_preferences="PRIVATE_STYLE"),
            paper=self.paper)

    def test_disjoint_evidence_and_image_receipts(self):
        before = manifest(self.paper.parent)
        report = self.audit()
        self.assertEqual(report,read(self.out/"audience-review.json"))
        self.assertEqual(report["manuscript"],digest(self.paper))
        self.assertEqual(manifest(self.paper.parent),before)
        self.assertEqual(set(self.calls),set(audience.LENSES)|{"chair"})
        self.assertEqual(report["status"],"PASS")
        self.assertTrue(all(agents.family(m)=="codex" for m,_,_ in self.calls.values()))
        self.assertEqual(self.calls["chair"][1]["intent"],dict(thesis="A scientific intent"))
        self.assertEqual(self.calls["chair"][1]["readers"],report["readers"])
        self.assertEqual(self.calls["title"][1]["text"],"Two routes to a common endpoint")
        self.assertEqual(self.calls["figures"][1]["text"],
                         "The abstract reports two feasible routes.\nOne route requires fewer measurements.")
        for role,expected in dict(title=["opening"], figures=["figure-1"], statements=[], adjacent=[],
                                  main=["opening","figure-1"],expert=["opening","figure-1","supplement-1"]).items():
            self.assertEqual(list(self.calls[role][1]["images"]),expected)
        self.assertNotIn("SUPPLEMENT_ONLY",self.calls["main"][1]["text"])
        self.assertIn("SUPPLEMENT_ONLY",self.calls["expert"][1]["text"])
        statements = self.calls["statements"][1]["text"]
        self.assertIn("Both routes terminate",statements)
        self.assertNotIn("_ONLY",statements)
        self.assertNotIn("opening",statements)
        adjacent = self.calls["adjacent"][1]["text"]
        self.assertIn("opening explains",adjacent)
        self.assertIn("discussion limits",adjacent)
        self.assertNotIn(ANCHOR,adjacent)
        self.assertNotIn("SUPPLEMENT_ONLY",adjacent)
        self.calls.clear()
        self.assertEqual(self.audit(),report)
        self.assertEqual(self.calls,{})
        picture(self.paper.parent/"map.png","yellow")
        self.audit()
        self.assertTrue({"main","expert","figures"}<=self.calls.keys())
        self.assertFalse({"title","statements","adjacent"} & self.calls.keys())

    def test_offline_inventory_never_renders_or_invokes_a_reviewer(self):
        with patch.object(audience,"_images",side_effect=AssertionError):
            for mode in ("offline","fixture","example"):
                report = self.audit(mode)
                self.assertEqual(report["status"],"NOT CHECKED")
                self.assertEqual(report["route"],"KEEP")
                self.assertEqual(report["views"]["title"]["unchecked"],["opening"])
                self.assertEqual(report["tasks"],[])
                self.assertEqual(report["readers"],{})
        self.assertEqual(self.calls,{})

    def test_missing_assets_do_not_leak_manuscript_pages(self):
        picture(self.root/"outside.png","black")
        for name in ("../outside.png","main.pdf","missing.png","page-1.png"):
            write(self.paper,TEX.replace("map.png",name))
            report = self.audit()
            self.assertEqual(report["status"],"ADVISORY")
            self.assertEqual(report["views"]["figures"]["unavailable"],["figure-1"])
            self.assertEqual(self.calls["figures"][2],{})
            self.assertIn("One route requires",self.calls["figures"][1]["text"])

    def test_source_mismatch_and_receipt_tampering_stop_the_review(self):
        with self.assertRaisesRegex(Stop,"matching manuscript"):
            audience.audit(self.root,self.out,TEX+" ","CMP","mixed",{},paper=self.paper)
        self.audit()
        path = next((self.root/"work/revision-readings/audience-title").glob("*.json"))
        row = read(path)
        row["answer"]["result"] = "A different result."
        write(path,row)
        with self.assertRaisesRegex(Stop,"Changed review receipt"):
            self.audit()

    def test_routing_is_bounded_to_editorial_work(self):
        for diagnosis,route,status in (("COMMUNICATION","EDIT","REVISE"),("UNDERUSED","CONSOLIDATE","REVISE"),
                                       ("LIMITATION","REASSESS","ADVISORY")):
            self.diagnosis = diagnosis
            write(self.paper,TEX.replace("the uncertainty","the uncertainty in "+diagnosis))
            report = self.audit("mixed")
            self.assertEqual(report["route"],route)
            self.assertEqual(report["status"],status)
            self.assertEqual(bool(report["tasks"]),status=="REVISE")
            self.assertEqual(report["confidence"],"MEDIUM")
            self.assertEqual(self.calls["chair"][0],"opus")
            self.assertFalse((self.root/"research").exists())

    def test_reject_unseen_quotes_images_or_missing_comparisons(self):
        for i,(name,change,message) in enumerate((
                ("title",dict(quote=ANCHOR),"quotation"), ("figures",dict(images_seen=[]),"figure IDs"),
                ("chair",dict(quote="Invented evidence from nowhere."),"quotation"),
                ("chair",dict(comparisons={}),"every completed reader"),
                ("chair",dict(tasks=["Investigate a third route."]),"editorial task"))):
            def invalid(model,role,task,prompt,cwd,retry):
                answer = self.answer(model,role,task,prompt,cwd,retry)
                if task["stage"]=="audience-"+name:
                    answer.update(change)
                return answer
            with self.subTest(name=name,change=change),patch.object(agents,"assigned_call",side_effect=invalid), \
                    self.assertRaisesRegex(Stop,message):
                write(self.paper,TEX.replace("abstract reports",f"abstract {i} reports"))
                self.audit()

    def test_nature_opening_and_optional_math(self):
        raw = r"""\title{Two routes to a common endpoint}\begin{document}
\lettrineabstract{The \emph{abstract} names a route.}
\normalsize Here is the opening.
\section*{Results}The longer route requires less information.
\section*{Discussion}The payoff is real.
\section*{Methods}METHODS_ONLY
\section*{Supplementary Information}SUPPLEMENT_ONLY
\end{document}"""
        write(self.paper,raw)
        report = self.audit()
        self.assertEqual(report["status"],"PASS")
        self.assertNotIn("statements",self.calls)
        self.assertEqual(report["views"]["statements"]["status"],"NOT APPLICABLE")
        self.assertIn("Here is the opening.",self.calls["adjacent"][1]["text"])
        self.assertIn("payoff",self.calls["adjacent"][1]["text"])
        self.assertNotIn("_ONLY",self.calls["adjacent"][1]["text"])
        self.assertNotIn("SUPPLEMENT_ONLY",self.calls["main"][1]["text"])
        self.assertEqual(self.calls["title"][2],{})

    def test_detached_imports_only_use_manifested_images(self):
        snap = self.root/"snapshot"
        self.paper = snap/"paper/main.tex"
        write(self.paper,TEX)
        write(snap/"manuscript.json",{})
        picture(snap/"narrative/opening.png","red")
        picture(snap/"narrative/figure.png","blue")
        picture(snap/"pages/page-1.png","black")
        write(self.root/"inputs.json",dict(snapshot=manifest(snap)))
        report = self.audit()
        self.assertEqual(list(report["views"]["title"]["images"]),["opening"])
        self.assertEqual(list(report["views"]["figures"]["images"]),["figure-1"])
        self.assertEqual(report["views"]["expert"]["unavailable"],["supplement-1"])
        picture(snap/"narrative/figure.png","black")
        report = self.audit()
        self.assertEqual(report["views"]["figures"]["unavailable"],["figure-1"])
        self.assertEqual(self.calls["figures"][2],{})

    def test_graphical_abstract_before_text_and_anonymous_title(self):
        tex = TEX.replace(r"\includegraphics{opening.png}","").replace(
            r"\begin{abstract}",r"\begin{graphicalabstract}\includegraphics{opening.png}"
            r"\end{graphicalabstract}\begin{abstract}").replace("endpoint}",r"endpoint\thanks{PRIVATE_CREDIT}}")
        write(self.paper,tex)
        report = self.audit()
        self.assertEqual(self.calls["title"][1]["text"],"Two routes to a common endpoint")
        self.assertEqual(list(report["views"]["title"]["images"]),["opening"])

    def test_embedded_or_inline_images_are_detached(self):
        raw = TEX.replace(r"\includegraphics{opening.png}",r"\pwoGraphic{opening}").replace(
            r"\includegraphics{map.png}",r"\begin{tikzpicture}HIDDEN_DRAWING\end{tikzpicture}")
        write(self.paper,raw)
        write(self.paper.with_suffix(".pdf"),"Synthetic article PDF.")
        def restore(tex,key,target):
            self.assertEqual(key,"opening")
            write(target,"Only an embedded drawing.")
        def render(work,item,target):
            if item.suffix==".pdf":
                self.assertEqual(item.read_text(),"Only an embedded drawing.")
            picture(target,"orange")
        def crop(pdf,count,targets):
            self.assertEqual(list(targets),["figure-1"])
            picture(targets["figure-1"],"blue")
            return {"figure-1":dict(top=110)}
        with patch("pwo.embedded.restore",side_effect=restore),patch("pwo.revision_visual._png",side_effect=render), \
                patch("pwo.inline_figures.render",side_effect=crop):
            report = self.audit()
        self.assertEqual(report["status"],"PASS")
        self.assertEqual(len(self.calls["title"][2]),1)
        self.assertEqual(len(self.calls["figures"][2]),1)
        self.assertNotIn("HIDDEN_DRAWING",self.calls["figures"][1]["text"])

    def test_skim_receipt_depends_on_image_bytes_even_with_identical_prompt(self):
        path = self.paper.parent/"map.png"
        with patch.object(agents,"assigned_call",return_value=dict(ok=True)) as transport:
            for color in ("red","blue","blue"):
                picture(path,color)
                skim.call(self.root,"astra","reader","test","Read",{}, {},lambda r:None,images=[path])
        self.assertEqual(transport.call_count,2)
