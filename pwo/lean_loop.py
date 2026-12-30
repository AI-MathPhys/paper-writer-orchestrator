"""Durable proof refinement. Compilation and correspondence are separate gates."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from threading import Semaphore

from . import agents, exploration, formal, research, mathlib_support, lean_parts
from .common import Stop, check, digest, nonempty, read, strings, write

CHECKER = Path(__file__).with_name("ProofCheck.lean")
COMPILERS = Semaphore(2)
PROOF_CALLS = Semaphore(5)
STALL = 6
FIRST_PART = 100_000
NEXT_PART = 40_000
ROLES = {"review": ("lean-coverage", "astra-math"), "repair": ("lean-repair", "opus")}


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


def compile_proof(draft, pin, *, library=None, interface=False):
    """Only the trusted checker is a Lean input. The proposal is parsed as data."""
    if not draft["source"]:
        return dict(passed=False, diagnostics="No proof text yet. Start a standalone Std module.")
    formal.validate_proposal(draft)
    binary = _compiler(pin)
    source = draft["source"].strip()
    names = draft["declarations"]
    header = mathlib_support.HEADER if library else "import Std\n"
    if not source.startswith(header):
        return dict(passed=False, diagnostics="Preserve the required import header exactly:\n"+header)
    with COMPILERS, tempfile.TemporaryDirectory(prefix="pwo-check-") as folder:
        path = Path(folder)
        write(path/"proposal.txt", "\n"*header.count("\n")+source[len(header):])
        write(path/"names.txt", "\n".join(names)+"\n")
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        env.update(TEMP=folder, TMP=folder, TMPDIR=folder, PATH=str(binary.parent))
        checker = CHECKER.resolve()
        if library:
            check(pin == mathlib_support.PIN, "Mathlib pin mismatch")
            env["LEAN_PATH"] = mathlib_support.environment(library)
            checker = path/"MathCheck.lean"
            write(checker, mathlib_support.checker(CHECKER.read_text(encoding="utf-8")))
        if interface:
            trusted = lean_parts.instrument(checker.read_text(encoding="utf-8"))
            checker = path/"OutlineCheck.lean"
            write(checker, trusted)
        try:
            proc = subprocess.run([str(binary), "-j1", "-M5200" if library else "-M3200", str(checker)],
                                  cwd=path, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                  encoding="utf-8", errors="replace", timeout=420)
        except subprocess.TimeoutExpired:
            return dict(passed=False, diagnostics="Lean timeout. Split expensive proofs into smaller lemmas.")
        output = (proc.stdout+proc.stderr).replace(str(checker), "Checker.lean")
        if proc.returncode:
            lines = [line for line in output.splitlines() if not line.startswith("PWO ")]
            return dict(passed=False, diagnostics="\n".join(lines)[:6000] or "Lean failed")
        try:
            result = _parse(output, names)
            if interface:
                result["interface"] = lean_parts.interface(source, header, output)
            return result
        except Stop as exc:
            return dict(passed=False, diagnostics=str(exc))


def revise(draft, reply, *, frozen=None):
    check(isinstance(reply, dict) and isinstance(reply.get("edits"), list)
          and strings(reply.get("add")) and strings(reply.get("remove"))
          and all(nonempty(reply.get(k)) for k in ("remaining", "correspondence")),
          "Incomplete edit response")
    if reply.get("kind") == "blocked":
        check(not reply["edits"], "Blocked response must have no edits")
        return dict(draft, remaining=reply["remaining"])
    prefix = frozen["source"] if frozen else ""
    check(draft["source"].startswith(prefix), "Changed checked prefix")
    source = draft["source"][len(prefix):]
    for edit in reply["edits"]:
        old, new = edit["old"], edit["new"]
        check(isinstance(old, str) and isinstance(new, str) and source.count(old) == 1,
              "Each replacement needs one unique exact anchor")
        source = source.replace(old, new, 1)
    names = [n for n in draft["declarations"] if n not in reply["remove"]]
    names = list(dict.fromkeys(names+reply["add"]))
    if frozen:
        check(set(frozen["declarations"]) <= set(names), "Cannot remove a checked declaration")
        check(not source or source.startswith("\n"), "Begin the extension on a new line")
    check(len(source.encode()) <= (90_000 if frozen else 170_000),
          "Reduce this extension. Resolve compiler errors before adding another lemma.")
    updated = dict(kind=reply["kind"], declarations=names, source=prefix+source,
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
        for attempt in range(4):
            try:
                with PROOF_CALLS:
                    row = agents.ask(role, folder, message, model)
                validate(row)
                return row
            except agents.ProofSizeError:
                raise
            except (Stop, KeyError, ValueError, TypeError, subprocess.TimeoutExpired) as exc:
                # invoke already tries a continuation. Allow one fresh, smaller
                # assignment after a double timeout, never an unbounded retry.
                timed = isinstance(exc, subprocess.TimeoutExpired)
                if attempt == 3 or (timed and attempt) or "timeout" in str(exc).lower() or "stopped" in str(exc):
                    raise
                reason = "Previous attempt exceeded the time limit." if timed else str(exc)[:300]
                message["correction"] = (reason+" Return only a valid JSON object. "
                    + ("Limit the patch to one small step. Prefer one new lemma and its proof."
                       if key == "repair" else "Keep the audit concise. Check every obligation."))
                print(f"[lean] {packet['target']} retrying {key} · {reason}", flush=True)
    path = folder/(key+".json")
    # Older proof rounds were keyed by the packet alone. Preserve their
    # original receipts, and identify the model used for each new repair.
    request = packet
    if key == "repair" and (not path.exists() or read(path)["input"] != exploration._hash(packet)):
        request = [agents.MODELS[model], packet]
    return research._cached(path, request, produce, validate)


def directory(folder, seed, pin):
    settings = ["proof-loop-v1", seed, pin, digest(CHECKER)]
    for role, model in ROLES.values():
        settings.extend([agents.MODELS[model], digest(agents.SKILLS/f"paper-{role}/SKILL.md")])
    current = folder/("proof-"+exploration._hash(settings)[:16])
    if not current.exists():
        previous = [agents.PREVIOUS_MODELS["fable"] if item == agents.MODELS["opus"] else item
                    for item in settings]
        old = folder/("proof-"+exploration._hash(previous)[:16])
        if (old/"progress.json").is_file():
            return old
    return current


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
            profile = seed.get("_support", {})
            draft = {k:v for k,v in seed.items() if k != "_support"}
            if profile:
                start = base/"start.json"
                if start.exists():
                    draft = _load(start)
                else:
                    # Carry the last checked version forward exactly once. A live
                    # Std worker can keep advancing without changing this history.
                    old = directory(folder, draft, pin)
                    if (old/"progress.json").exists():
                        number = _load(old/"progress.json").get("checked_round")
                        if type(number) is int and _load(old/str(number)/"kernel.json")["passed"]:
                            draft = _load(old/str(number)/"draft.json")
                        # Preserve useful extensions rejected solely by the Std grammar.
                        latest = _load(old/"progress.json")["round"]
                        last_check = old/str(latest)/"kernel.json"
                        if profile.get("library") and last_check.is_file() and "Unsupported proof syntax" in (
                                _load(last_check).get("diagnostics", "")):
                            draft = _load(old/str(latest)/"draft.json")
                    draft = mathlib_support.extend(draft, profile)
                    _save(start, draft)
            return _refine(base, name, record, draft, pin, paused, mark, profile)
        except Exception as exc:
            mark("INTERRUPTED", reason=str(exc)[:350])
            print(f"[lean] {name} interrupted · {str(exc)[:180]}", flush=True)
            raise


def _refine(base, name, record, draft, pin, paused, mark, profile):
    attempt, stale, previous, best = 0, 0, None, None
    frozen = None
    seen = set()
    target = dict(target=name, question=record["test"], result=record["proposal"], toolchain=pin)
    library = profile.get("library")
    if profile:
        target["resources"] = {k:v for k,v in profile.items() if k in ("prior_theorems","imports","names")}
    def build():
        if frozen or len(draft["source"].encode()) >= FIRST_PART:
            return compile_proof(draft, pin, library=library, interface=True)
        if library:
            return compile_proof(draft, pin, library=library)
        return compile_proof(draft, pin)

    def edit(reply):
        updated = revise(draft, reply, frozen=frozen)
        if library:
            prefix = mathlib_support.HEADER+"\n"+profile["foundation"]+"\n"
            check(updated["source"].startswith(prefix) and set(profile["names"]) <= set(updated["declarations"]),
                  "Keep the imports and shared foundation unchanged. Edit only the paper-specific declarations.")
        return updated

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
        kernel = research._cached(path/"kernel.json", [draft, pin], build,
                                  lambda k: check(type(k["passed"]) is bool, "Invalid kernel result"))
        fingerprint = exploration._hash(draft["source"])
        if attempt:
            stale += 1
        if kernel["passed"]:
            if not (path/"review.json").exists():
                mark("REVIEWING", round=attempt, kernel="PASSED", checked_round=attempt,
                     remaining=draft["remaining"])
            visible = dict(draft, source=kernel["interface"]) if "interface" in kernel else draft
            review = _agent(path, "review", dict(target, current=visible, checked=kernel["theorems"],
                                                 previous=previous), lambda r: _audit(r, kernel))
            if (review["verdict"] == "EXACT" and draft["kind"] == "proof"
                    and set(review["theorems"])-set(profile.get("names", []))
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
        # Transition legacy histories only at the first unsaved repair, never
        # reinterpret historical edits as edits to a shorter suffix.
        prefix = frozen["source"] if frozen else ""
        size = len(draft["source"][len(prefix):].encode())
        if kernel["passed"] and ((path/"part.lean").exists() or
                (not (path/"repair.json").exists() and size >= (NEXT_PART if frozen else FIRST_PART))):
            indexed = kernel
            if "interface" not in indexed:
                # Reindex an old kernel receipt in a separate immutable file.
                indexed = research._cached(path/"index.json", [draft,pin], build,
                    lambda row: check(row["passed"] and row["theorems"] == kernel["theorems"]
                                      and "interface" in row, "Cannot recheck frozen declarations"))
            frozen = lean_parts.persist(path, prefix, draft, indexed["interface"])
        packet = dict(target, current=draft, diagnostics=kernel.get("diagnostics"), review=previous,
                      consecutive_failures=stale, rethink=stale >= 3)
        if frozen:
            packet = lean_parts.repair_context(packet, frozen)
        reply = _agent(path, "repair", packet, edit)
        draft = edit(reply)
        attempt += 1
