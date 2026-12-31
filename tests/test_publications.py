import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pwo import paper, publications as pub
from pwo.common import Stop, read
from pwo.mathphys import literature


REF = dict(id="arxiv:quant-ph/9911117",authors=["B. Terhal","P. Horodecki"],
           title="A Schmidt number for density matrices",venue="arXiv",year=1999)
TEX = r"\cite{a}" + paper.bibliography(["a"], {"a":REF})


class Publications(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def audit(self, text=TEX, track="CMP"):
        return pub.audit(self.root,self.root,text,{"a":REF},track,"live")

    def test_private_sources_and_redirectors(self):
        for row in (dict(venue="Unpublished monograph"),dict(id="V158"),
                    dict(public_url="https://github.com/org/repo/blob/main/paper.pdf"),
                    dict(public_url="https://arxiv.org.evil.org/abs/9911117"),
                    dict(public_url="https://arxiv.org/abs/2012.00001")):
            with self.assertRaises(Stop):
                pub.edition(dict(REF,**row))
        self.assertIn("https://arxiv.org/abs/quant-ph/9911117", TEX)
        self.assertTrue(self.audit(TEX.replace("density matrices","unpublished monograph")))
        for text in ("",TEX.replace("{a}","{b}",1),TEX+TEX):
            self.assertTrue(self.audit(text))

    def test_pdf_required_even_for_registered_identifiers(self):
        with patch.object(literature,"acquire",side_effect=Stop("title mismatch")), \
                patch.object(pub.agents,"invoke") as call:
            self.assertIn("title mismatch",self.audit()[0])
            call.assert_not_called()
        self.assertEqual(read(self.root/"literature-audit.json")["status"],"REVISE")

    def test_material_gap_blocks_and_cache_is_bound_to_text(self):
        rows = {k:dict(keys=["a"],assessment="Specific prior comparison",gap="") for k in pub.AREAS}
        rows["closest"]["gap"]="Compare overlapping hypotheses"
        receipt=dict(url="https://arxiv.org/pdf/quant-ph/9911117",sha256="a"*64)
        with patch.object(literature,"acquire",return_value=(receipt,{"1":"paper"})), \
                patch.object(pub.agents,"invoke",return_value=rows) as call:
            for track in ("CMP","ATMP","machine-learning","nature-portfolio"):
                self.assertIn("overlapping",self.audit(track=track)[0])
                self.audit(track=track)
            self.assertEqual(call.call_count,4)
            rows["closest"]["gap"]=""
            self.assertEqual(self.audit("New text "+TEX),[])
            rows["closest"]["keys"]=["unknown"]
            with self.assertRaises(Stop):
                self.audit("Other text "+TEX)

    def test_scholarly_pdf_and_preprint(self):
        row = dict(REF,id="doi:10.1234/test",public_url="https://proceedings.mlr.press/v2/paper.pdf")
        self.assertEqual(pub.edition(row)[0],dict(public_pdf=row["public_url"]))
        self.assertRaises(Stop,pub.edition,dict(row,public_url="https://proceedings.mlr.press/../secret.pdf"))
        self.assertEqual(pub.edition(dict(row,public_url="https://arxiv.org/abs/2101.00001"))[0],
                         dict(arxiv="2101.00001"))
