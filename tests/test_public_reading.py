"""The remote and model in these tests are both simulated."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pwo.common import Stop, read, write
from pwo.mathphys import engine, literature as lit, supervise

REF = dict(id="doi:10.1234/test", title="Optimization of quantum storage",
           authors=["Firstname Surname"],year=2001,venue="Journal")
ANSWER = dict(results=[dict(page=2,locator="Theorem 1",anchor="the complete decomposition",
             hypotheses="One fixed cut.",conclusion="An inequality.",comparison="Only one cut.")],
              limits="Other cuts unknown.")
PAGES = {"1":"Optimization of quantum storage. Firstname Surname",
         "2":"Theorem 1. Given the complete decomposition there is a bound."}


class PublicReading(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.session = SimpleNamespace(root=self.base, mode="codex-only", cfg={},
            tracker=Mock(), ask=Mock(return_value=ANSWER))
        self.packet = dict(question="private question", references={"ref":REF})

    def test_no_network_without_enablement_and_no_reads_in_examples(self):
        with patch.object(lit,"collect") as collect:
            lit.attach(self.session,self.packet,[],self.base)
            self.session.cfg["public_literature"]=True
            self.session.mode = "example"
            lit.attach(self.session,self.packet,[],self.base)
            collect.assert_not_called()

    def test_only_public_identifier_sent_and_changed_cache_rejected(self):
        data = json.dumps(dict(locations=[dict(pdf_url="https://arxiv.org/pdf/1112.3853")])).encode()
        with patch.object(lit,"fetch",side_effect=[data,b"%PDF-1.4"]) as fetch, \
                patch.object(lit,"pages_of",return_value=PAGES):
            self.session.cfg["public_literature"]=True
            lit.attach(self.session,self.packet,["Check [@ref]"],self.base)
            self.assertEqual(fetch.call_count,2)
            self.assertNotIn("private",str(fetch.call_args_list))
            self.assertEqual(fetch.call_args.args[0],"https://arxiv.org/pdf/1112.3853")
            self.assertEqual(self.packet["source_reviews"]["ref"]["status"],"read")
            self.assertEqual(self.session.ask.call_args.args[1]["pages"],PAGES)
            self.assertEqual(self.session.ask.call_args.kwargs["model"],"astra")
            self.assertNotIn("pages",read(self.base/"source-reviews.json")["ref"])
            next(self.base.rglob("public.pdf")).write_bytes(b"changed")
            lit.attach(self.session,self.packet,[],self.base)
            self.assertEqual(self.packet["source_reviews"]["ref"]["status"],"unavailable")
            self.session.ask.assert_called_once()

    def test_refuse_unknown_host_or_path(self):
        with patch.object(lit,"fetch") as fetch:
            for pin in (dict(arxiv="https://host/1112.3853"),dict(file="../manuscript.pdf")):
                with self.assertRaises(Stop):
                    lit.acquire(self.base,REF,pin)
            fetch.assert_not_called()

    def test_page_anchor_and_identity(self):
        lit.identify(REF,PAGES["1"])
        with self.assertRaises(Stop):
            lit.identify(REF,"A different topic by Surname")
        task = dict(pages=PAGES)
        supervise.validate_answer("source-reader",task,ANSWER)
        for bad in (dict(page=1),dict(anchor="the wrong assertion"),dict(page=3)):
            with self.assertRaises(Stop):
                lit.validate(task,dict(ANSWER,results=[dict(ANSWER["results"][0],**bad)]))
        batches = list(lit.chunks({"1":"a"*99000,"2":"b"*99000}))
        self.assertEqual([list(b) for b in batches],[["1"],["2"]])

    def test_affiliation_numbers_on_short_surnames(self):
        row = dict(REF,authors=["Thomas Cope","Roope Uola"])
        lit.identify(row,REF["title"]+" Thomas Cope1 and Roope Uola2")
        with self.assertRaises(Stop):
            lit.identify(row,REF["title"]+" Someone Else1")
        with self.assertRaises(Stop):
            lit.identify(row,"An unrelated article. Thomas Cope1")

    def test_missing_sources_and_declined_suggestions_are_not_citations(self):
        write(self.base/"work/literature/links.json",{"_discover":True})
        self.session.ask.return_value = dict(papers=[dict(arxiv="1101.0001",title="Incorrect title")])
        meta = '<meta name="citation_arxiv_id" content="1101.0001"><meta name="citation_title" content="Other">'
        with patch.object(lit,"fetch",return_value=meta.encode()), patch.object(lit,"acquire",side_effect=OSError):
            lit.attach(self.session,self.packet,[],self.base)
        self.assertEqual(self.packet["references"], {"ref":REF})
        self.assertEqual(self.packet["source_reviews"]["ref"]["status"], "unavailable")
        self.assertTrue(read(self.base/"work/literature/unresolved.json"))

    def test_reads_beyond_first_twelve(self):
        self.packet["references"] = {f"ref{i}":REF for i in range(17)}
        receipt = dict(edition="preprint",url="https://arxiv.org/pdf/1112.3853",sha256="fixture")
        with patch.object(lit,"acquire",return_value=(receipt,PAGES)) as acquire:
            reviews = lit.collect(self.session,self.packet,[])
        self.assertEqual(acquire.call_count,17)
        self.assertEqual(reviews["ref16"]["status"],"read")

    def test_distinct_packet_budgets(self):
        data = dict(source_reviews={"paper":"a"*44000},past_directions=["b"*155000],claims="c"*235000)
        self.assertEqual(json.loads(engine.packet_text("synthesis",data,codex_only=True)),data)
        with self.assertRaises(Stop):
            engine.packet_text("synthesis",dict(data,claims="a"*245000),codex_only=True)
        data["previous"] = data.pop("past_directions")
        for role in ("challenge","opportunity"):
            self.assertEqual(json.loads(engine.packet_text(role,data,codex_only=True)),data)
            with self.assertRaises(Stop):
                engine.packet_text(role,dict(data,claims="a"*245000),codex_only=True)
            with self.assertRaises(Stop):
                engine.packet_text(role,data)

    def test_scout_needs_a_matching_public_record_and_page_evidence(self):
        write(self.base/"work/literature/links.json",{"_discover":True})
        title = "Evidence for quantum storage"
        meta = dict(arxiv_id="1101.0001", title=title, author="Surname, Firstname", date="2011/01/01")
        html = "".join(f'<meta name="citation_{k}" content="{v}">' for k,v in meta.items())
        self.session.ask.side_effect = [dict(papers=[dict(arxiv="1101.0001",title=title)]), ANSWER]
        record = dict(edition="arXiv 1101.0001",url="https://arxiv.org/pdf/1101.0001",sha256="fixture")
        with patch.object(lit,"fetch",return_value=html.encode()), \
             patch.object(lit,"acquire",side_effect=[OSError(),(record,PAGES)]):
            lit.attach(self.session,self.packet,[],self.base)
        key, = set(self.packet["references"])-{"ref"}
        self.assertEqual(self.packet["references"][key]["authors"],["Firstname Surname"])
        self.assertEqual(self.packet["source_reviews"][key]["status"],"read")

    def test_parallel_source_reader_preserves_order_and_contributions(self):
        self.packet["references"] = {f"ref{i}":REF for i in range(6)}
        self.session.contributions = []
        def fake_ask(role, task, model=None):
            return ANSWER
        self.session.ask = Mock(side_effect=fake_ask)
        receipt = dict(edition="preprint",url="https://arxiv.org/pdf/1112.3853",sha256="fixture")
        with patch.object(lit,"acquire",return_value=(receipt,PAGES)):
            reviews = lit.collect(self.session,self.packet,[])
        self.assertEqual(list(reviews), [f"ref{i}" for i in range(6)])
        self.assertTrue(all(r["status"] == "read" for r in reviews.values()))
        self.assertEqual(self.session.ask.call_count, 6)
