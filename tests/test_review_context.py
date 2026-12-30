from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import review_context as c, review_tex, strategy as s
from pwo.common import Stop, digest, manifest, read, write
from test_strategy import advisor, packet, vote


QUOTE = "The exact price is attained by this construction"
TEX = r"\begin{document}Theory here.\appendix " + QUOTE + r".\end{document}"


class ReviewContextTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base/"research-workspace"
        self.source = self.base/"canonical"
        self.tex = self.source/"paper/main.tex"
        write(self.tex,TEX)
        c.bind(self.root,self.source)

    def task(self):
        task = packet()
        task["charter"]["cycle"]="import"
        science = c.build(self.root,"import")
        return dict(task,current_science=science,review_check=c.review_check(science))

    @staticmethod
    def answer(role,folder,context,model,retry):
        item = advisor(context["role"]) if "role" in context else vote(fund=["ambition_1"])
        return dict(item,basis=dict(id=context["review_check"]["id"],quote=QUOTE,
                                     established="A sharp bound",gap="Other information regimes"))

    def test_canonical_source_precedence_and_drift(self):
        cfg = self.base/"review.json"
        write(cfg,dict(tex="old.tex"))
        write(self.base/"old.tex",TEX.replace(QUOTE,"An outdated conclusion"))
        write(self.root/"import.json",dict(config=str(cfg)))
        write(self.source/"verification/negative.md","No gain over refit")
        folder = self.root/"research/python/study/007"
        current = c.for_panel(folder)["current_science"]
        self.assertIn(QUOTE,current["manuscript"]["text"])
        self.assertEqual(current["reports"]["verification/negative.md"],"No gain over refit")
        write(self.source/"verification/negative.md","Revised measurement")
        self.assertNotEqual(current["id"],c.build(self.root,"import")["id"])
        self.tex.unlink()
        with self.assertRaises(Stop):
            c.build(self.root,"import")
        (self.root/c.LINK).unlink()
        self.assertIn("outdated",c.build(self.root,"import")["manuscript"]["text"])

    def test_reject_partial_manuscript_and_external_reports(self):
        with self.assertRaises(Stop):
            c.bind(self.root,self.source,["../outside.md"])
        write(self.tex,TEX.replace("Theory here.",r"\input{methods}"))
        with self.assertRaises(Stop):
            self.task()

    def test_prior_cycle_catalogue_prefix_counted_once_and_verified(self):
        prior, copied = ("a"*64, "b"*64)
        base = self.root/"research"
        output = dict(result=dict(metrics={"delta":-1},details={}))
        receipt = dict(output=output,sha256=c.exploration._hash(output))
        for name in (prior,copied):
            file = base/name/"001/receipt.json"
            write(file,receipt)
            record = dict(receipt=digest(file), result=output["result"],plan=dict(study="transfer"),
                          labels=dict(delta="Difference"),review=dict(outcome="REFUTED",finding="Loss",limitation="Small"))
            write(base/name/"panel-1/status.json",dict(campaign=prior,mode="codex-only",cycle="0001",rounds=[record]))
        records = c.build(self.root,"0002")["studies"]
        self.assertEqual(len(records),1)
        self.assertEqual(next(iter(records.values()))["metrics"]["delta"],-1)
        write(file,dict(receipt,output={}))
        with self.assertRaises(Stop):
            c.build(self.root,"0002")

    def test_historical_import_keeps_frozen_checks(self):
        cfg = self.base/"review.json"
        write(cfg,dict(tex="canonical/paper/main.tex",pdf="old.pdf"))
        snap = self.base/"snapshot"
        evidence = self.base/"measurements.csv"
        write(evidence,"original result")
        write(snap/"sources.json",dict(sha256={str(f):digest(f) for f in (self.tex,evidence)}))
        write(self.base/"inputs.json",dict(config=digest(cfg),snapshot=manifest(snap)))
        write(self.tex,TEX.replace("Theory","Revision"))
        with self.assertRaises(Stop):
            review_tex.verify(cfg,self.base)
        review_tex.verify(cfg,self.base,historical=True)
        write(evidence,"changed")
        with self.assertRaises(Stop):
            review_tex.verify(cfg,self.base,historical=True)

    def test_all_seven_read_supplement_and_reassess_on_tex_only_change(self):
        with patch.object(s.agents,"ask",side_effect=self.answer) as ask:
            first = s.assess(self.root,self.task())
            self.assertEqual(first,s.assess(self.root,self.task()))
            self.assertEqual(ask.call_count,7)
            for call in ask.call_args_list:
                science = call.args[2]["current_science"]
                self.assertIn(QUOTE,science["manuscript"]["text"])
                self.assertEqual(science["id"],first["basis"]["id"])
            write(self.tex,TEX.replace("Theory","Revision"))
            with self.assertRaises(Stop):
                s._allocate(self.root,first)
            second = s.assess(self.root,self.task())
            self.assertNotEqual(first["id"],second["id"])
            self.assertEqual(ask.call_count,14)
            self.assertEqual(read(self.root/s.BASE/second["id"]/"sources.json")["manuscript_sha256"],
                             digest(self.tex))

    def test_bad_quote_or_receipt_is_rejected(self):
        task = self.task()
        row = self.answer("",None,task,"",False)
        for change in [dict(quote="An invented result outside the current manuscript"),dict(id="old"),dict(gap="")]:
            with self.assertRaises(Stop):
                c.validate_basis(dict(basis=dict(row["basis"],**change)),task["current_science"])

    def test_report_arriving_during_vote_prevents_publication(self):
        def reply(role,*args):
            if role=="strategy-vote" and args[2]=="astra":
                write(self.source/"verification/new.md","New result")
            return self.answer(role,*args)
        with patch.object(s.agents,"ask",side_effect=reply),self.assertRaises(s.StaleReview):
            s.assess(self.root,self.task())
        self.assertFalse((self.root/s.BASE/"latest.json").exists())
