"""Find overlap with public GTT work in progress, separately from citation discovery."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
from http.client import HTTPException
import json
import re
from threading import Lock
from time import monotonic

from . import archives, grand_tensor
from .common import Stop, check

TREE = "https://api.github.com/repos/AI-MathPhys/grand-tensor-theory/git/trees/main?recursive=1"
RAW = "https://raw.githubusercontent.com/AI-MathPhys/grand-tensor-theory/main/"
BAD = (Stop, OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError, RecursionError)
IGNORE = set("with from than through over under this that their into theory tensor grand "
             "using systems models between without research quantum".split())
_lock = Lock()
_until = 0
_snapshot = None


def words(text):
    return {w.rstrip("s") for w in re.findall("[a-z]{4,}", text.lower()) if w not in IGNORE}


@lru_cache(maxsize=32)
def blob(path, oid):
    check(re.fullmatch(r"[a-zA-Z0-9_./-]+", path) and ".." not in path and
          (path == "registry.json" or path.startswith("papers/")), "Unexpected public path")
    data = archives.fetch(RAW + path, 1_500_000)
    # The raw and tree endpoints may see different tips during an upload.
    header = f"blob {len(data)}\0".encode()
    check(hashlib.sha1(header + data, usedforsecurity=False).hexdigest() == oid, "Archive changed")
    return data.decode("utf-8-sig")


def catalogue():
    global _until, _snapshot
    with _lock:
        if monotonic() >= _until:
            try:
                tree = json.loads(archives.fetch(TREE, 4_000_000))
                check(tree.get("truncated") is False, "Incomplete tree")
                files = {b["path"]: b["sha"] for b in tree["tree"] if b.get("type") == "blob"
                         and b.get("mode") == "100644" and 0 < b.get("size", 0) <= 1_500_000}
                papers = json.loads(blob("registry.json", files["registry.json"]))["papers"]
                check(isinstance(papers, dict) and papers, "Empty registry")
                _snapshot = papers, files
                _until = monotonic() + 900
            except BAD:
                _until = monotonic() + 60
                _snapshot = None
        return _snapshot


def excerpt(text, terms, scope):
    if scope:
        part = re.search(r"(?ms)^## (?:Scope|Abstract|Proposed abstract)[ \t]*\r?\n(.*?)(?:^## |\Z)", text)
        return " ".join((part[1] if part else text).split())[:650]
    blocks = re.split(r"(?=\\begin\{(?:theorem|lemma|proposition|corollary|remark|definition)\})", text)
    blocks = blocks[1:] if len(blocks) > 1 else re.split(r"\n\s*\n", text)
    def score(s):
        return (bool(re.search(r"\b(withdrawn|retracted|erratum)\b", s[:1000], re.I)),
                len(terms & words(s[:1300])))
    return " ".join(max(blocks, key=score).split())[:1300]


def screen(paper, query, linked=()):
    snapshot = catalogue()
    if not snapshot:
        return dict(status="unavailable", matches=[])
    papers, files = snapshot
    sources = []
    try:
        here = papers.get(paper, {})
        terms = words(str(query) + " " + here.get("title", ""))
        for pid, row in papers.items():
            if not grand_tensor.ID.fullmatch(pid) or row.get("publication_status") in ("withdrawn","retracted"):
                continue
            folder = row["path"] + "/"
            if not re.fullmatch(r"papers/[A-Za-z0-9_-]+/" + pid[4:] + r"-[A-Za-z0-9_-]+/", folder):
                continue
            topic = words(row["title"])
            shared = terms & topic
            related = pid[4:7] == paper[4:7] or paper[4:7] in (row.get("secondary_series") or [])
            if pid != paper and pid not in linked and not shared and not related:
                continue
            cycles = sorted((p for p in files if p.startswith(folder+"research-archive/") and p.endswith(".tex")),
                            key=lambda p: (int((re.findall(r"cycle_(\d+)\.tex$", p) or ["0"])[0]), p))
            paths = (cycles[-1:] + [folder+"paper/main.tex", folder+"research-archive/README.md",
                                    folder+"README.md"])
            path = next((p for p in paths if p in files), None)
            if path:
                rank = (pid == paper, pid in linked, len(shared) / max(1, len(topic | terms)) + 0.06 * related,
                        path != folder+"README.md", pid)
                sources.append((rank, pid, path, path == folder+"README.md", folder+"paper/main.tex"))
    except BAD:
        return dict(status="unavailable", matches=[])

    def read(candidate):
        _, pid, path, scope, draft = candidate
        try:
            result = dict(paper=pid, path=path, blob=files[path], scope_only=scope,
                          excerpt=excerpt(blob(path, files[path]), terms, scope))
        except BAD:
            result = dict(paper=pid, path=path, blob=files[path], unavailable=True)
        if draft in files and draft != path:
            try:
                result["manuscript"] = dict(path=draft, blob=files[draft],
                    excerpt=excerpt(blob(draft, files[draft]), terms, False)[:750])
            except BAD:
                result["manuscript_unavailable"] = True
        return result

    selected = sorted(sources, reverse=True)[:4]
    with ThreadPoolExecutor(max_workers=4) as pool:
        matches = list(pool.map(read, selected))
    missed = any(m.get("unavailable") or m.get("manuscript_unavailable") for m in matches)
    return dict(status="partial" if missed or not matches else "ok",
                registry_size=len(papers), candidates=len(sources), matches=matches)
