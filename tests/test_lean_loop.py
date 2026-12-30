import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from pwo import lean_loop as loop, verification
from pwo.common import Stop, read, write


@skipUnless(os.environ.get("PWO_LEAN_TEST") == "1", "Opt in with installed Lean 4.36.0")
class RestrictedCompiler(TestCase):
    def test_checked_interface_hides_only_theorem_bodies(self):
        source = ("import Std\ndef sample := 3\n"
                  "theorem truth (α : Nat) : α = α := by rfl\n"
                  "theorem twice : sample = 3 := by decide\n")
        draft = dict(kind="proof", source=source, declarations=["truth","twice"],
                     remaining="none", correspondence="checked")
        result = loop.compile_proof(draft, verification.DEFAULT, interface=True)
        self.assertTrue(result["passed"])
        self.assertEqual(result["interface"].count("kernel-checked proof omitted"), 2)
        self.assertIn("def sample := 3", result["interface"])
        self.assertIn("α = α", result["interface"])
        self.assertNotIn("by decide", result["interface"])

    def test_kernel_and_untrusted_commands(self):
        def check_source(extra):
            draft = dict(kind="partial", source="import Std\ntheorem sample : 2 + 2 = 4 := by decide\n"+extra,
                         declarations=["sample"], remaining="more", correspondence="example")
            return loop.compile_proof(draft, verification.DEFAULT)
        self.assertEqual(check_source("")["theorems"], ["sample"])
        for extra in ("#eval 42", "theorem other : False := by decide", "import Lean",
                      "theorem bad : True := by run_tac pure ()"):
            self.assertFalse(check_source(extra)["passed"], extra)


class ProofDelivery(TestCase):
    def test_large_proofs_are_transmitted_once_without_loss(self):
        task = dict(target="example", checked_prefix="theorem α : True\n"*14000,
                    current=dict(source='\nexample : "α" = "α" := rfl\n'),
                    diagnostics="end of log", review={"remaining":"Check this"})
        with TemporaryDirectory() as temp, patch.object(loop.agents, "assigned_call", return_value={}) as model:
            for role in loop.agents.PROOF_ROLES:
                loop.agents.ask(role, Path(temp), task, "astra")
                prompt = model.call_args.args[3]
                payload = prompt.split("\n")[1]
                self.assertGreater(len(payload.encode()), 240_000)
                self.assertEqual(json.loads(payload), task)
                self.assertEqual(prompt.count(payload), 1)

    def test_oversize_proof_fails_before_invocation_or_retry(self):
        task = dict(target="example", current={"source":"α"*(loop.agents.PROOF_LIMIT//2)})
        with TemporaryDirectory() as temp, patch.object(loop.agents,"auth"), \
                patch.object(loop.agents,"assigned_call") as model, \
                patch.object(loop.agents,"ask",wraps=loop.agents.ask) as ask:
            with self.assertRaisesRegex(loop.agents.ProofSizeError, "bytes"):
                loop._agent(Path(temp), "repair", task, lambda row: None)
            model.assert_not_called()
            ask.assert_called_once()
            self.assertFalse((Path(temp)/"repair.json").exists())


class ProofLoop(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.draft = dict(kind="partial", source="import Std\ntheorem part : True := by trivial\n",
                          declarations=["part"], remaining="missing theorem", correspondence="one step")
        self.record = dict(test="original question", proposal=dict(argument="argument", status="DERIVED"))
        self.pin = verification.DEFAULT
        self.base = loop.directory(self.folder, self.draft, self.pin)
        self.paused = False
        self.roles = []
        for m in (patch.object(loop.agents, "auth"),
                  patch.object(loop.agents, "ask", side_effect=self.answer),
                  patch.object(loop, "compile_proof", side_effect=self.compile)):
            m.start()
            self.addCleanup(m.stop)

    def compile(self, draft, pin):
        if "wrong" in draft["source"]:
            return dict(passed=False, diagnostics="type mismatch")
        return dict(passed=True, theorems=draft["declarations"], axioms={})

    def answer(self, role, folder, packet, model):
        self.roles.append((role, model))
        if role == "lean-coverage":
            full = "whole" in packet["checked"]
            return dict(verdict="EXACT" if full else "PARTIAL", advanced=True,
                        theorems=["whole" if full else "part"], coverage="statement map",
                        remaining="none" if full else "encode model", next_step="none" if full else "prove bound")
        self.assertEqual(packet["review"]["next_step"], "prove bound")
        if not packet["diagnostics"]:
            return dict(kind="proof", edits=[dict(old="trivial", new="wrong")],
                        add=[], remove=[], remaining="none", correspondence="attempt")
        self.assertEqual(packet["diagnostics"], "type mismatch")
        return dict(kind="proof", edits=[dict(old="wrong", new="trivial\ntheorem whole : True := by trivial")],
                    add=["whole"], remove=[], remaining="none", correspondence="complete")

    def drive(self, **kwargs):
        return loop.drive(self.folder, "claim", self.record, self.draft, self.pin, lambda: self.paused, **kwargs)

    def test_upgrade_resumes_historical_proof_with_opus_repairs(self):
        settings = ["proof-loop-v1", self.draft, self.pin, loop.digest(loop.CHECKER)]
        for role, model in loop.ROLES.values():
            previous = "fable" if model == "opus" else model
            settings.extend([loop.agents.PREVIOUS_MODELS[previous],
                             loop.digest(loop.agents.SKILLS/f"paper-{role}/SKILL.md")])
        old = self.folder/("proof-"+loop.exploration._hash(settings)[:16])
        loop._save(old/"progress.json", dict(status="PAUSED"))
        self.assertEqual(loop.directory(self.folder, self.draft, self.pin), old)
        self.assertEqual(self.drive()["status"], "VERIFIED")
        self.assertIn(("lean-repair", "opus"), self.roles)
        self.assertFalse(any(model == "fable" for _, model in self.roles))

    def test_repair_compiler_error_recheck_review_and_reuse(self):
        result = self.drive()
        self.assertEqual((result["status"], result["round"]), ("VERIFIED", 2))
        self.assertEqual(self.roles, [("lean-coverage", "astra-math"), ("lean-repair", "opus"),
                                      ("lean-repair", "opus"), ("lean-coverage", "astra-math")])
        self.assertEqual(self.drive(), result)
        self.assertEqual(len(self.roles), 4)
        self.assertEqual((self.base/"partial.lean").read_text(), self.draft["source"])
        write(self.base/"checked.lean", "tampering")
        with self.assertRaises(Stop):
            self.drive()

    def test_unbounded_while_material_progress_then_pause_and_resume(self):
        def advance(role, folder, packet, model):
            i = int(folder.name)
            if role == "lean-coverage":
                if i == 8:
                    self.paused = True
                return dict(verdict="PARTIAL", advanced=True, theorems=packet["checked"],
                            coverage="progress", remaining="next", next_step="next")
            name = "part"+str(i)
            return dict(kind="partial", edits=[dict(old="import Std", new="import Std\ntheorem "+name+
                        " : True := by trivial")], add=[name], remove=[], remaining="more", correspondence="step")
        loop.agents.ask.side_effect = advance
        result = self.drive()
        self.assertEqual((result["status"], result["checked_round"]), ("PAUSED", 8))
        count = loop.agents.ask.call_count
        self.paused = False
        def stuck(role, folder, packet, model):
            if role == "lean-coverage":
                return advance(role, folder, packet, model)
            return dict(kind="blocked", edits=[], add=[], remove=[], correspondence="step", remaining="stuck")
        loop.agents.ask.side_effect = stuck
        result = self.drive()
        self.assertEqual(result["status"], "STALLED")
        self.assertEqual(loop.agents.ask.call_count - count, 2*loop.STALL)
        self.assertEqual(self.drive(), result)
        def finish(role, folder, packet, model):
            if role == "lean-coverage":
                return self.answer(role, folder, packet, model)
            return dict(kind="proof", edits=[dict(old="import Std", new="import Std\ntheorem whole : True := by trivial")],
                        add=["whole"], remove=[], remaining="none", correspondence="complete")
        loop.agents.ask.side_effect = finish
        self.assertEqual(self.drive(retry=True)["status"], "VERIFIED")
        self.assertTrue((self.base/str(result["round"])/"retry.json").exists())

    def test_conflict_is_not_completion(self):
        loop.agents.ask.side_effect = None
        loop.agents.ask.return_value = dict(verdict="CONFLICT", advanced=False, theorems=[],
                                             coverage="mismatch", remaining="contradiction", next_step="revisit")
        self.assertEqual(self.drive()["status"], "CONFLICT")
        self.assertFalse((self.base/"checked.lean").exists())

    def test_invalid_coverage_or_axioms_are_rejected(self):
        row = dict(verdict="EXACT", advanced=True, theorems=["bad"],
                   coverage="full", remaining="none", next_step="none")
        with self.assertRaises(Stop):
            loop._audit(row, dict(theorems=["part"]))
        for text in ("PWO part theorem [sorryAx]\nPWO complete", "PWO complete",
                     "PWO part definition []\nPWO complete", "PWO part theorem []"):
            with self.assertRaises(Stop):
                loop._parse(text, ["part"])
        self.assertTrue(loop._parse("PWO part theorem [propext]\nPWO complete", ["part"])["passed"])

    def test_bad_edits_never_compile(self):
        for text in ("sorry", "native_decide", "admit"):
            reply = dict(kind="proof", edits=[dict(old="trivial", new=text)], add=[], remove=[],
                         correspondence="none", remaining="none")
            with self.assertRaises(Stop):
                loop.revise(self.draft, reply)

    def test_split_large_verified_prefix_and_retry_tail(self):
        self.draft["source"] += "-- " + "a"*139_800 + "\n"
        base = loop.directory(self.folder, self.draft, self.pin)
        initial = dict(self.draft)
        loop._save(base/"0"/"draft.json",initial)
        loop.research._cached(base/"0"/"kernel.json",[initial,self.pin],
                              lambda: self.compile(initial,self.pin),lambda row:None)
        old = (base/"0"/"kernel.json").read_bytes()
        def build(draft, pin, library, interface):
            self.assertTrue(interface)
            self.assertTrue(draft["source"].startswith(initial["source"]))
            return dict(self.compile(draft,pin), interface="theorem part : True")
        loop.compile_proof.side_effect = build
        def answer(role, folder, packet, model):
            if role == "lean-coverage":
                return self.answer(role,folder,packet,model)
            self.assertEqual(packet["current"]["source"],"")
            self.assertEqual(packet["checked_prefix"],"theorem part : True")
            self.paused = True
            return dict(kind="proof", edits=[dict(old="",new="\n-- "+"b"*500+"\ntheorem whole : True := part")],
                        add=["whole"], remove=[], remaining="none", correspondence="complete")
        loop.agents.ask.side_effect = answer
        self.assertEqual(self.drive()["status"], "PAUSED")
        self.assertEqual((base/"0"/"kernel.json").read_bytes(), old)
        block = base/"0"/"part.lean"
        self.assertEqual(block.read_bytes(), initial["source"].encode())
        self.paused = False
        write(block, "changed")
        with self.assertRaisesRegex(Stop, "Changed Lean source block"):
            self.drive()
        write(block,initial["source"])
        self.assertEqual(self.drive()["status"],"VERIFIED")
        self.assertGreater((base/"checked.lean").stat().st_size,140000)

    def test_timeout_and_malformed_reply_are_bounded(self):
        timeout = subprocess.TimeoutExpired(["claude"], 5)
        packet = dict(target="law")
        loop.agents.ask.side_effect = [timeout, Stop("invalid JSON"), {"valid": True}]
        self.assertTrue(loop._agent(self.folder,"repair",packet,lambda row:None)["valid"])
        self.assertIn("correction",loop.agents.ask.call_args.args[2])
        loop.agents.ask.side_effect = timeout
        with self.assertRaises(subprocess.TimeoutExpired):
            loop._agent(self.folder,"review",packet,lambda row:None)
        self.assertEqual(loop.agents.ask.call_count,5)

    def test_incomplete_receipt_restarts_from_last_success(self):
        loop.agents.ask.side_effect = [self.answer("lean-coverage", self.folder, {"checked":["part"]},
                                                  "astra-math"), Stop("timeout")]
        with self.assertRaises(Stop):
            self.drive()
        self.assertEqual(read(self.base/"progress.json")["output"]["status"], "INTERRUPTED")
        loop.agents.ask.side_effect = self.answer
        self.assertEqual(self.drive()["status"], "VERIFIED")
        self.assertEqual(self.roles.count(("lean-coverage", "astra-math")), 2)
