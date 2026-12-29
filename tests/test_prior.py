"""Prior work must be found before routing without becoming the primary manuscript."""
import io
import os
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli, agents, intake, mathphys, prior, exploration
from pwo.common import Stop, git, read, write


class ResearchNotes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home/"paper"
        self.archive = self.home/"archive"
        self.source = self.archive/"notes.md"
        write(self.source,"A quantum detector sees a heralded reset. Earlier proof assumes visible labels.")

    def run_cli(self,*args):
        with patch("sys.argv",["pwo",*map(str,args)]),redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(),0)
        return output.getvalue()

    def init(self,*args):
        self.run_cli("init",self.root,"--idea","Quantum detector reset","--instructions",
                     "Distinguish known and conjectural claims.",*args)
        return read(self.root/"intake/sources.json")

    def test_large_archive_middle_and_qualification_no_tracking(self):
        for i in range(25):
            write(self.archive/f"archive{i}.md",f"Other results {i}")
        write(self.archive/".hidden.md","unrelated secret")
        write(self.archive/"api-key.txt","secret")
        text = ("preface\n"*14000 + "Theorem. Quantum detector reset.\n" + "proof detail\n"*300 +
                "Important qualification. Visible labels only.\n"+"appendix\n"*12000)
        write(self.source,text)
        index = self.init("--notes",self.archive,"--notes",self.source)
        self.assertEqual(index["notes"]["documents"],26)
        self.assertEqual(list(index["artifacts"]),["src1"])
        self.assertEqual(read(self.root/"intake/decision.json")["stage"],"IDEA")
        hits = read(self.root/prior.STORE/"matches.json")
        self.assertTrue(any(v["first"]<=14001<=v["last"] for v in hits.values()))
        self.assertIn("Visible labels only",str(hits))
        self.assertNotIn(prior.STORE,git(self.root,"ls-files"))
        self.assertNotIn("qualification",str(index))
        self.assertIn("Visible labels only",self.run_cli("notes",self.root,"qualification"))
        self.assertEqual(git(self.root,"status","--short","--",prior.STORE),"")

    def test_auto_renewal_uses_highest_version_and_needs_explicit_sharing(self):
        for i in [9,10]:
            write(self.archive/f"Renewal_Grand_Tensor_Monograph_V{i}.tex",f"Quantum reset issue number {i}")
        with patch.dict(os.environ,{"PWO_GRAND_TENSOR":str(self.archive)}):
            self.run_cli("init",self.root,"--profile","mathematical-physics","--venue","CMP",
                         "--idea","Renewal geometry quantum reset")
        files = read(self.root/prior.STORE/"documents.json")["files"]
        self.assertEqual(files["d1"]["name"],"Renewal_Grand_Tensor_Monograph_V10.tex")
        with patch.object(agents,"ask") as ask,self.assertRaisesRegex(Stop,"share-notes"):
            mathphys.sources(self.root,read(self.root/"project.json"),dict(live=True))
        ask.assert_not_called()
        self.assertNotIn(prior.STORE,git(self.root,"ls-files"))

    def test_pin_and_followup_search_for_both_journal_tracks(self):
        file = self.archive/"Renewal_Grand_Tensor_Monograph_V9.tex"
        write(file,"Quantum detector reset\n"+"dummy\n"*7000+"corollary. Independently calibrated oscillator")
        for name,flags in [("CMP",["--profile","mathematical-physics","--venue","CMP"]),
                           ("nature",["--profile","nature"])]:
            self.root = self.home/name
            self.init(*flags,"--grand-tensor",file)
            cfg = read(self.root/"project.json")
            seen = []
            def ask(role,folder,task,model):
                seen.append(role)
                if len(seen)==1:
                    self.assertNotIn("oscillator",str(task["passages"]))
                    return dict(searches=["oscillator"])
                passage = next(k for k,v in task["passages"].items() if "oscillator" in v["text"])
                return dict(inherited=[dict(claim="corollary",action="attribute",evidence=[passage])],
                            consolidate=[],explore=[])
            with patch.object(agents,"auth"),patch.object(agents,"ask",side_effect=ask):
                packet = mathphys.sources(self.root,cfg,dict(live=True))
                self.assertEqual(packet,mathphys.sources(self.root,cfg,dict(live=True)))
            self.assertEqual(seen,["prior-work","prior-work"])
            self.assertEqual(packet["prior_work"]["inherited"][0]["claim"],"corollary")
            self.assertNotIn("oscillator",str(packet))
            self.assertIn("conjectural",packet["author_instructions"])
            self.assertNotIn(prior.STORE,git(self.root,"ls-files"))

    def test_programme_archive_and_personal_names_are_both_recognized(self):
        write(self.archive/"Renewal_Grand_Tensor_Monograph_V97.tex","Quantum reset before revision")
        write(self.archive/"Grand_Tensor_Monograph_V102.tex","Quantum reset after revision")
        self.init("--grand-tensor",self.archive)
        files = read(self.root/prior.STORE/"documents.json")["files"]
        self.assertEqual(files["d1"]["name"],"Grand_Tensor_Monograph_V102.tex")
        self.assertEqual(len(files),1)

    def test_ml_maps_prior_work_before_intake_and_passes_it_to_research(self):
        self.init("--notes",self.archive)
        seen = []
        def ask(role,folder,task,model):
            seen.append(role)
            if role=="prior-work":
                return dict(inherited=[],consolidate=[dict(claim="conditional",
                    evidence=[next(iter(task["passages"]))],action="verify")],explore=[])
            self.assertIn("conditional",str(task["prior_work"]))
            self.assertNotIn("passages",task)
            return intake._local(task)
        with patch.object(agents,"auth"),patch.object(agents,"ask",side_effect=ask):
            intake.start(self.root,live=True,codex_only=True,assess_only=True)
        self.assertEqual(seen,["prior-work","intake"])
        cfg = read(self.root/"project.json")
        packet,_ = exploration._round(self.root,cfg,[],[],{},{})
        self.assertEqual(packet["prior_work"]["consolidate"][0]["claim"],"conditional")
        self.assertIn("conjectural",packet["author_instructions"])

    def test_changed_index_and_fabricated_evidence_are_rejected(self):
        index = self.init("--notes",self.source)
        with self.assertRaises(Stop):
            prior.validate(dict(inherited=[dict(claim="x",evidence=["p999"],action="check")],
                                consolidate=[],explore=[]),{"p1":{}})
        write(self.root/prior.STORE/"matches.json",{})
        with self.assertRaisesRegex(Stop,"changed prior research"):
            prior.context(self.root,index,True,{})

    def test_instructions_without_notes(self):
        index = self.init("--profile","nature")
        self.assertNotIn("notes",index)
        packet = mathphys.sources(self.root,read(self.root/"project.json"),dict(live=False))
        self.assertIn("conjectural",packet["author_instructions"])
        self.assertNotIn("prior_work",packet)

    def test_empty_first_search_can_be_recovered_without_new_workspace(self):
        self.run_cli("init",self.root,"--idea","Equilibration","--notes",self.archive)
        index = read(self.root/"intake/sources.json")
        self.assertEqual(index["notes"]["passages"],0)
        answer = dict(inherited=[dict(claim="visible",action="compare",evidence=["p1"])],
                      consolidate=[],explore=[])
        with patch.object(agents,"auth"),patch.object(agents,"ask",side_effect=[dict(searches=["reset"]),answer]):
            result = prior.context(self.root,index,True,{"src1":"Equilibration"})
        self.assertEqual(result["notes_coverage"]["passages"],1)
        self.assertIn("visible",(self.root/prior.STORE/"report.md").read_text(encoding="utf8"))
