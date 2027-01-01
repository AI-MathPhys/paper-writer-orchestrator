"""Real TeX / Poppler with scripted layout, director, maker and independent review decisions."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, cycle, demo, displays, figures, layout, narrative, nature, paper
from pwo.common import Stop, digest, read, write
from pwo.mathphys import engine, example, research, writing
from pwo.nature import example as ring


def issue(page, key, action):
    return dict(page=page,display=key,action=action,reason="Crowded labels.",
                instruction="Improve legibility and keep the same scientific meaning.")


def table(anchor):
    return dict(after=anchor,source="Worked example",columns=["State of the system","Step index"],
                rows=[["Initial","0"],["After one update","1"]],caption="States along the illustrated trajectory.")


class Safety(unittest.TestCase):
    def test_skills_use_the_production_routes_in_both_runners(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            page=folder/"page.png"
            page.write_bytes(b"image")
            write(folder/"paper/main.tex","OUTSIDE THE TASK")
            with patch.object(agents,"auth"):
                session=engine.Session(folder,dict(venue="ATMP"),folder/"work",live=True,codex_only=True)
            for role,model in displays.ROUTES.items():
                def invoke(provider,prompt,work,retry):
                    self.assertEqual(provider,model)
                    self.assertIn("Your role is "+role,prompt)
                    self.assertNotIn("OUTSIDE THE TASK",prompt)
                    self.assertEqual((work/"page-001.png").read_bytes(),b"image")
                    return {"ok":True}
                task=dict(display="table-1")
                with patch.object(agents,"invoke",side_effect=invoke) as calls:
                    agents.ask(role,folder,task,model,images=(page,))
                    session.ask(role,task,model=model,image=(page,))
                    self.assertEqual(calls.call_count,2)

    def test_shipout_and_assignment(self):
        pages = displays.pages("PWO-DISPLAY:figure-1:6\nPWO-DISPLAY:table-1:7\nPWO-DISPLAY:opening:1\n")
        self.assertEqual(pages,{"opening":1,"figure-1":6,"table-1":7})
        task = dict(pages={1:["abstract"],6:["discussion"],7:[]},
                    displays=displays.catalog(pages,{k:{} for k in pages}))
        def validate(i):
            return layout.validate(dict(pages=[1,6,7],issues=[i]),task)
        for i in (issue(6,"table-1","table"),issue(7,"table-1","figure"),issue(1,"opening","caption"),
                  issue(6,"unlisted","figure"),dict(issue(6,"figure-1","caption"),section="discussion")):
            with self.assertRaises(Stop):
                validate(i)
        self.assertEqual(validate(issue(7,"table-1","caption"))[0]["display"],"table-1")

    def test_proposals_cannot_change_data_or_scientific_tokens(self):
        spec = dict(table("result-1"),caption="The {{estimate}} and $q$ (a) in 2021.")
        for changes in (dict(rows=[["x","2"]]),dict(caption="Improved."),dict(wrap=True),
                        dict(caption="The {{estimate}} and $q$ (b) in 2021."),dict(float=r"\input")):
            with self.assertRaises(Stop):
                displays.edit("table-1",deepcopy(spec),{"table"},changes)
        with self.assertRaises(Stop):
            displays.edit("table-1",spec,{"caption"},dict(spacing="compact"))
        for key,changes in (("opening",dict(caption="New.")),("figure-1",dict(keys=[])),
                            ("figure-1",{"panel.1.value":"other"})):
            with self.assertRaises(Stop):
                displays.edit(key,dict(job={},scene={"panels":[]}),{"figure"},changes)
        with self.assertRaisesRegex(Stop, "Scientific scope"):
            displays.edit("table-1",dict(spec,caption="Evidence for each policy."),{"caption"},
                          dict(caption="Evidence for some policies."))
        self.assertIn(r"\shortstack",displays.cell("Long column name",dict(wrap=12),paper.escape))
        with self.assertRaises(Stop):
            displays.register(dict(manuscript_tables=[spec]),["intro"])

    def test_rollback_restores_asset_bytes_and_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"paper"
            folder.mkdir()
            path = folder/"figure.pdf"
            path.write_bytes(b"original")
            assets = displays.Assets()
            item = dict(asset=digest(path),scene=dict(nodes=[],caption="Original"),job={})
            def prepare(key,candidate,previous):
                def draw(dest):
                    (dest/"figure.pdf").write_bytes(candidate["scene"]["caption"].encode())
                candidate["asset"] = assets.stage(folder,["figure.pdf"],draw)
            def preview(state):
                assets.sync(folder,"figure.pdf",state["figure-1"]["asset"])
                return dict(starts={"abstract":1})
            def inspect(folder,view,judge,temp):
                return dict(issues=[issue(1,"figure-1","caption")] if path.read_bytes()==b"original" else [],
                            errors=[],warnings=[],page_sha256={1:digest(path)},pdf_sha256=digest(path),
                            displays={"figure-1":dict(page=1,kind="figure")}),{1:path}
            def ask(role,task,model,images):
                if role=="display-director":
                    return dict(plans={"figure-1":"Shorten caption."})
                if role=="display-maker":
                    return dict(display="figure-1",changes=dict(caption="Attempt "+("A" if task["pass_number"]==1 else "B")))
                return dict(display="figure-1",page=1,verdict="REVISE",assessment="Ambiguous.",instruction="Clarify.")
            repair = displays.Repair(ask,lambda s:s,prepare,lambda *a:{})
            with patch.object(layout,"inspect",inspect):
                result,edits=layout.refine(folder,{"figure-1":item},preview,True,True,repair)
            self.assertTrue(edits)
            self.assertEqual(result["figure-1"]["scene"]["caption"],"Original")
            self.assertEqual(path.read_bytes(),b"original")
            report=read(folder.parent/"layout-review.json")
            self.assertEqual(report["selected"],0)
            self.assertEqual(len(report["passes"]),3)
            self.assertEqual(report["passes"][-1]["display_reviews"]["figure-1"]["verdict"],"REVISE")


@unittest.skipUnless(os.getenv("PWO_TEX_TEST"), "Requires TeX and Poppler")
class Rendered(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"project"
        self.calls = []
        self.edits = {"table-1":("table",dict(spacing="compact",wrap=12))}
        self.veto = None

    def judge(self,task,images):
        issues = []
        if not self.calls:
            for key,row in task["displays"].items():
                if key == "table-1" and "opening" in self.edits:
                    continue  # The ML width check must catch this without a model finding.
                if key in self.edits:
                    issues.append(issue(row["page"],key,self.edits[key][0]))
        return dict(pages=list(task["pages"]),issues=issues)

    def answer(self,role,task,model,images):
        self.assertEqual(model, "astra-max" if role=="display-maker" else "astra")
        self.assertTrue(images and all(p.read_bytes().startswith(b"\x89PNG") for p in images))
        key = task.get("display")
        self.calls.append((role,key))
        if role=="display-director":
            self.assertEqual(len(images),len(task["pages"]))
            return dict(plans={k:"Resolve the assigned issue." for k in task["issues"]})
        self.assertEqual(len(images),1)
        if role=="display-maker":
            if "f1a.title" in task["editable"] and "correction" not in task:
                return dict(display=key,changes={"f1a.title":"Even ring"})
            if task["pass_number"]==2:
                return dict(display=key,changes={"node.2.y":3.8})
            return dict(display=key,changes=self.edits[key][1])
        self.assertEqual(role,"display-reviewer")
        veto = self.veto==key
        if veto:
            self.veto=None
        return dict(display=key,page=task["page"],verdict="REVISE" if veto else "PASS",
                    assessment="Scripted independent check.",instruction="Check the middle label.")

    def journal(self,base):
        def ask(session,role,task,**kw):
            if role.startswith("display-"):
                return self.answer(role,task,kw["model"],kw["image"])
            return base(role,task)
        return ask

    def check_run(self,folder,passes=2):
        report = read(folder/"layout-review.json")
        self.assertEqual(report["status"],"clear")
        self.assertEqual(report["selected"],passes-1)
        first,last = report["passes"][0],report["passes"][-1]
        self.assertEqual(set(first["changed"]),set(self.edits))
        self.assertEqual(set(first["display_plans"]),set(self.edits))
        self.assertEqual(self.calls.count(("display-director",None)),passes-1)
        self.assertEqual(set(last["display_reviews"]),set(self.edits))
        for key,row in last["display_reviews"].items():
            self.assertIn(("display-maker",key),self.calls)
            self.assertIn(("display-reviewer",key),self.calls)
            self.assertEqual(row["verdict"],"PASS")
            self.assertEqual(row["page"],last["displays"][key]["page"])
            self.assertIn(row["page"],last["reviewed_pages"])
        self.assertNotEqual(first["page_sha256"],last["page_sha256"])
        self.assertEqual(last["pdf_sha256"],digest(folder/"paper/main.pdf"))
        tex=(folder/"paper/main.tex").read_text(encoding="utf8")
        self.assertIn(r"\setlength{\tabcolsep}{3pt}",tex)
        self.assertIn(r"\shortstack",tex)
        return report

    def test_math_reviewer_veto_requeues_single_diagram(self):
        self.edits["figure-1"]=("figure",{"node.2.y":4.2})
        self.edits["table-1"][1]["float"]="page"
        self.veto="figure-1"
        cfg=dict(venue="CMP",example=True,manuscript_tables=[table("math-1")])
        session=engine.Session(self.root,cfg,self.root/"work")
        claims=research.graph(example.CLAIMS)
        with patch.object(layout,"journal_judge",return_value=self.judge), \
             patch.object(engine.Session,"ask",self.journal(example.answer)):
            article,_=writing.build(session,dict(references={}),"Question",claims,self.root,[])
        report=self.check_run(self.root,3)
        self.assertEqual(report["passes"][1]["changed"],["figure-1"])
        self.assertNotEqual(report["passes"][0]["displays"]["table-1"]["page"],
                            report["passes"][1]["display_reviews"]["table-1"]["page"])
        self.assertEqual(article["figures"][0]["scene"]["nodes"][1]["y"],3.8)
        self.assertEqual(article["figures"][0]["scene"],read(self.root/"targets.json")["figure-1"]["scene"])
        self.assertEqual(article["tables"][0]["rows"],cfg["manuscript_tables"][0]["rows"])

    def test_nature_redraw_and_caption(self):
        from pwo import __main__ as cli
        self.edits["figure-1"]=("figure",{"f1a.title":"Occupancy on 16 sites"})
        self.edits["figure-2"]=("caption",dict(caption="Pauses break the parity constraint"))
        with patch("sys.argv",["pwo","init",str(self.root),"--profile","nature","--example"]):
            self.assertEqual(cli.main(),0)
        cfg=self.root/"project.json"
        write(cfg,dict(read(cfg),manuscript_tables=[table("result-1")]))
        with patch.object(layout,"journal_judge",return_value=self.judge), \
             patch.object(nature.Session,"ask",self.journal(ring.answer)):
            result=nature.run(self.root)
        folder=Path(result["output"])/"manuscript"
        report=self.check_run(folder)
        self.assertEqual(report["passes"][0]["display_corrections"][0]["display"],"figure-1")
        fig,second,*_=read(folder/"article.json")["figures"]
        self.assertEqual(fig["asset"],digest(folder/"paper/figure-1/figure.pdf"))
        self.assertEqual(fig["scene"],read(folder/"paper/figure-1/scene.json"))
        self.assertEqual(self.calls.count(("display-maker","figure-1")),2)
        self.assertEqual(fig["scene"]["panels"]["f1a"]["title"],"Occupancy on 16 sites")
        self.assertEqual(second["scene"]["title"],self.edits["figure-2"][1]["caption"])
        self.assertNotIn(("display-maker","figure-3"),self.calls)

    def test_ml_opening_figure_caption_and_supplementary_table(self):
        self.enterContext(patch("pwo.manuscript_review.gate", return_value=[]))
        self.enterContext(patch("pwo.agents.invoke", side_effect=AssertionError("unexpected model call")))
        cycle.initialize(self.root)
        cfg=read(self.root/"project.json")
        cfg["tables"][0]["columns"][0]="Policy used to decide which action to certify at the root of the graph"
        write(self.root/"project.json",cfg)
        self.edits["opening"]=("figure",{"panel.1.title":"Candidates","height":"compact"})
        self.edits["table-1"][1]["wrap"]=18
        caption=("Search effort at equal completion. (a) Campaigns completed by each policy on the "
                 "depth-ten graph. (b) Restricted mean evaluations per campaign with marginal "
                 "ninety-five percent intervals.")
        self.edits["figure-1"]=("caption",dict(caption=caption))
        def ask(role,snap,context,model,*args,**kwargs):
            if role=="layout":
                return self.judge(context,kwargs["images"])
            if role.startswith("display-"):
                return self.answer(role,context,model,kwargs["images"])
            if role.startswith("figure-"):
                return figures.scripted(role,context)
            if role=="math":
                return dict(results=[],open=[])
            if role=="section":
                return dict(target=context["task"]["target"],verdict="PASS",takeaway="OK",edits=[],
                            flow=dict(assessment="Clear.",improvement="Keep the transition."))
            if role=="reader":
                return {**{k:"OK" for k in narrative.AXES},"figure_seen":True,"uncertainties":[]}
            if role=="alignment":
                return dict(axes={k:dict(status="MATCH",reason="OK") for k in narrative.AXES},edits=[],takeaway="OK")
            return demo.reply(role)
        with patch.object(agents,"auth"),patch.object(agents,"ask",side_effect=ask):
            cycle.run(self.root,live=True,codex_only=True,full=True)
        snap=self.root/"cycles/0001/snapshot"
        report=self.check_run(snap)
        self.assertIn("too wide"," ".join(report["passes"][0]["errors"]))
        self.assertFalse(report["passes"][1]["errors"])
        self.assertEqual(read(snap/"visuals/plan.json")["figures"][0]["caption"],caption)
        self.assertEqual(read(snap/"visuals/opening.json")["panels"][0]["title"],"Candidates")
        self.assertEqual(digest(snap/"narrative/opening.png"),digest(snap/"visuals/opening.png"))
        paper.verify_inputs(snap,read(self.root/"project.json"))
