"""Scripted provider transport to exercise the real supervision and checkpoint loop."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli
from pwo.common import read, write, Stop
from pwo.mathphys import example, render, supervise, telemetry


class Supervision(unittest.TestCase):
    def setUp(self):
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

    def invoke(self,model,prompt,cwd,retry):
        task = json.loads(prompt.splitlines()[-1])
        role = prompt.split("\nYour role is ")[1].splitlines()[0]
        if role=="branch":
            self.proposals.append(task["objections"])
            task["execute"] = False
        if role=="challenge":
            decision = "EXPLORE" if self.freeze or not self.decisions else "CONSOLIDATE"
            self.decisions.append(decision)
            return dict(decision=decision,reason="Check sharpness",opportunity="Remove an assumption",
                        test="Try a smaller example",progress=not self.freeze,evidence="Probe the orbit")
        if role=="progress":
            return dict(progress=True,reason="Addressed an objection",pivot="Try a smaller example")
        if role=="audit" and task["lens"]=="rigor" and "article" in task and self.reject_final:
            self.reject_final = False
            return dict(verdict="RESEARCH",findings="Missing limit",tasks=["Check the limit"],
                        claims={k:"Check" for k in task["claims"]})
        if role=="audit" and task["lens"]=="exposition" and self.revise_once:
            self.revise_once = False
            return dict(verdict="REVISE",findings="Unclear",tasks=["Clarify the opening"],
                        claims={k:"Check" for k in task["claims"]})
        if role=="abstract" and self.invalid_once:
            self.invalid_once = False
            return dict(paragraphs=[])
        return example.answer(role,task)

    def compile(self,folder,article,claims,refs):
        render.article(article,claims,refs)
        write(folder/"layout.json",dict(overfull=[]))
        write(folder/"citations.json",["test"])
        return []

    def run_loop(self):
        with patch("pwo.agents.auth"),patch("pwo.agents.invoke",side_effect=self.invoke), \
                patch.object(render,"compile_paper",side_effect=self.compile):
            return supervise.supervise(self.root,codex_only=True,allow_agy=False)

    def test_challenge_final_reopens_and_repairs(self):
        self.reject_final = self.invalid_once = True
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
        self.assertFalse(stats["active"])
        cli.verify(self.root,None)

    def test_revision_does_not_inflate_exploration(self):
        self.revise_once = True
        self.assertEqual(self.run_loop(),"ADVISORY_ONLY")
        stats = telemetry.report(self.root)
        self.assertEqual(stats["counts"]["explored"],2)
        self.assertEqual(stats["counts"]["drafts"],2)

    def test_repeated_stall_no_paper(self):
        self.freeze = True
        self.assertEqual(self.run_loop(),"STALLED")
        self.assertEqual(len(self.decisions),4)
        self.assertFalse(list(self.root.glob("cycles/**/main.pdf")))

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
