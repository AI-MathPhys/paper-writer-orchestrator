from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import strategy as s, strategic_policy as p, team, branch_pool
from pwo.common import Stop, read, write


def bet(key="experiment", app="primary", **kwargs):
    b = dict(direction=key, application=app, domain=key, family=key, scope="CORE",
             value=5, cost="LOW", why="A mechanism", positive="Rule in", negative="Rule out",
             test="Test "+key, rival="refit", falsifier="tie")
    return dict(b,**kwargs)


def packet(bets=None):
    return dict(campaign="c1",charter=dict(question="Q",innovation="I",audience="A",boundaries="B"),
                evidence={"py1":{"study":"one"}}, new_evidence=["py1"], leads={}, pending=[], history=[],
                challenge=dict(started=False,spent=0,available=5),saturation=dict(distinct=1,recent=["py1"],trigger=False),
                candidates=bets if bets is not None else {"a":bet()},routes={"primary":"x","theory":"y"})


def vote(tier="SPOTLIGHT", choice="EXPLORE", **kwargs):
    return dict(dict(tier=tier, coherent=True, diminishing=True, vote=choice, anchors=["py1"],
                     claim="claim",risk="risk",reason="science",stop_when="criterion",reopen=None,
                     fund=["a"] if choice=="EXPLORE" else []), **kwargs)


def votes(*rows):
    return dict(zip(team.TRIO,rows if len(rows)==3 else rows*3))


def advisor(role):
    return dict(anchors=["py1"], brief="Specific scientific reasons", placements={},
                returns={"py1":dict(family="mechanism",value="HIGH",reason="Boundary")},
                bets=[bet()] if role=="ambition" else [])


class StrategyTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_closed_run_points_to_handoff_instead_of_earlier_vote(self):
        base = self.root/s.BASE
        write(base/"report.md","Explore")
        with patch("builtins.print") as output:
            s._print_outcome(base)
            output.assert_called_once_with(base/"report.md",flush=True)
            output.reset_mock()
            write(base/"progress.json",dict(phase="CONSOLIDATED",review="RETURN_TO_EXPLORATION",
                                            handoff="manuscript-handoff.json"))
            s._print_outcome(base)
            self.assertIn("RETURN_TO_EXPLORATION",output.call_args_list[0].args[0])
            output.assert_called_with("manuscript-handoff.json",flush=True)

    def test_material_negative_result_blocks_saturation(self):
        rows = {f"r{i}":dict(family=f"f{i}", value="LOW") for i in range(12)}
        self.assertTrue(p.returns(rows,rows)["trigger"])
        rows["r11"]["value"]="HIGH"
        self.assertFalse(p.returns(rows,rows)["trigger"])
        for i in range(50):
            rows["more"+str(i)] = dict(family="f0",value="LOW")
        self.assertEqual(p.returns(rows,rows)["distinct"],12)
        self.assertFalse(p.returns(rows,rows)["trigger"])
        rows["new"] = dict(family="f1",value="TRANSFORMATIVE")
        self.assertEqual(p.returns(rows,rows)["recent"][-1],"new")

    def test_repeated_settings_not_a_saturation_trigger(self):
        rows = {str(i):dict(family="same_family",value="LOW") for i in range(20)}
        self.assertFalse(p.returns(rows,rows)["trigger"])

    def test_spotlight_protection_and_dissent(self):
        end = vote(choice="CONSOLIDATE")
        result = p.decide(packet(),votes(end,end,vote()))
        self.assertEqual(result["action"],"CONSOLIDATE")
        self.assertEqual(result["phase"],"CONFIRMATION")
        self.assertEqual(p.decide(packet(),votes(dict(end,coherent=False)))["action"],"REFRAME")
        self.assertEqual(p.decide(packet(),votes(dict(end,tier="ACCEPTANCE")))["action"],"REFRAME")
        ready = p.decide(packet(), votes(dict(end,tier="STRONG_ACCEPTANCE",diminishing=False)))
        self.assertEqual(ready["action"], "CONSOLIDATE")
        self.assertFalse(ready["spotlight_ready"])
        self.assertEqual(p.decide(dict(packet(),pending=["running"]),votes(end))["action"],"WAIT")

    def test_stop_when_coherent_majority_reports_diminishing_returns_after_confirmation(self):
        task = packet()
        task["evidence"]["confirmation_1"] = dict(study="trial")
        votes3 = votes(vote("STRONG_ACCEPTANCE"),vote("STRONG_ACCEPTANCE"),vote("ACCEPTANCE",diminishing=False))
        result = p.decide(task,votes3)
        self.assertEqual((result["action"],result["funded"]),("CONSOLIDATE",[]))
        self.assertTrue(result["close_exploration"])
        self.assertEqual(p.decide(dict(task,pending=["busy"]),votes3)["action"],"WAIT")
        self.assertEqual(p.decide(dict(packet(),previous_diminishing=True),votes3)["action"],"CONSOLIDATE")
        self.assertEqual(p.decide(packet(),votes3)["action"],"EXPLORE")
        self.assertEqual(p.decide(task,votes(vote(diminishing=False)))["action"],"EXPLORE")
        self.assertEqual(p.decide(task,votes(vote("ACCEPTANCE")))["action"],"EXPLORE")

    def test_saturation_needs_reviewer_agreement(self):
        task = dict(packet(),saturation=dict(trigger=True))
        result = p.decide(task,votes(vote(diminishing=False),vote(diminishing=False),vote(choice="CONSOLIDATE")))
        self.assertEqual(result["action"],"EXPLORE")
        self.assertEqual(result["funded"],["a"])
        task["candidates"]["a"]["value"]=4
        self.assertEqual(p.decide(task,votes(vote()))["funded"],[])

    def test_challenge_budget_and_new_evidence(self):
        task = dict(packet(),challenge=dict(started=True,spent=5,available=0))
        self.assertEqual(p.decide(task,votes(vote()))["funded"],[])
        extension = vote(reopen={"evidence":"py1","reason":"Genuine new opportunity"})
        self.assertEqual(p.decide(task,votes(extension,vote(),vote()))["funded"],[])
        outcome = p.decide(task,votes(extension))
        self.assertEqual(outcome["funded"],["a"])
        self.assertEqual(outcome["extension"],"py1")
        with self.assertRaises(Stop):
            p.decide(dict(task,new_evidence=[]),votes(extension))

    def test_one_wildcard_unique_mechanism_and_one_table(self):
        options = dict(a=bet(),b=bet("second","air"),c=bet("third","public",scope="WILDCARD"),
                       d=bet("four","public",scope="WILDCARD"),e=bet("five","theory",family="experiment"))
        task = packet(options)
        result = p.decide(task,votes(vote("ACCEPTANCE",fund=list(options))))
        self.assertEqual(result["funded"],["a","c"])
        result = p.decide(task,votes(vote("SPOTLIGHT",fund=list(options))))
        self.assertEqual(result["funded"],["a"])

    def test_strategic_backlog_and_excluded_repetitions(self):
        task = packet()
        task["leads"] = {"side":dict(phase="QUEUED")}
        task["history"] = [dict(direction="experiment",test="old")]
        briefs = {k:advisor(k) for k in p.ROLES}
        briefs["ambition"]["bets"] += [bet("side"),bet("unrelated",scope="DISTRACTION")]
        briefs["coherence"]["placements"] = {"side":dict(scope="SPINOFF",reason="new question")}
        candidates, backlog = p.shortlist(task,briefs)
        self.assertFalse(candidates)
        self.assertIn("side",backlog)

    def test_companion_review_keeps_existing_unification_and_backlog(self):
        task = packet()
        task["leads"] = {"side":dict(phase="QUEUED")}
        write(self.root/"unification.json",{"question":"Shared frontier?"})
        write(self.root/s.BASE/"spinoffs.json",{"previous":"untouched"})
        def ask(role,folder,context,model,retry):
            self.assertIn("scope_review",context)
            if "role" not in context:
                return vote(fund=["ambition_1"])
            row = advisor(context["role"])
            if context["role"]=="coherence":
                row["placements"]={"side":dict(scope="SPINOFF",reason="Needs different dynamics")}
            return row
        with patch.object(s.agents,"ask",side_effect=ask):
            result=s.assess(self.root,task)
        base=self.root/s.BASE
        self.assertIn("side",read(base/result["id"]/"companions.json")["events"])
        self.assertEqual(read(base/"spinoffs.json"),{"previous":"untouched"})
        self.assertEqual(read(self.root/"unification.json"),{"question":"Shared frontier?"})
        self.assertFalse((base/"control.json").exists())

    def test_incomplete_votes_and_illegal_actions(self):
        for item in [vote(anchors=["fabricated"]),vote(fund=["bad"]),vote(fund=[]),vote(coherent=1)]:
            with self.assertRaises(Stop):
                p.ballot(item,packet())
        with self.assertRaises(Stop):
            p.decide(packet(), {"astra":vote()})
        with self.assertRaises(Stop):
            p.specialist(dict(advisor("ambition"),bets=[bet(app="../secrets")]),"ambition",packet())

    def test_seven_independent_calls_resume_and_persistent_challenge(self):
        task = packet()
        calls=[]
        def ask(role, folder, context, model, retry):
            calls.append((role,model))
            self.assertNotIn("votes",context)
            if "role" in context:
                self.assertNotIn("briefs",context)
                return advisor(context["role"])
            return vote(fund=["ambition_1"])
        with patch.object(s.agents,"ask",side_effect=ask):
            result = s.assess(self.root,task)
            self.assertEqual(s.assess(self.root,task),result)
        self.assertEqual(len(calls),7)
        self.assertCountEqual([m for r,m in calls if r=="strategy-vote"],team.MILESTONE_PANEL)
        self.assertFalse((self.root/s.BASE/"control.json").exists())
        allocation = s._allocate(self.root,result)
        self.assertEqual(allocation["challenge"]["spent"],1)
        self.assertEqual(s._history(self.root),allocation)
        with patch.object(s,"_start_primary",return_value=dict(rounds=[{"direction":s._direction(bet())}])) as run:
            s._execute(self.root,allocation)
            s._execute(self.root,allocation)
            run.assert_called_once()
        self.assertEqual(s._history(self.root)["challenge"]["spent"],1)
        with self.assertRaises(Stop):
            branch_pool.run(self.root,live=True,allow_agy=True)
        write(self.root/s.BASE/result["id"]/"allocation.json",{})
        with self.assertRaises(Stop):
            s._history(self.root)

    def test_parallel_public_theory_and_primary_jobs(self):
        import threading
        barrier = threading.Barrier(3,timeout=8)
        options = dict(a=bet(),b=bet("math","theory"),c=bet("wind","public"))
        base = self.root/"research/branches"
        write(base/"queue.json",[])
        write(self.root/branch_pool.CONFIG,dict(question="Q"))
        task = dict(id="s01",action="EXPLORE",funded=list(options),candidates=options)
        def work(*args):
            barrier.wait()
            return dict(phase="COMPLETE",rounds=[{"direction":s._direction(bet())}])
        with patch.object(s,"_start_primary",work), patch.object(s,"_theory",work), \
                patch.object(branch_pool,"_dispatch",work):
            self.assertEqual(len(s._execute(self.root,task)),3)
        self.assertEqual(read(base/"queue.json")[0]["id"],"wind")

    def test_no_action_when_busy_or_paused(self):
        for name in ("research/PAUSE",".running","research/branches/.running"):
            write(self.root/name,"")
            with patch.object(s,"snapshot") as snap:
                s._review(self.root,True,False)
                snap.assert_not_called()
            (self.root/name).unlink()

    def test_adoption_never_clears_a_user_pause(self):
        marker = self.root/"research/PAUSE"
        write(marker,"manual pause")
        with self.assertRaises(Stop):
            s._adopt(self.root)
        self.assertEqual(marker.read_text(),"manual pause")

    def test_parallel_handover_only_for_approved_theory(self):
        for route in ("primary","public","theory"):
            result = dict(funded=["a"],action="EXPLORE", candidates={"a":bet(app=route)})
            self.assertEqual(s._independent_work(result),route=="theory")
        task = packet()
        task["pending"] = ["still_running"]
        def ask(role,folder,ctx,model,retry):
            if "role" in ctx:
                row = advisor(ctx["role"])
                if row["bets"]:
                    row["bets"][0]["application"]="theory"
                return row
            return vote(fund=["ambition_1"])
        with patch.object(s.agents,"ask",side_effect=ask):
            decision=s.assess(self.root,task)
        with self.assertRaises(Stop):
            s._allocate(self.root,decision)
        with patch.object(s,"snapshot",return_value=task),patch.object(s,"_busy",side_effect=[True,True,False]), \
                patch.object(s,"_theory") as author:
            s._adopt(self.root)
            author.assert_called_once()
        self.assertFalse((self.root/"research/PAUSE").exists())
        self.assertEqual(s._history(self.root)["committed"][0]["direction"], "experiment")

    def test_change_during_review_cannot_authorize_work(self):
        task = packet()
        with patch.object(s,"snapshot",side_effect=[task,dict(task, new_evidence=["py2"])]), \
                patch.object(s,"assess",return_value={"action":"EXPLORE"}),patch.object(s,"_allocate") as launch:
            s._review(self.root, True,False)
        launch.assert_not_called()
        self.assertEqual(read(self.root/s.BASE/"progress.json")["phase"],"STALE")

    def _grant(self, pending=True, mix=False):
        task = packet()
        if pending:
            task["pending"] = ["air"]
        def answer(role,folder,ctx,model,retry):
            if "role" in ctx:
                row = advisor(ctx["role"])
                if ctx["role"]=="ambition":
                    row["bets"] = [bet("frontier","theory")]
                    if mix:
                        row["bets"].append(bet("new_trial"))
                return row
            return vote(fund=["ambition_1","ambition_2"] if mix else ["ambition_1"])
        with patch.object(s.agents,"ask",side_effect=answer):
            return task,s.assess(self.root,task)

    def test_apply_starts_theory_while_primary_holds_lock_and_charges_only_theory(self):
        task,decision = self._grant(mix=True)
        self.assertEqual(len(decision["funded"]),2)
        write(self.root/".running","experiment-owner")
        with patch.object(s,"snapshot",return_value=task),patch.object(s,"assess",return_value=decision), \
             patch.object(s,"_theory") as proof,patch.object(s,"_start_primary") as data:
            s._review(self.root,True,False)
            proof.assert_called_once()
            data.assert_not_called()
        result=s._history(self.root)
        self.assertEqual(result["funded"],["ambition_1"])
        self.assertEqual(result["deferred"],["ambition_2"])
        self.assertEqual(result["challenge"]["spent"],1)
        self.assertEqual([item["direction"] for item in result["committed"]],["frontier"])
        self.assertEqual((self.root/".running").read_text(),"experiment-owner")

    def test_recover_committed_study_without_replacing_original_update(self):
        item=bet()
        result=dict(campaign="abc",id="hearing")
        root=self.root/"research/python/abc"
        write(root/"status.json",dict(rounds=[{}]))
        saved=dict(strategy="hearing",selected=s._direction(item),update={"summary":"original"})
        write(root/"002/continuation.json",dict(record=saved))
        with patch.object(s.py,"iterate") as run, patch.object(s.continuation,"update") as update:
            s._start_primary(self.root,result,item)
            self.assertEqual(run.call_args.kwargs["strategic"],saved)
            update.assert_not_called()
            with self.assertRaises(Stop):
                s._start_primary(self.root,result,bet("changed"))

    def test_measured_study_and_proof_recover_in_parallel(self):
        import threading
        barrier=threading.Barrier(2,timeout=4)
        task,decision=self._grant()
        folder=self.root/"research/python/c1/002"
        write(folder.parent/"status.json",dict(rounds=[{}]))
        write(folder/"continuation.json",dict(record=dict(selected=dict(direction="air"))))
        self.assertIsNone(s._measured_pending(self.root,decision))
        write(folder/"result.json",{})
        write(folder/"rows.json",[])
        def overlap(*args,**kwargs):
            barrier.wait()
        with patch.object(s,"snapshot",return_value=task),patch.object(s,"assess",return_value=decision), \
             patch.object(s,"_theory",side_effect=overlap),patch.object(s.py,"iterate",side_effect=overlap) as resume:
            s._review(self.root,True,False)
            self.assertEqual(resume.call_args.kwargs["strategic"]["resume_pending"],"air")
        self.assertTrue((self.root/s.BASE/decision["id"]/"executed.json").exists())

    def test_cannot_commit_empirical_or_consolidate_during_pending_review(self):
        task,decision=self._grant()
        for action in ("EXPLORE","CONSOLIDATE","WAIT"):
            row=dict(decision,action=action,candidates={"ambition_1":bet()})
            with patch.object(s,"snapshot",return_value=task),patch.object(s,"assess",return_value=row), \
                 patch.object(s,"_allocate") as allocate:
                s._review(self.root,True,False)
                allocate.assert_not_called()
        write(self.root/"research/branches/PAUSE","operator")
        with patch.object(s,"_theory") as proof:
            s._review(self.root,True,False)
            proof.assert_not_called()

    def test_adopt_accepts_new_theory_after_previous_control_and_does_not_repeat(self):
        first=packet()
        with patch.object(s.agents,"ask",side_effect=lambda r,f,t,m,q:
                          advisor(t["role"]) if "role" in t else vote(fund=["ambition_1"])):
            previous=s._allocate(self.root,s.assess(self.root,first))
        write(self.root/s.BASE/previous["id"]/"executed.json",[])
        task,decision=self._grant()
        with patch.object(s,"snapshot",return_value=task),patch.object(s,"_theory") as proof, \
                patch.object(s,"_busy",side_effect=[True,True,False]):
            s._adopt(self.root)
            proof.assert_called_once()
        self.assertEqual(s._history(self.root)["id"],decision["id"])
        with patch.object(s,"_busy",side_effect=[True,False]),patch.object(s.time,"sleep"), \
                patch.object(s,"_execute") as launch:
            s._adopt(self.root)
            launch.assert_not_called()

    def test_follow_joins_concurrent_results_before_next_hearing(self):
        task,decision=self._grant()
        write(self.root/"research/branches/.running","branch")
        updated=dict(task,new_evidence=["math_frontier","branch_air"],pending=[])
        def finish(_):
            (self.root/"research/branches/.running").unlink()
        with patch.object(s,"snapshot",side_effect=[task,task,updated,updated]), \
                patch.object(s,"assess",side_effect=[decision,dict(action="WAIT",pending=[])]) as hear, \
                patch.object(s,"_theory") as proof,patch.object(s.time,"sleep",side_effect=finish):
            s._review(self.root,False,True)
            proof.assert_called_once()
            self.assertEqual(hear.call_args.args[1],updated)
            self.assertFalse((self.root/"research/branches/.running").exists())
