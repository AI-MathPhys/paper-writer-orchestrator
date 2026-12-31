import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import framing, prose, publications
from pwo.common import Stop, read, write
from pwo.formal import fingerprint


STAGES = dict(field="Monitoring traces emitted radiation.",
              challenge="Its cost remains unknown.",
              prior="Prior analyses fix the measurement.",
              limitation="The adaptive case remains open.",
              contribution="We bound memory for adaptive readers.")
ENDING = "The result keeps the finite observation window explicit."
TEX = (r"\section{Introduction}"+" ".join(STAGES.values())+
       "Background information.\n"*4200 + r"\section{Discussion}"+ENDING+
       r"\appendix\section{Analysis}"+"Auxiliary hypothesis.\n"*14000+ENDING)


class EditorialReading(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.calls = []
        self.bad = False

    def transport(self, model, prompt, cwd, retry):
        self.assertLess(len(prompt.encode()),235_000)
        packet = json.loads(prompt.splitlines()[-1])
        self.calls.append(packet)
        if "page_id" in packet:
            text = packet["text"]
            phrases = [s for s in [*STAGES.values(),ENDING] if s in text]
            return dict(page_id=packet["page_id"], notes="Read.", concerns=[],
                        passages=phrases or [text.strip()[:35]])
        if "assigned" in packet:
            quote = STAGES["prior"] if "Introduction" in packet["section"] else ENDING
            if self.bad and "Analysis" in packet["section"]:
                quote = "A fabricated passage."
            return dict(quote=quote,assessment="Clear flow.",task="")
        self.assertIn("paged_readings",packet["manuscript"])
        self.assertIn(ENDING,prompt)
        if "original" in packet:
            intro = packet["section"]=="introduction"
            if intro:
                self.assertIn("paged_readings",packet["original"])
            return dict(quote=STAGES["challenge"] if intro else ENDING,keys=["a"],
                        intro_order=dict(STAGES,prior="Invented passage.") if self.bad else STAGES,
                        assessment="Clear sequence.",task="")
        return {k:dict(assessment="Grounded.",keys=["a"],gap="") for k in publications.AREAS}

    def test_full_size_edits_invalidate_receipts_even_if_the_notes_match(self):
        def run(text):
            return publications.coverage(self.root,text,"CMP",{"a":{}})
        with patch("pwo.agents.invoke",side_effect=self.transport):
            run(TEX)
            count = len(self.calls)
            run(TEX)
            self.assertEqual(count,len(self.calls))
            run(TEX.replace("Auxiliary","Changed",1))
            self.assertGreater(len(self.calls),count)
            self.assertEqual(len([p for p in self.calls if "manuscript" in p]),2)

    def test_intro_order_still_checks_the_original_tex(self):
        write(self.root/"literature-audit.json",dict(status="PASS",manuscript=fingerprint(TEX),
                                                    areas={},sources={"a":{}}))
        with patch("pwo.agents.invoke",side_effect=self.transport):
            self.assertFalse(framing.gate(self.root,self.root,TEX,"CMP","mixed"))
            self.bad = True
            with self.assertRaisesRegex(Stop,"unique introduction passage"):
                framing.gate(self.root,self.root,TEX,"ATMP","mixed")

    def test_prose_checks_oversized_supplement_and_rejects_invented_text(self):
        with patch("pwo.agents.invoke",side_effect=self.transport):
            self.assertFalse(prose.review(self.root,self.root,TEX,"machine-learning","mixed"))
            records = read(self.root/"prose-review.json")["sections"]
            self.assertGreater(len(records["3. Analysis"]["reading"]["assigned"]["pages"]),3)
            self.bad = True
            with self.assertRaisesRegex(Stop,"exact passage"):
                prose.review(self.root,self.root,TEX,"nature-portfolio","mixed")
