"""Scripted provider transport to exercise the real supervision and checkpoint loop."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli
from pwo.common import read, write, Stop
from pwo.mathphys import agenda, compact, example, render, supervise, telemetry


class Supervision(unittest.TestCase):
    def setUp(self):
        # This fixture scripts the research supervisor. Its synthetic citation has
        # no public edition. Exercise real release checks in their own tests.
        # Keep the on-disk scientific inventory available to downstream reviews.
        for module in ("publications.audit", "framing.gate", "prose.review", "scientific_inventory._review", "skim.audit"):
            self.enterContext(patch("pwo."+module, return_value=[]))
        self.enterContext(patch("pwo.audience.audit",return_value=dict(status="PASS",route="KEEP",tasks=[])))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/"project"
        args = ["pwo","init",str(self.root),"--profile","mathematical-physics","--venue","CMP",
                "--idea","Test a known invariant","--formalization","off"]
        with patch("sys.argv",args):
            cli.main()
        config = read(self.root/"project.json")
        config["references"] = dict(test=dict(id="doi:10.1234/example",title="Fixture",
                                               authors=["Test"],venue="For testing",year=2000))
        write(self.root/"project.json",config)
        write(self.root/"references.lock.json",config["references"])
        self.proposals = []
        self.decisions = []
        self.reject_final = False
        self.revise_once = False
        self.invalid_once = False
        self.freeze = False
        self.focuses = []
        self.branch_packets = []
        self.result = "met"
        self.block_after_focus = False
        self.editor_action = "EXPLORE"
        self.persistent = False
        self.editors = []
        self.outlines = []
        self.side_result = False
        self.editor_outcome = "partial"

    def invoke(self,model,prompt,cwd,retry):
        task = json.loads(prompt.splitlines()[-1])
        if prompt.startswith("Frozen consolidation"):
            return {k:dict(action="PASS" if "Independent expansion" in prompt else "HOLD",
                           reason="Fixture only.") for k in task["candidates"]}
        if prompt.startswith(("Independent retrospective","Reconcile the independent retrospective")):
            return dict(brief="Preserve the invariant.",
                        reviews={k:dict(finding="pair",placement="retained",reason="Same invariant.")
                                 for k in task["sources"]})
        role = prompt.split("\nYour role is ")[1].splitlines()[0]
        if role=="scope-editor":
            self.editors.append(task)
            switch=bool(task["tested_limits"])
            return dict(action="DRAFT" if task["draft_now"] else self.editor_action,
                        thesis=example.QUESTION,roots=["pair"],rationale="Check the invariant.",
                        archived="Leave higher powers aside.",blocker="Check the premise.",
                        advanced=not self.freeze,same_blocker=self.freeze,next_test="Iterate twice.",
                        gain="Uniform control.",stop_condition="Equality for all states.",journal="Quantum",
                        audience="Dynamics",fit_reason="Narrow scope.",higher_bar="A general theorem.",
                        advance_evidence="Established the second iterate.",boundary_tested=switch,
                        boundary_test_id=next(iter(task["tested_limits"]),""),
                        boundary_evidence="A counterexample prevents uniform control." if switch else "")
        if role=="outline":
            self.outlines.append(task)
        if role=="synthesis":
            row=example.answer(role,task)
            if self.side_result:
                row["claims"]=[*row["claims"],dict(example.CLAIMS[0],id="side")]
            if task.get("editor_test"):
                row["editor_outcome"]=dict(result=self.editor_outcome,evidence="Tested the second iterate.")
            return row
        if role=="core-repair":
            self.assertNotIn("prior_draft_for_revision", task)
            self.assertNotIn("repair_response", task)
            return dict(response="Tightened hypotheses.",changes=[],unresolved=[])
        if self.persistent and role=="audit" and task["lens"]=="rigor" and "article" in task:
            return dict(verdict="RESEARCH",findings="Missing limit",tasks=["Check the limit"],
                        claims={k:"Check" for k in task["claims"]})
        if role=="branch":
            self.branch_packets.append(task)
            self.proposals.append(task["objections"])
            self.focuses.append(task["focus"])
            task["execute"] = False
        if role=="challenge":
            self.decisions.append(task["focus"])
            block = self.freeze or self.block_after_focus and task["focus"]
            objection = dict(kind="proof",claim="step",evidence="Missing base case",repair="Prove step")
            return dict(reason="Core checked",blockers=[objection] if block else [],
                        result=self.result if task["focus"] else "none",assessment="Tested the orbit",
                        support=["pair"] if task["focus"] else [],progress=not self.freeze,evidence="Probe the orbit")
        if role=="opportunity":
            return dict(question="Remove an assumption" if len(self.decisions)==1 else "Another advance",
                        test="Try a smaller example",criterion="Prove uniformity",falsifier="One violating orbit",
                        change="abstract",before="One step",after="All orbits",reason="Wider scope",
                        feasible=True,untested=True,coherent=True)
        if role=="progress":
            return dict(progress=True,reason="Addressed an objection",pivot="Try a smaller example")
        if role=="audit" and task["lens"]=="rigor" and "article" in task and self.reject_final:
            self.reject_final = False
            return dict(verdict="RESEARCH",findings="Missing limit",tasks=["Check the limit"],
                        claims={k:"Check" for k in task["claims"]})
        if role=="audit" and task["lens"]=="exposition" and (self.revise_once or getattr(self,"repeat_edits",False)):
            self.revise_once = False
            return dict(verdict="REVISE",findings="Unclear",tasks=["Clarify the opening"],
                        claims={k:"Check" for k in task["claims"]})
        if role=="abstract" and self.invalid_once:
            self.invalid_once = False
            return dict(paragraphs=[])
        return example.answer(role,task)

    def compile(self,folder,article,claims,refs):
        tex, cited = render.article(article,claims,refs)
        write(folder/"main.tex",tex)
        write(folder/"layout.json",dict(overfull=[]))
        write(folder/"citations.json",cited or ["test"])
        return []

    def run_loop(self):
        with patch("pwo.agents.auth"),patch("pwo.agents.invoke",side_effect=self.invoke), \
                patch.object(render,"compile_paper",side_effect=self.compile):
            return supervise.supervise(self.root,codex_only=True,allow_agy=False)

    def test_challenge_final_reopens_and_repairs(self):
        self.side_result = self.reject_final = self.invalid_once = True
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        stats = telemetry.report(self.root)
        self.assertEqual(stats["counts"]["explored"],3)
        self.assertEqual(stats["counts"]["drafts"],2)
        self.assertEqual(stats["counts"]["invalid"],1)
        self.assertEqual(stats["cycles"]["0002"]["verdict"],"EXPLORE")
        self.assertTrue(stats["cycles"]["0002"]["draft"])
        self.assertTrue((self.root/"work/monitor/calls.csv").exists())
        self.assertEqual(stats["agents"]["branch / astra-math"]["finish"],24)
        self.assertIn("Remove an assumption",str(self.proposals[9]))
        self.assertIn("Check the limit",str(self.proposals[18]))
        for task in self.branch_packets[18:]:
            self.assertTrue(task["repair_only"])
            self.assertIsNone(task["focus"])
            self.assertNotIn("Another advance", json.dumps(task))
            self.assertNotIn("test", task["previous"]["challenge"])
            self.assertTrue(task["previous"]["claims"])
            self.assertNotIn("side",{c["id"] for c in task["previous"]["claims"]})
        self.assertTrue(all(not t["repair_only"] for t in self.branch_packets[:18]))
        saved = read(self.root/"cycles/0002/snapshot/round-1/synthesis.json")
        self.assertEqual(saved["challenge"]["opportunity"], "Another advance")
        self.assertFalse(stats["active"])
        cli.verify(self.root,None)

    def test_revision_does_not_inflate_exploration(self):
        self.revise_once = True
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        stats = telemetry.report(self.root)
        self.assertEqual(stats["counts"]["explored"],2)
        self.assertEqual(stats["counts"]["drafts"],2)
        latest=read(self.root/"work/consolidation/latest.json")
        self.assertTrue(latest["editor"]["assessment_only"])
        self.assertTrue((Path(latest["result"]["path"])/"article.json").exists())

    def test_repeated_manuscript_edits_stop_after_two_repairs(self):
        self.repeat_edits=True
        self.assertEqual(self.run_loop(),"PAUSED")
        stats=telemetry.report(self.root)
        self.assertEqual(stats["counts"]["drafts"],3)
        self.assertEqual(stats["counts"]["explored"],2)

    def test_frozen_draft_pauses_after_two_repairs_and_resumes_without_extra_calls(self):
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        self.persistent=True
        with patch("pwo.agents.auth"),patch("pwo.agents.invoke",side_effect=self.invoke) as invoke, \
                patch.object(render,"compile_paper",side_effect=self.compile):
            settings=dict(live=True,codex_only=True,allow_agy=False)
            result=compact.run(self.root,settings,draft_now=True)
            self.assertEqual(result["verdict"],"PAUSED")
            self.assertEqual(result["repairs"],2)
            self.assertIn("Check the limit",result["issues"])
            self.assertEqual(list(result["claims"]),["step","pair"])
            self.assertEqual(result["journal"],"CMP")
            count=invoke.call_count
            self.assertEqual(compact.run(self.root,settings,draft_now=True),result)
            self.assertEqual(invoke.call_count,count)

    def test_editor_protects_focus_and_limits_stalled_repairs(self):
        row=dict(action="EXPLORE",journal="Quantum",boundary_tested=True,same_blocker=True,
                 blocker="Earlier proof",advanced=False)
        first=compact.decide(row,None,"CMP")
        second=compact.decide(row,first,"CMP")
        third=compact.decide(row,second,"CMP")
        self.assertEqual(third["action"],"PAUSE")
        unrelated=compact.decide(dict(row,same_blocker=False,blocker="Optional example"),first,"CMP")
        drift=compact.decide(dict(row,same_blocker=False,blocker="Another lemma"),unrelated,"CMP")
        self.assertEqual(drift["action"],"PAUSE")
        self.assertEqual(drift["stalled_repairs"],0)
        self.assertEqual(third["recommended"],"CMP")
        self.assertEqual(compact.decide(dict(row,action="DRAFT"),None,"CMP")["recommended"],"CMP")
        self.assertEqual(compact.decide(dict(row,action="DRAFT"),second,"CMP",focus=True)["action"],"EXPLORE")
        self.assertEqual(compact.decide(dict(row,advanced=True),second,"CMP")["stalled_repairs"],0)
        self.assertEqual(compact.decide(dict(row,boundary_tested=False),None,"CMP")["recommended"],"CMP")
        self.assertEqual(compact.disposition([],2,True),"ADVISORY_ONLY")

    def test_mixed_cli_retains_ambition_and_the_final_review_panel(self):
        from pwo import team
        from pwo import agents
        ref=read(self.root/"project.json")["references"]["test"]
        args=["pwo","run",str(self.root),"--live","--until-final"]
        with patch("sys.argv",args),patch("pwo.agents.auth"),patch("pwo.agents.invoke",side_effect=self.invoke) as calls, \
             patch("pwo.evidence.resolve",return_value=ref),patch.object(render,"compile_paper",side_effect=self.compile), \
             patch.multiple(agents,GEMINI_PAUSED=True,GEMINI_FULL=False,GEMINI_SELECTIVE=False,IMPLEMENTER="astra",
                            PROVIDERS=("codex","claude")), \
             patch.multiple(team,TRIO=team.DUAL_PANEL,MILESTONE_PANEL=team.DUAL_PANEL,WRITERS=("astra",)):
            cli.main()
        result=read(self.root/"work/consolidation/latest.json")
        self.assertEqual(result["result"]["verdict"],"READY_FOR_AUTHOR_REVIEW")
        self.assertEqual(result["result"]["journal"],"CMP")
        self.assertNotIn("neon",{c.args[0] for c in calls.call_args_list})
        panel=read(Path(result["result"]["path"])/"referees.json")
        self.assertEqual(set(panel["rigor"]["votes"]),{"astra-math","opus"})
        self.assertEqual(set(panel["novelty"]["votes"]),{"astra","opus"})

    def test_textual_dependency_closure(self):
        graph={r["id"]:dict(r,depends=[]) for r in example.CLAIMS}
        self.assertEqual(list(compact.closure(graph,["pair"])),["step","pair"])
        with self.assertRaises(Stop):
            compact.closure(graph,["unknown"])

    def test_overflow_warnings_locate_only_the_affected_source(self):
        paper=self.root/"work/previous/paper"
        write(paper/"main.tex","unrelated\nproof text\nmore proof\nunrelated")
        write(paper/"layout.json",dict(overfull=["Overfull in paragraph at lines 2--3",
                                                 "Overfull on line 8","No location"]))
        self.assertEqual(compact.overflow_context(paper),[
            dict(warning="Overfull in paragraph at lines 2--3",source="proof text\nmore proof")])

    def test_fixed_focus_survives_checkpoint_and_another_attractive_idea_is_parked(self):
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        first = read(self.root/"cycles/0001/snapshot/decision.json")["agenda"]["active"]
        self.assertEqual(first["criterion"],"Prove uniformity")
        self.assertEqual(self.focuses,[None]*9+[first]*9)
        snap = self.root/"cycles/0002/snapshot"
        plan = read(snap/"decision.json")["agenda"]
        self.assertEqual(plan["completed"]["result"],"met")
        self.assertEqual(read(snap/"follow-ups.json")[0]["question"],"Another advance")
        self.assertIsNone(plan["active"])
        self.assertEqual(telemetry.report(self.root)["cycles"]["0002"]["action"],"consolidate")

    def test_failed_optional_attempt_keeps_the_supported_core(self):
        self.result="unresolved"
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        self.assertEqual(len(self.decisions),2)
        self.assertEqual(read(self.root/"state.json")["last"]["agenda"]["follow_ups"][0]["result"],"unresolved")
        self.assertEqual(self.outlines[-1]["recommended_journal"],"CMP")

    def test_atmp_scope_and_specialist_fit_precede_writing_and_survive_revision(self):
        config=read(self.root/"project.json")
        config["venue"]="ATMP"
        write(self.root/"project.json",config)
        self.side_result=self.revise_once=True
        self.result="refuted"
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        self.assertEqual(len(self.editors),2)
        self.assertEqual(len(self.outlines),2)
        for packet in self.outlines:
            self.assertEqual(packet["recommended_journal"],"Quantum")
            self.assertEqual(set(packet["claims"]),{"step","pair"})
        for code in ("0002","0003"):
            snap=self.root/"cycles"/code/"snapshot"
            self.assertIn("side",read(snap/"round-1/graph.json"))
            self.assertNotIn("side",read(snap/"round-1/selected-graph.json"))
            self.assertEqual(read(snap/"scope.json")["excluded"],["side"])
            cli.verify(self.root,code)
        latest=read(self.root/"work/consolidation/latest.json")
        self.assertEqual(latest["editor"]["boundary_test_id"],"0002.1")
        self.assertEqual(latest["result"]["journal"],"Quantum")
        self.assertEqual(read(self.root/"project.json")["venue"],"ATMP")
        self.assertIn("Try a smaller example",(Path(latest["path"])/"editor.md").read_text(encoding="utf8"))

    def test_unchanged_editor_test_cannot_be_overruled_by_side_progress(self):
        self.block_after_focus=True
        self.editor_outcome="unchanged"
        def blocked(model,prompt,cwd,retry):
            answer=self.invoke(model,prompt,cwd,retry)
            if "\nYour role is challenge\n" in prompt and len(self.decisions)>=2:
                answer.update(progress=True,blockers=[dict(kind="proof",claim="step",evidence="Gap",
                                                         repair="Resolve the premise")])
            if "\nYour role is scope-editor\n" in prompt:
                answer["advance_evidence"]=f"Extra result {len(self.editors)}"
            return answer
        with patch("pwo.agents.auth"),patch("pwo.agents.invoke",side_effect=blocked):
            self.assertEqual(supervise.supervise(self.root,codex_only=True,allow_agy=False),"PAUSED")
        self.assertEqual(len(self.decisions),4)
        self.assertFalse(self.outlines)
        self.assertTrue(all("editor_test" in t for t in self.branch_packets[18:]))
        self.assertEqual(read(self.root/"work/consolidation/latest.json")["editor"]["stalled_repairs"],2)

    def test_defect_discovered_during_extension_takes_precedence(self):
        self.block_after_focus=True
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        self.assertEqual(len(self.decisions),3)
        self.assertIn("Prove step",str(self.proposals[18]))
        self.assertIsNone(self.focuses[18])

    def test_optional_criteria_and_validation(self):
        task = dict(focus={"criterion":"prove uniformity"}, synthesis={"claims":example.CLAIMS})
        critique=dict(result="met",assessment="proved",support=[],reason="why",blockers=[],
                      progress=True,evidence="new proof")
        with self.assertRaises(Stop):
            agenda.validate("challenge",task,critique)
        for kind in ("proof","prior_work","physical_scope"):
            issue=dict(kind=kind,claim="pair",evidence="problem",repair="correct")
            vote=dict(critique,support=["pair"],blockers=[issue])
            agenda.validate("challenge",task,vote)
            self.assertEqual(agenda.decide(agenda.initial({}),{"ready":True},vote,None,"1")[1],"repair")
        for muted in [dict(feasible=False),dict(untested=False),dict(coherent=False),dict(change="none")]:
            upgrade=dict(dict(feasible=True,untested=True,coherent=True,change="reader"),**muted)
            self.assertEqual(agenda.decide(agenda.initial({}),{"ready":True},critique,upgrade,"1")[1],"consolidate")

    def test_legacy_priority_is_tested_once(self):
        old = dict(cycle="0009",verdict="EXPLORE",synthesis=dict(challenge=dict(
            decision="EXPLORE",opportunity="Prior question",test="Try this concrete test")))
        focus = agenda.initial(old)["active"]
        self.assertEqual(focus["criterion"],"Try this concrete test")
        self.assertIsNone(agenda.initial(dict(old,verdict="REVISE"))["active"])
        self.assertIsNone(agenda.initial({})["active"])

    def test_repeated_stall_no_paper(self):
        self.freeze = True
        self.assertEqual(self.run_loop(),"PAUSED")
        self.assertEqual(len(self.decisions),3)
        self.assertFalse(list(self.root.glob("cycles/**/main.pdf")))

    def test_editor_stops_expansion_after_assigned_test(self):
        self.editor_action="DRAFT"
        self.reject_final=True
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        self.assertEqual(len(self.decisions),2)
        history=read(self.root/"work/consolidation/editor-history.json")
        self.assertEqual([r["action"] for r in history],["EXPLORE","DRAFT"])
        self.assertEqual(history[1]["selected"],["step","pair"])

    def test_whole_graph_stall_still_allows_a_narrower_draft(self):
        self.side_result=self.reject_final=True
        self.editor_action="DRAFT"
        with patch.object(supervise,"stalled",return_value=True):
            self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        self.assertEqual(len(self.decisions),2)
        self.assertEqual(self.outlines[-1]["challenges"],["Check the limit"])
        self.assertNotIn("side",self.outlines[-1]["claims"])
        self.assertEqual(self.editors[-1]["reviewed_claims"],["step","pair"])

    def test_unverified_venue_switch_is_ignored(self):
        def unsolicited(model,prompt,cwd,retry):
            answer=self.invoke(model,prompt,cwd,retry)
            if "\nYour role is scope-editor\n" in prompt:
                answer.update(boundary_tested=True,boundary_test_id="made-up",boundary_evidence="Too many rounds.",
                              tested_limit=dict(test="Invented",outcome="Negative"))
            return answer
        with patch("pwo.agents.auth"),patch("pwo.agents.invoke",side_effect=unsolicited), \
             patch.object(render,"compile_paper",side_effect=self.compile):
            self.assertEqual(supervise.supervise(self.root,codex_only=True,allow_agy=False),"ADVISORY_ONLY")
        self.assertEqual(self.outlines[-1]["recommended_journal"],"CMP")
        latest=read(self.root/"work/consolidation/latest.json")
        self.assertIsNone(latest["editor"]["tested_limit"])
        self.assertIn("venue_guard",latest["editor"])

    def test_progress_resets_stagnation(self):
        history = [dict(progress=b) for b in [False,False,True,False,False]]
        self.assertFalse(supervise.stalled(history,3))
        self.assertTrue(supervise.stalled(history+[dict(progress=False)],3))

    def test_oscillation_does_not_reset_stagnation(self):
        result = dict(cycle="0004",verdict="EXPLORE",output=str(self.root),tasks=["Check rank"],
                      synthesis=dict(thesis="A",selection="B",claims=[]))
        previous = [dict(signature=k,verdict="EXPLORE") for k in (supervise.science_signature(result),"other")]
        self.assertFalse(supervise.assess(self.root,result,previous,{})["progress"])

    def test_failed_call_and_cache_do_not_count_as_work(self):
        tracker = telemetry.Tracker(self.root,"0001")
        def failure():
            raise Stop("Simulated provider failure")
        with self.assertRaises(Stop):
            tracker.call("branch","astra",dict(lens="proof"),failure,"key",self.root/"work/call")
        tracker.event("cache",role="branch",model="astra",key="other")
        tracker.event("explored")
        tracker.event("explored")
        stats = telemetry.report(self.root)
        self.assertEqual(stats["counts"]["explored"],1)
        self.assertEqual(stats["counts"]["failure"],1)
        self.assertEqual(stats["counts"]["cache"],1)
        self.assertNotIn("finish",stats["counts"])
