"""Long evidence histories, with local stand-ins for the signed-in services."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import agents, review_packet as rp
from pwo.common import Stop, read, write


def task(reports):
    science = dict(id="f"*64,manuscript=dict(text="The full article and every line of the supplement."),
                   reports=reports,studies={},applications={},provisional_screens={},
                   provisional_mathematics={"robust":dict(proposal="Fresh argument",audits=["OPEN"])})
    return dict(current_science=science,evidence={"py1":dict(study="loss",outcome="REFUTED"),
                "math_robust":dict(study="robust",outcome="PROVISIONAL")},
                new_evidence=["math_robust"],candidates={"ambition_1":{"test":"verify the bound"}})


def page_response(prompt):
    data = json.loads(prompt.split(rp.READ)[1])
    marker = prompt.split("Required page_id ")[1].split(".")[0]
    return dict(page_id=marker,notes={k:"Observed harm. Exploratory only." for k in data["records"]})


class PacketTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()

    def test_unchanged_small_input(self):
        obj=task({"first":"no effect"})
        text,info=rp.prepare(obj,None)
        self.assertEqual(info["mode"],"full")
        self.assertEqual(text,rp.encode(obj))

    def test_oversize_ballot_is_lossless_and_frozen(self):
        repeated="α/β and zero benefit. "*12000
        obj=task({"folder/a~b.md":repeated})
        obj["planning_only"]=repeated
        before=rp.encode(obj)
        self.assertGreater(len(before.encode()),rp.LIMIT)
        def invoke(provider,prompt,work,retry):
            received=read(work/"task.json")
            self.assertEqual(received["planning_only"][rp.REF],"#/current_science/reports/folder~1a~0b.md")
            self.assertIn(rp.GUIDE,prompt)
            self.assertEqual(rp.encode(rp.expand(received)),before)
            self.assertLessEqual((work/"task.json").stat().st_size,rp.LIMIT)
            return dict(ok=True)
        with patch.object(agents,"invoke",side_effect=invoke) as calls:
            self.assertTrue(agents.ask("strategy-vote",self.root,obj,"astra")["ok"])
        self.assertEqual(calls.call_count,1)
        self.assertEqual(rp.encode(obj),before)
        self.assertEqual(read(next((self.root/"delivery").glob("*.json")))["mode"],"lossless")

    def test_no_external_or_ambiguous_reference(self):
        with self.assertRaises(Stop):
            rp.expand({rp.REF:"file:///somewhere"})
        with self.assertRaises(Stop):
            rp.compact({"data":{rp.REF:"#/other"}})

    def test_all_unique_sources_read_and_ledger_kept_including_large_utf8_entry(self):
        sources={"early":"初期失敗"*57000,"late":"é"*65000}
        obj=task(sources)
        seen=[]
        def invoke(provider,prompt,work,retry):
            self.assertEqual(provider,"fable")
            if prompt.startswith(rp.READ):
                records=json.loads(prompt.split(rp.READ)[1])["records"]
                seen.extend(item["content"] for item in records.values())
                self.assertLess(len(prompt.encode()),rp.LIMIT)
                return page_response(prompt)
            packet=rp.expand(read(work/"task.json"))
            self.assertIn("prior_readings",packet)
            self.assertEqual(packet["evidence"],obj["evidence"])
            self.assertEqual(packet["current_science"]["manuscript"],obj["current_science"]["manuscript"])
            self.assertEqual(packet["current_science"]["provisional_mathematics"],
                             obj["current_science"]["provisional_mathematics"])
            return {"ok":True}
        with patch.object(agents,"invoke",side_effect=invoke):
            agents.ask("strategy-vote",self.root,obj,"fable")
        self.assertEqual("".join(seen),"".join(sources.values()))
        delivery=read(next((self.root/"delivery").glob("*.json")))
        self.assertEqual(delivery["mode"],"paged")
        self.assertGreater(len(delivery["pages"]),1)
        self.assertEqual(len(seen),sum(len(p["sources"]) for p in delivery["pages"]))

    def test_pages_resume_by_content_and_reviewer_and_verify_receipts(self):
        page={"r1":dict(source="early",content="refuted")}
        calls=[]
        def run(prompt):
            calls.append(prompt)
            return page_response(prompt)
        def one(model):
            return rp.read_page(self.root,dict(model=model),page,run)
        key,answer=one("astra")
        self.assertEqual(one("astra"),(key,answer))
        self.assertEqual(len(calls),1)
        self.assertNotEqual(one("neon")[0],key)
        page["r1"]["content"]="corrected negative result"
        other,_=one("astra")
        self.assertNotEqual(other,key)
        self.assertEqual(len(calls),3)
        file=self.root/(other[:32]+".json")
        data=read(file)
        data["output"]["notes"]["r1"]="tampered"
        write(file,data)
        with self.assertRaises(Stop):
            one("astra")

    def test_missing_or_wrong_page_cannot_be_counted(self):
        for change in [dict(notes={}),dict(page_id="old")]:
            with self.assertRaises(Stop):
                rp.read_page(self.root,{},dict(r1="negative"),lambda p:dict(page_response(p),**change))
        self.assertFalse(list(self.root.glob("*.json")))

    def test_partial_page_failure_reuses_only_complete_pages(self):
        obj=task({"first":"a"*9000,"second":"b"*9000})
        count=0
        def invoke(prompt):
            nonlocal count
            count+=1
            if count==2:
                raise Stop("interrupted")
            return page_response(prompt)
        def read_page(page):
            return rp.read_page(self.root,{},page,invoke)
        with self.assertRaisesRegex(Stop,"interrupted"):
            rp.prepare(obj,read_page,limit=16000)
        text,info=rp.prepare(obj,read_page,limit=16000)
        self.assertEqual(count,3)
        self.assertEqual(len(info["pages"]),2)
        self.assertEqual(len(json.loads(text)["prior_readings"]),2)

    def test_multilevel_review_never_silently_discards_a_record(self):
        obj=task({f"item-{n}":str(n)+"x"*2200 for n in range(90)})
        def read_page(page):
            return "key",{k:v["source"]+"y"*270 for k,v in page.items()}
        text,info=rp.prepare(obj,read_page,limit=16000)
        keys=[s for p in info["pages"] if not p["level"] for s in p["sources"]]
        self.assertCountEqual(keys,["reports/"+k for k in obj["current_science"]["reports"]])
        self.assertGreater(max(p["level"] for p in info["pages"]),0)
        self.assertLessEqual(len(text.encode()),16000)

    def test_mandatory_field_cannot_be_silently_truncated(self):
        obj=task({"a":"small"})
        obj["current_science"]["manuscript"]["text"]="X"*24000
        with self.assertRaisesRegex(Stop,"mandatory"):
            rp.prepare(obj,None,limit=16000)
