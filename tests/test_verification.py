from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, exploration, review_context, strategy, team, verification as v
from pwo.common import Stop, read, write


class VerificationTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root/v.BASE
        auth = patch.object(agents, "auth")
        auth.start()
        self.addCleanup(auth.stop)
        self.calls = []
        ask = patch.object(agents, "ask", side_effect=self.answer)
        self.ask = ask.start()
        self.addCleanup(ask.stop)
        proof = patch.object(v.lean_loop, "drive", return_value=dict(status="PROPOSED"))
        self.drive = proof.start()
        self.addCleanup(proof.stop)

    def commit(self, name="bound", proof="private solution", status="DERIVED"):
        def receipt(key, data):
            write(folder/(key+".json"), dict(output=data, sha256=exploration._hash(data)))
        folder = self.root/v.THEORY/name
        author = dict(status=status, impact="answer", limitation="conditions", argument=proof)
        receipt("author", author)
        for model in team.TRIO:
            receipt(model, dict(author, argument="private audit"))
        receipt("result", dict(test="Solve "+name, study=name, outcome="PROVISIONAL",
                impact="answer", limitation="conditions", assessments={k:dict(status=status) for k in team.TRIO}))

    def answer(self, role, folder, task, model):
        self.calls.append((role, model))
        if role == "math-statement":
            return dict(model="finite game", assumptions="finite", claim="value")
        if role == "math-reconstruction":
            self.assertEqual(task, dict(problem=dict(model="finite game", assumptions="finite", claim="value")))
            return dict(status="DERIVED", statement="claim", argument="separate proof", check="boundary", remaining="none")
        if role == "math-comparison":
            self.assertEqual(task["independent"]["argument"], "separate proof")
            self.assertTrue(list(folder.glob("derive-*.json")))
            return dict(status="PARTIAL", scope="one case", analysis="different assumptions", remaining="missing limit")
        self.assertEqual(role, "formalizer")
        return dict(kind="partial", source="import Std\ntheorem part : True := by trivial",
                    declarations=["part"], correspondence="example", remaining="general case")

    def args(self, **values):
        args = dict(project=self.root, live=True, allow_agy=True, apply=True, follow=False,
                    release=False, adopt=False, status=False, paper_root=None, report=[])
        return SimpleNamespace(**dict(args, **values))

    def test_legacy_reconstruction_and_lean_seed_keep_their_original_identity(self):
        record = dict(test="claim", proposal=dict(argument="solution", impact="bound"))
        problem = dict(model="finite game", assumptions="finite", claim="value")
        for step, role in (("lean", "formalizer"), ("derive", "math-reconstruction")):
            with patch.dict(agents.MODELS, agents.PREVIOUS_MODELS), \
                    patch.dict(v.ROUTES, {step:(role, "fable")}):
                old = v._step(self.root, "claim", record, step, problem, run=True)
            self.calls.clear()
            with patch.dict(v.ROUTES, {step:(role, "opus")}):
                self.assertEqual(v._step(self.root, "claim", record, step, problem, run=True), old)
                self.assertEqual(self.calls, [])
                v._step(self.root, "changed", record, step, problem, run=True)
                self.assertEqual(self.calls, [(role, "opus")])

    def test_failure_visible_before_proof_drain_and_strategy_released(self):
        from contextlib import contextmanager
        base = self.root/strategy.BASE
        @contextmanager
        def draining(*args,**kwargs):
            try:
                yield
            finally:
                self.assertEqual(read(base/"progress.json")["phase"],"INTERRUPTED")
                self.assertFalse((base/".running").exists())
        with patch.object(v,"running",draining), patch.object(strategy,"_review",side_effect=Stop("panel failed")):
            with self.assertRaisesRegex(Stop,"panel failed"):
                strategy.command(self.args())

    def test_controller_backfills_both_lanes_with_experiment_and_review_running(self):
        self.commit()
        write(self.root/".running", "experiment")
        start = Barrier(3, timeout=8)
        release = Event()
        def work(role, *args):
            if role in ("math-reconstruction", "formalizer") and args[0].parent.name == "bound":
                start.wait()
                self.assertTrue(release.wait(8))
            return self.answer(role, *args)
        def review(*args, final, experiments):
            self.assertFalse(final)
            self.assertFalse(experiments)
            start.wait()
            self.assertTrue((self.base/".running").exists())
            self.assertTrue((self.root/strategy.BASE/".running").exists())
            self.commit("second")
            release.set()
        self.ask.side_effect = work
        with patch.object(strategy, "_review", side_effect=review):
            strategy.command(self.args())
        self.assertEqual((self.root/".running").read_text(), "experiment")
        self.assertEqual(set(v.status(self.root)), {"bound", "second"})
        self.assertEqual(self.drive.call_count, 2)
        for role, model in v.ROUTES.values():
            self.assertEqual(self.calls.count((role, model)), 2)
        self.assertFalse((self.base/".running").exists())

    def test_fresh_result_during_exploration_and_no_duplicate_jobs(self):
        with v.running(self.root):
            with self.assertRaises(Stop), v.running(self.root):
                pass
            self.commit()
            with v.running(self.root, attach=True):
                pass
        self.assertEqual(len(self.calls), 4)
        with v.running(self.root):
            pass
        self.assertEqual(len(self.calls), 4)
        record = review_context._theory(self.root)["bound"]
        self.assertEqual(record["status"], "PROVISIONAL")
        self.assertEqual(record["verification"]["lean_proposal"]["kernel"], "UNCHECKED")
        self.assertEqual(record["verification"]["independent"]["comparison"]["status"], "PARTIAL")
        self.commit(proof="new argument")
        self.assertNotIn("verification", review_context._theory(self.root)["bound"])
        with v.running(self.root):
            pass
        self.assertEqual(len(self.calls), 8)

    def test_interrupted_comparison_resumes_without_revealing_solution_or_repeating_lean(self):
        self.commit()
        def failed(role, *args):
            if role == "math-comparison":
                raise Stop("service unavailable")
            return self.answer(role, *args)
        self.ask.side_effect = failed
        self.assertEqual(v.command(self.args()), 1)
        self.assertEqual(v.status(self.root)["bound"]["independent"]["status"], "INTERRUPTED")
        self.assertNotIn("independent", review_context._theory(self.root)["bound"]["verification"])
        self.ask.side_effect = self.answer
        self.assertEqual(v.command(self.args()), 0)
        self.assertEqual(len(self.calls), 4)
        path = next(self.base.rglob("compare-*.json"))
        changed = read(path)
        changed["output"]["status"] = "MATCH"
        write(path, changed)
        with self.assertRaisesRegex(Stop, "changed receipt"):
            review_context._theory(self.root)

    def test_never_adopt_generated_code_or_let_bad_proof_block_math(self):
        self.commit()
        def unsafe(role, *args):
            row = self.answer(role, *args)
            if role == "formalizer":
                row.update(source="theorem bad : False := by sorry")
            return row
        self.ask.side_effect = unsafe
        with v.running(self.root):
            pass
        row = v.status(self.root)["bound"]
        self.assertEqual(row["formalization"]["status"], "INTERRUPTED")
        self.assertEqual(row["independent"]["status"], "PARTIAL")
        self.assertFalse(list(self.root.rglob("*.lean")))
        self.assertFalse(list(self.base.rglob("lean-*.json")))

    def test_pause_advisory_open_and_offline_never_dispatch(self):
        self.commit(status="OPEN")
        with v.running(self.root):
            pass
        self.commit()
        with patch.object(strategy, "_review"):
            strategy.command(self.args(apply=False))
        with self.assertRaises(Stop):
            v.command(self.args(live=False))
        write(self.base/"PAUSE", "")
        with v.running(self.root):
            pass
        v.command(self.args(status=True, live=False))
        self.ask.assert_not_called()

    def test_changed_toolchain_only_invalidates_lean(self):
        self.commit()
        with v.running(self.root):
            pass
        write(self.root/"lean/lean-toolchain", "leanprover/lean4:v4.37.1")
        row = v.status(self.root)["bound"]
        self.assertEqual(row["formalization"]["status"], "STALE")
        self.assertEqual(row["independent"]["status"], "PARTIAL")
        with v.running(self.root):
            pass
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(self.calls[-1], ("formalizer", "opus"))

    def test_open_reconstruction_cannot_be_marked_as_match(self):
        self.commit()
        def optimistic(role, *args):
            row = self.answer(role, *args)
            if role == "math-reconstruction":
                row["status"] = "OPEN"
            if role == "math-comparison":
                row["status"] = "MATCH"
            return row
        self.ask.side_effect = optimistic
        with v.running(self.root):
            pass
        self.assertEqual(v.status(self.root)["bound"]["independent"]["status"], "INTERRUPTED")
        self.assertNotIn("independent", review_context._theory(self.root)["bound"]["verification"])
