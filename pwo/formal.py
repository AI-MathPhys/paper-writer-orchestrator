"""Per-paper Lean inventory, proposed patches and independently checked coverage."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import agents
from .common import check, clean_env, digest, git, nonempty, read, strings, write

NAMED = "theorem|lemma|proposition|corollary|claim|conjecture|remark|definition|fact|thm|lem|prop|cor"
DISPLAY = r"equation|align|gather|multline|displaymath|eqnarray"
BLOCK = re.compile(r"\\begin\{((?:" + NAMED + "|" + DISPLAY +
                   r")\*?)\}(.*?)\\end\{\1\}|\\\[(.*?)\\\]|\$\$(.*?)\$\$", re.S)
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*")
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def inventory(tex):
    """Inventory flattened articles. Index unlabelled displays even in the appendix."""
    text = re.sub(r"(?<!\\)%[^\n]*", "", tex.read_text(encoding="utf-8-sig"))
    check(r"\begin{document}" in text and r"\end{document}" in text, "Expected a full article")
    body = text.split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
    check(not re.search(r"\\(?:input|include|subfile)\s*\{", body), "Flatten the article first")
    items = {}
    for match in BLOCK.finditer(body):
        kind = (match[1] or "display").rstrip("*")
        statement = match[0].strip()
        label = re.search(r"\\label\{([^}]+)\}", statement)
        key = label[1] if label else f"{kind}-{len(items)+1}"
        check(key not in items, f"Duplicate mathematical label {key}")
        surrounding = body[max(0, match.start()-650):match.start()] + "\n[RESULT]\n" + body[
            match.end():match.end()+400]
        items[key] = dict(kind=kind, statement=statement, sha256=fingerprint(statement),
                          surrounding=surrounding,
                          named=bool(re.fullmatch(NAMED, kind)))
    return items


def project(base, config):
    repo = (base / config["repository"]).resolve()
    check(Path(git(repo, "rev-parse", "--show-toplevel")).resolve() == repo,
          "Point repository at the dedicated paper Git root")
    root = (repo / config.get("lean_root", "lean")).resolve()
    check(root.is_relative_to(repo) and (root / "lean-toolchain").is_file()
          and any((root / name).is_file() for name in ("lakefile.toml", "lakefile.lean")),
          "Expected a pinned Lake project inside the paper repository")
    check(not (root / "pwo").is_symlink() and (root / "pwo").resolve().parent == root,
          "Unsafe ledger path")
    return root


def sources(root):
    files = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".lake", ".git"}]
        for name in names:
            if name.endswith(".lean"):
                p = Path(folder) / name
                files[p.relative_to(root).as_posix()] = digest(p)
    for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json"):
        if (root / name).exists():
            files[name] = digest(root / name)
    return fingerprint(files)


def probe(cfg):
    modules = cfg["imports"]
    check(strings(modules) and modules and all(NAME.fullmatch(n) for n in modules),
          "Invalid Lean imports")
    names = []
    for binding in cfg.get("bindings", {}).values():
        declared = binding.get("declarations", [])
        check(strings(declared) and all(NAME.fullmatch(n) for n in declared),
              "Invalid Lean declaration name")
        names.extend(declared)
    names = sorted(set(names))
    lines = ["import " + m for m in modules]
    for n in names:
        lines.extend(["#check " + n, "#print axioms " + n])
    return names, "\n".join(lines) + "\n"


def parse_axioms(names, output):
    found = {}
    for name in names:
        match = re.search("'" + re.escape(name) +
                          r"'\s+(?:depends on axioms:\s*\[([^\]]*)\]|does not depend on any axioms)",
                          output)
        check(match, f"Missing axiom report for {name}")
        axioms = {x.strip() for x in (match[1] or "").split(",") if x.strip()}
        check(axioms <= ALLOWED, f"Untrusted axioms for {name}: {axioms - ALLOWED}")
        found[name] = sorted(axioms)
    return found


def verify(root, cfg):
    """Only run for a trusted local checkout, never on generated suggestions."""
    names, commands = probe(cfg)
    check(names, "No declarations to check")

    def execute(args):
        proc = subprocess.run(args, cwd=root, env=clean_env(), stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=1800)
        check(proc.returncode == 0, (proc.stdout + proc.stderr)[-2500:] or "Lake failed")
        return proc.stdout

    execute(["lake", "build", *cfg["imports"]])
    with tempfile.TemporaryDirectory(prefix="pwo-lean-") as folder:
        file = Path(folder) / "Check.lean"
        write(file, commands)
        output = execute(["lake", "env", "lean", str(file)])
    return parse_axioms(names, output)


def coverage(items, cfg, tree, checked):
    rows = {}
    for key, item in items.items():
        binding = cfg.get("bindings", {}).get(key, {})
        names = binding.get("declarations", [])
        scope = binding.get("scope")
        token = fingerprint([key, item["sha256"], item["surrounding"], cfg.get("imports"), names, tree,
                             scope, cfg.get("context", "")])
        status = "missing"
        if binding:
            check(scope in ("partial", "exact", "notation"), "Unknown Lean binding scope")
            reviewed = (binding.get("reviewed_sha256") == token
                        and nonempty(binding.get("reviewer")) and nonempty(binding.get("reason")))
            if binding.get("statement_sha256") != item["sha256"]:
                status = "stale"
            elif scope == "notation":
                check(not item["named"] and not names, "Named results require declarations")
                status = "notation" if reviewed else "needs-review"
            elif not names or not set(names) <= checked.keys():
                status = "unchecked"
            elif scope == "partial":
                status = "partial"
            else:
                status = "verified" if reviewed else "needs-review"
        rows[key] = dict(kind=item["kind"], statement_sha256=item["sha256"], status=status,
                         declarations=names, review_sha256=token, reason=binding.get("reason", ""))
    return dict(source_sha256=tree, axioms=checked, results=rows,
                retired=sorted(set(cfg.get("bindings", {})) - items.keys()),
                pending=[k for k, v in rows.items() if v["status"] not in ("verified", "notation")])


def validate_proposal(reply):
    """Check the format of inert suggestions, never proof validity."""
    check(isinstance(reply, dict), "Expected a Lean proposal")
    kind = reply.get("kind")
    check(kind in {"proof", "partial", "blocked", "counterexample", "notation"} and
          nonempty(reply.get("correspondence")) and nonempty(reply.get("remaining")) and
          strings(reply.get("declarations")) and isinstance(reply.get("source"), str),
          "Malformed Lean proposal")
    if kind in ("proof", "partial", "counterexample"):
        check(nonempty(reply["source"]) and reply["declarations"] and
              all(NAME.fullmatch(x) for x in reply["declarations"]) and
              not re.search(r"\b(sorry|admit|axiom|unsafe|native_decide)\b", reply["source"]),
              "Incomplete or unsafe Lean proposal")
    else:
        check(not reply["source"] and not reply["declarations"], "Unexpected Lean proposal")


def suggest(root, items, cfg, ledger, output, limit):
    from . import lean_index
    check(type(limit) is int and limit >= 0, "Expected a nonnegative proposal limit")
    keys = sorted(ledger["pending"], key=lambda k: not items[k]["named"])
    calls = 0
    for key in keys:
        row = ledger["results"][key]
        task = dict(target=key, result=items[key], binding=row,
                    imports=cfg["imports"], context=cfg.get("context", ""),
                    toolchain=(root / "lean-toolchain").read_text().strip(),
                    diagnostics=cfg.get("diagnostics", {}).get(key, ""))
        refs = lean_index.lookup(root.parent.resolve(), items[key]["statement"], task["toolchain"])
        if refs:
            task["resources"] = dict(prior_theorems=refs)
        path = output / (fingerprint(task) + ".json")
        if path.exists():
            continue
        if not calls:
            agents.auth("opus")
        elif limit and calls >= limit:
            break
        calls += 1
        reply = agents.ask("formalizer", root, task, "opus")
        validate_proposal(reply)
        write(path, dict(target=key, statement_sha256=row["statement_sha256"], proposal=reply))


def adopt(tex, config, proposal, module):
    """Explicit operator action. Stage a reviewed module without executing it."""
    check(config and module and NAME.fullmatch(module), "Specify a reviewed Lean module name")
    data = read(config)
    cfg = data.get("lean", data)
    root = project(config.resolve().parent, cfg)
    record = read(proposal)
    key, row = record["target"], record["proposal"]
    items = inventory(tex)
    check(key in items and record["statement_sha256"] == items[key]["sha256"],
          "Proposal no longer matches the manuscript")
    check(row["kind"] in ("proof", "partial", "counterexample") and nonempty(row["source"])
          and row["declarations"] and nonempty(row["correspondence"]), "Expected a proof proposal")
    target = root.joinpath(*module.split(".")).with_suffix(".lean")
    check(target.resolve().is_relative_to(root) and not target.exists() and not target.is_symlink()
          and module not in cfg["imports"], "Use a new module inside the Lean project")
    bindings = cfg.setdefault("bindings", {})
    old = bindings.get(key, {})
    check(old.get("scope") != "exact", "Review the existing exact binding before replacing it")
    names = list(dict.fromkeys(old.get("declarations", []) + row["declarations"]))
    bindings[key] = dict(scope="partial", declarations=names, statement_sha256=items[key]["sha256"],
                         reason=row["correspondence"])
    cfg["imports"].append(module)
    probe(cfg)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(row["source"])
    write(config, data)
    return target


def run(tex, output, cfg=None, base=None, *, live=False, build=False, sync=False, limit=0):
    items = inventory(tex)
    cfg = cfg or {}
    check(cfg or not (build or live or sync), "Configure the dedicated Lean repository first")
    root = project(base, cfg) if cfg else None
    checked = {}
    if cfg:
        probe(cfg)
    if build and probe(cfg)[0]:
        checked = verify(root, cfg)
    tree = sources(root) if root else None
    ledger = coverage(items, cfg, tree, checked)
    ledger["article_sha256"] = digest(tex)
    write(output / "inventory.json", items)
    write(output / "coverage.json", ledger)
    if live:
        suggest(root, items, cfg, ledger, output / "proposals", limit)
    if sync:
        # Keep manuscript text and untrusted proposed modules out of the proof library.
        check(not (root / "pwo/coverage.json.tmp").exists(), "Ledger write in progress")
        write(root / "pwo/coverage.json", ledger)
    return ledger


def guard(decision, ledger):
    if ledger["pending"]:
        message = f"Lean coverage pending for {len(ledger['pending'])} mathematical items"
        decision["guards"].append(message)
        if decision["verdict"] == "ACCEPT_FOR_SUBMISSION":
            decision["verdict"] = "REVISE_MANUSCRIPT"
        if "supervision" in decision:
            from . import supervision
            record = decision["supervision"]
            record.update(action=decision["verdict"])
            if record["validity"] != "EXAMPLE":
                record["validity"] = "OPEN_ISSUES"
            if (record.get("next_round") or {}).get("kind") != "CORE_REPAIR":
                record["next_round"] = supervision.investment(
                    message, "Verify the required mathematical claims.",
                    "Resolve every pending formalization and rerun the coverage check.", blocker=True)
            if decision["verdict"] == "REVISE_MANUSCRIPT":
                record["readiness"] = "REVISIONS_REQUIRED"
        if not decision["tasks"]:
            decision["tasks"].append(message)
