import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from pwo import revision, revision_text, prose, intake_review, skim, layout
from pwo.common import Stop, read, write, digest


TEX = r"""\documentclass{article}
\title{The \emph{finite} limit}
\author{An Author}
\newcommand{\X}{x}
\begin{document}
\begin{abstract}An approved summary.\end{abstract}
\section{Introduction}
The uniform case is open.
\section{Construction}
The obstruction motivates the bound.

\begin{theorem}\label{thm:a}Some inputs have cost $2$.\end{theorem}
\begin{proof}Calculate the cost by addition.\end{proof}

The estimate explains the second step.

\begin{corollary}\label{cor:b}This also applies to $x$.\end{corollary}
\begin{proof}Apply Theorem~\ref{thm:a} to $x$.\end{proof}

\section{Discussion}
The result for some inputs is consequential. See Corollary~\ref{cor:b}.
\begin{thebibliography}{1}\bibitem{k}An author.\end{thebibliography}
\appendix
\section{Estimates}
A useful illustration.
\end{document}
"""


class Revision(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.tex = self.base/"main.tex"
        self.target = self.base/"out"
        self.tex.write_bytes(TEX.replace("\n","\r\n").encode())
        self.start = self.tex.read_bytes()
        self.plan = dict(mode="targeted",track="mathematical-physics",sections=["@supplement"])

    def test_appendix_only_source_fidelity(self):
        details = revision.inspect(self.tex)
        self.assertIn("supplement/estimates",details["sections"])
        for track in revision.policies.TRACKS:
            plan = dict(self.plan,track=track,sha256=details["sha256"],assets=details["assets"],
                        changes=[dict(section="supplement/estimates",before="A useful illustration.",
                                      after="An illustration of the estimate.")])
            target = self.target/track
            result = revision.revise(self.tex,target,plan)
            self.assertEqual(result["status"],"PASS")
            self.assertEqual(result["checks"]["scientific_comparison"],"NOT CHECKED")
            self.assertEqual((target/"paper/main.tex").read_bytes(),
                             self.start.replace(b"A useful illustration.",b"An illustration of the estimate."))
            self.assertEqual(self.tex.read_bytes(),self.start)
            self.assertIn("abstract",result["protected"])
            self.assertEqual(revision.verify(target),result)
            write(target/"paper/main.tex","Tampered")
            with self.assertRaises(Stop):
                revision.verify(target)

    def test_grand_tensor_revision_preserves_only_the_author_override(self):
        from pwo import provenance
        pub = dict(mode="ai-only",programme="Grand Tensor Theory")
        authors = ["Grand Tensor AI", "Aurelien Pelissier"]
        source = self.base/"draft/paper/main.tex"
        metadata = "alphaxiv/metadata.json"
        tex = TEX.replace(r"\author{An Author}",r"\author{"+provenance.byline(pub=pub)+"}\n"
                          +r"\hypersetup{pdfauthor={"+provenance.pdf_author(pub=pub)+"}}")
        write(source,tex.replace(r"\begin{thebibliography}",provenance.disclosure_heading(pub=pub)
                                 +"\n"+r"\begin{thebibliography}"))
        write(self.base/"draft"/metadata,dict(authors=authors,abstract="Previous abstract"))
        revision.revise(source,self.target,self.plan)
        self.assertEqual(read(self.target/metadata),dict(authors=authors))
        write(self.target/metadata,dict(authors=[]))
        with self.assertRaisesRegex(Stop,"alphaXiv"):
            revision.verify(self.target)

    def test_previous_keeps_approved_locks_until_explicitly_replaced(self):
        first = revision.revise(self.tex,self.target,dict(self.plan,locked=["abstract"],
            protected_text=["A useful illustration."],style={"palette":"navy"}))
        plan = dict(self.plan,previous=str(self.target),locked=[],protected_text=[],
                    changes=[dict(section="supplement/estimates",before="useful",after="helpful")])
        prior = self.target/"paper/main.tex"
        with self.assertRaises(Stop):
            revision.revise(prior,self.base/"v2",plan)
        with self.assertRaises(Stop):
            revision.revise(prior,self.base/"v2",dict(plan,changes=[],sections=["abstract"]))
        second = revision.revise(prior,self.base/"v2",dict(plan,replace_locks="Approved appendix edit."))
        self.assertEqual(second["preferences"]["style"],first["preferences"]["style"])
        self.assertEqual(second["replaced_locks"],"Approved appendix edit.")
        self.assertEqual(second["parent"],first["seal"])

    def test_protected_source_and_scope(self):
        with self.assertRaises(Stop):
            revision.revise(self.tex,self.target,dict(self.plan,sha256="wrong"))
        for old,new in (("approved","new"),("An Author","New Author"),("open.","closed."),
                        ("A useful","Some"),(r"\X",r"\Y"),("illustration.",r"version.\label{new}")):
            other = self.base/"new.tex"
            other.write_bytes(self.start.replace(old.encode(),new.encode()))
            with self.assertRaises(Stop):
                revision.revise(self.tex,self.target,self.plan,candidate=other)
            self.assertFalse(self.target.exists())
        with self.assertRaises(Stop):
            revision.revise(self.tex,self.target,dict(self.plan,locked=["@supplement"]))

    def test_scope_semantics_even_without_notation_changes(self):
        for a,b in (("some","all"),("finite","infinite"),("necessary","sufficient"),
                    ("associated","causal"),("may","must"),("conditional","unconditional"),
                    ("observational","prospective"),("a","a unique"),("2","3")):
            old,new = [r"This applies to "+x+r" inputs $x$." for x in (a,b)]
            with self.assertRaises(Stop):
                prose.restore(old,prose.protect(new)[0])
            with self.assertRaises(Stop):
                layout.preserve([old],[new])
            with self.assertRaises(Stop):
                intake_review.polish(old,dict(changes=[dict(before=old,after=new)]))

    def test_new_theorem_then_stronger_result_rechecks_transitive_support(self):
        block = r"\begin{lemma}\label{lem:new}An identity.\end{lemma}\begin{proof}Expand both sides.\end{proof}"
        plan = dict(self.plan,mode="integrate",sections=["construction"],
                    changes=[dict(section="construction",before="The obstruction",after=block+"\nThe obstruction")])
        first = revision.revise(self.tex,self.target,plan)
        self.assertEqual(first["impact"]["added"],["lem:new"])
        self.assertEqual(first["impact"]["changed"],[])
        second = revision.revise(self.target/"paper/main.tex",self.base/"v2",
            dict(plan,previous=str(self.target),changes=[
               dict(section="construction",before="cost $2$",after="cost $3$"),
               dict(section="construction",before="by addition.",after="by direct summation.")]))
        self.assertEqual(second["impact"]["changed"],["thm:a"])
        self.assertEqual(second["impact"]["recheck"],["cor:b","thm:a"])
        self.assertIn("discussion",second["impact"]["affected"])
        self.assertEqual(second["parent"],first["seal"])
        self.assertEqual(revision.verify(self.target),first)

    def test_lost_proof_and_dangling_labels(self):
        for text in (r"\begin{proof}Calculate the cost by addition.\end{proof}",r"\label{thm:a}"):
            with self.assertRaises(Stop):
                revision.revise(self.tex,self.target,dict(self.plan,mode="integrate",sections=["construction"],
                        changes=[dict(section="construction",before=text,after="")]))

    def test_changed_value_traces_registered_study_and_implicit_summary(self):
        record = {"study":dict(quote="A useful illustration.",assumptions="Held out",limits="One setting",
                               evidence=["test.csv @ a81"],mentions=["An approved summary."])}
        revised = {"study":dict(record["study"],quote="A corrected illustration.",evidence=["test.csv @ f62"])}
        row = revision.revise(self.tex,self.target,dict(self.plan,mode="integrate",claims=record,
            revised_claims=revised,changes=[dict(section="supplement/estimates",before="useful",after="corrected")]))
        self.assertEqual(row["impact"]["changed"],["study"])
        self.assertIn("abstract",row["impact"]["affected"])

    def test_map_frozen_or_refit(self):
        data = dict(operation="projection",method="Use frozen axes",before={"a":[1,2],"b":[3,4]},
                    after={"a":[2,3],"b":[3,4]},changed=["a"])
        revision._map_check(dict(map=data))
        data["after"]["b"]=[3,5]
        with self.assertRaises(Stop):
            revision._map_check(dict(map=data))
        data.update(operation="refit",reason="New observations")
        with self.assertRaises(Stop):
            revision._map_check(dict(lock="appearance",map=data))
        revision._map_check(dict(lock="none",map=data))

    def test_artwork_lock_and_copy_stale_pdf_excluded(self):
        from PIL import Image
        a,b = self.base/"image.png",self.base/"new.png"
        image = Image.new("RGB",(40,40),"white")
        image.save(a)
        image.putpixel((1,1),(0,0,0))
        image.save(b)
        write(self.tex,TEX.replace("A useful illustration.",r"\includegraphics{image.png}"))
        write(self.base/"main.pdf","Old PDF")
        spec = dict(replacement="new.png",source="Measured points")
        plan = dict(self.plan,mode="figures",artwork={"image.png":spec})
        with self.assertRaises(Stop):
            revision.revise(self.tex,self.target,plan)
        spec.update(lock="appearance",editable_regions=[[0,0,.1,.1]])
        report = revision.revise(self.tex,self.target,plan)
        self.assertEqual(report["files"]["image.png"],digest(b))
        self.assertNotIn("main.pdf",report["files"])
        self.assertNotEqual(digest(a),digest(b))

    def test_math_transition_editor_only_touches_links(self):
        old = "The estimate explains the second step."
        new = "This estimate permits the extension to the second step."
        def respond(model,role,task,prompt,cwd,retry):
            packet = json.loads(prompt.splitlines()[-1])
            if role=="polish":
                self.assertNotIn("Calculate the cost",str(packet["original"]))
                return {k:v.replace(old,new) for k,v in packet["masked"].items()}
            self.assertEqual(model,"opus")
            return dict(scope="Only a transition changed.",support="The proof remains.",tasks=[],unverified=[])
        plan = dict(self.plan,mode="transitions",sections=["construction"],auto_edit=True,skim=False)
        with patch("pwo.agents.assigned_call",side_effect=respond):
            report = revision.revise(self.tex,self.target,plan,live=True)
        self.assertEqual(report["checks"]["scientific_comparison"],"PASS")
        self.assertEqual((self.target/"paper/main.tex").read_bytes(),self.start.replace(old.encode(),new.encode()))

    def test_semantic_reviewer_can_block_unsound_paraphrase(self):
        plan = dict(self.plan,changes=[dict(section="supplement/estimates",before="A useful illustration.",
                                         after="A decisive argument.")])
        with patch("pwo.agents.assigned_call",return_value=dict(scope="Unsupported.",support="Example only.",
               tasks=["Restore the weaker claim."],unverified=[])):
            report = revision.revise(self.tex,self.target,plan,live=True,codex_only=True)
        self.assertEqual(report["status"],"FAIL")
        self.assertEqual(self.tex.read_bytes(),self.start)

    def test_integrator_uses_only_supplied_statement_and_proof(self):
        block = r"\begin{lemma}\label{lem:x}The identity holds.\end{lemma}\begin{proof}Expand.\end{proof}"
        plan = dict(self.plan,mode="integrate",skim=False,notes=dict(extra=dict(source="Proof A",text=block)))
        decision = dict(kind="prerequisite",reason="Needed for the estimate.",action="insert-after",
                        section="supplement/estimates",anchor="A useful illustration.")
        with patch("pwo.agents.assigned_call",side_effect=[dict(extra=decision),
                dict(scope="Correct.",support="Includes proof.",tasks=[],unverified=[])]):
            report = revision.revise(self.tex,self.target,plan,live=True)
        self.assertIn("lem:x",report["impact"]["added"])
        self.assertIn(block,(self.target/"paper/main.tex").read_text())

    def test_nature_opening_and_nested_title(self):
        tex = TEX.replace(r"\begin{abstract}An approved summary.\end{abstract}",r"\lettrineabstract{A {summary}.}"+ "\n"+
            r"\end{minipage}\normalsize Opening.").replace(r"\section{Introduction}",r"\section*{Results}")
        parts = revision_text.split(tex)
        self.assertEqual(parts["abstract"],"A {summary}.")
        self.assertIn("Opening.",parts["introduction"])
        self.assertEqual("".join(parts.values()),tex)

    def test_native_ml_proof_and_figure_table_are_protected(self):
        tex = TEX.replace(r"\begin{proof}Calculate the cost by addition.\end{proof}",
                          r"\textit{Proof.} Calculate the cost by addition.\par")
        tex = tex.replace("A useful illustration.", r"\begin{table}1.0\end{table}")
        write(self.tex,tex)
        self.assertIn("Calculate",revision.inspect(self.tex)["registry"]["claims"]["thm:a"]["proof"])
        self.assertNotIn("Calculate",str(skim.excerpts(tex)))
        with self.assertRaises(Stop):
            revision_text.guard(tex,tex.replace("Calculate","Omit"),{"construction"},"polish")
        with self.assertRaises(Stop):
            revision_text.guard(tex,tex.replace("1.0","9.5"),{"supplement/estimates"},"figures")
        source = r"First observation.\par Another finding.\par\begin{table}1.0\end{table}"
        self.assertEqual(list(revision_text.eligible(source,False).values()),
                         ["First observation.","Another finding."])

    def test_native_index_preserves_the_identity_of_a_revised_result(self):
        from pwo.revision_science import snapshot
        target = self.base/"cycles/0001/snapshot"
        write(target/"paper/main.tex",TEX)
        snapshot(self.base,target,TEX,"CMP")
        write(self.base/"state.json",dict(last=dict(cycle="0001")))
        next_tex = TEX.replace("cost $2$","cost $3$")
        write(self.target/"paper/main.tex",next_tex)
        latest = snapshot(self.base,self.target,next_tex,"CMP")
        self.assertEqual(latest["impact"]["recheck"],["cor:b","thm:a"])
        self.assertIn("discussion",latest["impact"]["affected"])

    def test_embedded_art_binds_to_native_figure(self):
        from pwo.revision_science import registry, compare
        asset = "\\pwoAsset{figure-1}{10}{20}{\n0 1 m S\n}\n"
        diagram = r"\begin{figure}\pwoGraphic{figure-1}\label{fig:x}\end{figure}"
        a = registry({"!preamble":asset,"results":diagram})
        b = registry({"!preamble":asset.replace("1 m","3 m"),"results":diagram})
        self.assertEqual(compare(a,b)["changed"],["fig:x"])

    def test_blind_skim_omits_proofs_and_intent_and_reuses_readings(self):
        calls = []
        def respond(model,role,task,prompt,cwd,retry):
            calls.append(model)
            if role=="reader":
                self.assertNotIn("Calculate the cost",prompt)
                self.assertNotIn("Hidden intention",prompt)
                self.assertIn(r"finite",prompt)
                return dict.fromkeys(skim.FIELDS,"Reading")
            self.assertIn("Hidden intention",prompt)
            return dict(title="Sound",consequence="Accurate",alignment="Missing link",
                        transitions=[],tasks=["Explain the scope."],
                        findings=[dict(finding="Bound",contrast="Rival",insight="A limit",scope="Finite",
                                       quote="Some inputs have cost")])
        with patch("pwo.agents.assigned_call",side_effect=respond):
            for _ in range(2):
                self.assertEqual(skim.audit(self.base,self.target,TEX,"CMP","mixed","Hidden intention"),
                                 ["Explain the scope."])
        self.assertEqual(calls,["astra","opus"])
        self.assertEqual(read(self.target/"skim-review.json")["status"],"REVISE")
