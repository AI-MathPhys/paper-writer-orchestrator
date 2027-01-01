"""Exact assets and visual appearance use distinct protections."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
from pwo import agents
from pwo.common import Stop
from pwo.revision_visual import audit


class Visual(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.first,self.second = self.root/"first.png",self.root/"second.png"
        image = Image.new("RGB",(64,48),"white")
        image.save(self.first)
        image.putpixel((32,20),(44,45,67))
        image.save(self.second)

    def test_exact_file_and_region_locks(self):
        self.assertEqual(audit(self.first,self.first,{"lock":"file"})["status"],"PASS")
        self.assertEqual(audit(self.first,self.second,{"lock":"file"})["status"],"FAIL")
        self.assertEqual(audit(self.first,self.second,{})["status"],"NOT CHECKED")
        lock = {"lock":"appearance"}
        self.assertEqual(audit(self.first,self.second,lock)["status"],"FAIL")
        lock.update(editable_regions=[[0.45,0.3,0.6,0.55]])
        self.assertEqual(audit(self.first,self.second,lock)["status"],"PASS")
        with Image.open(self.second) as image:
            image.putpixel((0,0),(0,0,0))
            image.save(self.second)
        self.assertEqual(audit(self.first,self.second,lock)["status"],"FAIL")
        Image.new("RGB",(128,96),"white").save(self.second)
        self.assertIn("dimensions",audit(self.first,self.second,lock)["reason"])

    def test_regions_do_not_allow_disabling_an_appearance_lock(self):
        for boxes in ([[0,0,1,1]],[[0,0,.5,1],[.5,0,1,1]],[[0,0,1]],[[0,0,2,1]],[[1,0,0,1]]):
            with self.assertRaises(Stop):
                audit(self.first,self.second,dict(lock="appearance",editable_regions=boxes))
        with self.assertRaises(Stop):
            audit(self.first,self.second,dict(lock="file",editable_regions=[[.1,.1,.7,.7]]))

    def test_live_uses_only_paired_images_and_does_not_override_locks(self):
        def reply(model,role,task,prompt,work,retry):
            self.assertEqual((model,role),("astra","figure-reviewer"))
            self.assertEqual(sorted(p.name for p in work.iterdir()),["page-001.png","page-002.png"])
            self.assertIn("Visual fidelity across revisions",prompt)
            self.assertIn("Held-out measurements",prompt)
            self.assertNotIn("Private text",prompt)
            return {"status":"PASS","reason":"Approved color key preserved."}
        spec = dict(source="Held-out measurements",style={"labels":"letters"},caption="Comparison",
                    lock="file",private="Private text")
        with patch.object(agents,"auth"),patch.object(agents,"assigned_call",side_effect=reply):
            record = audit(self.first,self.second,spec,live=True)
            self.assertEqual(record["checks"]["review"]["status"],"PASS")
            self.assertEqual(record["status"],"FAIL")

    def test_vector_request_checks_graphic_content(self):
        self.assertEqual(audit(self.first,self.first,{"vector":True})["status"],"FAIL")
        pdf = self.root/"figure.pdf"
        pdf.write_bytes(b"placeholder")
        with patch("pwo.revision_visual._run",side_effect=Stop("missing tool")):
            self.assertEqual(audit(pdf,pdf,dict(vector=True))["status"],"NOT CHECKED")

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"),"Requires Poppler")
    def test_wrapped_raster_and_vector_pdf_on_real_tools(self):
        from matplotlib.figure import Figure
        wrapped,vector = self.root/"wrapped.pdf",self.root/"real.pdf"
        with Image.open(self.first) as image:
            image.save(wrapped)
        fig = Figure(figsize=(4,2))
        fig.subplots().plot([0,1],[1,2])
        fig.savefig(vector)
        checks = dict(lock="appearance",vector=True)
        rejected = audit(wrapped,wrapped,checks)
        self.assertEqual(rejected["status"],"FAIL",rejected)
        record = audit(vector,vector,checks)
        self.assertEqual(record["status"],"PASS",record)
