import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

from pwo import programme_work as work, research_exchange as exchange
from pwo.common import Stop
from pwo.mathphys.engine import Session

HERE = "GTT-MEM-009"
OTHER = "GTT-OPR-010"
CONFIG = dict(publication=dict(manuscript_id=HERE))
ITEM = dict(id="lead", updated="2026-01-01", programme="Example", status="working", papers=[HERE, OTHER],
            title="A test", claim="An implication", check="A proof", limit="A hypothesis")


def feed(*items):
    return json.dumps(dict(schema=1, results=items)).encode()


class Exchange(TestCase):
    def setUp(self):
        for module, names in ((exchange, dict(_expires=0, _cache=None)),
                              (work, dict(_until=0, _snapshot=None))):
            mock = patch.multiple(module, **names)
            mock.start()
            self.addCleanup(mock.stop)
        work.blob.cache_clear()
        self.addCleanup(work.blob.cache_clear)

    def test_gates(self):
        with patch.object(exchange.archives, "fetch") as get:
            for cfg, mode, role in ((CONFIG, "example", "branch"), (CONFIG, "fixture", "outline"),
                                    (CONFIG, "live", "novelty"), (CONFIG, "live", "reader"),
                                    ({}, "live", "literature"), (dict(CONFIG, public_query=False), "mixed", "branch")):
                t = {}
                self.assertIs(exchange.attach(cfg, mode, role, t), t)
            get.assert_not_called()

    def test_validation(self):
        self.assertEqual(work.excerpt("# Title\n## Proposed abstract\nResult\n## Next\nBody", set(), True),
                         "Result")
        for items in ((ITEM, ITEM), (dict(ITEM, url="other"),), (dict(ITEM, papers=["bad"]),),
                      (dict(ITEM, status="verified"),), (dict(ITEM, title="broken\nvalue"),)):
            self.assertRaises(Stop, exchange.parse, feed(*items))

    def test_refresh_and_failure(self):
        with patch.object(exchange, "monotonic") as now, patch.object(exchange.archives, "fetch",
                side_effect=[feed(ITEM), feed(dict(ITEM, status="withdrawn")), OSError()]) as get:
            now.return_value = 1
            self.assertEqual(exchange.current()[HERE][0]["status"], "working")
            now.return_value = 900
            exchange.current()
            self.assertEqual(get.call_count, 1)
            now.return_value = 901
            self.assertEqual(exchange.current()[HERE][0]["status"], "withdrawn")
            now.return_value = 1802
            self.assertIsNone(exchange.current())

    def test_session_and_literature(self):
        p = "papers/MEM-memory/MEM-009-test"
        q = "papers/OPR-other/OPR-010-test"
        projects = {HERE: dict(title="Early trials", path=p), OTHER: dict(title="Other tests", path=q)}
        source = q+"/research-archive/exploration_notes_cycle_0002.tex"
        files = {"registry.json": json.dumps(dict(papers=projects)).encode(),
                 p+"/README.md": b"## Scope\nEarly trials", source: b"Existing proof",
                 q+"/research-archive/exploration_notes_cycle_0001.tex": b"Old proof",
                 q+"/paper/main.tex": b"Draft comparison"}
        tree = [dict(path=k, size=len(v), type="blob", mode="100644",
                     sha=hashlib.sha1(f"blob {len(v)}\0".encode()+v, usedforsecurity=False).hexdigest())
                for k, v in files.items()]
        def fetch(url, limit):
            if url == exchange.URL:
                return feed(ITEM, dict(ITEM, id="hold", status="withdrawn"),
                            dict(ITEM, id="unrelated", papers=["GTT-GEO-001"]))
            if url == work.TREE:
                return json.dumps(dict(tree=tree, truncated=False)).encode()
            return files[url.removeprefix(work.RAW)]
        with patch.object(exchange.archives, "fetch", side_effect=fetch) as get, \
             patch("pwo.mathphys.engine.agents.auth"), \
             patch.object(Session, "_ask", return_value=({}, "astra", "key", False)) as ask:
            session = Session(None, CONFIG, None, live=True, codex_only=True)
            task = {"question": "private question"}
            for role in ("branch", "source-scout", "investigate"):
                session.ask(role, task)
                data = ask.call_args.args[1]["public_research_exchange"]
                self.assertEqual([r["id"] for r in data["results"]], ["hold", "lead"])
                matches = data["existing_work"]["matches"]
                self.assertEqual([m["paper"] for m in matches], [HERE, OTHER])
                self.assertEqual(matches[1]["excerpt"], "Existing proof")
                self.assertEqual(matches[1]["manuscript"]["excerpt"], "Draft comparison")
                self.assertTrue(matches[0]["scope_only"])
            self.assertEqual(get.call_count, 6)
            self.assertNotIn("private", str(get.call_args_list))
            self.assertNotIn("public_research_exchange", task)
            for role in ("literature", "explorer"):
                self.assertIn("public_research_exchange", exchange.attach(CONFIG, "live", role, task))
            self.assertRaises(Stop, work.blob, source, "bad")
            self.assertRaises(Stop, work.blob, "papers/../forbidden", "bad")
