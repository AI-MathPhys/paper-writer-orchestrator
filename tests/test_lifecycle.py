"""Exercise strategy transitions without any live account or study."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from pwo import agents, consolidation, lifecycle, strategy as s, team
from pwo.common import Stop, read, write
from test_strategy import packet, vote, bet


class Lifecycle(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        d = self.root/s.BASE
        self.keys = ["commitment","tolerance"]
        proposals = {k:bet(k, "theory") for k in self.keys}
        self.science = dict(manuscript=None, id="a"*64, files={}, reports={}, imported_measurements={},
                            studies={}, applications={}, provisional_screens={}, provisional_mathematics={})
        self.input = dict(packet(proposals),current_science=self.science,review_check={},campaign="c1")
        self.dec = dict(self.input,id="s1",action="REFRAME",tier="STRONG_ACCEPTANCE",
                        coherent=True,committed=[],backlog={},funded=[],
                        votes={"astra":vote("STRONG_ACCEPTANCE",fund=self.keys[:1]),
                               "opus":vote("STRONG_ACCEPTANCE",fund=self.keys[1:])})
        write(d/"s1/decision.json",self.dec)
        self.decision = s._allocate(self.root,self.dec)
        self.reply = dict(action="INVESTIGATE",sources=self.keys,reason="common mechanism",
                          stop_when="one attempt", thesis="a boundary",bet=bet("frontier","theory"),
                          basis=dict(id="a"*16,established="One",gap="Two"))
        write(self.root/"project.json",dict(brief="question",metrics={}))
        self.folder=d/"hs1"

    def test_final_one_theory_even_if_open_then_confirmation_and_resume(self):
        calls=[]
        def answer(role,folder,request,model,retry):
            calls.append((role,model))
            if role=="strategy-reconcile":
                self.assertTrue(request["require_investigation"])
                self.assertEqual(list(request["proposals"]),self.keys)
                return self.reply
            self.assertEqual(role,"strategy-theory")
            return dict(status="OPEN",argument="bounded attempt",impact="boundary",limitation="gap")
        def current(root):
            file=root/s.BASE/"theory/frontier/result.json"
            if not file.exists():
                return self.input
            theory = s.review_context.theory_record(file)
            return dict(self.input,current_science=dict(self.science,provisional_mathematics={"frontier":theory}))
        state = dict(verdict="READY_TO_RUN",study="trial",completed=0,total=8,reason="ready")
        with patch.object(s,"snapshot",side_effect=current),patch.object(agents,"ask",side_effect=answer), \
                patch.object(s.research,"lock",s.research.exclusive), \
                patch.object(consolidation,"study",return_value=state) as confirm:
            s._review(self.root,False,True,final=True)
            self.assertFalse(confirm.call_args.kwargs["execute"])
            story = confirm.call_args.args[3]["synthesis"]
            self.assertEqual(story["final_theory"]["author"]["status"],"OPEN")
            self.assertEqual(len(story["final_theory"]["audits"]),len(team.TRIO))
            s._review(self.root,False,True,experiments=True)
            self.assertTrue(confirm.call_args.kwargs["execute"])
            self.assertEqual(len(calls),2+len(team.TRIO))
            write(self.folder/"input.json",dict(self.input,changed=True))
            with self.assertRaises(Stop):
                s._review(self.root,False,True)

    def test_missing_proposal_and_wrong_route_block_execution(self):
        for row in (dict(self.reply,sources=self.keys[:1]),dict(self.reply,bet=bet()),
                    dict(self.reply,action="CONSOLIDATE",bet=None)):
            with patch.object(agents,"ask",return_value=row),self.assertRaises(Stop):
                lifecycle._reconcile(self.folder,self.decision,self.input,True)

    def test_direct_consolidation_resumes_without_provider_revote(self):
        with patch.object(s,"_history",return_value=dict(self.decision,action="CONSOLIDATE")), \
                patch.object(s,"snapshot",return_value=dict(self.input,new_evidence=[])), \
                patch.object(lifecycle,"_confirm",return_value=True) as confirm, \
                patch.object(agents,"ask",side_effect=AssertionError):
            s._review(self.root,False,True,experiments=True)
            confirm.assert_called_once()

    def test_negative_confirmation_reaches_new_hearing(self):
        failed = dict(verdict="RETURN_TO_EXPLORATION",study="trial",completed=8,total=8,reason="null",
                      question="question",thesis="claim",summary={"issues":["null"]},tasks=["fix"],result_hash="pin")
        write(self.folder/"screened.json",{})
        write(self.folder/"screened.sha256",lifecycle.digest(self.folder/"screened.json"))
        with patch.object(s.research,"lock",s.research.exclusive), \
                patch.object(consolidation,"study",return_value=failed),patch.object(consolidation,"feedback"):
            self.assertFalse(lifecycle._confirm(self.root,self.folder,self.decision,self.input,None,True))
        record = s._receipt(self.root/s.BASE/"confirmations/trial.json")
        self.assertEqual(record["summary"]["issues"],["null"])

    def test_close_survives_negative_outcome_and_restart_including_prior_failure(self):
        failed = dict(verdict="RETURN_TO_EXPLORATION",study="trial",completed=8,total=8,reason="null",
                      question="question",thesis="claim",summary={"issues":["null"]},tasks=["fix"],result_hash="pin")
        cfg=dict(brief="study",metrics={},consolidation=dict(protocol=read(consolidation.EXAMPLE/"protocol.json")))
        write(self.root/"project.json",cfg)
        with patch.object(lifecycle, "_synthesize", return_value={"coverage":"NEEDS_RECONCILIATION"}) as panel, \
                patch.object(s,"snapshot",return_value=self.input),patch.object(s,"assess",side_effect=AssertionError), \
                patch.object(s.research,"lock",s.research.exclusive),patch.object(consolidation,"feedback"), \
                patch.object(consolidation,"study",return_value=failed) as study:
            s._review(self.root,False,True,experiments=True,close=True)
            s._review(self.root,False,True,experiments=True)
            self.assertEqual(read(self.root/s.BASE/"progress.json")["phase"],"NEEDS_RECONCILIATION")
            panel.assert_called()
            self.assertEqual(read(self.root/s.BASE/"progress.json")["coverage"], "NEEDS_RECONCILIATION")
            hand=read(self.root/s.BASE/"close-s1/manuscript-handoff.json")
            self.assertEqual(hand["confirmation"]["outcome"],"RETURN_TO_EXPLORATION")
            other=dict(self.decision,id="s2",close_exploration=True)
            old=dict(self.input,evidence={"confirmation_trial":hand["confirmation"]})
            study.reset_mock()
            with patch.object(consolidation,"current",return_value=failed):
                lifecycle._confirm(self.root,self.folder,other,old,None,True)
                study.assert_not_called()
            write(self.root/"project.json",dict(cfg,brief="changed"))
            with self.assertRaises(Stop):
                s._review(self.root,False,True,experiments=True)

    def test_pending_and_unfinished_jobs_cannot_be_closed(self):
        with patch.object(s,"snapshot",return_value=dict(self.input,pending=["job"])):
            with self.assertRaises(Stop):
                lifecycle.close(self.root,self.decision,True)
            with self.assertRaises(Stop):
                lifecycle.close(self.root,dict(self.decision,action="EXPLORE"),True)

    def test_pinned_confirmation_bypasses_generation_but_not_source_hashes(self):
        plan=read(consolidation.EXAMPLE/"protocol.json")
        write(self.root/"runner.py","pass")
        cfg=dict(brief="study",metrics={},consolidation=dict(protocol=plan,sources=["runner.py"],
            reviewed_sources={"runner.py":lifecycle.digest(self.root/"runner.py")},runner=["python","runner.py"],
            protocol_hash=lifecycle.exploration._hash(plan),reproduction="local"))
        write(self.root/"project.json",cfg)
        with patch.object(agents,"ask",side_effect=AssertionError):
            screened = dict(synthesis=dict(question="question",thesis="test"),rounds=1)
            result = consolidation.study(self.root,cfg,"live",screened,strategic=True)
            self.assertEqual(result["verdict"],"READY_TO_RUN")
            write(self.root/"runner.py","changed")
            with self.assertRaises(Stop):
                consolidation.study(self.root,cfg,"live",screened,strategic=True)
