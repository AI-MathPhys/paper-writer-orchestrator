"""Nature findings stay bound to their sources independently of the layout budget."""
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import nature
from pwo.common import Stop, digest, read, write
from pwo.nature import art, example, panels, style, writing


def data(kind, **kwargs):
    return dict(kind=kind,source="Illustrative fixture",description="Test grouping",**kwargs)


class Evidence(unittest.TestCase):
    def test_equations_keep_results_bound(self):
        packet = dict(metrics={"rate":dict(display="0.73")},references={})
        value = writing.prose("A 3D model compares $x^2$ and $y_{12}$ at {{rate}}.",packet,[])
        self.assertIn("$x^2$",value)
        self.assertIn("0.73",value)
        for sentence in ("We held out 3 subjects.", "Rate 0.3D", "Gap $a=0.73$.", "Improved by 45%."):
            with self.assertRaises(Stop):
                writing.prose(sentence,packet,[])

    def test_classification_cannot_override_a_registered_observation(self):
        outline = example.answer("outline",{})
        packet = dict(documents={},metrics={},panels=nature.observations(example.panels(),{})[0])
        record = style.evidence_map(outline,packet,example.plan())
        self.assertEqual(len(record),3)
        packet["panels"]["f1a"]["evidence_kind"]="observation"
        with self.assertRaisesRegex(Stop,"registered evidence"):
            style.evidence_map(outline,packet,example.plan())
        claim = outline["results"][0]["evidence"][0]
        claim["kind"]="observation"
        style.evidence_map(outline,packet,example.plan())
        claim["sources"].remove("f1a")
        with self.assertRaisesRegex(Stop,"displayed evidence"):
            style.evidence_map(outline,packet,example.plan())
        claim.update(sources=["invented"])
        with self.assertRaisesRegex(Stop,"registered sources"):
            style.evidence_map(outline,packet,example.plan())
        claim.update(sources=["f1b"],kind="proposed_application")
        with self.assertRaisesRegex(Stop,"proposals"):
            style.evidence_map(outline,packet,example.plan())

    def test_independent_discussion_reader_checks_status_and_implication(self):
        rubric = style.guidance("discussion")
        for phrase in ("competing explanation","decisive follow-up","causal interpretation"):
            self.assertIn(phrase,rubric)

    def test_fewer_panels_go_to_director_and_no_experiments(self):
        from pwo import __main__ as cli
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/"study"
            with patch("sys.argv",["pwo","init",str(root),"--profile","nature","--example"]):
                self.assertEqual(cli.main(),0)
            write(root/"inputs/panels.json",{"f1a":example.panels()["f1a"]})
            with patch.object(nature,"research",side_effect=AssertionError("Unexpected research")), \
                    patch.object(writing,"build",return_value=(None,["Repair figure layout"])) as build:
                result = nature.run(root,autonomous=True)
            self.assertEqual(result["verdict"],"REVISE")
            self.assertEqual(build.call_count,1)
            self.assertIn("Repair figure layout",result["tasks"])


class MixedPlates(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_semantic_colours_survive_series_reordering(self):
        slots = art.encodings(dict(first=dict(series={"A":[],"B":[]}),second=dict(samples={"B":[],"A":[]})))
        self.assertEqual(slots["first"],list(reversed(slots["second"])))
        self.assertEqual(len(set(slots["first"])),2)

    def test_director_can_illustrate_a_sourced_mechanism(self):
        packet = dict(target="Nature",metrics={},documents={"source":"A signal informs a decision."},panels={})
        job = dict(heading="A decision",question="Decision rule",takeaway="Outcome",rows=[["overview"]])
        concept = dict(description="Decision",source="source",steps=["Signal","Decision"],links=["informs"])
        plan = dict(title="Title",story="Signal",figures=[job],exception="The decision rule is the only display.",
                    schematics={"overview":concept})
        with patch.object(nature.Session,"ask",return_value=plan):
            session = nature.Session(self.root,dict(example=True),self.root)
            selected, _packet, registry = writing.design(session,packet,{},self.root)
            self.assertEqual(selected,plan)
            self.assertEqual(registry["overview"]["kind"],"schematic")
            self.assertEqual(nature.observations(registry,{})[1],{})
            concept.update(source="invented")
            self.assertIsNone(writing.design(session,packet,{},self.root)[0])
            concept.update(source="source",series={"Fake":[1,2]})
            self.assertIsNone(writing.design(session,packet,{},self.root)[0])

    def test_images_require_local_pinned_source_and_match_after_import(self):
        from PIL import Image
        asset = self.root/"sample.png"
        Image.new("RGB",(64,48),(125,131,155)).save(asset)
        row = data("image",image=asset.name,modality="Optical image",sha256=digest(asset))
        dest = self.root/"inputs"
        dest.mkdir()
        panels.import_images({"photo":row},self.root/"panels.json",dest)
        self.assertEqual(panels.load_image(dest,row).size,(64,48))
        with self.assertRaises(Stop):
            panels.load_image(dest,dict(row,image="../sample.png"))
        (dest/asset.name).write_bytes(b"changed")
        with self.assertRaises(Stop):
            panels.load_image(dest,row)

    def test_mixed_illustration_and_observation_plate(self):
        from PIL import Image
        asset = self.root/"sample.png"
        Image.new("RGB",(128,64),(21,73,121)).save(asset)
        nodes = [dict(id="left",x=0,y=0,label="A",offset=[-7,4]),
                 dict(id="right",x=1,y=1,label="B",offset=[7,4])]
        samples = dict(A=[1,3,1,2],B=[2,3,2,3])
        registry = art.validate(dict(
            process=data("schematic",steps=["Event","Score"],links=["informs"]),
            graph=data("network",nodes=nodes,directed=True,edges=[["left","right"]]),
            map=data("embedding",nodes=nodes,reference="Frozen fit",xlabel="U",ylabel="V"),
            hist=data("distribution",samples=samples,ylabel="Value"),
            phase=data("phase",xlabel="Time",ylabel="Mass",scale="Regime",phases=["Hot","Cold"],
                       x=[1,2],y=[1,2],grid=[[0,1],[1,0]]),
            pairs=data("matched",units=list("abcd"),samples=samples,ylabel="Value"),
            sample=data("image",image=asset.name,sha256=digest(asset),modality="Optical image")))
        panels_meta,anchors = nature.observations(registry,{})
        self.assertEqual(set(anchors),{"graph","hist","phase","pairs"})
        rows = [["process"],["graph","map","hist"],["phase","pairs","sample"]]
        job = dict(rows=rows)
        scene = dict(title="An observed contrast",panels={
            k:dict(title="Contrast",kind=d["kind"],legend="A comparison.") for k,d in registry.items()})
        out = self.root/"plot"
        art.draw(out,job,scene,registry,inputs=self.root)
        self.assertEqual(read(out/"panel-sources.json"),registry)
        self.assertIn("Event",(out/"figure.svg").read_text(encoding="utf8"))
        self.assertTrue((out/"figure.pdf").read_bytes().startswith(b"%PDF-"))
        with (out/"source-data.csv").open(encoding="utf8") as f:
            pairs = [r for r in csv.DictReader(f) if r["key"]=="pairs"]
        self.assertEqual([r["x"] for r in pairs],list("abcdabcd"))
        caption = writing.plate(1,dict(scene=scene,job=job),dict(panels=panels_meta))
        for phrase in ("Conceptual schematic","same unit","Cold","Optical image"):
            self.assertIn(phrase,caption)

    def test_invalid_sources(self):
        for row in [
            data("schematic",steps=["A","B"],links=[]),
            data("matched",samples=dict(A=[1],B=[1,2]),units=["X"],ylabel="Score"),
            data("embedding",nodes=[dict(id="a",x=1,y=0),dict(id="b",x=1,y=1)],xlabel="U",ylabel="V"),
            data("phase",xlabel="T",ylabel="M",scale="Region",phases=["Hot","Cold"],
                 x=[1,2],y=[1,2],grid=[[0,2],[1,0]])]:
            with self.subTest(row["kind"]), self.assertRaises(Stop):
                art.validate({"test":row})
