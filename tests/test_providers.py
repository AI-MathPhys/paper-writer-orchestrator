"""Exercise provider changes in a disposable checkout. No live CLI calls."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, exploration, research, strategy, team, strategic_policy, verification
from pwo.common import Stop, digest, write
from test_strategy import advisor, packet, vote


class ProviderTests(TestCase):
    def test_opus_is_the_only_live_claude_route(self):
        self.assertEqual({k:v for k,v in agents.MODELS.items() if v[0] == "claude"},
                         {"opus": ("claude", "claude-opus-5-6", "xhigh")})
        self.assertEqual(agents.recovery_effort("opus"), "xhigh")
        for old in team.HISTORICAL_PANELS:
            self.assertEqual(team.recorded_panel(old), old)
        with self.assertRaises(Stop):
            team.recorded_panel(["astra", "opus", "fable"])

    def test_upgrade_recovers_only_matching_measured_campaigns(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = ["study", agents.MODELS, "data"]
            prior = exploration._hash(["study", agents.PREVIOUS_MODELS, "data"])
            self.assertEqual(research.campaign_id(root, inputs), exploration._hash(inputs))
            write(root/prior/"status.json", {})
            self.assertEqual(research.campaign_id(root, inputs), prior)
            self.assertNotEqual(research.campaign_id(root, [*inputs, "changed"]), prior)

    def test_switch_across_processes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(Path(agents.__file__).parent, root/"pwo", ignore=shutil.ignore_patterns("__pycache__"))

            def run(*args):
                result = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=root,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            run("-m", "pwo", "providers", "--pause-gemini")
            self.assertIn("paused", run("-m", "pwo", "providers"))
            run("-c", """
from unittest.mock import patch
from pwo import agents, team, strategic_policy, verification
from pwo.common import Stop
from pwo.mathphys.engine import Session
from pathlib import Path
assert team.TRIO == ("astra", "opus")
assert team.WRITERS == ("astra",)
assert team.ROUTES["benchmark-code"] == agents.IMPLEMENTER == "astra"
assert verification.ROUTES["derive"][1] == "opus"
assert set(strategic_policy.ROLES.values()) == set(team.TRIO)
with patch.object(agents, "auth") as auth:
    agents.preflight(team.schedule(), False)
    Session(Path.cwd(), {}, Path.cwd(), live=True, allow_agy=True)
    assert [c.args[0] for c in auth.call_args_list] == ["claude","codex","codex","claude"]
with patch.object(agents.subprocess, "run") as call:
    for provider in ("neon","agy"):
        try:
            agents.invoke(provider, "test", Path.cwd())
        except Stop as exc:
            assert "paused" in str(exc)
        else:
            raise AssertionError("Gemini invoked")
    call.assert_not_called()
""")
            run("-m", "pwo", "providers", "--selective-gemini")
            self.assertIn("selective", run("-m", "pwo", "providers"))
            run("-c", """
from pathlib import Path
from unittest.mock import patch
from pwo import agents, team, strategic_policy, verification
from pwo.common import Stop
assert agents.IDEATOR == "neon" and agents.IMPLEMENTER == "astra"
assert team.TRIO == team.DUAL_PANEL and team.WRITERS == ("astra",)
assert verification.ROUTES["derive"][1] == "opus"
assert "neon" not in strategic_policy.ROLES.values()
assert {k for k,v in team.ROUTES.items() if "neon" in v} == set(agents.MILESTONE_REVIEWS)
assert "neon" not in str(team.schedule(True))
with patch.object(agents.subprocess, "run") as run:
    for provider in ("neon", "agy"):
        for args in (None, ("python-code", {}), ("strategy-vote", {}), ("research-panel", {})):
            try:
                agents.invoke(provider, "test", Path.cwd(), assignment=args)
            except Stop as exc:
                assert "Selective" in str(exc)
            else:
                raise AssertionError("Unauthorized Gemini call")
    run.assert_not_called()
    agents.GEMINI_PAUSE.touch()
    try:
        agents.invoke("neon", "test", Path.cwd(), assignment=("questioner", {}))
    except Stop as exc:
        assert "paused" in str(exc)
    else:
        raise AssertionError("Pause must take precedence")
""")
            run("-m", "pwo", "providers", "--resume-gemini")
            run("-c", "from pwo import team, agents; assert team.TRIO == team.FULL_PANEL "
                "and agents.IMPLEMENTER == 'neon'")

    def test_selective_strategy_invites_neon_once_per_independent_hearing(self):
        calls = []
        last = dict(action="EXPLORE", backlog={}, committed=[])
        def ask(role, folder, context, model, retry):
            self.assertNotIn("votes",context)
            if model == "neon":
                self.assertTrue(agents.selective_assignment(role,context))
                calls.append(role)
            if role == "strategy-specialist":
                return advisor(context["role"])
            if context.get("close"):
                return vote(choice="CONSOLIDATE")
            return vote(fund=["ambition_1"])
        with TemporaryDirectory() as tmp, patch.object(agents,"GEMINI_SELECTIVE",True), \
                patch.object(agents,"IDEATOR","neon"), patch.object(team,"TRIO",team.DUAL_PANEL), \
                patch.object(team,"MILESTONE_PANEL",team.FULL_PANEL), \
                patch.dict(strategic_policy.ROLES,investment="opus"), \
                patch.object(strategy,"_history",return_value=last), patch.object(agents,"ask",side_effect=ask):
            def assess(**kw):
                return strategy.assess(Path(tmp),dict(packet(),**kw))
            assess(pending=["other"])
            assess(challenge=dict(started=True,spent=1))
            self.assertEqual(calls, ["strategy-vote"]*2)
            calls.clear()
            result = assess()
            self.assertEqual(result["milestone"],"FINAL_CHALLENGE")
            self.assertEqual(set(result["votes"]),set(team.FULL_PANEL))
            self.assertEqual(assess(),result)
            self.assertEqual(calls,["strategy-vote"])
            # Simulate a new hearing ID with unchanged role inputs.
            with patch.object(strategy,"digest",side_effect=lambda p:
                              "new-policy" if p.name=="strategic_policy.py" else digest(p)):
                restored = assess()
            self.assertNotEqual(restored["id"],result["id"])
            self.assertEqual(restored["votes"],result["votes"])
            self.assertEqual(calls,["strategy-vote"])
            self.assertEqual(assess(close=True)["milestone"],"CONSOLIDATE")
            last["action"] = "REFRAME"
            assess(pending=["other"])
            self.assertEqual(calls,["strategy-vote","strategy-vote","strategy-specialist","strategy-vote"])

    def test_selective_track_boundaries(self):
        allowed = agents.selective_assignment
        for role in ("questioner","applications","branch-refill",*agents.MILESTONE_REVIEWS):
            self.assertTrue(allowed(role,{}))
        for role in ("writer","experiment","risk","chair","research-panel","math-reconstruction",
                     "formalizer","strategy-theory","strategy-vote","investigate","application-review"):
            self.assertFalse(allowed(role,{}))
        self.assertTrue(allowed("branch",dict(lens=agents.MATH_CONNECTION)))
        self.assertTrue(allowed("direction",dict(lens=agents.NATURE_DIRECTION)))
        self.assertFalse(allowed("branch",dict(lens="alternative proof")))
        self.assertTrue(allowed("audit",dict(lens="novelty")))
        self.assertFalse(allowed("audit",dict(lens="exposition")))
        self.assertTrue(allowed("audit",dict(stage="final",scope="main",main_assessment=True)))
        self.assertFalse(allowed("audit",dict(stage="final",scope="appendix")))

    def test_running_process_checks_pause_before_retry(self):
        with TemporaryDirectory() as tmp, patch.object(agents, "GEMINI_PAUSED", False), \
                patch.object(agents, "GEMINI_PAUSE", Path(tmp)/"pause"), \
                patch.object(agents.subprocess, "run") as call:
            agents.GEMINI_PAUSE.touch()
            with self.assertRaisesRegex(Stop, "paused"):
                agents._recover("agy", ["agy"], "prompt", Path(tmp), 1, subprocess.TimeoutExpired("agy", 1))
            call.assert_not_called()

    def test_dual_votes_and_historical_membership(self):
        with patch.object(team, "TRIO", team.DUAL_PANEL):
            ready = vote(choice="CONSOLIDATE")
            self.assertEqual(strategic_policy.decide(packet(), dict(astra=ready, opus=ready))["action"],
                             "CONSOLIDATE")
            self.assertNotEqual(strategic_policy.decide(packet(), dict(astra=ready, opus=vote()))["action"],
                                "CONSOLIDATE")
            for invalid in (dict(astra=ready), dict.fromkeys(team.FULL_PANEL, ready)):
                with self.assertRaises(Stop):
                    strategic_policy.decide(packet(), invalid)
            self.assertEqual(team.recorded_panel(team.FULL_PANEL), team.FULL_PANEL)
            with self.assertRaises(Stop):
                team.recorded_panel(["astra", "neon"])

    def test_completed_reconstruction_survives_switch(self):
        record = dict(test="question", proposal={"argument":"proof"})
        answer = dict(status="REFUTED", statement="claim", argument="counterexample",
                      check="checked", remaining="none")
        with TemporaryDirectory() as tmp, patch.object(agents, "auth"), \
                patch.object(agents, "ask", return_value=answer) as ask:
            def derive(model):
                with patch.dict(verification.ROUTES, derive=("math-reconstruction", model)):
                    return verification._step(Path(tmp).resolve(), "claim", record, "derive", {}, run=True)
            self.assertEqual(derive("neon"), answer)
            self.assertEqual(derive("opus"), answer)
            ask.assert_called_once()
            path = next(Path(tmp).rglob("derive-*.json"))
            write(path, dict(input="changed", output=answer))
            with self.assertRaises(Stop):
                derive("opus")

    def test_role_model_override_and_unconditional_assignment(self):
        import json as _json
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            role_cfg = root / "role-models.json"
            write(role_cfg, {
                "review": "gemini-flash-next",
                "transitions": {"model": "gemini-4-neon-2-medium", "effort": "medium"},
                "layout": {"model": "gemini-flash-next", "effort": ""},
                "agy": {"reader": "gemini-flash-next"},
            })
            # 1. assigned_call forwards assignment=(role, task) unconditionally even when GEMINI_SELECTIVE is False.
            with patch.object(agents, "GEMINI_SELECTIVE", False), \
                    patch.object(agents, "invoke", return_value={"ok": True}) as mock_invoke:
                agents.assigned_call("neon", "review", {"target": "math-1"}, "prompt", root, False)
            mock_invoke.assert_called_once_with("neon", "prompt", root, False, assignment=("review", {"target": "math-1"}))

            # 2. invoke applies local/role-models.json without modifying MODELS["neon"].
            seen_cmds = []
            def fake_run(cmd, **kw):
                seen_cmds.append(cmd)
                if cmd[0] == "/bin/agy":
                    line = _json.dumps({"event": "result", "result": {"status": "SUCCESS", "response": '{"ok": true}'}})
                    return subprocess.CompletedProcess(cmd, 0, stdout=(line + "\n").encode(), stderr=b"")
                if cmd[0] == "/bin/codex":
                    line = _json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": '{"ok": true}'}})
                    return subprocess.CompletedProcess(cmd, 0, stdout=(line + "\n").encode(), stderr=b"")
                return subprocess.CompletedProcess(cmd, 0, stdout=b'{"ok": true}', stderr=b"")

            before_neon = agents.MODELS["neon"]
            with patch.object(agents, "ROLE_MODELS", role_cfg), \
                    patch.object(agents, "GEMINI_PAUSED", False), \
                    patch.object(agents, "GEMINI_SELECTIVE", False), \
                    patch.object(agents, "_enabled"), \
                    patch.object(agents, "executable", side_effect=lambda p: f"/bin/{p}"), \
                    patch.object(agents.subprocess, "run", side_effect=fake_run):
                agents.assigned_call("neon", "review", {}, "p", root, False)
                agents.assigned_call("neon", "transitions", {}, "p", root, False)
                agents.assigned_call("neon", "layout", {}, "p", root, False)
                agents.assigned_call("neon", "reader", {}, "p", root, False)
                agents.assigned_call("neon", "mathematics", {}, "p", root, False)
                # Flat gemini-* override must NOT hijack claude/opus or codex/astra.
                agents.assigned_call("opus", "review", {}, "p", root, False)
                agents.assigned_call("astra", "reader", {}, "p", root, False)
            self.assertEqual(agents.MODELS["neon"], before_neon)
            self.assertEqual(seen_cmds[0][:5], ["/bin/agy", "--model", "gemini-flash-next", "--effort", "high"])
            self.assertEqual(seen_cmds[1][:5], ["/bin/agy", "--model", "gemini-4-neon-2-medium", "--effort", "medium"])
            self.assertEqual(seen_cmds[2][:3], ["/bin/agy", "--model", "gemini-flash-next"])
            self.assertNotIn("--effort", seen_cmds[2])
            self.assertEqual(seen_cmds[3][:5], ["/bin/agy", "--model", "gemini-flash-next", "--effort", "high"])
            self.assertEqual(seen_cmds[4][:5], ["/bin/agy", "--model", "gemini-4-neon", "--effort", "high"])
            self.assertEqual(seen_cmds[5][:5], ["/bin/claude", "--model", "claude-opus-5-6", "--effort", "xhigh"])
            self.assertEqual(seen_cmds[6][:6], ["/bin/codex", "exec", "--model", "gpt-6.3-astra", "--effort", "high"])
