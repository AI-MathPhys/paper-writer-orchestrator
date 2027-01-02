"""Public API shapes are exercised offline. No search or model credentials required."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from pwo import agents, archives, discovery, evidence, framing, mathphys, paper, publications
from pwo.common import Stop, read, write
from pwo.mathphys import literature, supervise


TITLE = "A public study of optimal quantum memory"
ARXIV = "2610.13951"
NATIVE = "2612.quantum-memory-example"
ZEN = "doi:10.5281/zenodo.1001"
ALPHA = dict(type="public", sourceName="alphaXiv AI Track", sourceId=NATIVE, versionLabel="v3",
             isCurrent=True, title=TITLE, citationBibtex="@misc{example,\n author={A. Smith and B. Lee},\n year={2026},\n}")
RECORD = dict(id=1001, doi=ZEN[4:], metadata=dict(title=TITLE, creators=[dict(name="Smith, Amy")],
              resource_type=dict(type="publication", subtype="preprint"), publication_date="2026-12-01"),
              files=[dict(key="main paper.pdf",links={"self":"https://untrusted.invalid/file"})])
ATOM = f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/{ARXIV}v2</id><title>Predictive holonomy and minimal completion</title>
<published>2026-10-01</published><author><name>A. Example</name></author></entry></feed>"""


def response(url):
    host = urlsplit(url).hostname
    if host == "export.arxiv.org":
        return ATOM.encode()
    if host == "api.crossref.org":
        item = {"DOI":"10.1234/a", "published":{"date-parts":[[2024]]}, "publisher":"Journal",
                "title":["Earlier study"], "author":[dict(family="Smith")]}
        return json.dumps(dict(message=dict(items=[item]))).encode()
    if host == "api.archives-ouvertes.fr":
        return json.dumps(dict(response=dict(docs=[dict(title_s=["Earlier study"], docType_s="ART",
                                                        doiId_s="10.1234/A")]))).encode()
    if host == "zenodo.org":
        dataset = dict(RECORD,metadata=dict(resource_type=dict(type="dataset")))
        return json.dumps(dict(hits=dict(hits=[dataset, RECORD]))).encode()
    if host == "api.alphaxiv.org":
        return json.dumps([dict(paperId=code, title=TITLE, publicationDate="2026-12-01")
                           for code in (ARXIV,"2612.10001","2612.10002","2612.10003","2612.10004",NATIVE)]).encode()
    raise AssertionError(url)


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def search(self):
        with patch.object(evidence,"fetch",side_effect=response):
            return discovery.search("quantum memory")

    def test_five_indexes_and_mirrors_preserve_native_records(self):
        data = self.search()
        self.assertEqual(tuple(data["sources"]), discovery.INDEXES)
        self.assertEqual(data["sources"]["Zenodo"]["retained"],1)
        self.assertTrue(all(r["status"]=="ok" for r in data["sources"].values()))
        leads = {row["id"]:row["indexes"] for row in data["leads"]}
        self.assertEqual(leads["doi:10.1234/a"],["Crossref","HAL"])
        self.assertEqual(leads["arxiv:"+ARXIV+"v2"],["arXiv","alphaXiv"])
        self.assertNotIn("arxiv:"+ARXIV,leads)
        self.assertEqual(leads[ZEN], ["Zenodo"])
        self.assertEqual(leads["alphaxiv:"+NATIVE], ["alphaXiv"])

    def test_partial_search_cannot_masquerade_as_no_prior_work(self):
        def broken(url):
            if "crossref" in url:
                raise TimeoutError("sensitive details")
            if "alphaxiv" in url:
                return b'{"error":"bad gateway"}'
            if "archives-ouvertes" in url:
                return b'{"response":{"docs":[]}}'
            if "zenodo" in url:
                return b'{"hits":{"hits":[{"metadata":{"resource_type":{"type":"software"}}}]}}'
            return response(url)
        with patch.object(evidence,"fetch",side_effect=broken):
            data = discovery.search("quantum memory")
        self.assertEqual([source["status"] for source in data["sources"].values()],
                         ["unavailable","ok","empty","filtered","unavailable"])
        self.assertNotIn("sensitive details",json.dumps(data))

    def test_no_external_project_text_and_cache_bound_to_query(self):
        cfg = dict(brief="secret", author_instructions="secret")
        with patch.object(evidence,"fetch",side_effect=response) as fetch:
            self.assertIsNone(discovery.for_project(self.root,cfg,live=True,outline="private"))
            self.assertRaises(Stop,discovery.for_project,self.root,cfg,live=True,required=True)
            cfg["public_query"] = "quantum memory"
            self.assertIsNone(discovery.for_project(self.root,cfg,live=False))
            fetch.assert_not_called()
            first = discovery.for_project(self.root,cfg,live=True,outline="private")
            self.assertEqual(discovery.for_project(self.root,cfg,live=True),first)
            self.assertEqual(fetch.call_count,5)
            cfg["public_query"] = "coarse dynamics"
            discovery.for_project(self.root,cfg,live=True)
            self.assertEqual(fetch.call_count,10)
            self.assertNotRegex(str(fetch.call_args_list),"secret|private")
            self.assertRaises(Stop,discovery.search,"name@example.org")
            for file in self.root.glob("work/literature/discovery/*.json"):
                receipt = read(file)
                receipt["search"]["leads"] = []
                write(file,receipt)
            self.assertRaises(Stop,discovery.for_project,self.root,cfg,live=True)

    def test_shared_journal_inputs_never_add_hits_to_registry(self):
        cfg = dict(references={}, public_query="quantum memory")
        write(self.root/"intake/sources.json",dict(artifacts={"a":dict(file="a.txt")}))
        write(self.root/"inputs/a.txt","unpublished material")
        with patch.object(mathphys.background,"context",return_value={}), \
                patch.object(evidence,"fetch",side_effect=response) as fetch:
            for track in ("mathematical-physics","nature-portfolio"):
                packet = mathphys.sources(self.root,dict(cfg,profile=track),dict(live=True))
                self.assertEqual(packet["references"],{})
                self.assertEqual(len(packet["literature_search"]["sources"]),5)
            self.assertNotIn("unpublished",str(fetch.call_args_list))
            self.assertEqual(fetch.call_count,5)

    def test_programme_screen_filters_self_versions_plans_and_withdrawals(self):
        def paper_row(pid, **fields):
            return dict(dict(id=pid,title=TITLE,publication_status="preprint"),**fields)
        rows = [paper_row("GTT-QIN-001",alphaxiv=NATIVE,version=NATIVE+"v3"),
                paper_row("GTT-GEO-002",hal="hal-05755431v1",secondary_series=["QIN"]),
                paper_row("GTT-REN-003",title="Proposed study",publication_status="proposed"),
                paper_row("GTT-QIN-004",doi=ZEN[4:],publication_status="withdrawn"),
                paper_row("GTT-GEO-005",title="Published study",doi="10.1234/A",publication_status="published")]
        def fetch(url):
            if url == discovery.REGISTRY:
                return json.dumps(dict(papers={r["id"]:r for r in rows}))
            return response(url)
        pub = dict(manuscript_id="GTT-QIN-001")
        with patch.object(evidence,"fetch",side_effect=fetch) as request:
            data = discovery.for_project(self.root,dict(publication=pub,public_query="quantum memory"),live=True)
            self.assertEqual(request.call_count,6)
            self.assertNotIn("GTT-QIN",str(request.call_args_list))
            self.assertNotIn("Proposed study",str(data))
            self.assertNotIn(NATIVE,str(data))
            self.assertNotIn(ZEN,str(data))
            peers = {r["programme_id"]:r for r in data["leads"] if "programme_id" in r}
            self.assertEqual(set(peers),{"GTT-GEO-002","GTT-GEO-005"})
            self.assertEqual(peers["GTT-GEO-005"]["indexes"],["Crossref","HAL",discovery.PROGRAMME])
            self.assertEqual(sum(r["id"]=="doi:10.1234/a" for r in data["leads"]),1)
            other = discovery.for_project(self.root,dict(publication={"manuscript_id":"GTT-QIN-008"}),live=True)
            self.assertIn(NATIVE+"v3",str(other))
            self.assertEqual(set(other["sources"]),{discovery.PROGRAMME})
            self.assertEqual(request.call_count,7)

    def test_programme_guidance_is_conditional_and_never_requires_a_citation(self):
        cfg = dict(publication={"programme":"Grand Tensor Theory"})
        with patch.object(evidence,"fetch",side_effect=OSError("registry offline")) as get:
            self.assertIsNone(discovery.for_project(self.root,dict(cfg,public_query=False),live=True))
            self.assertIsNone(discovery.for_project(self.root,cfg,live=False))
            self.assertIsNone(discovery.for_project(self.root,{"publication":{"mode":"ai-only"}},live=True))
            get.assert_not_called()
            data = discovery.for_project(self.root,cfg,live=True)
            self.assertEqual(data["sources"][discovery.PROGRAMME]["status"],"unavailable")
        self.assertNotIn("Grand Tensor",agents.literature_guidance(self.search()))
        write(self.root/"evidence/literature-search.json",data)
        with patch.object(agents,"assigned_call",return_value={}) as ask:
            for role, task in (("literature",{}),("novelty",None),("writer",{"guide":{"STYLE":"","RUBRICS":""}})):
                agents.ask(role,self.root,task,"astra")
                prompt = ask.call_args.args[3]
                self.assertIn("Grand Tensor Theory",prompt)
                self.assertIn("No quota",prompt)
        rows = {k:dict(keys=["p"],assessment="Direct comparison",gap="") for k in publications.AREAS}
        rows["closest"]["index_review"] = {}
        with patch.object(agents,"invoke",return_value=rows):
            self.assertRaises(Stop,publications.coverage,self.root,"Text","CMP",{"p":{}},data)
            rows["closest"]["index_review"][discovery.PROGRAMME] = dict(lead_id="",assessment="Index unavailable")
            self.assertEqual(publications.coverage(self.root,"Updated","CMP",{"p":{}},data),rows)

    def test_refresh_seeds_only_from_remotely_resolved_titles(self):
        config = dict(references={"prior":dict(id=ZEN,title="Secret manuscript title")})
        with patch.object(evidence,"resolve",return_value={"title":"Quantum memory channels"}), \
                patch.object(evidence,"fetch",side_effect=response) as fetch:
            data = discovery.for_project(self.root,config,live=True,lookup=True)
            self.assertEqual(data["query"],"quantum memory channels")
            self.assertNotIn("secret",str(fetch.call_args_list).lower())
            self.assertEqual(fetch.call_count,5)
            disabled = dict(config,public_query=False)
            self.assertIsNone(discovery.for_project(self.root,disabled,live=True,lookup=True))
            self.assertRaises(Stop,discovery.for_project,self.root,disabled,live=True,required=True)
            self.assertEqual(fetch.call_count,5)

    def test_versioned_identifiers_and_verified_zenodo_file(self):
        with patch.object(evidence, "fetch",return_value=json.dumps(ALPHA)):
            ref = evidence.resolve("alphaxiv:"+NATIVE)
        self.assertEqual(ref["id"],"alphaxiv:"+NATIVE+"v3")
        self.assertIn("https://www.alphaxiv.org/abs/"+NATIVE+"v3", paper.bibliography(["p"],{"p":ref}))
        self.assertEqual(ref["authors"],["A. Smith","B. Lee"])
        for invalid in ("alphaxiv:"+NATIVE,"alphaxiv:2610.13951v2","alphaxiv:2612.bad/evilv3","hal:hal-12345678"):
            self.assertRaises(Stop,publications.edition, dict(ref,id=invalid))
        self.assertRaises(Stop,archives.resolve,"alphaxiv:"+NATIVE+"v2",Mock(return_value=json.dumps(ALPHA)))
        self.assertRaises(Stop,publications.edition,dict(ref,public_url="https://example.org/x"))
        record = json.dumps(RECORD)
        ref, url = archives.resolve(ZEN,Mock(return_value=record))
        self.assertEqual(url,"https://zenodo.org/api/records/1001/files/main%20paper.pdf/content")
        self.assertEqual(ref["authors"],["Amy Smith"])
        with patch.object(literature,"fetch",side_effect=[record,b"%PDF-fixture"]) as fetch, \
                patch.object(literature,"pages_of",return_value={"1":"verified"}):
            receipt,_ = literature.acquire(self.root,ref,publications.edition(ref)[0])
            self.assertEqual(receipt["url"],url)
            self.assertEqual(fetch.call_args.args[0],url)
        self.assertRaises(Stop,archives.resolve,ZEN,Mock(return_value=json.dumps(dict(RECORD,id=555))))
        multi = dict(RECORD,files=[dict(key="one.pdf"),dict(key="two.pdf")])
        self.assertIsNone(archives.resolve(ZEN,Mock(return_value=json.dumps(multi)))[1])

    def test_scout_requires_hit_and_page_evidence(self):
        packet = dict(literature_search=self.search(),question="private question",references={})
        valid = dict(papers=[dict(id=ZEN,title=TITLE)])
        supervise.validate_answer("source-scout",packet,valid)
        self.assertRaises(Stop,supervise.validate_answer,"source-scout",packet,
                          dict(papers=[dict(id="doi:10.1234/unknown",title=TITLE)]))
        answer = dict(results=[],limits="No support")
        session = SimpleNamespace(root=self.root, ask=Mock(side_effect=[valid,answer]))
        record = dict(edition="Zenodo preprint",url="https://zenodo.org/records/1001",sha256="fixture")
        with patch.object(evidence,"fetch",return_value=json.dumps(RECORD)), \
                patch.object(literature,"acquire",return_value=(record,{"1":"some text"})):
            literature.collect(session,packet,[])
        self.assertEqual(packet["references"],{})
        self.assertIn("literature_search",session.ask.call_args_list[0].args[1])

    def test_audit_checks_each_index_and_passes_assessments_to_both_writers(self):
        data = self.search()
        rows = {k:dict(keys=["p"],assessment="Direct comparison",gap="") for k in publications.AREAS}
        reviews = {name:dict(lead_id="",assessment="No matching claim") for name in discovery.INDEXES}
        rows["closest"]["index_review"] = reviews
        reviews["alphaXiv"]["lead_id"] = ZEN
        tex = r"\section{Introduction}Opening prose with the prior theorem.\section{Discussion}Closing prose about the implications."
        with patch.object(agents,"invoke",return_value=rows) as call:
            self.assertRaises(Stop,publications.coverage,self.root,tex,"CMP",{"p":{}},data)
            reviews["alphaXiv"]["lead_id"] = "alphaxiv:"+NATIVE
            for track in ("CMP","ATMP","nature-portfolio","machine-learning"):
                self.assertEqual(publications.coverage(self.root,tex,track,{"p":{}},data),rows)
                self.assertIn(ZEN,call.call_args.args[1])
        from pwo.formal import fingerprint
        audit = dict(status="PASS", manuscript=fingerprint(tex),sources={"p":{}},areas=rows,literature_search=data)
        drafts = framing.passages(tex)
        def writer(model,role,task,prompt,*args):
            self.assertIn("alphaXiv",prompt)
            self.assertIn(ZEN,prompt)
            self.assertIn("index_review",prompt)
            text = drafts[task["section"]]
            return dict(quote=text,keys=["p"],assessment="Specific",task="",paragraphs=[text])
        with patch.object(agents,"assigned_call",side_effect=writer) as call:
            framing.assess(self.root,tex,"CMP","codex-only",audit,drafts=drafts)
            self.assertEqual(call.call_count,2)

    def test_fetch_requested_topical_keyword_fallback_caps_dedup_and_persists(self):
        from unittest.mock import Mock
        from pwo.mathphys import literature as mp_lit
        # 1. Query extraction: extracts up to 2 short topical queries, strips LaTeX, ignores non-search edits.
        texts = [
            "Clarify the transition in Section 2.",
            "Run targeted public literature searches across Crossref/arXiv for lamplighter-graph $L^2$-cutoff and wreath-product mixing times.",
            "Perform an external literature search on discrete Hodge-Dirac operators for non-reversible Markov chains.",
            "Search arXiv for third topic that should be capped.",
        ]
        queries = mp_lit.extract_search_queries(texts)
        self.assertEqual(len(queries), 2)
        self.assertIn("lamplighter", queries[0].lower())
        self.assertIn("l2", queries[0].lower())
        self.assertIn("cutoff", queries[0].lower())
        self.assertIn("hodge", queries[1].lower())

        # 2. Bounded search execution: caps at 3 newly added OA papers, deduplicates existing refs,
        # skips paywalled leads, updates packet['literature_search'], runs collect(), and persists fetched-citations.json.
        existing_ref = dict(id="arxiv:2401.00001", title="Already Cited Cutoff Paper",
                            authors=["A Author"], year=2024, venue="arXiv")
        fake_leads_q1 = [
            dict(id="arxiv:2401.00001", title="Already Cited Cutoff Paper", year=2024, venue="arXiv", authors=["A"], indexes=["arXiv"]),
            dict(id="doi:10.9999/paywalled", title="Paywalled Classic", year=1985, venue="J", authors=["B"], indexes=["Crossref"]),
            dict(id="arxiv:2402.00002", title="Lamplighter L2 Cutoff One", year=2024, venue="arXiv", authors=["C"], indexes=["arXiv"]),
            dict(id="arxiv:2402.00003", title="Lamplighter L2 Cutoff Two", year=2024, venue="arXiv", authors=["D"], indexes=["arXiv"]),
        ]
        fake_leads_q2 = [
            dict(id="arxiv:2402.00004", title="Hodge Dirac Graphs Three", year=2024, venue="arXiv", authors=["E"], indexes=["arXiv"]),
            dict(id="arxiv:2402.00005", title="Hodge Dirac Graphs Four Over Cap", year=2024, venue="arXiv", authors=["F"], indexes=["arXiv"]),
        ]
        def fake_search(q):
            leads = fake_leads_q1 if "lamplighter" in q.lower() else fake_leads_q2
            return dict(query=q, checked_utc="2026-01-01T00:00:00+00:00",
                        sources={"arXiv": dict(status="ok", returned=len(leads), retained=len(leads), invalid=0),
                                 "Crossref": dict(status="ok", returned=1, retained=1, invalid=0)},
                        leads=leads)
        def fake_resolve(ident):
            if ident == "doi:10.9999/paywalled":
                return dict(id=ident, title="Paywalled Classic", authors=["B"], year=1985, venue="J")
            code = ident.split(":")[1]
            return dict(id=ident, title=f"Title for {code}", authors=["Author"], year=2024, venue="arXiv")
        def fake_collect(sess, pkt, fb, *, keys=None):
            return {k: dict(status="read", edition="arXiv", readings=[dict(first=1, last=2, results=[], limits="None")])
                    for k in (keys or ())}

        sess = Mock(root=self.root, work=self.root / "work/draft-1", mode="mixed", cfg={}, tracker=None)
        packet = dict(question="Cutoff on lamplighter graphs", references={"old": existing_ref})
        with patch.object(discovery, "search", side_effect=fake_search) as m_search, \
                patch.object(evidence, "resolve", side_effect=fake_resolve), \
                patch.object(mp_lit, "collect", side_effect=fake_collect) as m_collect:
            added, failed = mp_lit.fetch_requested(sess, packet, texts)
        self.assertEqual(m_search.call_count, 2)
        self.assertEqual(len(added), 3)  # Capped at MAX_SEARCH_ADDED=3; existing + paywalled skipped, 4th capped.
        self.assertEqual(failed, [])
        self.assertEqual(len(packet["references"]), 4)
        self.assertIn("literature_search", packet)
        self.assertEqual(len(packet["literature_search"]["supplemental_queries"]), 2)
        self.assertEqual(m_collect.call_count, 1)
        self.assertEqual(set(packet["source_reviews"]), set(added))
        saved = read(sess.work / "fetched-citations.json")
        self.assertEqual(len(saved["queries"]), 2)
        self.assertEqual(set(saved["added"]), set(added))
        self.assertEqual(set(saved["reports"]), set(added))
        # Calling again with the already-executed search texts skips duplicate queries.
        self.assertEqual(mp_lit.extract_search_queries(texts[:3], existing_search=packet["literature_search"]), [])

    def test_fetch_requested_reuses_cached_file_on_restart_and_preserves_checked_utc(self):
        from unittest.mock import Mock
        from pwo.mathphys import literature as mp_lit
        existing_ref = dict(id="arxiv:2401.00001", title="Already Cited Paper",
                            authors=["A Author"], year=2024, venue="arXiv")
        texts = ["Run targeted public literature searches across Crossref/arXiv for lamplighter-graph $L^2$-cutoff."]
        ticks = [0]
        def fake_search(q):
            ticks[0] += 1
            return dict(query=q, checked_utc=f"2026-01-01T00:00:0{ticks[0]}+00:00",
                        sources={"arXiv": dict(status="ok", returned=1, retained=1, invalid=0)},
                        leads=[dict(id="arxiv:2402.00009", title="Lamplighter Cutoff", year=2024,
                                    venue="arXiv", authors=["C"], indexes=["arXiv"])])
        def fake_resolve(ident):
            return dict(id=ident, title="Lamplighter Cutoff", authors=["C"], year=2024, venue="arXiv")
        def fake_collect(sess, pkt, fb, *, keys=None):
            return {k: dict(status="read", edition="arXiv", readings=[dict(first=1, last=2, results=[], limits="None")])
                    for k in (keys or ())}

        sess = Mock(root=self.root, work=self.root / "work/draft-1", mode="mixed", cfg={}, tracker=None)
        packet1 = dict(question="Cutoff", references={"old": existing_ref})
        with patch.object(discovery, "search", side_effect=fake_search) as m_search, \
                patch.object(evidence, "resolve", side_effect=fake_resolve) as m_resolve, \
                patch.object(mp_lit, "collect", side_effect=fake_collect) as m_collect:
            added1, failed1 = mp_lit.fetch_requested(sess, packet1, texts)
        self.assertEqual(m_search.call_count, 1)
        self.assertEqual(m_resolve.call_count, 1)
        self.assertEqual(m_collect.call_count, 1)
        ts1 = packet1["literature_search"]["checked_utc"]

        # Simulate mid-draft restart with a fresh packet reconstructed from draft-0:
        # fetch_requested() MUST hit fetched-citations.json with 0 network/reader calls and identical checked_utc.
        packet2 = dict(question="Cutoff", references={"old": existing_ref})
        with patch.object(discovery, "search", side_effect=AssertionError("must not re-search on restart")), \
                patch.object(evidence, "resolve", side_effect=AssertionError("must not re-resolve on restart")), \
                patch.object(mp_lit, "collect", side_effect=AssertionError("must not re-read on restart")):
            added2, failed2 = mp_lit.fetch_requested(sess, packet2, texts)
        self.assertEqual(added2, added1)
        self.assertEqual(failed2, failed1)
        self.assertEqual(packet2["literature_search"], packet1["literature_search"])
        self.assertEqual(packet2["literature_search"]["checked_utc"], ts1)
        self.assertEqual(packet2["references"], packet1["references"])
        self.assertEqual(packet2["source_reviews"], packet1["source_reviews"])

        # Backward compatibility: pre-existing fetched-citations.json without input_queries MUST also hit cache.
        saved = read(sess.work / "fetched-citations.json")
        saved.pop("input_queries", None)
        write(sess.work / "fetched-citations.json", saved)
        packet3 = dict(question="Cutoff", references={"old": existing_ref})
        with patch.object(discovery, "search", side_effect=AssertionError("legacy cache must hit")), \
                patch.object(evidence, "resolve", side_effect=AssertionError("legacy cache must hit")), \
                patch.object(mp_lit, "collect", side_effect=AssertionError("legacy cache must hit")):
            added3, _ = mp_lit.fetch_requested(sess, packet3, texts)
        self.assertEqual(added3, added1)
        self.assertEqual(packet3["literature_search"]["checked_utc"], ts1)

        # discovery.cached_search() also preserves checked_utc across restarts (used by ML cycle.py and fallback).
        with patch.object(discovery, "search", side_effect=AssertionError("cached_search must reuse disk receipt")):
            again = discovery.cached_search(self.root, saved["queries"][0]["query"])
        self.assertEqual(again["checked_utc"], ts1)

        # Distinct new query in the same work dir must NOT falsely hit the prior cache.
        new_texts = ["Search arXiv for discrete Hodge-Dirac operators on graphs."]
        packet4 = dict(question="Cutoff", references={"old": existing_ref})
        with patch.object(discovery, "search", side_effect=fake_search) as m_search4, \
                patch.object(evidence, "resolve", side_effect=fake_resolve), \
                patch.object(mp_lit, "collect", side_effect=fake_collect):
            mp_lit.fetch_requested(sess, packet4, new_texts)
        self.assertEqual(m_search4.call_count, 1)
