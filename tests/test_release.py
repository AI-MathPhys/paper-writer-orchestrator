"""Independent panel and release checks use only a scripted model transport."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, reading, referees, release, supervision
from pwo.common import Stop, digest, manifest, read, write


def note(prompt):
    data = json.loads(prompt.splitlines()[-1])
    source = data["text"]
    quote = source[:36] if isinstance(source,str) else source[0]["passages"][0]
    return dict(page_id=data["page_id"],notes="Check assumptions",concerns=["Verify the price."],
                passages=[quote])


class Reading(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.opts = dict(folder=self.root,assignment=dict(model="A",role="coverage"))

    def test_split_reassembles_utf8_without_splitting_an_ordinary_section(self):
        text = "".join("\\section{"+k+"}\n"+"α"*20+"\n" for k in "αβγ")
        self.assertEqual(len(reading.split_text(text,60)),3)
        for text in (text,"𝑛π\n𝑛 𝑛"*230, "A"*500, "abc\n\nZ\nx\n"*50):
            for limit in (4,17,97):
                parts = reading.split_text(text,limit)
                self.assertEqual("".join(parts),text)
                self.assertTrue(all(0<len(t.encode())<=limit for t in parts))

    def test_review_every_part_and_validate_cache(self):
        original = "small"
        self.assertEqual(reading.prepare(original,invoke=self.fail,**self.opts)[0],original)
        source = "".join((str(i)+"α"*999) for i in range(12))
        text, audit = reading.prepare(source,limit=2000,budget=800,invoke=note,**self.opts)
        self.assertLessEqual(len(text.encode()),800)
        self.assertIn("Verify the price",text)
        self.assertEqual(audit["mode"],"paged")
        pages = audit["pages"]
        self.assertEqual(sum(x["bytes"] for x in pages if x["level"]==0),len(source.encode()))
        self.assertTrue(any(x["level"] for x in pages))
        self.assertEqual((text,audit),reading.prepare(source,limit=2000,budget=800,invoke=self.fail,**self.opts))
        receipt = next(self.root.glob("*.json"))
        row = read(receipt)
        row["reading"]["notes"]="Drift"
        write(receipt,row)
        with self.assertRaisesRegex(Stop,"Changed reading receipt"):
            reading.prepare(source,limit=2000,budget=800,invoke=note,**self.opts)

    def test_no_fabricated_excerpts(self):
        with self.assertRaisesRegex(Stop,"verbatim|exactly"):
            reading.prepare("A"*2000,budget=500,**self.opts,
                            invoke=lambda p:dict(note(p),passages=["Forged"]))


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/"snapshot/paper/main.tex"
        self.out = self.root/"report"
        self.tex = "\\author{Example}\n\\begin{document}\nA result.\n\\end{document}"
        write(self.source,self.tex)
        self.opts = dict(title="Result",version="v1",journal="Quantum")
        self.calls = []
        for obj in (patch.object(agents,"auth"), patch.object(agents,"assigned_call",side_effect=self.answer)):
            obj.start()
            self.addCleanup(obj.stop)

    def answer(self, model, role, task, prompt, work, retry):
        self.calls.append((model,prompt))
        if prompt.startswith(reading.READ):
            row = note(prompt)
            row["notes"] = model+"-private"
            return row
        return dict(summary="Summary",assessment="Careful.",major=[],minor=[],
                    recommendation="Accept",rationale="Original contribution.")

    def test_targeted_readings_and_revised_final_votes(self):
        blocks = [r"\section{"+k+"}\n"+k*80500+"\n" for k in "ABC"]
        text = "Opening argument\n\\appendix\n"+"".join(blocks)
        write(self.source,text)
        rec = release.build(self.source,self.out,**self.opts)
        self.assertEqual(rec["outcome"]["panel"],"COMPLETE")
        finals = {m:p for m,p in self.calls if p.startswith("Write")}
        self.assertEqual(set(finals),set(referees.PANEL))
        for m,prompt in finals.items():
            self.assertIn("Opening argument",prompt)
            self.assertIn("Verify the price",prompt)
            self.assertIn(m+"-private",prompt)
            for other in set(finals)-{m}:
                self.assertNotIn(other+"-private",prompt)
        self.calls.clear()
        release.build(self.source,self.root/"copy",**self.opts)
        self.assertFalse(self.calls)
        write(self.source,text.replace("B"*40,"D"*40,1))
        with self.assertRaisesRegex(Stop,"Stale review.*main.tex"):
            release.verify(self.source,self.out)
        release.build(self.source,self.root/"v2",**self.opts)
        # Only the changed part and each corresponding final vote are repeated.
        self.assertEqual(len(self.calls),2*len(referees.PANEL))
        self.assertEqual(sum(p.startswith(reading.READ) for m,p in self.calls),len(referees.PANEL))

    def test_grand_tensor_author_order_survives_bundle_and_handoff(self):
        from zipfile import ZipFile
        from pwo import finalization, provenance
        pub = dict(mode="ai-only",manuscript_id="GTT-QIN-002")
        authors = ["Grand Tensor AI", "Aurelien Pelissier"]
        record = provenance.build(pub,"Result",[],profile="CMP",mode="example")
        write(self.source,"\n".join([
            r"\hypersetup{pdfauthor={"+provenance.pdf_author(record)+"}}",
            r"\author{"+provenance.byline(record)+"}",r"\begin{document}",
            "A result.",provenance.disclosure(record),r"\begin{thebibliography}{1}",
            r"\end{thebibliography}",r"\end{document}"]))
        sidecar = "alphaxiv/metadata.json"
        write(self.source.parent.parent/sidecar,dict(abstract="Earlier draft"))
        provenance.save(self.source.parent.parent,record)
        release.build(self.source,self.out,bundle=True,**self.opts)
        release.verify(self.source,self.out)
        self.assertEqual(read(self.out/sidecar),dict(authors=authors))
        target = self.root/"handoff"
        finalization.finalize(self.out,target)
        finalization.verify(self.out,target)
        self.assertEqual(read(target/sidecar),dict(authors=authors))
        with ZipFile(target/"submission.zip") as archive:
            self.assertNotIn(sidecar,archive.namelist())
        write(self.out/sidecar,dict(authors=authors[::-1]))
        with self.assertRaisesRegex(Stop,"alphaXiv"):
            release.verify(self.source,self.out)

    def test_nature_bundle_tracks_all_assets_and_private_evidence(self):
        paper = self.source.parent
        write(self.source,r"\input{structure.tex}"+"\n"+r"\includegraphics[width=\linewidth]{figure-1/figure.pdf}")
        write(paper/"structure.tex","Format")
        write(paper/"figure-1/figure.pdf","Artwork")
        write(paper/"main.pdf","Rendered")
        write(self.root/"snapshot/evidence/y.json","Unshared data")
        private = self.root/"private.txt"
        shared = self.root/"research.md"
        write(private,"Confidential calculation")
        write(shared,"Independent dataset")
        opts = dict(evidence=[private],include=[shared])
        record = release.build(self.root/"snapshot",self.out,**self.opts,**opts,bundle=True)
        self.assertEqual(record,release.verify(self.source,self.out,**opts))
        self.assertEqual(manifest(paper),manifest(self.out/"paper"))
        self.assertNotIn("private.txt",str(record))
        for _,prompt in self.calls:
            self.assertIn("Independent dataset",prompt)
            self.assertNotIn("Confidential",prompt)
            self.assertNotIn("Unshared",prompt)
        for item in (paper/"figure-1/figure.pdf",paper/"structure.tex",paper/"main.pdf",private,shared,
                     self.root/"snapshot/evidence/y.json",self.out/"report.md",self.out/"referees.json",
                     self.out/"paper/main.pdf"):
            with self.subTest(path=item.name):
                data = item.read_bytes()
                item.write_bytes(b"Drift")
                with self.assertRaises(Stop):
                    release.verify(self.source,self.out,**opts)
                item.write_bytes(data)
        self.assertEqual(len(self.calls),3)

    def test_old_checks_and_open_scientific_issues_remain_visible(self):
        write(self.root/"snapshot/coverage.json",dict(sha256="old",status="PASS"))
        row = supervision.assessment(supervision.ML,"PIVOT_TO_RESEARCH",mode="live",blockers=["Check price"])
        decision = self.root/"decision.json"
        write(decision,dict(hashes=manifest(self.root/"snapshot"),supervision=row))
        self.assertEqual(release.freeze(self.source)["supervision"]["validity"],"OPEN_ISSUES")
        record = release.build(self.source,self.out,**self.opts,decision=decision)
        self.assertEqual(record["outcome"]["action"],"ADDRESS_FINDINGS")
        self.assertEqual(record["frozen"]["checks"]["coverage.json"]["status"],"STALE")
        self.assertIn("open issues",(self.out/"overview.md").read_text(encoding="utf8"))
        write(self.source,"Another manuscript")
        self.assertEqual(release.freeze(self.source)["checks"]["decision.json"]["status"],"STALE")
        with self.assertRaisesRegex(Stop,"different manuscript"):
            release.freeze(self.source,decision=decision)

    def test_ml_release_uses_the_disclosed_copy_and_the_frozen_assessment(self):
        from pwo import paper, provenance
        pub = dict(mode="ai-only",manuscript_id="BED-002")
        snap = self.source.parent.parent
        write(self.source,"\n".join([r"\author{"+provenance.byline(pub=pub)+"}",
             r"\begin{document}","A result.",paper.ai_use_statement(pub),
             r"\begin{thebibliography}{1}",r"\end{thebibliography}",r"\end{document}"]))
        write(snap/"paper"/paper.STYLE.name,"Style")
        write(snap/"editorial/input.json",dict(draft=dict(title="A result")))
        write(snap/"coverage.json",dict(status="PASS",sha256=digest(self.source)))
        write(snap/"evidence/item.txt","Observations")
        row = supervision.assessment(supervision.ML,"REVISE_MANUSCRIPT",mode="live",reviewed=True)
        decision = dict(hashes=manifest(snap),supervision=row,verdict="REVISE_MANUSCRIPT")
        write(self.root/"decision.json",decision)
        with patch.object(paper,"compile_pdf",side_effect=lambda d:write(d/"main.pdf","Final PDF")):
            provenance.finish_ml(self.root,pub,"fixture",decision,{},False)
        final = self.root/"publication/paper/main.tex"
        self.assertEqual(release.locate(self.root),final.resolve())
        frozen = release.freeze(self.root)
        self.assertEqual(frozen,release.freeze(final,decision=self.root/"decision.json"))
        self.assertEqual(frozen["files"]["main.tex"],digest(final))
        self.assertEqual(frozen["checks"]["coverage.json"]["status"],"PASS")
        self.assertEqual(frozen["supervision"]["readiness"],"REVISIONS_REQUIRED")
        self.assertIn("evidence",frozen["evidence"])
        for item in (self.source,final,final.with_suffix(".pdf")):
            original = item.read_bytes()
            write(item,"Drift")
            with self.assertRaisesRegex(Stop,"Changed ML"):
                release.freeze(final)
            item.write_bytes(original)

    def test_fit_only_editor_reuses_exact_journal_snapshot(self):
        snap = self.root/"cycles/0002/snapshot"
        article = snap/"round-1/manuscript"
        write(article/"paper/main.tex",self.tex)
        row = supervision.assessment(supervision.MATH,"READY_FOR_AUTHOR_REVIEW",mode="mixed",
                                     target="CMP",recommended="Quantum",reviewed=True)
        write(snap/"decision.json",dict(round=1,verdict=row["action"]))
        write(snap.parent/"gates.json",dict(sha256=manifest(snap)))
        decision = self.root/"work/consolidation/latest.json"
        write(decision,dict(editor=dict(assessment_only=True),result=dict(
            verdict=row["action"],path=str(article),supervision=row)))
        self.assertEqual(release.freeze(snap,decision=decision)["supervision"]["recommended"],"Quantum")
        write(article/"paper/main.tex","Edited after the verdict")
        with self.assertRaisesRegex(Stop,"different manuscript"):
            release.freeze(snap,decision=decision)

    def test_journal_round_number_and_decision_are_pinned(self):
        snap = self.root/"cycles/0001/snapshot"
        path = snap/"round-2/manuscript/paper/main.tex"
        write(path,self.tex)
        row = supervision.assessment(supervision.MATH,"READY_FOR_AUTHOR_REVIEW",mode="mixed",
                                     target="CMP",recommended="Quantum",reviewed=True)
        decision = snap/"decision.json"
        write(decision,dict(round=2,supervision=row))
        write(snap.parent/"gates.json",dict(sha256=manifest(snap)))
        self.assertEqual(release.locate(snap.parent),path.resolve())
        record = release.build(snap,self.out,**self.opts,decision=decision)
        self.assertEqual(record["outcome"]["prior_assessment"]["ambition"],"ALTERNATIVE_VENUE")
        write(decision,dict(round=2,supervision=dict(row,validity="Different")))
        with self.assertRaisesRegex(Stop,"Changed supervisor decision"):
            release.verify(path,self.out,decision=decision)

    def test_no_false_vote_and_no_reuse_of_missing_referee(self):
        def partial(model,*a):
            if model=="neon":
                raise Stop("unavailable")
            return self.answer(model,*a)
        with patch.object(agents,"assigned_call",side_effect=partial):
            interim = release.build(self.source,self.out,allow_partial=True,**self.opts)
        self.assertEqual(interim["outcome"]["pending"],["neon"])
        with self.assertRaisesRegex(Stop,"Interim"):
            release.verify(self.source,self.out)
        self.assertEqual(interim,release.verify(self.source,self.out,allow_partial=True))
        self.calls.clear()
        release.build(self.source,self.root/"done",**self.opts)
        self.assertEqual([model for model,_ in self.calls],["neon"])

    def test_changes_during_review_never_appear_as_completed(self):
        def change(*a):
            if a[0]=="opus":
                self.source.write_text("Drift",encoding="utf8")
            return self.answer(*a)
        with patch.object(agents,"assigned_call",side_effect=change):
            with self.assertRaisesRegex(Stop,"changed during review"):
                release.build(self.source,self.out,**self.opts)
        self.assertFalse((self.out/"release.json").exists())

    def test_untrusted_graphic_path_is_rejected_before_authentication(self):
        write(self.source,r"\includegraphics{../secret.pdf}")
        with self.assertRaisesRegex(Stop,"local static"):
            release.build(self.source,self.out,**self.opts)
        self.assertFalse(self.calls)
