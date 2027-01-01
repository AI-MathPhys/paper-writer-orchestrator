import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, competition, policies, revision, revision_agents, revision_text
from pwo.common import Stop, read
from pwo.formal import fingerprint

OLD = "The measurement hides the sign."
FIRST = "The sign is lost in the measurement."
SECOND = "The measurement leaves the sign unknown."
TEX = r"""\begin{document}
\begin{abstract}The measurement hides the sign.\end{abstract}
\section{Introduction}
For $x$ and $-x$ the readings agree. The measurement hides the sign.

An exact protected sentence.
\section{Methods}
The measurement hides the sign.
\section{Discussion and outlook}
The measurement hides the sign. See \cite{a}.
\end{document}
""".replace("\n","\r\n")
PLAN = dict(track="machine-learning",mode="polish",request="Revise the logical sequence.",
            protected_text=["An exact protected sentence."],auto_edit=True)


class Script:
    """Choose by content regardless of the host's permutation."""
    def __init__(self):
        self.calls = []
        self.prefer = FIRST
        self.alternate = SECOND
        self.verdict = {}
        self.fidelity = dict(equivalent=True,concerns=[],reason="Both versions retain the same sign ambiguity.")
        self.fail = None

    def __call__(self, model, role, task, prompt, cwd, retry):
        data = json.loads(prompt.splitlines()[-1])
        stage = task.get("stage",role)
        self.calls.append((stage,model,data,cwd))
        if self.fail==stage:
            raise Stop("Simulated unavailable review")
        if stage=="polish":
            wording = FIRST if model=="astra" else self.alternate
            return {k:v.replace(OLD,wording) for k,v in data["masked"].items()}
        if stage=="competition-judge":
            result = {}
            for key,ballot in data["passages"].items():
                quotes = {k:next(q for q in (OLD,FIRST,SECOND) if q in text)
                          for k,text in ballot["options"].items()}
                winner = next(k for k,q in quotes.items() if q==self.prefer)
                row = dict(winner=winner,merit="material",worth_changing=True,regressions=[],quotes=quotes,
                           improvement=f"“{quotes[winner]}” brings the sign ambiguity into focus for the reader.")
                result[key] = {**row,**self.verdict}
            return result
        if stage=="competition-fidelity":
            return {k:self.fidelity for k in data["passages"]}
        if stage=="revision":
            return dict(scope="The sign remains ambiguous.",support="Measurement unchanged.",tasks=[],unverified=[])
        raise AssertionError(stage)


class Competition(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.parts = revision_text.split(TEX)
        self.script = Script()
        self.enterContext(patch.object(agents,"assigned_call",side_effect=self.script))

    def run_edit(self, plan=PLAN, allowed=("abstract",), **kwargs):
        out = self.root/str(len(self.script.calls))
        edits, blocked = revision_agents.edit(out,plan,self.parts,set(allowed),competitive=True,**kwargs)
        return edits,blocked,read(out/"competition.json")

    def test_track_scope_blindness_batching_and_restoration(self):
        allowed = {"abstract","introduction","discussion and outlook","methods"}
        with patch.object(competition.SystemRandom,"shuffle",lambda self,values:values.reverse()):
            for track in policies.TRACKS:
                with self.subTest(track=track):
                    start = len(self.script.calls)
                    plan = dict(PLAN,track=track,_brief="Public structural brief.",
                                style={"private":"NEVER DISCLOSE"},writing_preferences="NEVER DISCLOSE")
                    edits,blocked,report = self.run_edit(plan,allowed)
                    self.assertEqual(blocked,[])
                    after = revision_text.apply(self.parts,edits,allowed)
                    self.assertEqual(after,TEX.replace(OLD,FIRST))
                    revision_text.guard(TEX,after,allowed,"polish",PLAN["protected_text"])
                    calls = self.script.calls[start:]
                    self.assertEqual([(s,m) for s,m,_,_ in calls],[
                        ("polish","astra"),("polish","astra"),("polish","opus"),
                        ("competition-judge","astra-max"),("competition-fidelity","opus")])
                    self.assertEqual(len({cwd for _,_,_,cwd in calls}),5)
                    self.assertNotIn("NEVER DISCLOSE",str(calls))
                    self.assertNotIn("Public structural brief",str(report))
                    for _,_,draft,_ in calls[:3]:
                        self.assertIn("Public structural brief",str(draft))
                        self.assertNotIn("An exact protected sentence.",str(draft["original"]))
                        self.assertNotIn(FIRST,str(draft))
                        self.assertNotIn(SECOND,str(draft))
                    judge, fidelity = calls[-2][2],calls[-1][2]
                    self.assertEqual(set(judge),{"track","passages"})
                    self.assertEqual(len(judge["passages"]),3)
                    for private in ("astra","opus","original","Public structural brief",PLAN["request"]):
                        self.assertNotIn(private,str(judge))
                        self.assertNotIn(private,str(fidelity))
                    self.assertNotIn("quotes",str(fidelity))
                    self.assertNotIn(SECOND,str(fidelity))
                    for key,record in report["passages"].items():
                        self.assertEqual(record["selected"],"astra")
                        self.assertEqual(record["order"],dict(A="opus",B="astra",C="original"))
                        row = judge["passages"][key]
                        self.assertEqual(set(row),{"section","options"})
                        self.assertEqual(record["source"],fingerprint(row["options"]["C"]))
                        self.assertEqual(record["drafts"]["astra"],fingerprint(row["options"]["B"]))

    def test_scope_and_override_require_exact_open_sections(self):
        important = {"abstract","introduction","discussion and outlook","conclusion","conclusions"}
        allowed = important | {"supplement/discussion","methods","abstract algebra"}
        self.assertEqual(competition.sections(PLAN,allowed),important)
        self.assertFalse(competition.sections(dict(PLAN,mode="transitions"),allowed))
        for invalid in (None,"abstract",["Introduction"],["@main"],["abstract"]*2,["locked"]):
            with self.assertRaises(Stop):
                self.run_edit(dict(PLAN,competition_sections=invalid),allowed)
        self.assertFalse(self.script.calls)
        edits,blocked,report = self.run_edit(dict(PLAN,competition_sections=["methods"]),{"abstract","methods"})
        self.assertFalse(blocked)
        self.assertEqual({e["section"] for e in edits},{"methods","abstract"})
        self.assertEqual([r["section"] for r in report["passages"].values()],["methods"])

    def test_codex_only_records_single_family_and_fresh_sessions(self):
        self.script.prefer = SECOND
        edits,blocked,report = self.run_edit(codex_only=True)
        self.assertFalse(blocked)
        self.assertEqual(edits[0]["after"],SECOND)
        self.assertEqual(report["provider_families"],["codex"])
        self.assertEqual([m for _,m,_,_ in self.script.calls],["astra","astra-math","astra-max","astra"])
        self.assertEqual(report["passages"]["p1"]["reviewer"],"astra")
        self.assertNotEqual(self.script.calls[0][2]["guidance"],self.script.calls[1][2]["guidance"])

    def test_ties_weak_preferences_and_unanchored_gains_keep_source(self):
        for verdict in (dict(winner="tie"),dict(worth_changing=False),dict(merit="minor"),
                        dict(regressions=["The step is now implicit."]),dict(improvement="Better."),
                        dict(improvement="This one reads quite a bit better."),
                        dict(quotes=dict(A="Invented text",B="more text",C="missing quote"))):
            with self.subTest(verdict=verdict):
                self.script.verdict = verdict
                edits,blocked,report = self.run_edit()
                self.assertFalse(edits or blocked)
                self.assertEqual(report["passages"]["p1"]["selected"],"original")
        self.script.prefer = OLD
        self.assertFalse(self.run_edit()[0])
        self.assertFalse(any(s=="competition-fidelity" for s,*_ in self.script.calls))

    def test_fidelity_veto_and_incomplete_readings_fail_closed(self):
        for field in (dict(equivalent=False),dict(equivalent="yes"),dict(reason=""),
                      dict(concerns=["The remaining inference is stronger."])):
            with self.subTest(field=field):
                self.script.fidelity = {**Script().fidelity,**field}
                edits,blocked,report = self.run_edit()
                self.assertFalse(edits)
                self.assertTrue(blocked)
                self.assertEqual(report["passages"]["p1"]["selected"],"original")
        for stage in ("polish","competition-judge","competition-fidelity"):
            self.script.fail = stage
            edits,blocked,_ = self.run_edit()
            self.assertFalse(edits)
            self.assertTrue(blocked)

    def test_scientific_or_tex_drift_rejected_before_judging(self):
        for bad in ("Every measurement hides the sign.","The measurement hides 2 signs.",
                    r"\label{new} Hidden sign.", "The sign is @1@ hidden."):
            self.script.alternate = bad
            edits,blocked,report = self.run_edit()
            self.assertFalse(edits)
            self.assertTrue(blocked)
            self.assertIn("unsafe draft",report["passages"]["p1"]["reason"])
        for duplicate in (OLD,FIRST):
            self.script.alternate = duplicate
            edits,blocked,_ = self.run_edit()
            self.assertFalse(edits or blocked)
        self.assertTrue(all(s=="polish" for s,*_ in self.script.calls))
        with self.assertRaisesRegex(Stop,"Moved section heading"):
            competition._restore(r"\section{Results} Finding.","Finding. @1@")

    def test_large_scope_splits_bounded_batches_without_losing_a_passage(self):
        self.parts["abstract"] = "\n\n".join(f"Run {i}. {OLD}" for i in range(25))
        edits,blocked,report = self.run_edit()
        self.assertFalse(blocked)
        self.assertEqual(len(edits),25)
        self.assertEqual(len(report["passages"]),25)
        self.assertEqual([len(data["passages"]) for s,_,data,_ in self.script.calls
                          if s=="competition-judge"],[24,1])

    def test_reviewer_for_opus_winner_uses_other_family(self):
        self.script.prefer = SECOND
        edits,blocked,report = self.run_edit()
        self.assertFalse(blocked)
        self.assertEqual(edits[0]["after"],SECOND)
        self.assertEqual(report["passages"]["p1"]["reviewer"],"astra")
        self.assertEqual(report["provider_families"],["claude","codex"])

    def test_minor_offline_and_ineligible_passages_avoid_competition(self):
        source = self.root/"source.tex"
        source.write_bytes(TEX.encode())
        with self.assertRaises(Stop):
            revision.revise(source,self.root/"offline",PLAN)
        self.assertFalse(self.script.calls)
        edits,blocked,report = self.run_edit(dict(PLAN,protected_text=[OLD]))
        self.assertFalse(self.script.calls or edits or report["passages"])
        self.assertTrue(blocked)
        revision_agents.edit(self.root,PLAN,self.parts,{"abstract"})
        self.assertEqual([(s,m) for s,m,_,_ in self.script.calls],[("polish","astra")])
        self.assertFalse((self.root/"competition.json").exists())

    def test_schedule_and_sealed_receipt_on_real_revision_path(self):
        source = self.root/"article.tex"
        source.write_bytes(TEX.encode())
        base = dict(PLAN,mode="targeted",sections=["abstract"],skim=False)
        for stage in ("minor","auto","major","final"):
            target = self.root/stage
            plan = dict(base,editorial_stage=stage)
            record = revision.revise(source,target,plan,live=True,codex_only=True)
            self.assertEqual(source.read_bytes(),TEX.encode())
            self.assertEqual((target/"paper/article.tex").read_bytes(),TEX.replace(OLD,FIRST,1).encode())
            self.assertEqual(revision.verify(target),record)
            receipt = target/"competition.json"
            if stage in ("auto","minor"):
                self.assertFalse(receipt.exists())
                self.assertFalse(any(s.startswith("competition") for s,*_ in self.script.calls))
            else:
                self.assertTrue(receipt.is_file())
                self.assertIn(receipt.name,record["records"])
                receipt.write_text("{}",encoding="utf8")
                with self.assertRaises(Stop):
                    revision.verify(target)
        self.assertTrue(all(agents.family(m)=="codex" for _,m,_,_ in self.script.calls))
