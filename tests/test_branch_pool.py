import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pwo import branch_pool as pool, continuation, tabular
from pwo.common import Stop, read, write


def idea(i):
    return dict(id=f"lead_{i}", domain=f"field_{i}", proposal=f"Acquire {i}", scope="Forecast")


class TestBranches(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root / "research/branches"
        self.cfg = dict(question="When is the signal useful?", target=3, leads=[idea(i) for i in range(3)])
        write(self.root / pool.CONFIG, self.cfg)
        auth = patch.object(pool.agents, "auth")
        self.auth = auth.start()
        self.addCleanup(auth.stop)

    def launch(self, **options):
        return pool.run(self.root, live=True, allow_agy=True, **options)

    def test_three_concurrent_failures_isolated_replacements_and_resume(self):
        barrier = threading.Barrier(3, timeout=8)
        started = []
        def execute(root, cfg, lead, stage):
            key = lead["id"]
            started.append(key)
            stage("CHECKING", key)
            if key in ("lead_0", "lead_1", "lead_2"):
                barrier.wait()
            if key == "lead_1":
                raise Stop("test interruption")
            return dict(phase="COMPLETE", reason="Measured", metrics={"cost": -0.1})
        fresh = dict(leads=[idea(3), idea(4)], reason="Two feasible leads")
        exhausted = dict(leads=[], reason="No fresh leads")
        with patch.object(pool, "_run_lead", execute), patch.object(
                pool, "_refill", side_effect=[fresh, exhausted]):
            state = self.launch()
        self.assertCountEqual(started, [f"lead_{i}" for i in range(5)])
        self.assertEqual(state["active"], [])
        self.assertEqual(state["phase"], "INTERRUPTED")
        self.assertIn("test interruption", state["states"]["lead_1"]["reason"])
        self.assertEqual(len(read(self.base / "evidence.json")), 4)
        with patch.object(pool, "_run_lead", return_value=dict(phase="COMPLETE", reason="Ready")) as work:
            self.launch(once=True)
            work.assert_not_called()
            self.assertEqual(self.launch(once=True, retry=True)["phase"], "BATCH_COMPLETE")
            self.assertEqual(work.call_count, 1)
            self.assertEqual(work.call_args.args[2]["id"], "lead_1")

    def test_exhaustion_and_operational_failure_have_different_states(self):
        write(self.root / pool.CONFIG, dict(self.cfg, leads=[]))
        with patch.object(pool, "_refill", side_effect=Stop("provider timeout")):
            state = self.launch()
            self.assertEqual(state["phase"], "INTERRUPTED")
            self.assertIn("timeout", state["reason"])
        with patch.object(pool, "_refill", return_value=dict(reason="No evidence", leads=[])):
            self.assertEqual(self.launch()["phase"], "EXHAUSTED")

    @patch.object(pool.agents, "GEMINI_PAUSED", False)
    @patch.object(pool, "_run_lead", side_effect=AssertionError("Unexpected online lead"))
    @patch.object(pool, "_refill", side_effect=AssertionError("Unexpected online refill"))
    def test_no_network_without_opt_in_and_bounded_target(self, refill, lead):
        for options in ({}, dict(live=True), dict(allow_agy=True)):
            with self.assertRaises(Stop):
                pool.run(self.root, **options)
        for n in [True, 2, 6, "3"]:
            write(self.root / pool.CONFIG, dict(self.cfg, target=n))
            with self.assertRaises(Stop):
                self.launch()
        self.auth.assert_not_called()
        lead.assert_not_called()
        refill.assert_not_called()

    def test_handoff_never_starts_a_second_copy_of_an_active_study(self):
        from concurrent.futures import Future
        future = Future()
        future.set_result(dict(phase="COMPLETE", reason="Original job finished"))
        with patch.object(pool, "_run_lead", return_value=dict(phase="COMPLETE",reason="Done")) as worker:
            result = pool._schedule(self.root, self.cfg, once=True, inflight={future:"lead_0"})
            self.assertEqual(result["states"]["lead_0"]["reason"], "Original job finished")
            self.assertCountEqual([c.args[2]["id"] for c in worker.call_args_list], ["lead_1","lead_2"])
            with self.assertRaises(Stop):
                pool._schedule(self.root, self.cfg, once=True, inflight={future:"missing"})

    def test_paused_queue_and_lock(self):
        write(self.base / "PAUSE", "")
        with patch.object(pool, "_run_lead") as work, patch.object(pool, "_refill") as refill:
            state = self.launch()
            self.assertEqual(state["phase"], "PAUSED")
            self.assertEqual(len(state["queued"]), 3)
            self.assertFalse(state["active"])
            work.assert_not_called()
            refill.assert_not_called()
        with pool.research.exclusive(self.base), self.assertRaises(Stop):
            self.launch()
        write(self.root / pool.CONFIG, dict(self.cfg, question="Changed"))
        with self.assertRaises(Stop):
            self.launch()

    def test_stale_heartbeat_cannot_claim_active_workers(self):
        saved = dict(phase="RUNNING", active=["lead_0"], updated=100)
        write(self.base / "status.json", saved)
        with patch.object(pool.time, "time", return_value=161):
            report = pool.status(self.root)
        self.assertEqual(report["phase"], "STALE")
        self.assertEqual(report["last_active"], ["lead_0"])
        self.assertFalse(report["active"])
        self.assertEqual(read(self.base / "status.json"), saved)
        self.auth.assert_not_called()

    def test_status_uses_a_fresh_handover_only_while_draining(self):
        old = dict(phase="DRAINING", updated=100, active=["lead_0"])
        new = dict(phase="RUNNING", updated=103, active=["lead_0","lead_1"], handover="Transition")
        write(self.base / "status.json", old)
        write(self.base / "live.json", new)
        with patch.object(pool.time, "time", return_value=106):
            self.assertEqual(pool.status(self.root), new)
        with patch.object(pool.time, "time", return_value=121):
            self.assertEqual(pool.status(self.root), old)

    def test_windows_cli_releases_working_directory_after_exit(self):
        busy = PermissionError("busy")
        busy.winerror = 32
        with patch.object(pool.agents.tempfile, "TemporaryDirectory") as new, \
                patch.object(pool.agents.time, "sleep"):
            temp = new.return_value
            temp.cleanup.side_effect = [busy, busy, None]
            with pool.agents._workspace() as work:
                self.assertEqual(work, temp.name)
            self.assertEqual(temp.cleanup.call_count, 3)
            temp.cleanup.side_effect = PermissionError("other")
            with self.assertRaisesRegex(PermissionError, "other"), pool.agents._workspace():
                pass

    def test_deduplicate_aliases_and_block_reserved_names(self):
        self.assertEqual(pool._new([dict(idea(1), domain="field-0"),
                                    dict(idea(2), proposal="Acquire 0!"), idea(3), idea(3)], [idea(0)]), [idea(3)])
        for name in ["../lead", "plans", "C:/", "status"]:
            with self.assertRaises(Stop):
                pool._new([dict(idea(2), id=name)], [])

    def test_feedback_survives_repeated_publish_and_keeps_negative_results(self):
        prior = dict(summary="Main experiment", sources=["primary"], suggestions=["challenge"])
        write(self.root / "research-update.json", prior)
        bad = dict(gain_ar=0, gain_j=.04, worst_a=.4, mean_delta=.011)
        for _ in range(2):
            pool._feedback(self.root, self.cfg["leads"],
                           {"lead_0":dict(phase="PLANNING", metrics=bad), "lead_1":dict(phase="SEARCHING")})
        update = continuation.update(self.root)
        self.assertEqual(update["summary"].count("Automatic application evidence"), 1)
        self.assertIn("Main experiment", update["summary"])
        self.assertEqual(update["suggestions"], prior["suggestions"])
        self.assertEqual(len(update["sources"]), 2)
        evidence = read(self.base / "evidence.json")
        self.assertEqual(len(evidence), 1)
        self.assertFalse(evidence[0]["guard_pass"])

    def test_source_rejection_stops_after_freeze(self):
        options = [{"id":"uci_9"}, {"id":"uci_10"}]
        def prepare(folder, cfg, lead, choice, source, stage):
            write(folder / source["id"] / "freeze.json", {"heldout":True})
            raise Stop("No valid adapter")
        with patch.object(pool, "search"), patch.object(pool, "shortlist", return_value=({}, options)), \
                patch.object(pool, "prepare", side_effect=prepare) as attempt, self.assertRaises(Stop):
            pool._run_lead(self.root, self.cfg, idea(0), lambda *a: None)
        self.assertEqual(attempt.call_count, 1)

    def test_preprocessing_fit_development_only_freeze_replay_and_drift(self):
        folder = self.base / "lead_0"
        path = self.root / "archive"
        write(path, "archive")
        raw = [[i] for i in range(100)]
        spec = dict(members=[{}], split=dict(kind="ordered", fraction=.5, gap=0),
                    schema="time and signal", brief="Forecast", budget=.5, qc="Time cut", source="guest only")
        source = dict(id="uci_9")
        target = folder / "uci_9"
        def execute(source, func, data, **kwargs):
            if func=="fit":
                self.assertEqual([r[0] for r in data], list(range(50)))
                return {"fit":True}
            self.assertTrue(kwargs["state"]["fit"])
            if data[0][0] >= 50:
                self.assertTrue((target / "freeze.json").is_file())
            return [[i, i//5, x] for i,x in data]
        args = folder, self.cfg, idea(0), {}, source, lambda *a:None
        with patch.object(pool, "acquire", return_value=(path, {})), \
                patch.object(tabular, "read_table", return_value=(["time"], raw)), \
                patch.object(pool.python_guest, "engine", return_value="guest"), \
                patch.object(pool.python_guest, "execute", side_effect=execute) as guest, \
                patch.object(pool.agents, "ask", side_effect=[spec,{"pass":True,"findings":"ok","repairs":[]}]):
            output = pool.prepare(*args)
            self.assertEqual(output[1]["counts"], [50, 50])
            self.assertEqual(guest.call_count, 6)
            self.assertEqual(pool.prepare(*args), output)
            self.assertEqual(guest.call_count, 6)
            write(target / "audit-1.json", {"output":{"pass":False}})
            with self.assertRaises(Stop):
                pool.prepare(*args)

    def test_embargo_grouping_and_malformed_records(self):
        raw = [[i%40, i] for i in range(200)]
        dev, test = pool._partition(raw, dict(kind="time", columns=[1], dev_until=80, test_from=100))
        self.assertEqual((len(dev),len(test)), (80,100))
        dev, test = pool._partition(raw, dict(kind="groups", columns=[0]))
        self.assertFalse({r[1] for r in dev} & {r[1] for r in test})
        records = [[i, i//5, i%2, i%4, i%2, i%2, (i//3)%2] for i in range(40)]
        rows = [[i] for i in range(40)]
        pool._rows(records, rows, True)
        for k, value in [(0,40), (0,1), (1,-1), (2,8), (3,32), (4,1), (5,2), (5,float("nan"))]:
            broken = [r[:] for r in records]
            broken[0][k] = value
            with self.assertRaises(Stop):
                pool._rows(broken, rows, True)
