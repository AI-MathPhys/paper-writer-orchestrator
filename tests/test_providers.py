"""Exercise provider changes in a disposable checkout. No live CLI calls."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, exploration, research, team, strategic_policy, verification
from pwo.common import Stop, write
from test_strategy import packet, vote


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
            run("-m", "pwo", "providers", "--resume-gemini")
            run("-c", "from pwo import team, agents; assert team.TRIO == team.FULL_PANEL "
                "and agents.IMPLEMENTER == 'neon'")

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
