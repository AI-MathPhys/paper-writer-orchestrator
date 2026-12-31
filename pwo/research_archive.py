"""Private, versioned scientific records, kept outside publication snapshots."""
from pathlib import Path
import hashlib
import json
import os
import re
import sys
import tempfile
import threading

from .common import Stop, check, digest, read

LIMIT = 8 * 1024 * 1024
_guard = threading.Lock()
SCIENCE = set("""
graph.json selected-graph.json branches.json synthesis.json challenge.json agenda.json
incoming-agenda.json core-review.json opportunity.json follow-ups.json editor-test.json
referees.json source-reviews.json research.json selection.json evidence-audit.json
final-audit.json protocol.json plan.json proposal.json observations.json failure.json retrospective.json companions.json
diagnostics.json results.json summary.json metrics.json scope.json exploration.json
benchmark-protocol.json proof-ledger.json coverage.json scientific-inventory.json storyline.json records.json
""".split())
STUDIES = set("""
rounds.json questions.json inventory.json spinoffs.json executed.json allocation.json
review.json application.json design.json result.json rows.json freeze.json
experiment.py experiment.js confirmation.json review-tests.json replay.json
status.json evidence.json theory.json tests.json comparison.json disputes.json completed.json
decision.json
""".split())
SECRET = re.compile(rb'(?i)-----BEGIN [A-Z ]*PRIVATE KEY|(?:authorization|api[_-]?key|access[_-]?token|'
                    rb'password|client_secret)["\x27]?\s*[:=]\s*["\x27]?\S{5}|https?://[^/\s]+:[^/\s]+@')


SKIP_DIRS = {"calls", "inputs", "documents", "downloads", "datasets", "node_modules",
             "raw", "sources", "venv", "__pycache__", "work"}


def included(name):
    return name not in SKIP_DIRS and not name.startswith(".")


def paths(folder):
    """Do not descend into user documents, external code, caches or raw provider logs."""
    if not folder.is_dir() or folder.resolve() != folder:
        return
    for base, dirs, files in os.walk(folder):
        here = Path(base)
        dirs[:] = sorted(d for d in dirs if included(d) and (here/d).resolve() == here/d)
        for name in sorted(files):
            path = here/name
            if path.is_file() and path.resolve() == path:
                yield path


def candidates(root):
    for cycle in sorted((root/"cycles").glob("*")):
        snap = cycle/"snapshot"
        if not cycle.name.isdecimal() or cycle.resolve() != cycle or not (cycle/"gates.json").is_file():
            continue
        gates = cycle/"gates.json"
        check(gates.resolve() == gates and snap.resolve() == snap, "Linked checkpoint")
        hashes = read(gates)["sha256"]
        expected = {rel for rel in hashes if all(map(included, Path(rel).parts[:-1]))
                    and (Path(rel).name in SCIENCE | {"decision.json"} or Path(rel).suffix == ".lean")}
        for path in paths(snap):
            if path.name in SCIENCE | {"decision.json"} or path.suffix == ".lean":
                rel = path.relative_to(snap).as_posix()
                check(digest(path) == hashes.get(rel), "Changed scientific record " + rel)
                expected.discard(rel)
                yield path
        if expected:
            raise Stop(f"Missing or inaccessible scientific record in cycle {cycle.name} " + min(expected))
        for name in ("decision.json", "plan.md"):
            path = cycle/name
            if path.is_file() and path.resolve() == path:
                yield path
    for area in ("exploration", "research", "consolidation", "work/consolidation", "work/retrospective"):
        for path in paths(root/area):
            if area == "work/retrospective":
                if path.name in ("retrospective.json", "retrospective.md"):
                    yield path
                continue
            if area == "work/consolidation":
                if path.name in {"graph.json", "selection.json", "response.json", "referees.json", "coverage.json",
                                 "scientific-inventory.json"}:
                    yield path
                continue
            if (path.name in SCIENCE | STUDIES or path.suffix == ".lean"
                    or ("theory" in path.parts and path.name in {"author.json", "astra.json", "opus.json",
                                                                  "fable.json", "neon.json"})
                    or (path.parent.name == "jobs" and path.suffix == ".json")
                    or (path.parent.name.startswith(("experiment", "attempt-")) and path.name == "request.json")
                    or (area == "consolidation" and "proposed" in path.parts
                        and path.suffix in {".py", ".js", ".R", ".jl"})):
                yield path


def safe(base, name):
    path = base/name
    check(path.resolve() == path and path.is_relative_to(base) and ".." not in path.parts,
          "Unsafe research archive path")
    return path


def save(base, name, data):
    path = safe(base, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(path)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def portable(rel, sha):
    """Bound path lengths for long Windows study IDs while retaining the full source in the manifest."""
    if len(rel) <= 78:
        return "records/" + rel
    name = hashlib.sha256(rel.encode()).hexdigest()[:16]
    return f"records/{name}-{sha[:12]}-{Path(rel).name[-28:]}"


def synthesis_records(path, body):
    """Use the existing ML exporter, including its full arguments and negative evidence."""
    from . import synthesis
    data = json.loads(body)
    check(all(re.fullmatch(r"F\d+", k) for k in data["items"]), "Unexpected synthesis key")
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp).resolve()
        synthesis.export(data, directory)
        for file in sorted(directory.rglob("*")):
            if file.is_file():
                yield ("synthesis/" + path.parent.name + "/" + file.relative_to(directory).as_posix(),
                       file.read_bytes())


def argument_page(graph):
    lines = ["# Historical arguments", "",
             "These are proposals from this round. Read the challenge and later corrections before reuse.", ""]
    for name, claim in graph.items():
        lines.extend(["## " + name, "", claim.get("kind", "Claim"), "",
                      claim.get("statement", ""), ""])
        if claim.get("proof"):
            lines.extend(["**Proposed proof**", "", claim["proof"], ""])
        if claim.get("depends"):
            lines.extend(["Uses " + ", ".join(claim["depends"]), ""])
    return ("\n".join(line.rstrip() for line in lines).strip()+"\n").encode()


def inventory(base):
    file = safe(base, "inventory.json")
    if file.exists():
        index = read(file)
        check(index.get("format") == "pwo-research-archive-1", "Unknown research archive inventory")
        return index
    return dict(format="pwo-research-archive-1", files={}, latest={})


def verify(base):
    base = base.resolve()
    check((base/"inventory.json").is_file(), "Missing research archive inventory")
    data = inventory(base)
    for key, row in data["files"].items():
        if row.get("excluded"):
            continue
        path = safe(base, key)
        check(path.is_file() and digest(path) == row["sha256"], "Changed or missing archive record " + key)
    for src, key in data["latest"].items():
        check(data["files"].get(key, {}).get("source") == src, "Missing history for " + src)
    return data


def sync(root):
    root = root.resolve()
    check((root/"project.json").is_file() or (root/"import.json").is_file(), "Expected a paper workspace")
    base = safe(root, "research-archive")
    with _guard:
        return _sync(root, base)


def _sync(root, base):
    data = inventory(base)
    for path in candidates(root):
        rel = path.relative_to(root).as_posix()
        size = path.stat().st_size
        body = path.read_bytes() if size <= LIMIT else None
        sha = hashlib.sha256(body).hexdigest() if body is not None else digest(path)
        key = portable(rel, sha)
        if key in data["files"] and data["files"][key]["sha256"] != sha:
            key = "versions/" + sha[:16] + "/" + key.removeprefix("records/")
        row = dict(source=rel, sha256=sha, bytes=size)
        if body is None:
            row["excluded"] = "Large file. Retain in the private study archive."
        elif SECRET.search(body):
            row["excluded"] = "Potential credential. Review locally."
        else:
            target = safe(base, key)
            if target.exists():
                check(digest(target) == sha, "Refusing to overwrite " + key)
            else:
                save(base, key, body)
        check(data["files"].get(key, row) == row, "Conflicting version " + key)
        data["files"][key] = row
        data["latest"][rel] = key
        if "excluded" not in row and rel.startswith("research/synthesis/") and path.name == "inventory.json":
            for target, content in synthesis_records(path, body):
                save(base, target, content)
                data["files"][target] = dict(source=rel, sha256=hashlib.sha256(content).hexdigest(),
                                             bytes=len(content))
    lines = ["# Research archive", "",
             "Private research history. A proposal, a proof attempt and a completed experiment have different "
             "evidentiary status. Check the corresponding review and failure records before reuse.", "",
             "The [inventory](inventory.json) records source paths, checksums and earlier versions. "
             "The links below point to the latest saved copy for each source. Missing or filtered payloads "
             "are listed explicitly. Keep hand-written notes outside the generated files.", ""]
    for key in sorted(data["files"]):
        if key.startswith("synthesis/") and key.endswith("/inventory.md"):
            lines.append(f"- [Strategic ML synthesis {key.split('/')[1]}]({key})")
    leads = []
    previous = None
    for src, key in sorted(data["latest"].items()):
        group = "/".join(src.split("/")[:2])
        if group != previous:
            lines.extend(["", "## " + group, ""])
            previous = group
        skip = data["files"][key].get("excluded")
        lines.append(f"- {src} — {skip}" if skip else f"- [{src}](<{key}>)")
        if not skip and Path(src).name in ("companions.json","rounds.json"):
            from .companions import index_entries
            leads.extend(index_entries(src,key,read(safe(base,key))))
    if leads:
        lines.extend(["","## Potential companion papers","",
                      "Historical decisions in source order. Reconsider shared principles before separating work.",
                      "A test or parked lead is provisional. Follow each link for its evidence and limitations.",
                      "",*leads])
    results = {}
    latest_cycle = 0
    for src, key in sorted(data["latest"].items()):
        if src.startswith("cycles/") and src.endswith("/graph.json") and "excluded" not in data["files"][key]:
            graph = read(safe(base, key))
            if isinstance(graph, dict):
                latest_cycle = max(latest_cycle, int(src.split("/")[1]))
                page = "arguments/" + src.removeprefix("cycles/").replace("/snapshot/", "/") + ".md"
                content = argument_page(graph)
                save(base, page, content)
                data["files"][page] = dict(source=src, sha256=hashlib.sha256(content).hexdigest(), bytes=len(content))
                for name in graph:
                    results.setdefault(name, []).append((src.split("/")[1], page+"#"+name))
    if results:
        lines[2:2] = ["[Mathematical results across cycles](CLAIMS.md)", ""]
        index = ["# Mathematical results across cycles", "",
                 "Each link leads to the full graph for that cycle. Names can change meaning across rounds. "
                 "Compare statements, dependencies and objections before moving a proof into a paper.", ""]
        for present, heading in [(False, "Earlier labels absent from"), (True, "Labels recorded in")]:
            group = [(name, rows) for name, rows in sorted(results.items())
                     if any(int(code) == latest_cycle for code, _ in rows) == present]
            index.extend([f"## {heading} cycle {latest_cycle} ({len(group)})", ""])
            for name, rows in group:
                links = " · ".join(f"[{code}](<{key}>)" for code, key in rows)
                index.append(f"- `{name}` — {links}")
            index.append("")
        save(base, "CLAIMS.md", "\n".join(index).encode())
    if not (base/".gitattributes").exists():
        save(base, ".gitattributes", b"* -text\n")
    save(base, "inventory.json", encode(data))
    save(base, "INDEX.md", ("\n".join(lines) + "\n").encode())
    if not (base/"README.md").exists():
        save(base, "README.md", b"# Research archive\n\n[Scientific records and history](INDEX.md)\n\n"
             b"Private working material. Retain failed as well as successful tests. "
             b"Record what entered the manuscript, what was set aside and why.\n")
    return data


def checkpoint(root):
    """A notes export failure must not invalidate completed scientific work."""
    try:
        sync(root)
    except (Stop, OSError, ValueError, KeyError) as exc:
        print(f"Research archive incomplete. Retry with pwo research-archive after resolving {exc}", file=sys.stderr)
