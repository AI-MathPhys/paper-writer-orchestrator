"""Synthetic cases only. Never use the operator's actual library."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from pwo import editorial_benchmark as bench, personal_library as library, policies, revision, finalization
from pwo.common import Stop, clean_env, read, write

TEX = r"""\documentclass{article}
\title{Study}
\begin{document}
\begin{abstract}A short introduction.\end{abstract}
\section{Results}
The observations support this interpretation.
\end{document}
"""
SENTINEL = "SYNTHETIC-SECRET-781"
CASE = dict(id="short",project="a",track="machine-learning",section="results",split="development",
            original="A result is available. It may generalize.",criticism=SENTINEL,
            approved="The result may generalize.",avoid=["available"],keep=["may"],
            order=["result","generalize"])
LESSON = dict(id="local",project="alpha",track="machine-learning",scope="project",
              note=SENTINEL,avoid="unhelpful",section="results")


class Local(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.enterContext(patch.dict(os.environ,PWO_PRIVATE_HOME=str(self.root/"library")))
        self.store = library.Store()
        self.enterContext(patch("pwo.agents.invoke",side_effect=AssertionError("private provider call")))

    def test_boundaries(self):
        self.assertNotIn("PWO_PRIVATE_HOME",clean_env())
        for path in (".git","project.json","inputs.json","revision.json"):
            top = self.root/"work"/path.replace(".","-")
            top.mkdir(parents=True)
            (top/path).touch()
            with patch.dict(os.environ,PWO_PRIVATE_HOME=str(top/"data")), self.assertRaises(Stop):
                library.Store()
        for name in ("../path","/root","a/b","a:b",".","..",""):
            with self.assertRaises(Stop):
                library.learn(self.store,dict(LESSON,id=name))
        self.assertFalse(self.store.rows("lessons"))

    def test_holdout_quarantine_both_directions(self):
        bench.add(self.store,CASE)
        other = dict(CASE,id="new",original="Fresh.",approved="A result may generalize.",split="holdout")
        with self.assertRaises(Stop):
            bench.add(self.store,other)
        with self.assertRaises(Stop):
            bench.add(self.store,dict(other,project="b",original="THE result may generalize!"))
        bench.add(self.store,dict(other,project="b"))
        with self.assertRaises(Stop):
            library.learn(self.store,dict(LESSON,project="b"))
        with self.assertRaises(Stop):
            library.learn(self.store,dict(LESSON,before="Fresh.",after="Adjusted."))
        library.learn(self.store,LESSON)
        with self.assertRaises(Stop):
            bench.add(self.store,dict(other,project="alpha",id="seen",original="Earlier."))
        with self.assertRaises(Stop):
            bench.start(self.store,"run",{"v1":{"short":"Candidate."}},"holdout")

    def test_benchmark_does_not_invent_votes_or_credit_an_unsafe_polish(self):
        bench.add(self.store,CASE)
        bench.add(self.store,dict(CASE,id="strong",project="b",track="nature-portfolio",
                  original="Retain this.",approved="Retain this.",keep=[],avoid=[],order=[]))
        data = {"v1":{"short":"The result must generalize.","strong":"Change this."},
                "v2":{"short":CASE["approved"],"strong":"Retain this."}}
        bench.start(self.store,"versions",data,"development")
        stats = bench.summary(self.store,"versions")
        self.assertNotIn(SENTINEL,json.dumps(stats))
        self.assertEqual(stats["readers"],0)
        tested = stats["groups"]["all"]["versions"]
        self.assertNotIn("reader_flow",tested["v1"])
        self.assertEqual(tested["v1"]["fidelity_screen"],dict(mean=.5,n=2))
        self.assertEqual(tested["v1"]["author_criteria"],dict(mean=0,n=1))
        self.assertEqual(tested["v2"]["unchanged_control"],dict(mean=1,n=1))
        for reader in ("one","two"):
            ident = bench.ballot(self.store,"versions",reader)
            form = self.store.load("ballots",ident)
            self.assertNotIn(SENTINEL,json.dumps(form))
            self.assertNotIn("v1",json.dumps(form))
            self.assertEqual(len(form["cases"]["strong"]["options"]),2)
            with self.assertRaises(Stop):
                bench.record(self.store,form)
            for k,row in form["cases"].items():
                best = data["v2"][k]
                row.update(winner=next(i for i,t in row["options"].items() if t==best),
                           flow=dict.fromkeys(row["flow"],4),fidelity=dict.fromkeys(row["flow"],"unknown"))
            form["cases"]["short"]["options"]["1"] += "!"
            with self.assertRaises(Stop):
                bench.record(self.store,form)
            form["cases"]["short"]["options"]["1"] = form["cases"]["short"]["options"]["1"][:-1]
            bench.record(self.store,form)
            with self.assertRaises(Stop):
                bench.record(self.store,form)
            with self.assertRaises(Stop):
                bench.ballot(self.store,"versions",reader)
        scores = bench.summary(self.store,"versions")["groups"]["all"]["versions"]
        self.assertEqual(scores["v2"]["blind_preference"],dict(mean=1,n=4))
        self.assertEqual(scores["v1"]["reader_flow"],dict(mean=4,n=4))
        self.assertNotIn("reader_fidelity",scores["v2"])

    def test_one_off_isolation_and_promotion(self):
        once = dict(LESSON,note="This time change panel A.")
        once.pop("scope")
        self.assertEqual(library.learn(self.store,once)["classification"],"once")
        self.assertFalse(library.proposals(self.store))
        for i,track in enumerate(policies.TRACKS):
            library.learn(self.store,dict(LESSON,scope="universal",id="a"+str(i),project="p"+str(i),track=track))
            ident,proposal = next(iter(library.proposals(self.store).items()))
            self.assertFalse(proposal["active"])
            if i<2:
                with self.assertRaises(Stop):
                    library.decide(self.store,ident)
        library.decide(self.store,ident)
        for track in policies.TRACKS:
            self.assertIn(ident,library.approved("new",track))
        library.decide(self.store,ident,True)
        self.assertFalse(library.approved("new",policies.TRACKS[0]))

    def test_article_type_is_narrow_and_approval_never_mutates_the_source(self):
        for i in range(3):
            library.learn(self.store,dict(LESSON,id="a"+str(i),scope="article",article="benchmark",project="p"+str(i)))
        ident = next(iter(library.proposals(self.store)))
        library.decide(self.store,ident)
        self.assertFalse(library.approved("other","machine-learning","theory"))
        self.assertFalse(library.approved("other","nature-portfolio","benchmark"))
        rules = library.approved("other","machine-learning","benchmark")
        self.assertTrue(rules)
        library.guard(rules,TEX,TEX.replace("short","unhelpful"))
        with self.assertRaises(Stop):
            library.guard(rules,TEX,TEX.replace("observations","unhelpful observations"))

    def test_private_guards_never_enter_the_project_or_provider(self):
        source = self.root/"main.tex"
        write(source,TEX)
        library.learn(self.store,LESSON)
        ident = next(iter(library.proposals(self.store)))
        library.decide(self.store,ident)
        plan = dict(track="machine-learning",mode="targeted",sections=["results"],
                    changes=[dict(section="results",before="observations",after="unhelpful observations")])
        self.assertFalse(library.approved("other","machine-learning"))
        out = self.root/"candidate"
        with self.assertRaises(Stop):
            revision.revise(source,out,plan,personal="alpha",live=True)
        self.assertFalse(out.exists())
        plan["changes"][0]["after"]="findings"
        with patch("pwo.agents.assigned_call",return_value=dict(scope="Same.",support="Same.",
                   unverified=[],tasks=[])) as provider:
            revision.revise(source,out,plan,personal="alpha",live=True)
        self.assertEqual(provider.call_count,1)
        public = str(provider.call_args_list)+json.dumps(policies.effective(
            dict(writing_preferences=SENTINEL),"fixture"))
        finalization.finalize(out/"paper/main.tex",self.root/"delivery",revision=out/"revision.json")
        with ZipFile(self.root/"delivery/submission.zip") as z:
            self.assertEqual(z.namelist(),["main.tex"])
            public+=z.read("main.tex").decode()
        public+="".join(p.read_text(encoding="utf8") for p in out.rglob("*") if p.is_file())
        for term in (SENTINEL,"unhelpful",ident):
            self.assertNotIn(term,public)
        self.assertNotIn(SENTINEL,policies.preferences(dict(writing_preferences=SENTINEL),"writer",shared=True))

    def test_cli_summary_contains_no_passages(self):
        def call(*args):
            buf = io.StringIO()
            with redirect_stdout(buf):
                library.main(args)
            self.assertNotIn(SENTINEL,buf.getvalue())
            return json.loads(buf.getvalue())
        src = self.root/"input.json"
        write(src,dict(CASE,split="holdout",track="mathematical-physics"))
        call("case",str(src))
        write(src,{"v1":{"short":CASE["approved"]}})
        result = call("benchmark","r1",str(src),"--split","holdout")
        self.assertEqual(result,call("summary","r1"))
        self.assertNotIn(CASE["approved"],json.dumps(result))
