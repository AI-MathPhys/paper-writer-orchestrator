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
            if "Resolve the assigned objection" in prompt:
                return dict(claim="Claim",resolution="Gap in premise",limits="Gap",
                            open=["Proof dispute"],sources=["F003"])
            if "Independently check the objection" in prompt:
                return dict(status="BLOCKED",analysis="Missing law",corrections=["Missing law"],progress=False)
            if "Repeat consolidation" in prompt:
                return dict(vote(self.keys),checks={"B01":["OPEN","Missing law"]},changes={})
            self.assertIn("Your notes from all pages",prompt)
            return vote(self.keys,blockers=["Proof dispute"])
        with patch.object(syn.strategy,"snapshot",return_value=self.packet), \
             patch.object(syn,"_send",side_effect=send):
            folder=syn.run(self.root,live=True)
            self.assertEqual("RECONCILIATION_BLOCKED",read(folder/"review.json")["status"])
            with self.assertRaisesRegex(Stop,"blockers"):
                syn.writing_plan(self.root)


    def test_repair_before_new_panel_and_fresh_writing_orders(self):
        self.theory["proposal"]["argument"]="short"
        attempts = []
        calls = []
        def send(model,prompt):
            calls.append(model)
            if "Resolve the assigned objection" in prompt:
                attempts.append(model)
                if len(attempts)==2:
                    self.assertIn("Address endpoint",prompt)
                return dict(claim="Theorem",resolution="new proof "+str(len(attempts)),limits="Finite",
                            sources=["F003"],open=[])
            if "Independently check the objection" in prompt:
                self.assertEqual("opus",model)
                again = len(attempts)==1
                return dict(status="REPAIR" if again else "PASS",analysis="Checked",
                            corrections=["Address endpoint"] if again else [],progress=True)
            if "Repeat consolidation" in prompt:
                self.assertIn("new proof 2",prompt)
                return dict(vote(self.keys),checks={"B01":["CLOSED","Endpoint fixed"]},
                            changes={"F003":["MAIN","Established theorem"]})
            return vote(self.keys,blockers=["Check F003"])
        with patch.object(syn.strategy,"snapshot",return_value=self.packet), \
             patch.object(syn,"_send",side_effect=send):
            folder=syn.run(self.root,live=True)
            n=len(calls)
            self.assertEqual(attempts,["astra-math","astra-math"])
            self.assertEqual(n,2*(len(syn.team.MILESTONE_PANEL)+1)+4)
            self.assertEqual(read(folder/"review.json")["status"],"READY_FOR_DRAFT")
            self.assertEqual(read(folder/"writing/F003.json")["destination"],"MAIN")
            self.assertEqual(syn.writing_plan(self.root)["resolutions"][0]["B01"]["resolution"],"new proof 2")
            syn.run(self.root,live=True)
            self.assertEqual(n,len(calls))
            write(self.root/"synthesis-sources.json",dict(a=dict(sources=[],text="new evidence")))
            with self.assertRaisesRegex(Stop,"Changed reconciliation evidence"):
                syn.writing_plan(self.root)

    def test_reopen_parked_result_and_follow_new_objection(self):
        self.theory["proposal"]["argument"]="supporting lemma"
        investigations = []
        def send(model,prompt):
            if "Resolve the assigned objection" in prompt:
                investigations.append(model)
                if len(investigations)==2:
                    self.assertIn("Check boundary",prompt)
                    self.assertIn("first proof",prompt)
                return dict(claim="Claim",resolution="first proof" if len(investigations)==1 else "boundary",
                            limits="Finite",sources=["F003"],open=[])
            if "Independently check the objection" in prompt:
                return dict(status="PASS",analysis="Verified",corrections=[],progress=True)
            if "Repeat consolidation" in prompt:
                first = len(investigations)==1
                return dict(vote(self.keys,blockers=["Check boundary"] if first else []),
                            checks={"B01":["CLOSED","Checked"]},
                            reconsidered=["F003"] if first else [],
                            changes={"F003":["SUPPLEMENT","Supports main proof"]} if first else {})
            initial = vote(self.keys,where="MAIN",blockers=["Check F003"])
            initial["placements"]["F003"]=["COMPANION","Different question"]
            return initial
        with patch.object(syn.strategy,"snapshot",return_value=self.packet), \
             patch.object(syn,"_send",side_effect=send):
            folder=syn.run(self.root,live=True)
            self.assertEqual(2,len(investigations))
            self.assertEqual("SUPPLEMENT",read(folder/"writing/F003.json")["destination"])
            self.assertEqual(2,len(syn.writing_plan(self.root)["resolutions"]))

    def test_refresh_during_synthesis(self):
        import copy
        self.theory["proposal"]["argument"]="short"
        before=copy.deepcopy(self.packet)
        before["current_science"]["id"]="earlier"
        with patch.object(syn.strategy,"snapshot",side_effect=[before,self.packet,self.packet]), \
             patch.object(syn,"_send",return_value=vote(self.keys)):
            folder=syn.run(self.root,live=True)
            self.assertEqual(read(folder/"inventory.json")["science_id"],"one")

    def test_stalled_objection_cannot_be_voted_away(self):
        self.theory["proposal"]["argument"]="short"
        def send(model,prompt):
            if "Resolve the assigned objection" in prompt:
                return dict(claim="Claim",resolution="same proof",limits="None",sources=["F003"],open=[])
            if "Independently check the objection" in prompt:
                return dict(status="REPAIR",analysis="Wrong",corrections=["missing proof"],progress=False)
            if "Repeat consolidation" in prompt:
                return dict(vote(self.keys),checks={"B01":["CLOSED","Done"]},changes={})
            return vote(self.keys,where="MAIN",blockers=["Check F003"])
        with patch.object(syn.strategy,"snapshot",return_value=self.packet), \
             patch.object(syn,"_send",side_effect=send):
            folder=syn.run(self.root,live=True)
            result=read(folder/"review.json")
            self.assertEqual(result["repairs"][0]["B01"]["attempts"],3)
            self.assertEqual(result["decision"]["checks"]["B01"][0],"OPEN")
            self.assertEqual(result["status"],"RECONCILIATION_BLOCKED")
