"""Final handoff and integrity checks. No models, remote downloads or live papers."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pwo import finalization as qa, paper, policy, release, venue
from pwo.common import Stop, digest, write


TEX = r"""\documentclass{article}
\begin{document}
\begin{abstract}An illustration for the reader.\end{abstract}
\section{Introduction}
An example.
\end{document}
"""
RULES = dict(venue="Journal",year=2026,stage="preprint",article_type="method",
             source="https://example.org/guide",checked_on="2026-01-01",abstract_max_words=6,
             template="article",required_headings=["Introduction"],total_max_pages=3)


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.source = self.folder/"draft/main.tex"
        self.out = self.folder/"out"
        write(self.source,TEX)

    def test_draft_does_not_claim_human_verification(self):
        for pub in ({},dict(mode="human-reviewed")):
            statement = paper.ai_use_statement(pub)
            self.assertIn("pending confirmation",statement)
            for term in ("Gemini","Astra","reviewed and verified"):
                self.assertNotIn(term,statement)
        self.assertIn("Custom statement",paper.ai_use_statement({"ai_use":"Custom statement"}))
        write(self.source,TEX+policy.AI_USE)
        self.assertEqual(qa.finalize(self.source,self.out)["checks"]["declarations"]["status"],"FAIL")

    def test_offline_default_never_executes_or_packages_stale_pdf(self):
        write(self.source.with_suffix(".pdf"),"Old PDF")
        write(self.source.with_suffix(".log"),"Unrelated")
        with patch("subprocess.run",side_effect=AssertionError("unexpected process")):
            record = qa.finalize(self.source,self.out)
            self.assertEqual(record,qa.verify(self.source,self.out))
        self.assertEqual(record["status"],"NOT CHECKED")
        self.assertEqual(record["checks"]["compilation"]["status"],"NOT CHECKED")
        self.assertEqual(set(record["files"]),{"main.tex"})
        with ZipFile(self.out/"submission.zip") as files:
            self.assertEqual(files.namelist(),["main.tex"])
            self.assertEqual(files.read("main.tex"),self.source.read_bytes())
        with self.assertRaises(Stop):
            qa.finalize(self.source,self.out)
        write(self.out/"submission.zip","damaged")
        with self.assertRaisesRegex(Stop,"deliverables"):
            qa.verify(self.source,self.out)

    def test_bind_class_bibliography_bibstyle_and_figures(self):
        write(self.source,TEX.replace("{article}","{special}")+r"""
\input{structure.tex}
\bibliography{sources/papers,base}
\addbibresource{archive.bib}
\bibliographystyle{custom}
\includegraphics{plot}""")
        files = ["special.cls","sources/papers.bib","base.bib","archive.bib","custom.bst","plot.pdf","extra.sty"]
        for name in files:
            write(self.source.parent/name,"Unique")
        write(self.source.parent/"structure.tex",r"\RequirePackage{extra}")
        record = qa.finalize(self.source,self.out)
        self.assertEqual(set(record["inputs"]),{"structure.tex","main.tex",*files})
        for name in files:
            path = self.source.parent/name
            write(path,"Drift")
            with self.assertRaisesRegex(Stop,"Stale finalization"):
                qa.verify(self.source,self.out)
            write(path,"Unique")

    def test_missing_or_escaping_bibliographic_source(self):
        for cmd in (r"\bibliography{../data}",r"\addbibresource{https://example.org/data.bib}",
                    r"\bibliography{missing}"):
            write(self.source,TEX+cmd)
            with self.assertRaises(Stop):
                qa.finalize(self.source,self.out)
            self.assertFalse(self.out.exists())

    def test_asset_only_drift_and_unsealed_changes_fail_preservation(self):
        write(self.source,TEX+r"\bibliography{refs}")
        path = self.source.parent/"refs.bib"
        write(path,"Before")
        inputs = qa._inputs(self.source)[2]
        record = dict(version=1,status="PASS",source="main.tex",sha256=digest(self.source),files=inputs)
        sealed = dict(record,seal=qa.fingerprint(record))
        for name,report,status in (("accepted",sealed,"PASS"),("missing",record,"FAIL"),
                                   ("changed",dict(sealed,mode="integrate"),"FAIL")):
            checks = qa.finalize(self.source,self.folder/name,revision=report)["checks"]
            self.assertEqual(checks["preservation"]["status"],status)
        write(path,"After")
        checks = qa.finalize(self.source,self.out,revision=sealed)["checks"]
        self.assertEqual(checks["preservation"]["status"],"FAIL")

    def test_trust_and_visual_sharing_are_separate(self):
        with redirect_stdout(io.StringIO()):
            base = [str(self.source),str(self.out)]
            with self.assertRaises(Stop):
                release.main(base+["--finalize","--visual-live"])
            with self.assertRaises(Stop):
                release.main(base+["--verify","--trust-source"])
            self.assertEqual(release.main(base+["--finalize"]),0)
            self.assertEqual(release.main(base+["--verify"]),0)
        write(self.source,TEX+"Modified")
        with self.assertRaises(Stop):
            release.main(base+["--verify"])

    def test_venue_requires_specific_active_limits(self):
        self.assertEqual(venue.evaluate(None,TEX,{})["status"],"NOT CHECKED")
        self.assertEqual(venue.evaluate(RULES,TEX,{"page_count":3})["status"],"PASS")
        self.assertEqual(venue.evaluate(RULES,TEX,{})["status"],"NOT CHECKED")
        sample = TEX.replace(r"\begin{document}",r"\author{Example}\begin{document}")
        rules = dict(RULES,main_pages=[1,3],anonymous=True,abstract_max_words=4)
        checks = venue.evaluate(rules,sample,dict(page_count=3,main_pages=4))["details"]
        for key in ("anonymous","abstract_max_words","main_pages"):
            self.assertEqual(checks[key]["status"],"FAIL")
        self.assertEqual(venue.count_abstract(r"\lettrineabstract{The test.}\end{minipage}"),2)
        self.assertEqual(venue.count_abstract(r"\begin{abstract}We prove $\mathcal{L}_s = 0$.\end{abstract}"), 3)
        long_abs = " ".join(["word"] * 180) + "."
        write(self.source, TEX.replace("An illustration for the reader.", long_abs))
        rec = qa.finalize(self.source, self.folder / "long-abs")
        self.assertEqual(rec["checks"]["hygiene"]["status"], "FAIL")
        self.assertIn("[P1]", rec["checks"]["hygiene"]["reason"])
        write(self.source, TEX)
        for rules in ({"abstract_max_words":20},dict(RULES,main_pages=[7,6]),dict(RULES,typo=12)):
            with self.assertRaises(Stop):
                venue.evaluate(rules,TEX,{})

    def test_visual_receipt_and_locks_must_match_actual_images(self):
        review = dict(page_count=2,page_sha256={"1":"p","2":"q"},reviewed_pages=[1,2],issues=[],errors=[])
        checks = {}
        qa._visual_checks(checks,dict(passes=[review],selected=0),review)
        self.assertEqual(checks["visual"]["status"],"PASS")
        changed = dict(review,page_sha256={"1":"p","2":"different"})
        checks = {}
        qa._visual_checks(checks,dict(review,locked_pages=[2]),changed)
        self.assertEqual(checks["locked_pages"]["status"],"FAIL")
        self.assertEqual(checks["visual"]["status"],"NOT CHECKED")
        checks = {}
        qa._visual_checks(checks,dict(review,issues=["Illegible legend"]),review)
        self.assertEqual(checks["visual"]["status"],"FAIL")
        checks = {}
        qa._visual_checks(checks,changed,changed,dict(locked_pages=[2],page_sha256={"2":"q"}))
        self.assertEqual(checks["visual"]["status"],"PASS")
        self.assertEqual(checks["locked_pages"]["status"],"FAIL")

    def test_failed_compile_explicit_and_preservation_not_inferred(self):
        old = dict(sha256="old",status="PASS")
        with patch.object(qa,"_run",side_effect=Stop("Compile failed")):
            record = qa.finalize(self.source,self.out,trusted=True,revision=old,
                                 scientific=dict(old,sha256=digest(self.source)))
        self.assertEqual(record["status"],"FAIL")
        self.assertEqual(record["checks"]["preservation"]["status"],"FAIL")
        self.assertEqual(record["checks"]["scientific"]["status"],"PASS")
        self.assertEqual(record["checks"]["compilation"]["status"],"FAIL")
        self.assertNotIn("main.pdf",record["files"])
        self.assertEqual(qa.verify(self.source,self.out),record)

    def test_display_verification_is_independent_of_rendering(self):
        figure = r"\begin{figure}\caption{Plot.}\label{fig:a}\end{figure}"
        tex = TEX.replace("An example.",figure)
        self.assertEqual(qa._displays(tex,{"page_count":2})["status"],"FAIL")
        tex = tex.replace(figure,figure+r"\ref{fig:a}")
        self.assertEqual(qa._displays(tex,{"page_count":2})["status"],"PASS")

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"),"Requires pdfLaTeX, BibTeX and Poppler")
    def test_clean_build_with_real_bibliography_and_visual_receipt(self):
        write(self.source,TEX.replace("An example.",r"""A reference \cite{a}.
\bibliographystyle{plain}
\bibliography{refs}"""))
        write(self.source.parent/"refs.bib",
              "@article{a,author={Smith, A.},title={A test},journal={Example},year={2025}}")
        write(self.source.with_suffix(".pdf"),"Stale PDF")
        first = qa.finalize(self.source,self.out,trusted=True,venue=RULES)
        self.assertEqual(first["checks"]["compilation"]["status"],"PASS",first["checks"])
        self.assertEqual(first["checks"]["references"]["status"],"PASS",first["build"])
        self.assertEqual(first["checks"]["rendering"]["status"],"PASS",first["checks"])
        self.assertEqual(first["checks"]["visual"]["status"],"NOT CHECKED")
        self.assertIn("bibtex",first["build"]["runs"])
        self.assertEqual(self.source.with_suffix(".pdf").read_bytes(),b"Stale PDF")
        self.assertEqual(qa.verify(self.source,self.out),first)
        visual = dict(page_count=1,reviewed_pages=[1],issues=[],errors=[],
                      page_sha256=first["build"]["page_sha256"],locked_pages=[1])
        ok = dict(status="PASS",sha256=digest(self.source),files=first["inputs"])
        second = qa.finalize(self.source,self.out.parent/"checked",trusted=True,
                             venue=RULES,visual=visual,revision=ok,scientific=ok)
        self.assertEqual(second["status"],"PASS",second["checks"])
