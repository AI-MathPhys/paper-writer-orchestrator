"""Exercise transfer without contacting any model provider."""
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from pwo import applications, continuation, domains, python_research as py
from pwo.common import Stop, digest, read, write


class Transfer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root/"research/python/campaign"
        self.cfg = dict(primary_domain="images",branches={})
        self.context = dict(question="Which measurement?",schema="Images")
        self.previous = dict(rounds=[dict(result=dict(metrics=dict(a=1)),review=dict(finding="weak"))]*2)
        write(self.root/"project.json",{})
        for i,name in enumerate(("power","movement"),2):
            self.cfg["branches"][name] = dict(domain=name,decision="Choose a bit",source=name+" data")
            branch = self.root/"applications"/name
            file = branch/"study-data.json"
            write(file,[[0,0,i],[0,0,i],[1,0,i+100]])
            write(branch/py.CONFIG,dict(brief="Probe",schema="group,value",data_sha256=digest(file)))
        write(self.root/domains.CONFIG,self.cfg)
        self.calls = []

    def ask(self,role,folder,packet,provider,retry):
        self.calls.append(role)
        if role=="applications":
            row=applications.fixture(role,packet)
            for key,name in zip(("immediate","current"),self.cfg["branches"]):
                row[key]["data"].update(kind="PUBLIC",id=name)
            return row
        if role=="application-review":
            return applications.fixture(role,packet)
        self.assertEqual(role,"research-panel")
        self.assertIn(provider,("astra","neon","fable"))
        self.assertEqual(len(packet["experiments"]),2)
        return dict(anchors=["power_a"],finding="One negative result",limitation="Small",
                    recommendation="EXPLORE",oral_case=False,next_test="New decision")

    def test_reviewed_proposals_run_in_parallel_and_return_to_primary(self):
        barrier=Barrier(2,timeout=5)
        plan=dict(metrics={"a":"paired gain"},protocol="compare",prediction="gain",falsifier="loss")
        def prepare(folder, design, packet, splits, retry):
            self.assertEqual(design,plan)
            self.assertIn(packet["application"]["data"]["id"],self.cfg["branches"])
            barrier.wait()
            return (1,dict(source="program"),{"pass":True},dict(ok=True))
        def score(folder, design, splits, *approved):
            self.assertEqual(splits[0][0][1]+100,splits[1][0][1])
            write(folder/"rows.json",splits[1])
            return dict(metrics=dict(a=splits[0][0][1]),details={})
        def run():
            return domains.expand(self.root,self.path,self.context,self.previous,
                                  dict(summary="Prior",sources=["Old"],suggestions=[]),False)
        with patch("pwo.agents.ask",side_effect=self.ask),patch.object(py,"_plan",return_value=plan), \
                patch.object(py,"_prepare",side_effect=prepare),patch.object(py,"_evaluate",side_effect=score):
            result = run()
            self.assertIn("Prior",result["summary"])
            self.assertIn("One negative result",result["summary"])
            self.assertIn("New decision",result["suggestions"])
            self.assertEqual(result,run())
            self.assertEqual(self.calls.count("research-panel"),3)
            self.assertEqual(self.calls.count("applications"),1)
            folder=next((self.root/"research/applications").glob("*/runs"))
            write(folder/"power/rows.json",[])
            with self.assertRaisesRegex(Stop,"Changed application"):
                run()

    def test_distinct_inputs_and_provenance(self):
        self.cfg["branches"]["power"]["domain"]="im_ages"
        write(self.root/domains.CONFIG,self.cfg)
        with self.assertRaisesRegex(Stop,"Repeated"):
            domains._inputs(self.root)
        self.cfg["branches"]["power"]["domain"]="power"
        write(self.root/domains.CONFIG,self.cfg)
        table=self.root/"applications/power/study-data.json"
        write(table,[])
        with self.assertRaisesRegex(Stop,"changed"):
            domains._inputs(self.root)

    def test_transfer_priority_and_frozen_table_for_replay(self):
        _,tables=domains._inputs(self.root)
        vote=dict(action="CONTINUE",direction="primary_test",test="A strong local study",
                  reason="decisive",rival="control",falsifier="loss",value=5)
        alternate=dict(vote,direction="new_decision",test="Change the acquisition",
                       application="power",value=4)
        votes={"astra":alternate,"neon":vote}
        chosen=continuation.select(votes,[],prefer_transfer=True)
        self.assertEqual(chosen["application"],"power")
        self.assertEqual(continuation.select(votes,[])["direction"],"primary_test")
        packet=dict(direction=chosen,research_update=dict(tables=tables))
        context,splits=py._route(self.root,self.path,packet,None)
        self.assertEqual(context["schema"],"group,value")
        self.assertEqual(splits,[[[0,2],[0,2]],[[0,102]]])
        self.assertEqual(py._bound_splits(self.root,self.path,None),splits)
        with self.assertRaises(Stop):
            py._route(self.root,self.path,dict(packet,direction=dict(application="../power")),None)
        write(self.root/"applications/power/study-data.json",[])
        with self.assertRaisesRegex(Stop,"changed"):
            py._bound_splits(self.root,self.path,None)

    def test_rejected_author_output_is_repaired_without_unblinding(self):
        spec=dict(schema="group,m",design={},runtime="python",revision=None)
        folder=self.root/"code"
        too_big={"source":"a"*48001,"notes":"ok"}
        with patch("pwo.agents.ask",side_effect=[too_big,dict(source="pass",notes="ok")]) as ask:
            failed=py._author(folder,1,spec,False)
            self.assertIn("48001",failed["format_error"])
            self.assertEqual(failed,py._author(folder,1,spec,False))
            self.assertNotIn("source",read(folder/"code-1.json")["output"])
            fix=py._author(folder,2,dict(spec,revision=failed),False)
            self.assertEqual(fix["source"],"pass")
            self.assertEqual(ask.call_count,2)

    def test_prepared_public_table_uses_download_ledger_only_once(self):
        self.cfg["branches"]["air"]=dict(domain="weather",decision="Transmit",source="station")
        archive=self.root/"archive.json"
        write(archive,[[0,0,5],[1,0,105]])
        sha=digest(archive)
        self.cfg["public_tables"]={"air":dict(
            dataset=dict(url="https://archive.ics.uci.edu/static/air.json",terms="CC BY",
                         description="Hourly station",citation="Test",sha256=sha),
            table=dict(schema="group,observation",brief="test",data_sha256=sha))}
        write(self.root/domains.CONFIG,self.cfg)
        with patch("pwo.datasets.collect",return_value={"path":str(archive)}) as collect:
            self.assertEqual(domains._inputs(self.root)[1]["air"]["data_sha256"],sha)
            domains._inputs(self.root)
            self.assertEqual(collect.call_count,1)

    def test_shared_program_freezes_all_approved_tables_before_scoring(self):
        cfg,tables=domains._inputs(self.root)
        cfg["shared_design"]={"plan":{}}
        prepared=[]
        def fit(folder, shared, splits):
            prepared.append(folder.name)
            def score():
                self.assertEqual(sorted(prepared),["movement","power"])
                return dict(metrics={"a":0})
            return score
        plan=dict(protocol="P",prediction="Q",falsifier="F",metrics={"a":"A"})
        with patch("pwo.domains._common_program",return_value=(plan,)), \
                patch("pwo.domains._transfer",side_effect=fit):
            evidence=domains._evidence(self.root,self.path,self.context,cfg,tables,dict(selected={}),False)
            self.assertEqual(set(evidence),set(tables))
