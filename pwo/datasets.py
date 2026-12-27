"""Shared, content-checked public research downloads. No model-generated URLs or code."""
from contextlib import closing
import hashlib
from http.client import HTTPException
from pathlib import Path
import re
import shutil
import sqlite3
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from . import __version__
from .common import Stop, check, digest, nonempty, slug

CACHE = Path(__file__).resolve().parents[1] / "local" / "public-data"
LIMIT = 100_000_000_000
RESERVE = 100_000_000
HOSTS = {"archive.ics.uci.edu", "zenodo.org", "raw.githubusercontent.com", "data.nist.gov",
         "physionet.org", "storage.googleapis.com", "data.mendeley.com", "datasets-server.huggingface.co"}


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _open(url):
    request = Request(url, headers={"User-Agent": f"paper-writer-orchestrator/{__version__}",
                                    "Accept-Encoding": "identity"})
    return build_opener(DirectOnly()).open(request, timeout=60)


def catalog(config):
    # Only non-secret project-supplied metadata goes to the models.
    entries = {}
    for key, item in config.get("datasets", {}).items():
        slug(key)
        check(all(nonempty(item.get(k)) for k in ("description", "url", "citation", "terms")),
              f"Missing public source or reuse terms for {key}")
        url = urlsplit(item["url"])
        check(url.scheme == "https" and url.netloc in HOSTS and url.path.startswith("/")
              and not (url.query or url.fragment) and not any(c.isspace() for c in item["url"]),
              f"Use a direct public dataset URL without credentials for {key}")
        if "sha256" in item:
            check(re.fullmatch("[0-9a-f]{64}", item["sha256"]), "Invalid dataset digest")
        entries[key] = {k: item[k] for k in ("description", "citation", "terms")}
    return entries


def _transfer(url, temp, budget):
    check(budget > 0, "Public dataset budget exhausted")
    free = shutil.disk_usage(temp.parent).free - RESERVE
    check(free > 0, "Insufficient disk space")
    with _open(url) as response, temp.open("xb") as out:
        check(response.status == 200 and response.headers.get("Content-Encoding", "identity") == "identity"
              and "text/html" not in response.headers.get("Content-Type", "").lower(),
              "Expected a direct public file")
        length = response.headers.get("Content-Length")
        if length is not None:
            length = int(length)
            check(0 < length <= budget, "Download would exceed the shared 100 GB budget")
            check(length <= free, "Insufficient disk space")
        cap = min(budget, free)
        while out.tell() < cap:
            block = response.read(min(1024 * 1024, cap - out.tell()))
            if not block:
                break
            out.write(block)
        check(out.tell() and (out.tell() == length if length is not None else out.tell() < cap),
              "Incomplete download or size limit reached")


def collect(config, key):
    check(key in catalog(config), "Unknown dataset")
    item = config["datasets"][key]
    url = item["url"]
    token = hashlib.sha256(url.encode()).hexdigest()
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / (token + ".data")
    temp = CACHE / (token + ".part")
    # One writer across all CLI processes and projects. Count every stored partial transfer,
    # even after a failed hash check or an interrupted prior invocation.
    with closing(sqlite3.connect(CACHE / "ledger.sqlite", timeout=600)) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS downloads (url TEXT, bytes INTEGER, sha TEXT,"
                   " citation TEXT, terms TEXT, fetched TEXT DEFAULT CURRENT_TIMESTAMP)")
        try:
            for partial in CACHE.glob("*.part"):
                if re.fullmatch("[0-9a-f]{64}", partial.stem):
                    db.execute("INSERT INTO downloads(bytes) VALUES (?)", (partial.stat().st_size,))
                    partial.unlink()
            known = {hashlib.sha256(u.encode()).hexdigest()
                     for u, in db.execute("SELECT DISTINCT url FROM downloads WHERE sha IS NOT NULL")}
            # If interrupted between renaming a complete file and committing the ledger,
            # reserve its bytes even though its origin is no longer verified.
            unknown = sum(p.stat().st_size for p in CACHE.glob("*.data") if p.stem not in known)
            used = db.execute("SELECT coalesce(sum(bytes), 0) FROM downloads").fetchone()[0] + unknown
            record = db.execute("SELECT sha, bytes FROM downloads WHERE url=? AND sha IS NOT NULL "
                                "ORDER BY rowid DESC LIMIT 1", (url,)).fetchone()
            check(record or not path.exists(), "Unverified dataset in cache, inspect before reuse")
            if record and path.exists():
                sha, size = record
                check(path.stat().st_size == size and digest(path) == sha == item.get("sha256", sha),
                      "Cached dataset differs from its recorded or pinned digest")
            else:
                try:
                    _transfer(url, temp, LIMIT - used)
                    sha, size = digest(temp), temp.stat().st_size
                    check(sha == item.get("sha256", sha), "Dataset digest mismatch")
                    temp.replace(path)
                except BaseException:
                    if temp.exists():
                        db.execute("INSERT INTO downloads(url,bytes) VALUES (?,?)", (url, temp.stat().st_size))
                        temp.unlink()
                    raise
                db.execute("INSERT INTO downloads(url,bytes,sha,citation,terms) VALUES (?,?,?,?,?)",
                           (url, size, sha, item["citation"], item["terms"]))
                used += size
        finally:
            db.commit()
    return dict(id=key, sha256=sha, bytes=size, path=str(path), citation=item["citation"],
                terms=item["terms"], url=url, remaining=LIMIT-used)


def requested(config, reports, live):
    out = {}
    for row in reports.values():
        data = row["data"]
        key = data["id"]
        if data["kind"] != "PUBLIC" or not key or key in out:
            continue
        if not live:
            out[key] = dict(status="OFFLINE")
            continue
        try:
            out[key] = dict(status="CACHED", **collect(config, key))
        except (OSError, ValueError, HTTPException, Stop, sqlite3.Error) as exc:
            out[key] = dict(status="UNAVAILABLE", reason=str(exc) if isinstance(exc, Stop)
                            else type(exc).__name__)
    return out
