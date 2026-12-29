"""Search the public UCI catalogue without sending research text to a search service.

Only catalogue IDs and validated UCI dataset slugs enter requests. The host
derives each archive URL from a matching download link on the official page.
This module reads metadata only. Data transfers go through datasets.collect.
"""
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import time

from . import datasets
from .common import Stop, check, nonempty, strings


ORIGIN = "https://archive.ics.uci.edu"
MAX_BYTES = 1_500_000
MAX_CANDIDATES = 8
TTL = 7 * 24 * 60 * 60


def _fetch(cache, filename, route):
    """Cache bounded individual responses atomically across concurrent branches."""
    path = cache / filename
    check(path.resolve() == path, "Unexpected public metadata path")
    if path.exists() and time.time() - path.stat().st_mtime < TTL:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
        check(0 < len(raw) <= MAX_BYTES, "Invalid public metadata cache size")
        return raw.decode("utf-8")
    with datasets._open(ORIGIN + route) as response:
        check(response.status == 200 and response.headers.get("Content-Encoding", "identity") == "identity",
              "Invalid UCI metadata response")
        raw = response.read(MAX_BYTES + 1)
    check(0 < len(raw) <= MAX_BYTES, "Oversized or empty UCI metadata")
    text = raw.decode("utf-8")
    if route.startswith("/api/"):
        item = json.loads(text)
        check(isinstance(item, dict) and item.get("status") == 200 and item.get("data"),
              "UCI metadata unavailable")
    with NamedTemporaryFile(dir=cache, delete=False) as handle:
        handle.write(raw)
    Path(handle.name).replace(path)
    return text


def _words(text):
    return {w.removesuffix("s") for w in re.findall("[a-z0-9]+", text.casefold())
            if len(w) > 2 and w not in {"for", "the", "and", "with", "from", "data", "dataset"}}


def _rank(terms, index):
    words = _words(" ".join(terms))
    scored = []
    for item in index:
        if not isinstance(item, dict) or not nonempty(item.get("name")):
            continue
        key = item.get("id")
        if type(key) is not int or not 0 < key < 1_000_000:
            continue
        title = _words(item["name"])
        overlap = len(title & words)
        if overlap:
            scored.append((-overlap, len(title), key))
    return [key for _, _, key in sorted(scored)]


def _record(cache, key):
    info = json.loads(_fetch(cache, f"{key}.json", f"/api/dataset?id={key}"))["data"]
    check(isinstance(info, dict) and info.get("uci_id") == key and nonempty(info.get("name")),
          "Mismatched UCI dataset")
    doi = info.get("dataset_doi")
    check(nonempty(doi) and re.fullmatch(r"10\.24432/[A-Za-z0-9_-]+", doi), "Missing UCI DOI")
    route = f"/dataset/{key}/"
    page = info.get("repository_url")
    check(nonempty(page) and re.fullmatch(re.escape(ORIGIN + route) + r"[a-zA-Z0-9+_-]{1,220}", page),
          "Unexpected UCI record address")
    text = _fetch(cache, f"{key}.html", page[len(ORIGIN):])
    link = re.search(rf'href="(/static/public/{key}/[a-zA-Z0-9+_-]{{1,220}}\.zip)"\s+download\b', text)
    check(link and "(CC BY 4.0) license" in text and
          'href="https://creativecommons.org/licenses/by/4.0/legalcode"' in text,
          "Missing direct archive or unsupported license")
    terms = "CC BY 4.0"
    info_text = json.dumps(info.get("additional_info") or {})
    if re.search(r"research purposes only|exclusively for research|non[- ]commercial|commercial purposes are fully excluded",
                 text + info_text, re.I):
        terms += " (archive notes restrict use to noncommercial research)"
    title = " ".join(info["name"].split())[:220]
    description = " ".join(str(info.get("abstract") or title).split())[:420]
    check(all(info.get(k) is None or type(info[k]) is int for k in ("num_instances","num_features")),
          "Invalid UCI dataset dimensions")
    fields = [v["name"][:48] for v in info.get("variables") or []
              if isinstance(v, dict) and nonempty(v.get("name"))][:24]
    return dict(id=f"uci_{key}", name=title, description=description, doi=doi,
                citation=f"{title}. UCI Machine Learning Repository. https://doi.org/{doi}",
                url=ORIGIN + link.group(1), terms=terms, repository_url=page,
                instances=info.get("num_instances"), features=info.get("num_features"), variables=fields)


def search(terms: list[str], ids: list[int], cache: Path) -> list[dict]:
    """Prefer the requested IDs, then the closest UCI title matches. Skip unusable records."""
    check(strings(terms) and len(terms) <= 32 and all(len(term) <= 256 for term in terms),
          "Expected short public dataset search terms")
    check(isinstance(ids, list) and len(ids) <= MAX_CANDIDATES and
          all(type(key) is int and 0 < key < 1_000_000 for key in ids), "Expected numeric UCI IDs")
    cache = Path(os.path.abspath(cache)) / "uci"
    check(cache.resolve() == cache, "Invalid public metadata cache path")
    cache.mkdir(parents=True, exist_ok=True)
    keys = list(ids)
    if terms:
        try:
            index = json.loads(_fetch(cache, "index.json", "/api/datasets/list"))["data"]
            check(isinstance(index, list), "Invalid public dataset index")
            keys.extend(_rank(terms, index))
        except (HTTPException, OSError, ValueError, KeyError, Stop):
            if not keys:
                raise
    found, seen = [], set()
    for key in list(dict.fromkeys(keys))[:MAX_CANDIDATES]:
        try:
            record = _record(cache, key)
        except (HTTPException, OSError, ValueError, KeyError, TypeError, Stop):
            continue
        # UCI can list multiple releases of the same archive (e.g. Air Quality).
        signature = (record["name"].casefold(), record["instances"], record["features"])
        if key in ids or signature not in seen:
            found.append(record)
            seen.add(signature)
    return found
