from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import synthesis as syn
from pwo.common import Stop, read, write


def vote(keys, where="SUPPLEMENT", blockers=None):
    return dict(thesis="Question", alternative="Split", connections="Different models",
                recommendation="State both sets of assumptions", sections=["Definitions", "Result"],
                blockers=blockers or [], placements={k:[where,"Argument"] for k in keys})


class Synthesis(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        write(self.root/"project.json", {})
        self.theory = dict(test="A", proposal=dict(argument="λ"*260000, limitation="Finite"),
                           audits=dict(opus=dict(verdict="NARROW")))
        self.packet = dict(campaign="test", charter={}, evidence={"math_a":dict(study="a"),
                           "unexpected": dict(study="other",outcome="negative")},
                           current_science=dict(id="one", manuscript={"text":"Article"},
                               studies={"confirmation_trial":dict(question="test", outcome="RETURN_TO_EXPLORATION",
                                        thesis="Claim",summary="negative")},
                               provisional_mathematics={"a":self.theory}))
        self.data = syn.inventory(self.root, self.packet)
        self.keys = list(self.data["items"])

    def test_inventory_and_round_trip(self):
        self.assertEqual(3,len(self.keys))
        dest = self.root/"export"
        syn.export(self.data, dest)
        for k in self.keys:
            self.assertEqual(self.data["items"][k], read(dest/"records"/(k+".json")))
        self.assertIn("λ"*260000,(dest/"arguments/F003.md").read_text(encoding="utf-8"))
        with self.assertRaises(Stop):
            syn.export(self.data,dest)
        with self.assertRaises(Stop):
            syn.inventory(self.root, dict(self.packet,pending=["pending"]))

    def test_coverage(self):
        for row in (vote(self.keys[:-1]),vote(self.keys+["unknown"]),vote(self.keys,"MAYBE")):
            with self.assertRaises(Stop):
                syn.validate(row,self.keys)
        row = vote(self.keys)
        row["placements"]["F001"][1]=" "
        with self.assertRaises(Stop):
            syn.validate(row,self.keys)

    def test_reconciliation_preserves_dissent_over_limit(self):
        records = {k:syn.card(item) for k,item in self.data["items"].items()}
        self.theory["proposal"].update(argument="full proof",impact="praise"*90000)
        records["independent_reviews"]={"opus":vote(self.keys, blockers=["unresolved objection"])}
        with patch.object(syn,"_send",return_value=vote(self.keys)) as send:
            syn._review(self.root/"panel","astra",records,self.keys,"Reconcile")
            prompt=send.call_args.args[1]
            self.assertIn("unresolved objection",prompt)
            self.assertIn("full proof",prompt)
            self.assertNotIn("praise",prompt)
            self.assertLess(len(prompt.encode()),syn.review_packet.LIMIT)

    def test_independent_resume_and_stale(self):
        calls = []
        def send(model,prompt):
            calls.append((model,"independent_reviews" in prompt))
            return vote(self.keys, "MAIN" if model=="opus" else "SUPPLEMENT")
        self.theory["proposal"]["argument"]="proof"
        with patch.object(syn.strategy,"snapshot",return_value=self.packet), \
             patch.object(syn.team,"MILESTONE_PANEL",("astra","neon","opus")), \
             patch.object(syn,"_send",side_effect=send):
            folder=syn.run(self.root,live=True)
            archive = self.root/"research-archive/synthesis"/folder.name
            self.assertEqual(read(archive/"records/F003.json"), self.data["items"]["F003"])
            self.assertTrue((archive/"arguments/F003.md").exists())
            syn.run(self.root,live=True)
            self.assertCountEqual(calls,[("astra",False),("opus",False),("neon",False),("astra",True)])
            self.assertEqual(self.keys,read(folder/"review.json")["differences"])
            self.assertEqual("proof",read(folder/"writing/F003.json")["record"]["proposal"]["argument"])
            syn.writing_plan(self.root)
            self.packet["current_science"]["manuscript"]["text"]="updated"
            with self.assertRaisesRegex(Stop,"Changed evidence"):
                syn.writing_plan(self.root)
            self.packet["current_science"]["manuscript"]["text"]="Article"
            write(folder/"writing/F003.json",{})
            with self.assertRaisesRegex(Stop,"writing order"):
                syn.writing_plan(self.root)

    def test_page_overflow_and_scientific_block(self):
        self.theory["proposal"]["argument"]="λ"*270000
        def send(model,prompt):
            if "Required page_id " in prompt:
                receipt=prompt.split("Required page_id ")[-1].split(".")[0]
                keys=prompt.split("Required notes keys ")[-1].split(", ")
                return dict(page_id=receipt,notes={k:"note" for k in keys})
            self.assertIn("Your notes from all pages",prompt)
            return vote(self.keys,blockers=["Proof dispute"])
        with patch.object(syn.strategy,"snapshot",return_value=self.packet), \
             patch.object(syn,"_send",side_effect=send):
            folder=syn.run(self.root,live=True)
            self.assertEqual("NEEDS_RECONCILIATION",read(folder/"review.json")["status"])
            with self.assertRaisesRegex(Stop,"blockers"):
                syn.writing_plan(self.root)
