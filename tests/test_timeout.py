"""CLI time limits and session-scoped recovery without a network dependency."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents
from pwo.common import Stop
from pwo.mathphys.telemetry import Tracker, report

THREAD = "0199a213-81c0-7800-8aa1-bbab2a035a53"


def stream(text):
    return json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=text))).encode()+b"\n"


def expired():
    prefix = json.dumps(dict(type="thread.started", thread_id=THREAD)).encode()
    return subprocess.TimeoutExpired(["codex"], 3600, output=prefix+b"\n"+stream("partial")+b'{"type":')


class TimeoutTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        executable = patch("pwo.agents.executable", side_effect=lambda name:name)
        executable.start()
        self.addCleanup(executable.stop)
        cli = patch("pwo.agents.subprocess.run")
        self.run = cli.start()
        self.addCleanup(cli.stop)
        self.ok = subprocess.CompletedProcess([],0,stream('{"ok":true}'),b"")

    def test_timeout_resumes_exact_thread_and_tracks_recovery(self):
        (self.root/"page-001.png").touch()
        self.run.side_effect = [expired(), self.ok]
        track = Tracker(self.root,"0001")
        answer = track.call("branch","astra-math",{"lens":"example"},
                            lambda: agents.invoke("astra-math","private",self.root),
                            "key",self.root/"work/calls/test.json")
        self.assertEqual(answer,{"ok":True})
        primary, recovery = self.run.call_args_list
        for call, effort in zip([primary,recovery],["xhigh","medium"]):
            args = call.args[0]
            self.assertEqual(call.kwargs["timeout"],3600)
            self.assertEqual(args[args.index("--effort")+1],effort)
            self.assertIn("read-only",args)
            self.assertIn("--json",args)
            self.assertNotIn("--ephemeral",args)
            self.assertNotIn("--last",args)
        self.assertIn("--image",primary.args[0])
        self.assertNotIn("--image",recovery.args[0])
        self.assertNotIn("--no-read-memories",recovery.args[0])
        self.assertEqual(recovery.args[0][-3:],["resume",THREAD,"-"])
        self.assertEqual(recovery.kwargs["input"],agents.FINALIZE.encode())
        info = report(self.root)
        self.assertEqual(info["counts"]["timeout"],1)
        self.assertEqual(info["agents"]["branch / astra-math"]["recovery_finish"],1)
        self.assertIsNone(agents.timeout_observer.get())
        log = (self.root/"work/monitor/events.jsonl").read_text()
        self.assertNotIn(THREAD,log)
        self.assertNotIn("private",log)

    def test_missing_id_reconstructs_only_from_this_assignment(self):
        partial = b'{"type":"thread.started","thread_id":"--last"}\n'+stream("unfinished")
        self.run.side_effect = [subprocess.TimeoutExpired([],1,output=partial,stderr=b"unrelated"),self.ok]
        agents.invoke("codex","task",self.root,timeout=1)
        call = self.run.call_args
        self.assertNotIn("resume",call.args[0])
        self.assertIn("medium",call.args[0])
        self.assertIn(b"unfinished",call.kwargs["input"])
        self.assertIn(b"task",call.kwargs["input"])
        self.assertNotIn(b"unrelated",call.kwargs["input"])

    def test_recovery_timeout_does_not_recurse(self):
        self.run.side_effect = [expired(), subprocess.TimeoutExpired(["resume",THREAD],3600)]
        with self.assertRaises(subprocess.TimeoutExpired) as info:
            agents.invoke("astra","test",self.root,retry=True)
        self.assertNotIn(THREAD,str(info.exception))
        self.assertEqual(self.run.call_count,2)

    def test_invalid_followup_cannot_pass(self):
        self.run.side_effect = [expired(), subprocess.CompletedProcess([],0,stream("partial"),b"")]
        with self.assertRaisesRegex(Stop,"invalid JSON"):
            agents.invoke("astra","test",self.root)

    def test_normal_completion_uses_last_public_answer(self):
        self.run.return_value = subprocess.CompletedProcess([],0,stream("started")+self.ok.stdout,b"")
        self.assertEqual(agents.invoke("astra-max","test",self.root),{"ok":True})
        self.run.assert_called_once()

    def test_single_fenced_reply_allows_preamble_but_rejects_ambiguous_answers(self):
        answer = '```json\n{"ok":true}\n```'
        self.assertEqual(agents._json_reply("Here is the answer.\n"+answer),{"ok":True})
        for reply in (answer+answer, "{}"+answer, answer+"{}"):
            with self.assertRaises(json.JSONDecodeError):
                agents._json_reply(reply)

    def test_other_drivers_retain_provider(self):
        for profile, cli in (("neon","agy"),("opus","claude"),("claude","claude")):
            answer = (b'{"event":"result","result":{"status":"SUCCESS","response":"{}"}}'
                      if cli == "agy" else b"{}")
            self.run.side_effect = [subprocess.TimeoutExpired([],3600),subprocess.CompletedProcess([],0,answer,b"")]
            agents.invoke(profile,"assignment",self.root)
            call = self.run.call_args
            self.assertEqual(call.args[0][0],cli)
            if cli == "claude":
                for attempt in self.run.call_args_list[-2:]:
                    command = attempt.args[0]
                    self.assertEqual(command[command.index("--model")+1], "claude-opus-5-6")
                    self.assertEqual(command[command.index("--effort")+1], "xhigh")
            else:
                self.assertIn("medium",call.args[0])
            text = call.kwargs["input"].decode()
            if cli == "agy":
                text = json.loads(text)["message"]["content"][0]["text"]
            self.assertIn("assignment",text)
            self.assertIn(agents.FINALIZE,text)

    def test_neon_headless(self):
        payload = b'{"event":"init"}\n{"event":"result","result":{"status":"SUCCESS","response":"{\\"ok\\":true}"}}'
        self.run.return_value = subprocess.CompletedProcess([], 0, payload, b"")
        self.assertEqual(agents.invoke("neon", "private material", self.root), {"ok": True})
        command = self.run.call_args.args[0]
        self.assertNotIn("private material", " ".join(command))
        self.assertIn("--print=", command)
        self.assertFalse((self.root/"REQUEST.txt").exists())
        data = json.loads(self.run.call_args.kwargs["input"])
        self.assertEqual(data["event"], "user")
        self.assertEqual(data["message"]["content"][0]["text"], "private material")
        for bad in [b"", payload+b"\n"+payload, payload.replace(b"SUCCESS", b"ERROR")]:
            with self.assertRaises(Stop):
                agents._agy_result(bad)

    def test_neon_large_packet_requires_every_page_in_order(self):
        prompt = "science α " * 36000 + "final instructions"
        messages, markers = agents._agy_messages(prompt)
        self.assertGreater(len(markers),1)
        lines = agents._input("agy", prompt).splitlines()
        self.assertEqual([json.loads(x)["message"]["content"][0]["text"] for x in lines],messages)
        self.assertTrue(all(len(m.encode()) < 135000 for m in messages))
        pieces = [m.split("\n",1)[1].rsplit("\nEnd of page.",1)[0] for m in messages]
        self.assertEqual("".join(pieces),prompt)
        def stream(codes):
            return b"\n".join(json.dumps(dict(event="result",result=dict(
                status="SUCCESS",response=c))).encode() for c in [*codes,'{"ok":true}'])
        self.run.return_value = subprocess.CompletedProcess([],0,stream(markers),b"")
        self.assertEqual(agents.invoke("neon",prompt,self.root),{"ok":True})
        # Tolerate brief receipt wrappers (<= 160 chars) containing the exact marker token.
        wrapped = [f"Receipt: `{m}`." for m in markers]
        self.assertEqual(agents._agy_result(stream(wrapped), markers), '{"ok":true}')
        for invalid in (markers[1:],markers[::-1],[*markers,"extra"],["missing"]+markers[1:],
                        [f"{m} " + "x"*160 for m in markers]):
            with self.assertRaises(Stop):
                agents._agy_result(stream(invalid),markers)

    def test_json_reply_handles_latex_preamble_and_invalid_escapes(self):
        latex_preamble = 'Checked $\\mathcal{L}_{\\mathrm{sym}}$ for $x \\in \\{0,1\\}$.\n```json\n{"eq": "\\alpha + \\gamma"}\n```'
        self.assertEqual(agents._json_reply(latex_preamble), {"eq": r"\alpha + \gamma"})
        # Still rejects ambiguous adjacent JSON objects.
        for bad in ('{"a":1}\n```json\n{"b":2}\n```', '```json\n{"a":1}\n```\n{"b":2}'):
            with self.assertRaises(json.JSONDecodeError):
                agents._json_reply(bad)

    def test_neon_uses_auto_mode_with_readonly_permissions(self):
        payload = b'{"event":"result","result":{"status":"SUCCESS","response":"{\\"ok\\":true}"}}'
        self.run.return_value = subprocess.CompletedProcess([], 0, payload, b"")
        self.assertEqual(agents.invoke("neon", "check", self.root), {"ok": True})
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--mode")+1], "auto")
        settings = json.loads(cmd[cmd.index("--settings")+1])
        self.assertIn("write_file", settings["permissions"]["deny"])
        self.assertIn("run_command", settings["permissions"]["deny"])
        self.assertNotIn("allow", settings["permissions"])
        (self.root/"page-001.png").touch()
        agents.invoke("neon", "inspect", self.root)
        cmd = self.run.call_args.args[0]
        settings = json.loads(cmd[cmd.index("--settings")+1])
        self.assertEqual(settings["permissions"]["allow"], ["read_file"])

    def test_json_decode_error_retries_once_and_includes_head_preview(self):
        bad = subprocess.CompletedProcess([], 0, stream("not valid json payload"), b"")
        self.run.side_effect = [bad, self.ok]
        with patch("pwo.agents.time.sleep") as sleep:
            self.assertEqual(agents.invoke("astra", "test", self.root, retry=True), {"ok": True})
        sleep.assert_called_once_with(2)
        self.run.side_effect = [bad]
        with self.assertRaisesRegex(Stop, r"invalid JSON.*head='not valid json payload'"):
            agents.invoke("astra", "test", self.root, retry=False)
