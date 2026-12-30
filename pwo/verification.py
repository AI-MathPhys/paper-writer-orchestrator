"""Independent, resumable verification of provisional strategic mathematics.

The committed result files are the queue. No experimental or strategy lock is
required. Lean compilation and independent statement review are separate.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import json
import subprocess
from threading import Event, Thread
import time

from . import agents, exploration, formal, lean_index, lean_loop, mathlib_support, research, review_context
from .common import Stop, check, digest, nonempty, read, slug, write

BASE = "research/verification"
THEORY = "research/strategy/theory"
ROUTES = {"statement": ("math-statement", "astra"),
          "derive": ("math-reconstruction", agents.RECONSTRUCTOR),
          "compare": ("math-comparison", "astra-math"),
          "lean": ("formalizer", "opus")}
DEFAULT = "leanprover/lean4:v4.36.0"
STATE = {"independent": "reconstruction.json", "formalization": "formalization.json"}
LANES = tuple(STATE)


def _toolchain(root):
    config = root/review_context.LINK
    base = (root/read(config)["paper_root"]).resolve() if config.exists() else root
    pin = base/"lean/lean-toolchain"
    return pin.read_text(encoding="utf-8-sig").strip() if pin.is_file() else DEFAULT


def _folder(root, name, record):
    folder = root/BASE/slug(name)/exploration._hash([record["test"], record["proposal"]])[:20]
    check(folder.resolve() == folder.absolute(), "Use an ordinary verification directory")
    return folder


def _packet(root, name, record, step, problem=None, independent=None):
    if step == "statement":
        if name.startswith("sealed_revision_"):
            # The repair author supplies a standalone problem. Even the
            # extractor cannot see the proof, earlier answers, or objections.
            return dict(question=record["test"], instructions=(
                "Extract independent tasks using only the question. For an existence, sharpness or "
                "impossibility assertion, ask the solver to find a construction. Remove candidate "
                "extremizers, recipes, counterexamples, and solution hints. Keep the defining data "
                "of explicitly fixed instances. Include every subclaim and all endpoint conditions."))
        return dict(question=record["test"], proposal=record["proposal"]["argument"])
    if step == "derive":
        # Even the research question may contain hints about the proof.
        return dict(problem=problem)
    if step == "compare":
        return dict(question=record["test"], original=record["proposal"],
                    problem=problem, independent=independent)
    return dict(target=name, question=record["test"], result=record["proposal"],
                toolchain=_toolchain(root), imports=["Std"],
                context="Produce a standalone import Std module. Prefer exact arithmetic. "
                        "If the full theorem is intractable prove a substantive part and identify every gap.")


def _validate(step, row):
    if step == "statement":
        check(isinstance(row, dict) and set(row) == {"model", "assumptions", "claim"}
              and all(nonempty(value) for value in row.values()), "Expected a standalone problem")
        return
    if step == "lean":
        formal.validate_proposal(row)
        return
    statuses, fields = (("DERIVED REFUTED OPEN", "statement argument check remaining") if step == "derive"
                        else ("MATCH PARTIAL CONFLICT OPEN", "scope analysis remaining"))
    check(isinstance(row, dict) and row.get("status") in statuses.split()
          and all(nonempty(row.get(k)) for k in fields.split()), "Incomplete "+step+" report")


def _step(root, name, record, step, problem=None, independent=None, *, run=False):
    role, model = ROUTES[step]
    packet = _packet(root, name, record, step, problem, independent)
    folder = _folder(root, name, record)
    request = [role, model, agents.MODELS[model], digest(agents.SKILLS/f"paper-{role}/SKILL.md"), packet]
    # Separate revisions preserve old proofs and any independent negative answers.
    def receipt():
        path = folder/(step+"-"+exploration._hash(request)[:16]+".json")
        if not path.exists() and step in ("derive", "lean"):
            # Validate historical answers under their actual model and effort.
            alternatives = ("neon", "opus", "fable") if step == "derive" else ("fable",)
            for previous in alternatives:
                if previous == model:
                    continue
                models = agents.PREVIOUS_MODELS if previous == "fable" else agents.MODELS
                prior = [role, previous, models[previous], *request[3:]]
                stored = folder/(step+"-"+exploration._hash(prior)[:16]+".json")
                if stored.is_file():
                    return stored, prior
        return path, request
    path, key = receipt()
    support = {}
    if step == "lean":
        support = mathlib_support.context(root, packet["toolchain"])
        candidates = lean_index.candidates(root, record, packet["toolchain"])
        if candidates:
            support["prior_theorems"] = candidates
        if support and run:
            # Stable per-revision discovery evidence for human audit.
            refs = dict(indices=candidates, mathlib=support.get("library"), foundation=support.get("names", []))
            write(folder/("reuse-"+exploration._hash(refs)[:16]+".json"), refs)
        if not path.exists() and support:
            # Reuse immutable pre-upgrade seeds, otherwise search before the first call.
            packet["resources"] = {k:v for k,v in support.items() if k in ("prior_theorems", "foundation", "imports")}
            if support.get("library"):
                packet["imports"] = list(support["imports"])
                packet["context"] = ("Mathlib is preloaded. Supply only the new declarations in a module "
                                     "starting with import Std. The host will prepend the checked foundation.")
            path, key = receipt()

    def validate(row):
        _validate(step, row)
        if step == "compare" and row["status"] == "MATCH":
            check(independent["status"] != "OPEN", "An unresolved reconstruction cannot match")

    def produce():
        check(run and key is request, "Missing verification receipt")
        agents.auth(model)
        print(f"[verify] {name} {step} · {model}", flush=True)
        message = packet.copy()
        timed_out = False
        for attempt in range(3):
            try:
                reply = agents.ask(role, folder, message, model)
                validate(reply)
                return reply
            except agents.ProofSizeError:
                raise
            except (Stop, ValueError, TypeError, subprocess.TimeoutExpired) as exc:
                # A normal timeout already included the driver's same-thread
                # recovery. Allow only one fresh, compact restart on timeout.
                timeout = isinstance(exc, subprocess.TimeoutExpired) or "timeout" in str(exc).lower()
                if attempt == 2 or _paused(root) or (timeout and timed_out) or "stopped" in str(exc):
                    raise
                timed_out |= timeout
                message["correction"] = (
                    "Return a compact complete JSON object in the specified schema. No commentary. "
                    "Report any unresolved obligations explicitly. " +
                    ("Provide a small, self-contained first module and list the work left for repair."
                     if step == "lean" else "Preserve all assumptions, checks and quantifiers."))
    if run or path.is_file():
        reply = research._cached(path, key, produce, validate)
        return dict(reply, _support=support) if support else reply


def findings(root, name, record):
    """Only pinned, completed checks enter a later hearing. No status polling noise."""
    if not (root/BASE/name).is_dir():
        return {}
    report = {}
    proof = _step(root, name, record, "lean")
    if proof:
        report["lean_proposal"] = dict(kind=proof["kind"], remaining=proof["remaining"],
                                       correspondence=proof["correspondence"], kernel="UNCHECKED")
        progress = lean_loop.progress(_folder(root, name, record), proof, _toolchain(root))
        if progress and progress["status"] in ("VERIFIED", "STALLED", "CONFLICT"):
            report["formalization"] = {k:v for k,v in progress.items() if k != "updated"}
            if progress["status"] == "VERIFIED":
                del report["lean_proposal"]
    problem = _step(root, name, record, "statement")
    independent = problem and _step(root, name, record, "derive", problem)
    if independent:
        compared = _step(root, name, record, "compare", problem, independent)
        if compared:
            report["independent"] = dict(problem=problem, reconstruction=independent, comparison=compared,
                                         scope="Independent model analysis only. No formal certification.")
    return report


def _work(root, name, record, lane, retry=False, *, resolve=True):
    folder = _folder(root, name, record)
    state = folder/STATE[lane]

    def mark(status, **extra):
        write(state, dict(status=status, updated=time.time(), **extra))

    try:
        mark("RUNNING")
        if lane == "formalization":
            proposal = _step(root, name, record, "lean", run=True)
            mark("PROPOSED", kind=proposal["kind"], kernel="UNCHECKED", remaining=proposal["remaining"])
            result = lean_loop.drive(folder, name, record, proposal, _toolchain(root),
                                     lambda: _paused(root), retry=retry)
            write(state, result)
        else:
            problem = _step(root, name, record, "statement", run=True)
            mark("RECONSTRUCTING")
            independent = _step(root, name, record, "derive", problem, run=True)
            mark("COMPARING", reconstruction=independent["status"])
            comparison = _step(root, name, record, "compare", problem, independent, run=True)
            mark(comparison["status"], remaining=comparison["remaining"])
        print(f"[verify] {name} {lane} · {read(state)['status']}", flush=True)
    except Exception as exc:
        mark("INTERRUPTED", reason=str(exc)[:350])
        print(f"[verify] {name} {lane} interrupted · {str(exc)[:200]}", flush=True)
        return
    if resolve and read(state)["status"] == "CONFLICT":
        from . import disputes
        issue = comparison if lane == "independent" else {k:v for k,v in result.items() if k != "updated"}
        try:
            disputes.resolve(root, name, record, lane, issue, retry=retry)
        except Exception as exc:
            # A repair outage must never overwrite a valid negative finding.
            print(f"[conflict] {name} interrupted · {str(exc)[:200]}", flush=True)


def _results(root):
    for file in sorted((root/THEORY).glob("*/result.json")):
        check(file.resolve() == file, "Use local theory receipts")
        record = review_context.theory_record(file)
        if record["proposal"]["status"] in ("DERIVED", "REFUTED"):
            yield slug(file.parent.name), record


def status(root):
    from . import disputes
    rows = {}
    for name, record in _results(root):
        folder = _folder(root, name, record)
        current = findings(root, name, record)
        rows[name] = {}
        for lane in LANES:
            path = folder/STATE[lane]
            state = read(path) if path.exists() else dict(status="QUEUED")
            if lane == "formalization":
                draft = _step(root, name, record, "lean")
                progress = draft and lean_loop.progress(folder, draft, _toolchain(root))
                if progress:
                    state = progress
                elif state["status"] in ("VERIFIED", "CONFLICT", "STALLED", "PAUSED"):
                    state = dict(status="STALE")
            key = "lean_proposal" if lane == "formalization" else "independent"
            if state["status"] in ("PROPOSED", "BLOCKED", "MATCH", "PARTIAL", "CONFLICT", "OPEN") and key not in current:
                state = dict(status="STALE")
            fixes = [item for item in disputes.summaries(root,name) if item["channel"] == lane]
            rows[name][lane] = dict(state, repairs=fixes) if fixes else state
    return rows


def _paused(root):
    return any((root/path/"PAUSE").exists() for path in (BASE, "research", "research/branches"))


@contextmanager
def running(root, *, enabled=True, attach=False, lean_only=False, retry=False):
    """Backfill on entry, watch atomic result commits, drain after exploration."""
    if not enabled:
        yield
        return
    base = root/BASE
    check(base.resolve() == base, "Use a local verification folder")
    base.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        try:
            lock = base/("lean-mathlib" if (root/mathlib_support.CONFIG).exists() else "lean-only") if lean_only else base
            check(lock.resolve() == lock, "Linked verification lock")
            lock.mkdir(exist_ok=True)
            stack.enter_context(research.exclusive(lock))
        except Stop:
            if not attach:
                raise
            print("[verify] Existing verification worker owns this queue. Check verify-theory --status.", flush=True)
            yield
            return
        done = Event()
        queued = set()
        errors = []
        jobs = []
        with ThreadPoolExecutor(max_workers=5) as maths, ThreadPoolExecutor(max_workers=12) as lean:
            def scan():
                if _paused(root):
                    return
                for name, record in _results(root):
                    folder = _folder(root, name, record)
                    if folder in queued:
                        continue
                    if lean_only and (base/".running").exists() and not _step(root, name, record, "lean"):
                        # A pre-upgrade worker still owns the initial Opus call.
                        continue
                    # Resolve and create the revision once. On Windows resolving
                    # a half-created directory from the other worker can race.
                    folder.mkdir(parents=True, exist_ok=True)
                    check(folder.resolve(strict=True) == folder, "Linked verification revision")
                    queued.add(folder)
                    for pool, lane in zip((maths, lean), LANES):
                        if lean_only and lane != "formalization":
                            continue
                        jobs.append(pool.submit(_work, root, name, record, lane, retry, resolve=not lean_only))

            def watch():
                try:
                    while not done.wait(2):
                        scan()
                except Exception as exc:
                    errors.append(exc)
                    print("[verify] Cannot read theory queue:", str(exc)[:200], flush=True)

            scan()
            thread = Thread(target=watch, name="theory-watch")
            thread.start()
            try:
                yield
            finally:
                done.set()
                thread.join()
                scan()
                # Corrections can arrive while draining. Include their own
                # independent and Lean checks before releasing the queue.
                for job in jobs:
                    job.result()
                    scan()
        if errors:
            raise errors[0]
        for job in jobs:
            job.result()


def command(args):
    root = args.project.resolve()
    if args.status:
        print(json.dumps(status(root), indent=2, ensure_ascii=False))
        return 0
    lean_only = getattr(args, "lean_only", False)
    check(args.live and (lean_only or not agents.GEMINI_FULL or args.allow_agy), "Verification requires --live --allow-agy")
    check((root/"research/strategy").is_dir(), "Expected a strategic research workspace")
    with running(root, lean_only=lean_only, retry=getattr(args, "retry_stalled", False)):
        while args.follow and not _paused(root) and ((root/"research/strategy/.running").exists()
                or (lean_only and (root/BASE/".running").exists())):
            time.sleep(2)
    report = status(root)
    print(json.dumps(report, ensure_ascii=False))
    return int(any(r["status"] in ("INTERRUPTED", "STALE", "STALLED", "CONFLICT")
                   for row in report.values() for k,r in row.items() if not lean_only or k == "formalization"))
