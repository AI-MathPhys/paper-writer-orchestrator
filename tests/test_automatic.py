"""No model accounts needed. Execute the actual guest in a fresh process."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import automatic, cycle, decision, demo, exploration, opportunity, research, numerics, evidence
from pwo.common import Stop, git, manifest, read, write, digest
from pwo.cycle import commit, initialize

SOURCE = """
function run({n,rng,data}) {
  if (typeof process !== "undefined" || typeof require !== "undefined" ||
      typeof fetch !== "undefined" || typeof Date !== "undefined" ||
      typeof Math.random !== "undefined" || typeof setTimeout !== "undefined") throw Error("unexpected");
  const rows=[];
  for(let i=0;i<n;i++) { const x=rng(), y=x+(data?data[0][0]:2); rows.push({x,y,gap:y-x}); }
  return rows;
}
"""


class Numerics(unittest.TestCase):
    def test_disposable_runtime(self):
        one = numerics.execute(SOURCE, 8, 55, [[4]])
        self.assertEqual(one, numerics.execute(SOURCE, 8, 55, [[4]]))
        self.assertNotEqual(one, numerics.execute(SOURCE, 8, 56, [[4]]))
        self.assertAlmostEqual(one[0]["gap"], 4)

    def test_invalid_output_or_timeout(self):
        for source in ["function run(){while(true){}}", "function run(){require('fs')}", "run(]"]:
            with self.assertRaises(Stop):
                numerics.execute(source, 3, 1, seconds=.1)

    def test_middle_replay_rejects_undisclosed_state(self):
        batch = numerics.execute(automatic._per_row(SOURCE,verify=True), 8, 500)
        self.assertEqual(len(batch), 8)
        self.assertEqual(batch[4],numerics.execute(SOURCE,1,504)[0])
        source = "function run(){globalThis.counter=(globalThis.counter||0)+1;return [{x:counter}]}"
        with self.assertRaises(Stop):
            numerics.execute(automatic._per_row(source,verify=True),8,500)

    def test_host_estimator(self):
        self.assertAlmostEqual(numerics.binomial_upper(0, 4096), 1-.05**(1/4096))
        self.assertAlmostEqual(numerics.binomial_upper(1, 2), .95**.5)
        self.assertEqual(numerics.binomial_upper(2, 2), 1.)
        plan = dict(metrics=dict(pair="Difference"))
        r = numerics.summarize([{"pair":-1},{"pair":3}], plan, 2)
        self.assertEqual(r["metrics"], {"pair":1})
        self.assertEqual(r["details"]["mc_se"]["pair"], 2)
        for bad in [True, "1", None, float("inf"), float("nan")]:
            with self.assertRaises(Stop):
                numerics.summarize([{"pair":1},{"pair":bad}], plan, 2)
        with self.assertRaises(Stop):
            numerics.summarize([{"pair":1,"hidden":1},{"pair":2}], plan, 2)
        with self.assertRaises(Stop):
            numerics.summarize([{"pair":1}], plan, 2)


class Automatic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "paper"
        initialize(self.root)
        snapshot = self.root / "cycles/0001/snapshot"
        write(snapshot / "paper/main.tex", r"\begin{document}A fixed scientific question.\end{document}")
        head = commit(self.root, "Freeze", "cycles")
        git(self.root, "tag", "cycle-0001-rc1")
        self.parent = dict(cycle="0001", mode="codex-only", tag="cycle-0001-rc1", commit=head,
                           hashes=manifest(snapshot), verdict=decision.PIVOT,
                           open={"0001-empirical-1":"Does intervention work?"}, tasks=["Test mechanism"])
        write(self.root / "cycles/0001/decision.json", self.parent)
        write(self.root / "state.json", dict(last=self.parent))
        commit(self.root, "Review", "cycles", "state.json")
        self.calls = []
        self.fail = self.repair = self.pilot = self.ready = False
        for stub in [patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=self.ask)]:
            stub.start()
            self.addCleanup(stub.stop)

    def ask(self, role, folder, packet, provider, retry):
        self.calls.append((role, packet))
        if role == "study-design":
            return dict(study="new_"+folder.name, addresses=list(self.parent["open"]),
                        system="numerical_fixture", contrast="paired_gap",
                        headline=["gap"], pilot_summary="Paired comparison on independent draws.",
                        question="X?", why="Review", protocol="Compare", prediction="Lower",
                        rival="Higher", falsifier="Positive", checks="paired", n=64,
                        metrics=dict(x="First",y="Second",gap="Second minus first"))
        if role == "study-code":
            self.assertNotIn("seed", packet)
            return dict(source="function run() {return []}" if self.pilot and not packet["revision"] else SOURCE,
                        notes="Numerical", runner="must never run")
        if role == "study-audit":
            if self.repair:
                self.repair=False
                return {"pass":False, "findings":"Bug","repairs":["Check pairing"]}
            return {"pass":True, "findings":"Inspected","repairs":[]}
        if role == "study-correction":
            return dict(allow=False, reason="No valid correction")
        common = dict(finding="Higher",limitation="Small",next_test="Harder test")
        if role == "research-review":
            if self.fail:
                raise Stop("interrupted")
            return dict(common, outcome="REFUTED", anchors=["gap"])
        self.assertNotIn("last_panel", packet)
        self.assertNotIn("review", packet["experiments"][0])
        return dict(common, recommendation="CONSOLIDATE" if self.ready else "EXPLORE",
                    breadth_limit="The single analytic identity fixes this comparison in every system." if self.ready else "",
                    oral_case=self.ready, anchors=["auto1_gap"])

    def go(self, rounds=1):
        return automatic.iterate(self.root, live=True, codex_only=True, rounds=rounds)

    def test_mixed_autonomous_keeps_exploring_until_panel_ready(self):
        parent = dict(self.parent,mode="live")
        calls = []
        def ask(role,folder,packet,provider,retry):
            if role in ("applications","application-review"):
                from pwo import applications
                return applications.fixture(role,packet)
            if role=="research-continuation":
                n=packet["completed"]
                return dict(action="CONTINUE",direction=f"lead_{n}",value=5,test=f"Study {n+1}",
                            rival="Reference",falsifier="Tied",reason="Decisive")
            if role=="experiment-plan":
                return dict(plan="Test",gaps=[])
            if role=="study-design":
                calls.append(packet.get("direction",{}).get("test"))
                self.ready=len(calls)==4
            return self.ask(role,folder,packet,provider,retry)
        with patch("pwo.research._parent",return_value=parent),patch("pwo.agents.ask",side_effect=ask):
            status=automatic.iterate(self.root,live=True,allow_agy=True)
        self.assertEqual(status["verdict"],"PLAN_CONFIRMATION")
        self.assertEqual(calls,[None,"Study 2","Study 3","Study 4"])

    def test_long_panel_history_keeps_original_metric_numbers(self):
        context=dict(question="Question",objections={},preceding_studies=[],direction={"test":"New"},
                     research_update={"summary":"External replication"})
        record=dict(plan=dict(study="study",question="Q",protocol="P",prediction="Prediction",
                              falsifier="Failure"), labels={"gain":"Gain"},
                    result=dict(metrics={"gain":0},details={}))
        def inspect(folder,name,role,model,packet,validate,retry):
            items=packet["experiments"]
            self.assertEqual(packet["older_studies_omitted"],15)
            self.assertEqual(packet["additional_evidence"],"External replication")
            self.assertEqual(len(items),10)
            self.assertIn("auto16_gain",items[0]["metrics"])
            self.assertIn("auto25_gain",items[-1]["metrics"])
            return {}
        with patch("pwo.automatic._ask",side_effect=inspect):
            automatic._judge(self.root,context,[record]*25,True,False)

    def test_archive_never_falls_back_to_an_unrelated_simulation(self):
        self.parent.update(opportunity=demo.reply(opportunity.ROLE))
        with patch("pwo.research._parent", return_value=self.parent):
            result = self.go()
        self.assertEqual(result["verdict"], "NEEDS_EVIDENCE")
        self.assertEqual(self.calls, [])
        self.assertIn("archived", result["reason"])

    def test_autonomous_pre_draft_pilot_is_reviewed_and_reused(self):
        root = self.root.parent / "undrafted"
        initialize(root)
        prospect = dict(demo.reply(opportunity.ROLE), route="SIMULATION")
        received = []
        def ask(role, folder, task, provider, retry):
            if role == opportunity.ROLE:
                received.append(task.get("pilot"))
                return prospect
            if role == "study-design":
                self.assertEqual(task["opportunity"], prospect)
                return dict(self.ask(role, folder, task, provider, retry), addresses=["oral"])
            if role in ("study-code", "study-audit", "research-review"):
                return self.ask(role, folder, task, provider, retry)
            return exploration.fixture(role, task)
        with patch("pwo.agents.ask", side_effect=ask):
            options = dict(live=True, codex_only=True, pilot=True, rounds=1)
            first = cycle.run(root, **options)
            self.assertEqual(first["verdict"], "EXPLORE")
            self.assertEqual(first["pilot"]["outcome"], "REFUTED")
            self.assertEqual(first["pilot"]["result"]["metrics"]["gap"], 2)
            self.assertFalse((root/"cycles").exists())
            with patch("pwo.numerics.execute", side_effect=AssertionError):
                second = cycle.run(root, **options)
                self.assertEqual(received, [None, first["pilot"]])
                self.assertEqual(first["pilot"], second["pilot"])
                rows = next((root/"exploration").glob("pilots/*/rows.json"))
                write(rows, [])
                with self.assertRaisesRegex(Stop, "pilot drift"):
                    cycle.run(root, **options)

    def test_table_pilot_uses_pinned_observations_and_checks_access(self):
        prospect = dict(demo.reply(opportunity.ROLE), route="TABLE")
        packet = dict(results={"joint": 1}, question="Test the gap", limitations=["Pilot"])
        folder = self.root / "exploration"
        with self.assertRaisesRegex(Stop, "pinned"):
            automatic.early_study(folder, "a", packet, prospect, None, None, True, False)
        self.assertFalse(self.calls)
        write(self.root / "study-data.json", [[7]])
        write(self.root / "autonomy.json", dict(data_description="Test offset",
              data_sha256=digest(self.root / "study-data.json")))
        options, data = automatic.study_data(self.root)
        self.parent["open"] = {"oral": prospect["test"]}
        summary = automatic.early_study(folder, "a", packet, prospect, options["data_description"],
                                        data, True, False)
        self.assertEqual(summary["result"]["metrics"]["gap"], 7)
        write(self.root / "study-data.json", [[8]])
        with self.assertRaisesRegex(Stop, "pinned"):
            automatic.study_data(self.root)

    def folder(self, status):
        return self.root/"research/automatic"/status["campaign"]/"001"

    def test_no_registered_runner_two_rounds_and_handoff(self):
        self.repair = True
        with patch("pwo.research._measure", side_effect=AssertionError):
            first = self.go()
            self.assertEqual(first["verdict"], "EXPLORE")
            self.assertTrue((self.folder(first)/"code-2.json").exists())
            status = self.go()
        self.assertEqual(len(status["rounds"]), 2)
        with patch("pwo.agents.ask", side_effect=AssertionError), patch("pwo.agents.auth", side_effect=AssertionError):
            self.assertEqual(automatic.replay(self.root,2)["rows"],64)
            with self.assertRaisesRegex(Stop,"existing"):
                automatic.replay(self.root,3)
        designs = [x for role,x in self.calls if role=="study-design"]
        self.assertEqual(designs[0]["runtime"],automatic.RUNTIME)
        self.assertTrue(all("runtime" in packet for role,packet in self.calls if role=="study-code"))
        self.assertEqual(designs[1]["new_studies"][0]["review"]["outcome"], "REFUTED")
        self.assertIn("Harder test", designs[1]["tasks"])
        packet=research.handoff(self.root,self.parent,"codex-only")
        self.assertAlmostEqual(packet["measurements"]["auto2_gap"]["raw"], 2)
        self.assertNotIn("review",packet["numbers"]["auto1"])
        evidence.capture(self.root,self.root/"next",read(self.root/"project.json"),"0002",False,reopened=packet)
        self.assertEqual(read(self.root/"state.json")["last"], self.parent)
        write(self.folder(first)/"experiment.js", "tampered")
        with self.assertRaisesRegex(Stop, "drift"):
            research.handoff(self.root, self.parent, "codex-only")

    def test_pilot_repair_data_privacy_and_input_drift(self):
        self.pilot=True
        table=self.root/"study-data.json"
        write(table,[[7.87876]])
        write(self.root/"autonomy.json",dict(data_sha256=digest(table),data_description="Numbers"))
        status=self.go()
        self.assertTrue((self.folder(status)/"code-2.json").exists())
        self.assertNotIn("7.87876",str(self.calls[0]))
        self.assertAlmostEqual(status["rounds"][0]["result"]["metrics"]["gap"],7.87876)
        write(table,[[42]])
        with self.assertRaisesRegex(Stop,"pinned"):
            self.go()

    def test_crash_after_measurement(self):
        self.fail=True
        with self.assertRaisesRegex(Stop,"interrupted"):
            self.go()
        self.fail=False
        with patch("pwo.numerics.execute",side_effect=AssertionError):
            self.go()
        self.assertEqual(sum(k=="study-design" for k,_ in self.calls),1)

    def test_advisory_only_early_stop(self):
        self.ready=True
        status=self.go(rounds=3)
        self.assertEqual(status["verdict"],"ADVISORY_ONLY")
        self.assertEqual(len(status["rounds"]),1)
        self.assertEqual(self.go(),status)

    def test_consensus_without_a_breadth_reason_keeps_exploring(self):
        self.ready = True
        def votes(role, folder, context, provider, retry):
            reply = self.ask(role, folder, context, provider, retry)
            if role == "research-panel" and context["lens"] == "empirical":
                reply["breadth_limit"] = ""
            return reply
        with patch("pwo.agents.ask", side_effect=votes):
            status = self.go(2)
        self.assertEqual(status["verdict"], "EXPLORE")
        self.assertFalse(status["oral_signal"])
        self.assertEqual(status["breadth"]["systems"], 1)
        self.assertEqual(status["breadth"]["completed"], 2)
        self.assertEqual(status["breadth"]["comparisons"], 1)

    def test_failed_audits_stop_before_measurement(self):
        with patch("pwo.automatic._pilot",return_value=dict(ok=True,digest="example")), \
             patch("pwo.automatic._measure",side_effect=AssertionError):
            def reject(role, folder, packet, provider, retry):
                self.repair = True
                return self.ask(role, folder, packet, provider, retry)
            with patch("pwo.agents.ask",side_effect=reject), self.assertRaisesRegex(Stop,"Three failed"):
                self.go()
        self.assertEqual(sum(role=="study-code" for role,_ in self.calls),3)
        self.assertFalse((self.root/"research/automatic/latest.json").exists())

    def test_correction_preserves_prediction_and_seeds(self):
        def correct(role, folder, packet, provider, retry):
            if role == "study-correction":
                return dict(allow=True, reason="Fix sanity check only", checks="Check difference", attempt=2,row_seed=5400)
            if role == "study-audit":
                self.repair = "correction" not in packet["design"]
            return self.ask(role, folder, packet, provider, retry)
        with patch("pwo.agents.ask",side_effect=correct):
            status=self.go()
        folder=self.folder(status)
        rows=read(folder/"rows.json")
        self.assertEqual(rows[1],numerics.execute(SOURCE,1,5401)[0])
        self.assertEqual(read(folder/"freeze.json")["design"]["prediction"],"Lower")
        self.assertEqual(automatic.replay(self.root,1)["metrics"],3)

    def test_cli_pivot_without_local_consent(self):
        from pwo import __main__ as cli
        argv = ["pwo","run",str(self.root),"--live","--codex-only","--auto-research","--autonomous","--rounds","1"]
        with patch("sys.argv",argv), patch.object(cli,"run",return_value=self.parent), \
             patch("pwo.research.iterate",side_effect=AssertionError):
            self.assertEqual(cli.main(),0)
        self.assertTrue((self.root/"research/automatic/report.md").is_file())
        self.assertFalse((self.root/"research.json").exists())

    def test_live_ml_cli_reopens_scientific_pivots_by_default(self):
        from pwo import __main__ as cli
        argv = ["pwo", "run", str(self.root), "--live", "--allow-agy"]
        status = dict(tag="automatic", verdict="EXPLORE", mode="live", reason="Round limit")
        for flags, changes, expected in [
            ([], {}, True), (["--stop-after-review"], {}, False), (["--review-only"], {}, False),
            ([], dict(open={}), False), ([], dict(verdict=decision.REVISE), False),
        ]:
            with self.subTest(flags=flags, changes=changes), patch("sys.argv", argv + flags), \
                    patch.object(cli, "run", return_value=dict(self.parent, tag="paper", **changes)), \
                    patch("pwo.automatic.iterate", return_value=status) as iterate, \
                    patch("pwo.research.iterate", side_effect=AssertionError):
                self.assertEqual(cli.main(), 0)
                self.assertEqual(iterate.called, expected)
                if expected:
                    self.assertIsNone(iterate.call_args.kwargs["rounds"])

    def test_no_scientific_pivot(self):
        with patch("pwo.research._parent",return_value=dict(self.parent,verdict=decision.REVISE)):
            with self.assertRaisesRegex(Stop,"scientific"):
                self.go()
        self.assertFalse(self.calls)

    def test_referee_requires_active_independent_replay(self):
        def respond(role, folder, packet, provider, retry):
            if role == "study-correction":
                return dict(allow=True,reason="Missing independent replay",checks="Replay middle",
                            attempt=3,row_seed=1100)
            if role == "study-audit":
                self.repair = "verification" not in packet
            return self.ask(role,folder,packet,provider,retry)
        with patch("pwo.agents.ask",side_effect=respond):
            status=self.go()
        folder=self.folder(status)
        self.assertFalse(read(folder/"audit-4.json")["output"]["pass"])
        self.assertTrue(read(folder/"audit-5.json")["output"]["pass"])
        self.assertEqual(len(read(folder/"rows.json")),64)
        self.assertEqual(automatic.replay(self.root,1)["rows"],64)
