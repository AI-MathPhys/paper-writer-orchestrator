from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from pwo import branches, datasets, exploration
from pwo.common import Stop, read, write
from pwo.cycle import initialize, run


class Research(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "pilot"
        initialize(self.root)
        self.cfg = read(self.root / "project.json")

    def test_concurrent_private_histories_and_reconciliation(self):
        meeting = Barrier(3, timeout=10)
        tasks = {}

        def ask(role, folder, packet, provider, retry):
            if role == "branch":
                meeting.wait()  # sequential calls would time out
                name = packet["branch"]
                tasks[packet["round"], name] = packet, provider
                self.assertNotIn("branches", packet)
                self.assertNotIn("synthesis", packet)
                self.assertNotIn("previous", packet)
                self.assertEqual(packet["manuscript"], "A selected article")
                self.assertEqual([r["title"] for r in packet["own_history"]],
                                 [branches.fixture(role, packet)["title"]] * (packet["round"]-1))
            else:
                self.assertNotIn("manuscript", packet)
            if role == "synthesis":
                self.assertEqual(set(packet["branches"]), set(branches.NAMES))
            if role == "triage":
                self.assertIn("synthesis", packet)
            return exploration.fixture(role, packet)

        write(self.root / "inputs/section.tex", "A selected article")
        self.cfg["exploration"]["manuscript"] = "section.tex"
        write(self.root / "project.json", self.cfg)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            run(self.root, live=True, allow_agy=True, rounds=1)
            result = run(self.root, live=True, allow_agy=True, rounds=1)
        self.assertEqual([tasks[1,k][1] for k in branches.NAMES], ["astra-math", "fable", "neon"])
        self.assertEqual([tasks[2,k][0]["phase"] for k in branches.NAMES], ["attack"]*3)
        self.assertIn("branches", result)
        self.assertIn("PARK", (self.root/"exploration/branches.md").read_text(encoding="utf8"))
        self.assertFalse((self.root/"cycles").exists())

    def test_reuse_successful_siblings_only_for_matching_inputs(self):
        names = []
        def ask(role, folder, packet, provider, retry):
            if role == "branch":
                name = packet["branch"]
                names.append(name)
                if name == "rival" and names.count(name) == 1:
                    raise Stop("unavailable")
            return exploration.fixture(role, packet)

        self.cfg["exploration"]["branches"] = 2
        write(self.root/"project.json", self.cfg)
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=ask):
            with self.assertRaisesRegex(Stop, "unavailable"):
                run(self.root, live=True, codex_only=True, rounds=1)
            self.assertFalse((self.root/"exploration/latest.json").exists())
            result = run(self.root, live=True, codex_only=True, rounds=1)
            self.assertCountEqual(names, ["mechanism", "rival", "rival"])
            self.assertEqual(set(result["branches"]), {"mechanism", "rival"})
            run(self.root, live=True, allow_agy=True, rounds=1)
            self.assertEqual(names.count("mechanism"), 2)

    def test_synthesis_must_choose_a_single_story_and_cover_all_branches(self):
        reports = dict.fromkeys(branches.NAMES)
        row = branches.fixture("synthesis", {"branches":reports})
        results = {"joint":1,"leaf":2}
        row["roles"]["rival"]["role"] = "CORE"
        with self.assertRaisesRegex(Stop,"one core"):
            branches.validate_story(row, reports, results)
        del row["roles"]["rival"]
        with self.assertRaisesRegex(Stop,"each branch"):
            branches.validate_story(row, reports, results)

    def test_branch_can_veto_premature_stop_and_wait(self):
        reports = {k:dict(status="EXHAUSTED") for k in branches.NAMES}
        story = branches.fixture("synthesis", {"branches":reports})
        packet = dict(branches=reports, round=3, synthesis=story)
        reports["rival"]["status"] = "ACTIVE"
        for verdict in ("PAUSE", "ADVANCE", "NEEDS_EVIDENCE"):
            decision = dict(verdict=verdict, stop="DISPERSION", guards=[], selected=None)
            branches.guard(packet, decision)
            self.assertEqual(decision["verdict"], "EXPLORE")
            self.assertEqual(decision["selected"]["test"], story["test"])
            self.assertIsNone(decision["stop"])

    def test_untrusted_paths_unknown_anchors_and_sources(self):
        self.cfg["exploration"]["manuscript"] = "../project.json"
        with self.assertRaisesRegex(Stop,"excerpt"):
            exploration.screen(self.root,self.cfg,"fixture",{}, {}, rounds=1)
        task = dict(branch="mechanism", phase="discover", own_history=[], results={}, catalog={})
        report = branches.fixture("branch", task)
        with self.assertRaisesRegex(Stop,"evidence"):
            branches.validate_branch(report,task)
        task["results"]={"joint":1,"leaf":2}
        report["data"].update(kind="PUBLIC",id="untrusted")
        with self.assertRaisesRegex(Stop,"dataset"):
            branches.validate_branch(report,task)


class File(BytesIO):
    status = 200
    def __init__(self, payload, length=None):
        super().__init__(payload)
        self.headers={} if length is None else {"Content-Length":str(length)}


class Datasets(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)
        for name,val in [("CACHE",self.cache),("LIMIT",10),("RESERVE",0)]:
            p = patch.object(datasets,name,val)
            p.start()
            self.addCleanup(p.stop)
        self.cfg = dict(datasets={k:dict(url="https://archive.ics.uci.edu/"+k, citation="Source",
                        terms="Research use",description="A small archive") for k in ("alpha","beta")})

    def test_shared_quota_across_projects_and_deduplication(self):
        with patch("pwo.datasets._open", side_effect=lambda u:File(b"123456",6)) as fetch:
            with ThreadPoolExecutor(max_workers=2) as pool:
                receipts = list(pool.map(lambda _:datasets.collect(self.cfg,"alpha"), range(2)))
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(receipts[0]["remaining"],4)
            with self.assertRaisesRegex(Stop,"budget"):
                datasets.collect(dict(datasets={"beta":self.cfg["datasets"]["beta"]}),"beta")
            self.assertEqual(len(list(self.cache.glob("*.data"))),1)
            Path(receipts[0]["path"]).write_bytes(b"123457")
            with self.assertRaisesRegex(Stop,"digest"):
                datasets.collect(self.cfg,"alpha")

    def test_no_length_still_capped_and_interrupted_transfers_charged(self):
        with patch("pwo.datasets._open",side_effect=[File(b"abc",5), File(b"z"*50), File(b"x",1)]):
            for k in ("alpha","beta"):
                with self.assertRaisesRegex(Stop, "Incomplete"):
                    datasets.collect(self.cfg,k)
            with self.assertRaisesRegex(Stop,"budget"):
                datasets.collect(self.cfg,"alpha")
        self.assertFalse(list(self.cache.glob("*.data")))
        self.assertFalse(list(self.cache.glob("*.part")))

    def test_exact_cap_is_allowed_and_bad_digest_fails(self):
        self.cfg["datasets"]["alpha"]["sha256"]="0"*64
        with patch("pwo.datasets._open",side_effect=[File(b"ab",2),File(b"12345678",8)]):
            with self.assertRaisesRegex(Stop,"digest"):
                datasets.collect(self.cfg,"alpha")
            self.assertEqual(datasets.collect(self.cfg,"beta")["remaining"],0)

    def test_do_not_send_urls_or_download_unapproved_targets(self):
        self.assertNotIn("url",datasets.catalog(self.cfg)["alpha"])
        for url in ["http://archive.ics.uci.edu/data","https://127.0.0.1/secret",
                    "https://other@archive.ics.uci.edu/","https://archive.ics.uci.edu/file?key=x"]:
            self.cfg["datasets"]["alpha"]["url"]=url
            with self.assertRaises(Stop):
                datasets.catalog(self.cfg)

    def test_automatic_public_fetch_leaves_gated_data_local(self):
        reports = {"a":{"data":{"kind":"PUBLIC","id":"beta"}},
                   "b":{"data":{"kind":"ACCESS","id":""}}}
        with patch("pwo.datasets._open",return_value=File(b"test",4)) as fetch:
            self.assertEqual(datasets.requested(self.cfg,reports,False)["beta"]["status"],"OFFLINE")
            fetch.assert_not_called()
            out = datasets.requested(self.cfg,reports,True)
            self.assertEqual(list(out),["beta"])
            self.assertEqual(out["beta"]["status"],"CACHED")
            fetch.assert_called_once()
