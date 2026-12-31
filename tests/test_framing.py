import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import framing, manuscript_review, publications
from pwo.common import Stop, read, write
from pwo.formal import fingerprint


STAGES = dict(field="Quantum monitoring tracks emissions.",
              challenge="The necessary memory is unknown.",
              prior="A prior theorem bounds storage.",
              limitation="It fixes the observer's measurements.",
              contribution="We prove a bound for arbitrary measurements.")
OPEN = " ".join(STAGES.values())
CLOSE = "Here the observer may redesign the entire strategy."
TEX = (r"\section{Introduction}"+OPEN+r"\section{Method}A frozen scientific claim."
       r"\section{Discussion}"+CLOSE+r"\appendix\section{Appendix}Unrelated material.")


class Framing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/"literature-audit.json"
        self.audit = dict(manuscript=fingerprint(TEX),status="PASS",sources={"prior":{}},areas={})
        write(self.path,self.audit)
        write(self.root/"paper/main.tex",TEX)

    @staticmethod
    def reply(model, role, task, prompt, cwd, retry):
        packet=json.loads(prompt.splitlines()[-1])
        return dict(quote=packet.get("original",packet.get("assigned")),keys=["prior"],assessment="A precise comparison.",
                    task="Explain the assumption." if packet["section"]=="discussion" else "",
                    intro_order=STAGES, paragraphs=["A suggested passage."])

    def test_early_contribution_cannot_pass_by_repeating_it_after_the_gap(self):
        preview = "We propose a new detector."
        opening = OPEN.replace(STAGES["prior"],preview+" "+STAGES["prior"])
        premature = TEX.replace(OPEN,opening)
        write(self.path,dict(self.audit,manuscript=fingerprint(premature)))
        def reply(*args):
            result = self.reply(*args)
            result.update(task="",intro_order=dict(STAGES,contribution=preview))
            return result
        with patch.object(framing.agents,"assigned_call",side_effect=reply) as call:
            for track in ("CMP","ATMP","nature-portfolio","machine-learning"):
                tasks = framing.gate(self.root,self.root,premature,track,"mixed")
                self.assertEqual(len(tasks),1)
                self.assertIn(preview,tasks[0])
                self.assertEqual(read(self.root/"literature-framing.json")["status"],"REVISE")
            for invocation in call.call_args_list:
                prompt=invocation.args[3]
                section=json.loads(prompt.splitlines()[-1])["section"]
                self.assertEqual(framing.INTRO_EVIDENCE in prompt,section=="introduction")

    def test_intro_order_checks_actual_passages(self):
        def inspect(text, **overrides):
            return framing.introduction_order(text,dict(intro_order=dict(STAGES,**overrides)))
        self.assertEqual(inspect(OPEN.replace(" ", "\n")), "")
        self.assertIn("limitation",inspect(OPEN,limitation=""))
        self.assertIn("in that order",inspect(OPEN,field=STAGES["challenge"],challenge=STAGES["field"]))
        with self.assertRaises(Stop):
            inspect(OPEN,prior="Something from the abstract.")
        with self.assertRaises(Stop):
            inspect(OPEN+" "+STAGES["contribution"])
        with self.assertRaises(Stop):
            framing.introduction_order(OPEN,{})

    def test_cross_track_review_and_receipt_binding(self):
        with patch.object(framing.agents,"assigned_call",side_effect=self.reply) as call:
            for profile in ("CMP","ATMP","machine-learning","nature-portfolio"):
                for _ in range(2):
                    tasks = framing.gate(self.root,self.root,TEX,profile,"mixed")
                    self.assertEqual(len(tasks),1)
                    self.assertIn("discussion",tasks[0])
            self.assertEqual(call.call_count,8)
            self.assertTrue(all(c.args[0]=="opus" for c in call.call_args_list))
            for invocation in call.call_args_list:
                prompt = invocation.args[3]
                self.assertIn(framing.agents.framing_guidance(), prompt)
                self.assertIn("consistent level of generality", prompt)
            write(self.path,dict(self.audit,areas={"closest":{"assessment":"Updated source comparison"}}))
            framing.gate(self.root,self.root,TEX,profile,"mixed")
            self.assertEqual(call.call_count,10)
            with self.assertRaises(Stop):
                framing.gate(self.root,self.root,TEX+" Changed","CMP","mixed")
            self.assertEqual(framing.gate(self.root,self.root,TEX,profile,"example"),[])

    def test_review_blocks_release_and_gaps_go_first(self):
        with patch.object(publications,"audit",return_value=["Missing public source"]) as audit, \
                patch.object(framing.agents,"assigned_call",side_effect=self.reply) as call:
            def gate():
                return manuscript_review.gate(self.root,self.root,None,"CMP","codex-only",references={})
            self.assertEqual(gate(),["Missing public source"])
            call.assert_not_called()
            audit.return_value=[]
            self.assertIn("discussion",gate()[0])
            self.assertEqual(read(self.root/"coverage.json")["status"],"REVISE")
            self.assertTrue(all(c.args[0]=="astra" for c in call.call_args_list))

    def test_repair_is_focused_and_a_new_source_resets_scope(self):
        current = TEX
        with patch.object(framing.agents,"assigned_call",side_effect=self.reply) as call:
            framing.gate(self.root,self.root,current,"CMP","mixed")
            current = current.replace(CLOSE,CLOSE+" The distinction matters.")
            write(self.path,dict(self.audit,manuscript=fingerprint(current)))
            framing.gate(self.root,self.root,current,"CMP","mixed")
            for invocation in call.call_args_list[2:]:
                packet = json.loads(invocation.args[3].splitlines()[-1])
                expected = "Explain the assumption." if packet["section"]=="discussion" else ""
                self.assertEqual(packet["previous_section_review"]["task"],expected)
            framing.gate(self.root,self.root,current,"CMP","mixed")
            self.assertEqual(call.call_count,4)
            write(self.path,dict(self.audit,manuscript=fingerprint(current),sources={"prior":{},"added":{}}))
            framing.gate(self.root,self.root,current,"CMP","mixed")
            self.assertEqual(call.call_count,6)
            self.assertNotIn("previous_section_review",call.call_args.args[3])

    def test_suggestions_do_not_approve_or_change_source(self):
        with patch.object(framing.agents,"assigned_call",side_effect=self.reply):
            result = framing.assess(self.root,TEX,"Quantum","mixed",self.audit,drafts=framing.passages(TEX))
        self.assertEqual(set(result),{"introduction","discussion"})
        self.assertFalse((self.root/"literature-framing.json").exists())
        self.assertEqual((self.root/"paper/main.tex").read_text(),TEX)

    def test_section_boundaries(self):
        nature = (r"\normalsize"+OPEN+r"\section*{Results}Observations."
                  r"\section*{Discussion}"+CLOSE+r"\section*{Methods}Other text.")
        integrated = TEX.replace(r"\section{Discussion}","")
        self.assertEqual(framing.passages(nature),framing.passages(TEX))
        self.assertTrue(framing.passages(integrated)["discussion"].endswith(CLOSE))
        row = dict(quote=OPEN,keys=["prior"],assessment="Reason",task="")
        with patch.object(framing.agents,"assigned_call",return_value=row):
            with self.assertRaises(Stop):
                framing.gate(self.root,self.root,TEX,"CMP","mixed")
