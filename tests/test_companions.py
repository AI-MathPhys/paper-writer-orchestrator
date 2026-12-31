import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from pwo import companions as c, cycle, exploration, manuscript_review, nature, retrospective
from pwo.common import Stop, read, write, manifest
from pwo.mathphys import engine, research, example


def nominate(packet, lens, action="PARK"):
    response = c.fixture(packet)
    response["decisions"][lens] = dict(action=action, reason="Different loss model", question="When does coding help?",
        claim="A rate threshold", evidence="An erasure example", bridge="Relate the two noise budgets",
        test="Use the same erasure rate", falsifier="A flag is invisible",
        revisit="A common model", independence="No loss in the baseline channel")
    return response


class CompanionTests(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.branches = dict(proof={"work":"proof"},coding={"work":"test"},rival={"work":"threat"})
        self.req = c.task("CMP","How long?",self.branches,protected=["rival"])

    def test_keep_main_and_protect_challenge(self):
        pair = c.task("machine-learning","Q",dict(mechanism={},rival={}),protected=["rival"])
        with self.assertRaises(Stop):
            c.validate(nominate(pair,"mechanism"),pair)
        for key in ("bridge","evidence","revisit","independence"):
            proposal = nominate(self.req,"coding")
            del proposal["decisions"]["coding"][key]
            with self.assertRaises(Stop):
                c.validate(proposal,self.req)
        with self.assertRaises(Stop):
            c.validate(nominate(self.req,"rival"),self.req)
        with self.assertRaises(Stop):
            c.validate({"decisions":{}},self.req)
        with self.assertRaises(Stop):
            c.validate(nominate(self.req,"coding","SPLIT"),self.req)

    def test_bound_one_test_and_keep_disconfirming_evidence(self):
        proposal = nominate(self.req,"coding","TEST")
        for outcome in ("LINK","OPEN","ADVERSE","SEPARATE"):
            def test(request):
                self.assertIn("falsifier",request["bridge_test"])
                return dict(outcome=outcome,reason="Checked",work="Calculation",independence="No overlap")
            result = c.record(self.req,proposal,test)
            self.assertEqual("coding" in c.eligible(self.branches,result),outcome!="SEPARATE")
            self.assertEqual(c.findings(result)["assessments"]["coding"]["outcome"],outcome)
            again = c.task("CMP","How long?",self.branches,result["state"])
            with self.assertRaises(Stop):
                c.record(again,proposal,self.fail)
        proposal["decisions"]["proof"] = proposal["decisions"]["coding"]
        with self.assertRaises(Stop):
            c.record(self.req,proposal,self.fail)

    def test_archive_and_reentry(self):
        write(self.root/"project.json",{})
        event = c.record(self.req,nominate(self.req,"coding"),self.fail)
        memory = event["state"]
        req = c.task("CMP","How long?",self.branches,memory)
        restore = c.fixture(req)
        key = next(iter(memory["parked"]))
        restore["decisions"]["coding"]["restore"] = key
        with self.assertRaises(Stop):
            c.record(req,restore,self.fail)
        restore["decisions"]["coding"]["evidence"] = "An erasure example"
        with self.assertRaises(Stop):
            c.record(req,restore,self.fail)
        restore["decisions"]["coding"]["evidence"] = "The same noise limit holds at stopping"
        result = c.record(req,restore,self.fail)
        self.assertFalse(result["state"]["parked"])
        self.assertIn(key,memory["parked"])
        for i,item in enumerate([event,result],1):
            path = self.root/f"cycles/{i:04}/snapshot"
            write(path/"round-1/companions.json",item)
            write(path.parent/"gates.json",dict(sha256=manifest(path)))
        units = retrospective.units_for(self.root)
        self.assertEqual(len(units),2)
        report = (self.root/"research-archive/INDEX.md").read_text(encoding="utf8")
        self.assertIn("When does coding help?",report)
        self.assertIn("RESTORE",report)
        self.assertEqual(units[0]["evidence"]["provisional_direction"]["work"],self.branches["coding"])

    def test_ml_focus_and_saved_work(self):
        project = self.root/"ml"
        cycle.initialize(project)
        restarted = []
        def reply(role,folder,packet,model,retry):
            if role=="branch" and packet["branch"]=="transfer" and packet["round"]==2:
                restarted.append((packet["phase"],packet["own_history"]))
            if role==c.ROLE:
                if packet["round"]==2:
                    response = c.fixture(packet)
                    response["decisions"]["transfer"].update(restore=next(iter(packet["parked"])),
                                                           evidence="A common channel explains both.")
                    return response
                return nominate(packet,"transfer")
            if role=="synthesis":
                self.assertEqual("transfer" in packet["branches"],packet["round"]==2)
            return exploration.fixture(role,packet)
        with patch("pwo.agents.auth"),patch("pwo.agents.ask",side_effect=reply):
            result = cycle.run(project,live=True,codex_only=True,rounds=1)
            cycle.run(project,live=True,codex_only=True,rounds=1)
        self.assertEqual(restarted,[("discover",[])])
        self.assertEqual(result["verdict"],"EXPLORE")
        self.assertEqual(result["synthesis"]["roles"]["transfer"]["role"],"PARK")
        self.assertIn("work",result["branches"]["transfer"])
        self.assertTrue(any("transfer" in x["source"] for x in retrospective.units_for(project)))

    def test_journal_corrects_invalid_cached_decision(self):
        session = engine.Session(self.root,dict(example=True),self.root)
        bad = (nominate(self.req,"rival"),"fixture","bad",True)
        good = (c.fixture(self.req),"fixture","ok",False)
        with patch.object(session,"_ask",side_effect=[bad,good]) as ask:
            self.assertFalse(c.journal(session,self.root,self.req)["events"])
        self.assertIn("correction",ask.call_args.args[1])

    def test_journal_routing_and_repair_priority(self):
        case = self
        class Session:
            def ask(self,role,packet,model=None):
                if role==c.ROLE:
                    case.assertFalse(packet["question"].get("focus"))
                    return nominate(packet,"generalization")
                if role=="synthesis":
                    case.assertEqual("generalization" in packet["branches"],bool(packet.get("focus")))
                return example.answer(role, packet)
        for i,focus in enumerate([None,dict(test="Protect this extension")]):
            folder = self.root/str(i)
            research.explore(Session(),dict(question="Q",focus=focus),folder,None,[],False)
            case.assertEqual((folder/"companions.json").exists(),not focus)
            case.assertEqual(len(read(folder/"branches.json")["branches"]),9)

    def test_nature_rival_and_pilot(self):
        case = self
        class Session:
            def ask(self,role,packet,model=None):
                if role=="direction":
                    return dict.fromkeys(["insight","work","test","falsifier","impact"],"pilot")
                if role==c.ROLE:
                    return nominate(packet,"new framing or transfer")
                if role=="reconcile":
                    case.assertIn("mechanism and rival explanation",packet["directions"])
                    case.assertNotIn("new framing or transfer",packet["directions"])
                    return dict(story="one",priority="rival",deferred="transfer",protocol="pilot",
                                needs_data="none",computable=False)
                case.fail(role)
        nature.research(Session(),dict(target="Nature"),self.root,True)
        self.assertEqual(len(read(self.root/"research.json")["directions"]),3)
        self.assertTrue(read(self.root/"companions.json")["state"]["parked"])

    def test_ddg_unification_has_authority(self):
        scope = dict(plan=dict(placements={"F1":["MAIN","common principle"]}),
                     sources={"F1":"study"},retained={},unification=dict(decision="UNIFY"))
        items = manuscript_review.inventory(None,scope)
        split = dict(action="SPLIT",reason="different theorem",question="Q",claim="A",
                     evidence="B",independence="different model")
        with self.assertRaises(Stop):
            manuscript_review.validate("companion",{"plan-F1":split},items,"",{})
        with self.assertRaises(Stop):
            manuscript_review.validate("coverage",{"plan-F1":dict(action="OMIT",reason="different")},
                                       items,"",{})
        scope["unification"]["decision"]="SPLIT"
        with self.assertRaises(Stop):
            manuscript_review.validate("companion",{"plan-F1":split},manuscript_review.inventory(None,scope),"",{})
        scope["plan"]["placements"]["F1"]=["COMPANION","an independent question"]
        manuscript_review.validate("companion",{"plan-F1":split},manuscript_review.inventory(None,scope),"",{})
        scope["plan"]["placements"]["F1"]=["EXCLUDE","insufficient evidence"]
        with self.assertRaises(Stop):
            manuscript_review.validate("companion",{"plan-F1":split},manuscript_review.inventory(None,scope),"",{})
