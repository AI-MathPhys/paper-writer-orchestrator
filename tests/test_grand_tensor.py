"""The publication boundary is a verified deposit, never a writing or review verdict."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import grand_tensor as gt
from pwo.common import Stop, digest, read, write


class Registry(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "registry.json"
        self.pid = "GTT-QIN-003"
        self.area = self.root / "papers/QIN-quantum"
        self.paper = self.area / "QIN-003-reset"
        self.slug = "2701.example"
        self.address = gt.ALPHA + self.slug
        self.authors = ["Grand Tensor AI", "Aurelien Pelissier"]
        self.base = dict(schema_version=3, series={"QIN": dict(path="papers/QIN-quantum")},
                         papers={self.pid: dict(id=self.pid, series="QIN", title="Working title",
                            path="papers/QIN-quantum/QIN-003-reset", secondary_series=["GEO"],
                            publication_status="proposed", planned_authorship="AI", verification=None)})
        write(self.path, self.base)
        self.pdf = self.paper / "paper/main.pdf"
        self.pdf.parent.mkdir(parents=True)
        self.pdf.write_bytes(b"%PDF-1.5\npublic")
        self.record = dict(programme="Grand Tensor Theory", system="Grand Tensor AI",
                           manuscript=dict(id=self.pid, title="Published title", publication_status="preprint"),
                           review=dict(manuscript_review=True),
                           release=dict(submitted=True, date="2027-01-02", version=self.slug+"v1",
                                        public_url=self.address, paper_url=self.address+"v1.pdf",
                                        sha256={"paper/main.pdf":digest(self.pdf)}))
        self.metadata = dict(title="Published title", authors=self.authors, abstract="Abstract.")
        write(self.paper / "alphaxiv/metadata.json", self.metadata)

    def run_sync(self, record=None):
        write(self.paper / "provenance.json", record or self.record)
        return gt.sync(self.root, write=True)

    def current(self):
        return read(self.path)["papers"][self.pid]

    def test_promote_revise_idempotent_and_keep_editorial_fields(self):
        write(self.paper / "provenance.json", self.record)
        original = self.path.read_bytes()
        self.assertEqual(gt.sync(self.root), [self.pid])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.run_sync(), [self.pid])
        row = self.current()
        self.assertEqual(row["title"], "Published title")
        self.assertEqual(row["authors"], self.authors)
        self.assertEqual(row["authorship"], "mixed")
        self.assertEqual(row["verification"], "automated review")
        self.assertEqual(row["secondary_series"], ["GEO"])
        self.assertEqual(row["planned_authorship"], "AI")
        self.assertEqual(row["alphaxiv"], self.slug)
        self.assertEqual(row["pdf_sha256"], digest(self.pdf))
        for version in ("v2", "v10"):
            self.pdf.write_bytes(version.encode())
            self.record["release"].update(version=self.slug+version, paper_url=self.address+version+".pdf",
                                          sha256={"paper/main.pdf":digest(self.pdf)})
            self.assertEqual(self.run_sync(), [self.pid])
            self.assertEqual(self.current()["version"], self.slug+version)
        self.assertEqual(len(read(self.path)["papers"]), 1)
        published = self.path.read_bytes()
        self.assertEqual(self.run_sync(), [])
        self.assertEqual(self.path.read_bytes(), published)
        self.record["release"].update(version=self.slug+"v9", paper_url=self.address+"v9.pdf")
        with self.assertRaisesRegex(Stop, "Stale"):
            self.run_sync()
        self.assertEqual(self.path.read_bytes(), published)

    def test_new_id_and_no_nested_checkpoint(self):
        write(self.path, dict(self.base, papers={}))
        write(self.paper / "checkpoint-20/provenance.json", {"invalid": True})
        self.assertEqual(self.run_sync(), [self.pid])
        self.assertEqual(self.current()["path"], self.base["papers"][self.pid]["path"])

    def test_examples_drafts_pending_and_review_packages_do_nothing(self):
        draft = deepcopy(self.record)
        draft["manuscript"].pop("publication_status")
        write(self.paper / "release.json", {"verdict":"ACCEPT"})
        for status in ("in_review", "editing", "cancelled", "rejected", "errored"):
            write(self.paper / "alphaxiv/result.json", dict(status=status, url=self.address))
            self.assertEqual(self.run_sync(draft), [])
        self.record["manuscript"]["status"] = "illustration"
        self.assertEqual(self.run_sync(), [])
        self.assertEqual(read(self.path), self.base)

    def test_verified_raw_publisher_receipt(self):
        self.record["release"] = {}
        self.record["manuscript"]["publication_status"] = "proposed"
        write(self.paper / "alphaxiv/result.json", dict(status="published", url=self.address))
        live = dict(universalId=self.slug, versionLabel="v4", isCurrent=True, sourceUrl=self.address+"v4",
                    publicationDate=1798761600000, title=self.metadata["title"], abstract="Abstract.",
                    citationBibtex="author={Grand Tensor AI and Aurelien Pelissier}")
        with patch.object(gt, "build_opener") as opener:
            get = opener.return_value.open
            get.side_effect = [io.BytesIO(json.dumps(live).encode()), io.BytesIO(self.pdf.read_bytes())]
            self.assertEqual(self.run_sync(), [self.pid])
            self.assertEqual(get.call_args_list[1].args[0], self.address+"v4.pdf")
            self.assertEqual(self.current()["version"], self.slug+"v4")
            self.assertEqual(self.current()["date"], "2027-01-01")
            get.side_effect = [io.BytesIO(json.dumps(live).encode()), io.BytesIO(b"wrong")]
            with self.assertRaises(Stop):
                self.run_sync()
            get.side_effect = [io.BytesIO(json.dumps(dict(live, citationBibtex="author={Other}")).encode())]
            with self.assertRaisesRegex(Stop, "author order"):
                self.run_sync()
            write(self.paper / "alphaxiv/result.json", dict(status="published", url="https://example.org/abc"))
            with self.assertRaisesRegex(Stop, "alphaXiv URL"):
                self.run_sync()

    def test_hal_uses_deposit_and_preserves_scope(self):
        self.base["papers"][self.pid]["verification_scope"] = "deposit only"
        write(self.path, self.base)
        pdf = self.paper / "hal/hal-123v2.pdf"
        pdf.parent.mkdir()
        pdf.write_bytes(b"historical")
        record = dict(id=self.pid, programme="Grand Tensor Theory", authorship="human",
                      publication_status="preprint", verification="human-verified",
                      deposit=dict(id="hal-123v2", title="HAL title", authors=["A. Author"],
                                   date="2026-12-10", file="hal/hal-123v2.pdf", url="https://hal.science/hal-123v2"),
                      sha256={"hal/hal-123v2.pdf":digest(pdf)})
        self.assertEqual(self.run_sync(record), [self.pid])
        row = self.current()
        self.assertEqual(row["hal"], "hal-123v2")
        self.assertEqual(row["pdf_sha256"], digest(pdf))
        self.assertEqual(row["verification_scope"], "deposit only")
        self.assertEqual(row["authorship"], "human")

    def test_unchanged_journal_and_withdrawn_status(self):
        for status in ("published", "withdrawn", "retracted"):
            self.base["papers"][self.pid].update(publication_status=status)
            write(self.path, self.base)
            self.assertEqual(self.run_sync(), [])
            self.assertEqual(self.current()["publication_status"], status)

    def test_invalid_batch_is_atomic(self):
        extra = deepcopy(self.record)
        extra["manuscript"]["id"] = "GTT-QIN-004"
        bad = self.area / "QIN-004-other"
        write(bad / "provenance.json", extra)
        with self.assertRaisesRegex(Stop, "checksum"):
            self.run_sync()
        self.assertEqual(read(self.path), self.base)
        (bad / "paper").mkdir()
        (bad / "paper/main.pdf").write_bytes(self.pdf.read_bytes())
        write(bad / "alphaxiv/metadata.json", self.metadata)
        with self.assertRaisesRegex(Stop, "Duplicate"):
            self.run_sync()
        self.assertEqual(read(self.path), self.base)

    def test_wrong_folder_identity_or_bytes_are_blocked(self):
        for group, key, value in (("manuscript", "id", "GTT-QIN-004"),
                                  ("release", "public_url", "http://example.org/"),
                                  ("release", "paper_url", self.address+"v9.pdf"),
                                  ("release", "versions", [dict(version=self.slug+"v1", authors=self.authors[::-1])]),
                                  ("release", "sha256", {})):
            with self.subTest(key=key), self.assertRaises(Stop):
                other = deepcopy(self.record)
                other[group][key] = value
                self.run_sync(other)
        self.assertEqual(read(self.path), self.base)


if __name__ == "__main__":
    unittest.main()
