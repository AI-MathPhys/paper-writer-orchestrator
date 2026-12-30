"""Durable proof refinement. Compilation and correspondence are separate gates."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from threading import Semaphore

from . import agents, exploration, formal, research
from .common import Stop, check, digest, nonempty, read, strings, write

CHECKER = Path(__file__).with_name("ProofCheck.lean")
COMPILERS = Semaphore(2)
STALL = 6
ROLES = {"review": ("lean-coverage", "astra-math"), "repair": ("lean-repair", "fable")}


def _compiler(pin):
    check(re.fullmatch(r"leanprover/lean4:v[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?", pin),
          "Require a pinned Lean release")
    base = Path(os.environ.get("ELAN_HOME", Path.home()/".elan"))/"toolchains"
    binary = base/pin.replace("/", "--").replace(":", "---")/"bin"/("lean.exe" if os.name == "nt" else "lean")
    check(binary.is_file(), "Install the pinned toolchain first: "+pin)
    return binary.resolve()


def _parse(output, names):
    found, theorems = {}, []
    check("PWO complete" in output.splitlines(), "Incomplete Lean kernel report")
    for name, kind, deps in re.findall(r"^PWO (\S+) (theorem|definition) \[([^\]]*)\]$", output, re.M):
        axioms = {x.strip() for x in deps.split(",") if x.strip()}
        check(name not in found and axioms <= formal.ALLOWED, "Duplicate declaration or untrusted axioms: "+name)
        found[name] = sorted(axioms)
        if kind == "theorem":
            theorems.append(name)
    check(set(found) == set(names) and theorems, "Need new named theorems and complete axiom reports")
    return dict(passed=True, theorems=theorems, axioms=found)


def compile_proof(draft, pin):
    """Only the trusted checker is a Lean input. The proposal is parsed as data."""
    if not draft["source"]:
        return dict(passed=False, diagnostics="No proof text yet. Start a standalone Std module.")
    formal.validate_proposal(draft)
    binary = _compiler(pin)
    source = draft["source"].strip()
    names = draft["declarations"]
    if source.splitlines()[0].strip() != "import Std":
        return dict(passed=False, diagnostics="Begin with import Std on its own line.")
    with COMPILERS, tempfile.TemporaryDirectory(prefix="pwo-check-") as folder:
        path = Path(folder)
        write(path/"proposal.txt", "\n"+source.partition("\n")[2])
        write(path/"names.txt", "\n".join(names)+"\n")
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        env.update(TEMP=folder, TMP=folder, TMPDIR=folder, PATH=str(binary.parent))
        try:
            proc = subprocess.run([str(binary), "-j1", "-M3200", str(CHECKER.resolve())],
                                  cwd=path, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                  encoding="utf-8", errors="replace", timeout=420)
        except subprocess.TimeoutExpired:
            return dict(passed=False, diagnostics="Lean timeout. Split expensive proofs into smaller lemmas.")
        output = (proc.stdout+proc.stderr).replace(str(CHECKER.resolve()), "Checker.lean")
        if proc.returncode:
            lines = [line for line in output.splitlines() if not line.startswith("PWO ")]
            return dict(passed=False, diagnostics="\n".join(lines)[:6000] or "Lean failed")
        try:
            return _parse(output, names)
        except Stop as exc:
            return dict(passed=False, diagnostics=str(exc))


def revise(draft, reply):
    check(isinstance(reply, dict) and isinstance(reply.get("edits"), list)
          and strings(reply.get("add")) and strings(reply.get("remove"))
          and all(nonempty(reply.get(k)) for k in ("remaining", "correspondence")),
          "Incomplete edit response")
    if reply.get("kind") == "blocked":
        check(not reply["edits"], "Blocked response must have no edits")
        return dict(draft, remaining=reply["remaining"])
    source = draft["source"]
    for edit in reply["edits"]:
        old, new = edit["old"], edit["new"]
        check(isinstance(old, str) and isinstance(new, str) and source.count(old) == 1,
              "Each replacement needs one unique exact anchor")
        source = source.replace(old, new, 1)
    names = [n for n in draft["declarations"] if n not in reply["remove"]]
    names = list(dict.fromkeys(names+reply["add"]))
    check(0 < len(source.encode()) <= 140000, "Keep the module within 140 kB")
    updated = dict(kind=reply["kind"], declarations=names, source=source,
                   remaining=reply["remaining"], correspondence=reply["correspondence"])
    formal.validate_proposal(updated)
    return updated


def _audit(row, kernel):
    check(isinstance(row, dict) and row.get("verdict") in ("EXACT", "PARTIAL", "CONFLICT")
          and type(row.get("advanced")) is bool and strings(row.get("theorems"))
          and set(row["theorems"]) <= set(kernel["theorems"])
          and all(nonempty(row.get(k)) for k in ("coverage", "remaining", "next_step")),
          "Need a correspondence verdict with kernel-checked theorem names")
    if row["verdict"] == "EXACT":
        check(row["theorems"] and all(row[k].strip().lower() == "none" for k in ("remaining", "next_step")),
              "Full coverage requires witnesses and no unresolved obligations")


def _agent(folder, key, packet, validate):
    role, model = ROLES[key]
    def produce():
        agents.auth(model)
        print(f"[lean] {packet['target']} {key} {folder.name} · {model}", flush=True)
        message = packet.copy()
        for attempt in range(3):
            try:
                row = agents.ask(role, folder, message, model)
                validate(row)
                return row
            except (Stop, KeyError, ValueError, TypeError) as exc:
                if attempt == 2 or "timeout" in str(exc).lower() or "stopped" in str(exc):
                    raise
                message["correction"] = "Return corrected JSON. "+str(exc)[:300]
    return research._cached(folder/(key+".json"), packet, produce, validate)


def directory(folder, seed, pin):
    settings = ["proof-loop-v1", seed, pin, digest(CHECKER)]
    for role, model in ROLES.values():
        settings.extend([agents.MODELS[model], digest(agents.SKILLS/f"paper-{role}/SKILL.md")])
    return folder/("proof-"+exploration._hash(settings)[:16])


def _save(path, row):
    write(path, dict(output=row, sha256=exploration._hash(row)))


def _load(path):
    row = read(path)
    check(row["sha256"] == exploration._hash(row["output"]), "Changed proof record: "+path.name)
    return row["output"]


def progress(folder, seed, pin):
    base = directory(folder, seed, pin)
    if not (base/"progress.json").exists():
        return None
    row = _load(base/"progress.json")
    if row["status"] == "VERIFIED":
        last = base/str(row["round"])
        draft = _load(last/"draft.json")
        kernel = _load(last/"kernel.json")
        review = _load(last/"review.json")
        check(kernel["passed"] and review["verdict"] == "EXACT"
              and row["proof"] == exploration._hash([draft, kernel, review])
              and (base/"checked.lean").read_bytes() == draft["source"].encode(), "Changed verified proof")
        _audit(review, kernel)
    return row


def drive(folder, name, record, seed, pin, paused, *, retry=False):
    """Replay saved steps and continue until exact coverage or a named blocker."""
    base = directory(folder, seed, pin)
    check(base.resolve() == base, "Linked proof directory")
    base.mkdir(parents=True, exist_ok=True)
    with research.exclusive(base):
        previous = progress(folder, seed, pin)
        if previous and (previous["status"] in ("VERIFIED", "CONFLICT") or
                         (previous["status"] == "STALLED" and not retry)):
            return previous
        if previous and previous["status"] == "STALLED" and retry:
            write(base/str(previous["round"])/"retry.json", dict(at=time.time()))
        state = dict(round=0, checked_round=None, kernel="UNCHECKED", remaining=seed["remaining"])
        def mark(status, **kw):
            state.update(status=status, updated=time.time(), **kw)
            _save(base/"progress.json", state)
            return state.copy()
        try:
            return _refine(base, name, record, seed, pin, paused, mark)
        except Exception as exc:
            mark("INTERRUPTED", reason=str(exc)[:350])
            print(f"[lean] {name} interrupted · {str(exc)[:180]}", flush=True)
            raise


def _refine(base, name, record, draft, pin, paused, mark):
    attempt, stale, previous, best = 0, 0, None, None
    seen = set()
    target = dict(target=name, question=record["test"], result=record["proposal"], toolchain=pin)
    while True:
        path = base/str(attempt)
        check(path.resolve() == path, "Linked proof round")
        if paused():
            return mark("PAUSED")
        file = path/"draft.json"
        if file.exists():
            check(_load(file) == draft, "Proof revision changed")
        else:
            _save(file, draft)
        if not (path/"kernel.json").exists():
            mark("CHECKING", round=attempt, stalled_rounds=stale)
        kernel = research._cached(path/"kernel.json", [draft, pin], lambda: compile_proof(draft, pin),
                                  lambda k: check(type(k["passed"]) is bool, "Invalid kernel result"))
        fingerprint = exploration._hash(draft["source"])
        if attempt:
            stale += 1
        if kernel["passed"]:
            if not (path/"review.json").exists():
                mark("REVIEWING", round=attempt, kernel="PASSED", checked_round=attempt,
                     remaining=draft["remaining"])
            review = _agent(path, "review", dict(target, current=draft, checked=kernel["theorems"],
                                                 previous=previous), lambda r: _audit(r, kernel))
            if (review["verdict"] == "EXACT" and draft["kind"] == "proof"
                    and draft["remaining"].strip().lower() == "none"):
                write(base/"checked.lean", draft["source"])
                return mark("VERIFIED", round=attempt, checked_round=attempt, kernel="PASSED",
                            proof=exploration._hash([draft, kernel, review]), coverage=review["coverage"],
                            theorems=review["theorems"], remaining="none")
            if review["verdict"] == "CONFLICT" or (draft["kind"] == "counterexample" and review["verdict"] == "EXACT"):
                return mark("CONFLICT", round=attempt, remaining=review["remaining"], coverage=review["coverage"])
            if fingerprint not in seen and (previous is None or review["advanced"]):
                stale = 0
                best = attempt
                write(base/"partial.lean", draft["source"])
            previous = review
        seen.add(fingerprint)
        if (path/"retry.json").exists():
            stale = 0
        details = dict(round=attempt, checked_round=best, stalled_rounds=stale,
                       kernel="PASSED" if kernel["passed"] else "FAILED",
                       remaining=previous["remaining"] if previous else draft["remaining"])
        if stale >= STALL:
            return mark("STALLED", **details, reason="Six consecutive rounds without checked progress")
        if paused():
            return mark("PAUSED", **details)
        if not (path/"repair.json").exists():
            mark("REPAIRING", **details)
        packet = dict(target, current=draft, diagnostics=kernel.get("diagnostics"), review=previous,
                      consecutive_failures=stale, rethink=stale >= 3)
        reply = _agent(path, "repair", packet, lambda r: revise(draft, r))
        draft = revise(draft, reply)
        attempt += 1
