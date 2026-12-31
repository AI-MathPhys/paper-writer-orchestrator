"""Independent votes have to account for old work before a manuscript can advance."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pwo import retrospective as r
from pwo.common import Stop, manifest, read, write


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        write(self.root/"project.json", {})
        self.calls = []

    def reply(self, model, prompt, cwd, retry):
        data = json.loads(prompt.splitlines()[-1])
        self.calls.append((model,data))
        return dict(reviews={k:dict(placement="main",finding="earlier bound",reason="same channel")
                             for k in data["sources"]}, brief="Check the earlier bound.")

    def test_all_rounds_and_cache(self):
        for i in range(1,21):
            snap = self.root/f"cycles/{i:04}/snapshot"
            write(snap/"round-1/graph.json", {f"old{i}":dict(statement=str(i), proof="attempt")})
            write(snap.parent/"gates.json",dict(sha256=manifest(snap)))
        with patch.object(r.team,"TRIO",r.team.FULL_PANEL), patch.object(r.agents,"invoke",self.reply):
            def run():
                return r.gate(self.root, {"current":["old20"]}, "mixed", True)
            first = run()
            self.assertEqual(len(self.calls),4)
            self.assertEqual(set(m for m,_ in self.calls),set(r.team.FULL_PANEL))
            self.assertTrue(all(len(t["sources"])==20 for _,t in self.calls))
            self.assertEqual(first["sources"],20)
            self.assertEqual(first,run())
            self.assertEqual(len(self.calls),4)
            self.assertEqual(len(first["recoveries"]),20)
            report = self.root/"work/retrospective"/first["signature"][:16]/"retrospective.md"
            self.assertIn("cycles/0001/snapshot", report.read_text(encoding="utf8"))
            self.assertIn("Panel · neon", report.read_text(encoding="utf8"))
            write(snap/"round-1/graph.json",{})
            with self.assertRaises(Stop):
                run()

    def test_omission_blocks_handoff(self):
        write(self.root/"exploration/trial/rounds.json", [{"brief":"before"},{"brief":"after"}])
        with patch.object(r.agents,"invoke",return_value={"reviews":{}}),self.assertRaises(Stop):
            r.gate(self.root, {}, "codex-only",False)
        self.assertFalse((self.root/"work/retrospective/latest.json").exists())

    def test_nature_and_changed_ml_history(self):
        path = self.root/"exploration/trial/rounds.json"
        write(path,[dict(brief="earlier",pilot={"outcome":"REFUTED"})])
        snap = self.root/"work/new/snapshot"
        write(snap/"round-1/research.json",dict(plan="control"))
        write(snap/"round-1/pilot/observations.json",{"rows":[1]})
        with patch.object(r.agents,"invoke",self.reply):
            first = r.gate(self.root,{}, "codex-only",False,snapshot=snap)
            self.assertEqual(first["sources"],3)
            self.assertIn("REFUTED",str(self.calls))
            write(path,[dict(brief="new question")])
            self.assertNotEqual(first,r.gate(self.root,{}, "codex-only",False,snapshot=snap))
            self.assertEqual(len(self.calls),4)

    def test_reject_malformed_chair_or_duplicate(self):
        unit = dict(source="one")
        with self.assertRaises(Stop):
            r.review(self.root,[unit,unit],{},mode="example")
        with self.assertRaises(Stop):
            r.validate({"reviews":{"1":{"placement":"exclude","finding":"old","reason":"why"}}},["1"],True)

    def test_reject_stale_votes(self):
        with patch.object(r.agents,"invoke",self.reply):
            r.review(self.root,[dict(source="one")],{},mode="codex-only")
            file = next(self.root.glob("*/astra-*.json"))
            record = read(file)
            record["reply"]["reviews"]["1"]["finding"]="edited"
            write(file,record)
            with self.assertRaises(Stop):
                r.review(self.root,[dict(source="one")],{},mode="codex-only")

    def test_large_records_and_missing_rounds(self):
        unit = dict(source="long", proof="Ω"*100000+"end")
        parts = list(r.pages([unit]))
        self.assertGreater(len(parts),1)
        self.assertEqual(json.loads("".join(p["excerpt"] for p in parts)),unit)
        write(self.root/"state.json", dict(last=dict(cycle="0002")))
        with self.assertRaisesRegex(Stop, "Missing saved checkpoint"):
            r.gate(self.root,{}, "example",False)

    def test_partial_advisory_cannot_replace_panel(self):
        one = {"1":dict(placement="main", finding="bound", reason="same model")}
        units = [dict(source="one"),dict(source="two")]
        with patch.object(r.team, "TRIO", r.team.DUAL_PANEL), patch.object(r.agents,"invoke",self.reply):
            record = r.review(self.root,units,{},mode="mixed",advisory={"neon":one})
            self.assertEqual(record["advisory"]["neon"],one)
            self.assertEqual(set(record["votes"]),set(r.team.DUAL_PANEL))
            self.assertTrue(all(len(v)==2 for v in record["votes"].values()))
            with self.assertRaises(Stop):
                r.review(self.root,units,{},mode="mixed",advisory={"opus":one})
