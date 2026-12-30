"""Review-driven Python studies, with development-only repair and frozen evaluation."""
import json
import math
import random
import secrets
from pathlib import Path

from . import agents, automatic, continuation, evidence, exploration, python_guest, research, team
from .common import Stop, check, digest, manifest, nonempty, read, slug, strings, write

CONTRACT = """Offline CPython 3.13 in Pyodide, NumPy 2.2.5 and SciPy 1.14.1. No network,
files, host tools or package installs. Two separate disposable processes, no global state between.
fit(data, seed) receives development rows and a fixed integer seed. Return all fitted state in
plain JSON (under 4 MB, finite numbers, lists, string keys). score(state, data) receives this
state and evaluation rows. Return a list of plain dicts, exactly one per group, each containing
'group' (integer) and every planned metric (finite numbers) and no other keys. Use observed
group IDs, not hardcoded counts. The host strips split IDs before both calls. The first column
is always the group. A small pilot runs on one development group split in two. Never assume
the full sample count. Use checks for stochastic decisions, constraints and nesting wherever
applicable. Full fit time limit 300 seconds. Use deterministic code, small LPs, no threads.
The host reports unweighted group means plus paired group records. Never claim independence."""
CONFIG = "python-study.json"


def _inputs(root):
    cfg = read(root / CONFIG)
    check(set(cfg) == {"data_sha256", "schema", "brief"} and nonempty(cfg["schema"])
          and nonempty(cfg["brief"]), "Specify the Python table schema and research brief")
    path = root / "study-data.json"
    check(path.resolve() == path and path.stat().st_size <= 32_000_000
          and digest(path) == cfg["data_sha256"], "Python table is missing, too large or changed")
    rows = read(path)
    check(isinstance(rows, list) and rows and isinstance(rows[0], list) and len(rows[0]) >= 3,
          "Expected [split, group, ...] rows")
    splits = [[], []]
    for r in rows:
        check(isinstance(r, list) and len(r) == len(rows[0]) and type(r[0]) is int and r[0] in (0, 1)
              and type(r[1]) is int and all(type(x) in (int, float) and math.isfinite(x) for x in r),
              "Invalid Python numeric table")
        splits[r[0]].append(r[1:])
    groups = {r[0] for r in splits[0]}
    check(groups and groups == {r[0] for r in splits[1]}, "Group coverage differs by split")
    return cfg, splits


def _settings(root, parent, mode):
    base = research.registered_handoff(root, parent, mode)
    if (root / CONFIG).exists():
        cfg, splits = _inputs(root)
    else:
        check((parent.get("opportunity") or {}).get("route") not in ("TABLE", "ARCHIVE"),
              "Pin the required archive in python-study.json")
        cfg = dict(schema="Simulation only. Rows are [group] with a unique integer group ID per replicate.",
                   brief="Test a scientific mechanism with a new simulation. No real data claims.",
                   data_sha256=None)
        splits = [[[i] for i in range(32)] for _ in range(2)]
    prior = [] if not base else [dict(study=k, protocol=v["protocol"], metrics=v["metrics"])
                                for k, v in base["numbers"].items()]
    context = dict(question=base["question"] if base else read(root / "project.json")["brief"],
                   objectives=cfg["brief"], schema=cfg["schema"], runtime=CONTRACT,
                   objections=parent["open"], preceding_studies=prior,
                   tasks=base["tasks"] if base else parent["tasks"])
    version = research.campaign_id(root/"research/python", [parent, mode, base and base["campaign"], context, cfg, agents.MODELS,
              *(manifest(agents.SKILLS / ("paper-"+r)) for r in (*agents.PYTHON, "experiment-plan",
                      "research-review", "research-panel")), digest(agents.SKILLS / "research-data.md"),
              digest(agents.SKILLS / "paper-scope.md"), python_guest.engine()])
    return root / "research/python" / version, context, splits


def _validate_design(d, packet):
    slug(d["study"])
    check(d["study"] not in {s["study"] for s in packet["preceding_studies"]}, "Repeated study")
    check(strings(d["addresses"]) and d["addresses"] and set(d["addresses"]) <= packet["objections"].keys(),
          "Unknown scientific objection")
    check(all(nonempty(d[k]) for k in ("question", "why", "protocol", "prediction", "rival",
                                      "falsifier", "checks")), "Incomplete Python design")
    check(isinstance(d["metrics"], dict) and 3 <= len(d["metrics"]) <= 16
          and all(slug(k) != "group" and len(k) <= 32 and nonempty(v) for k, v in d["metrics"].items()),
          "Invalid prespecified Python metrics")


def _plan(folder, packet, retry):
    print(f"[python {folder.name}] planning from scientific feedback", flush=True)
    advice = research._cached(folder / "consultation.json", [packet, team.TRIO],
        lambda: team.consult("experiment-plan", folder, packet, folder, retry, resume=True),
        lambda a: check(nonempty(a["plan"]) and strings(a["gaps"]), "Invalid Python consultation"))
    return automatic._ask(folder, "design", "python-design", agents.IMPLEMENTER, dict(packet, consultation=advice),
                          lambda d: _validate_design(d, packet), retry)


def _summary(rows, labels, test):
    expected = {r[0] for r in test}
    check(isinstance(rows, list) and len(rows) == len(expected) and all(
        isinstance(row, dict) and set(row) == {"group", *labels} and type(row["group"]) is int
        and all(type(row[k]) in (int, float) and abs(row[k]) < 1e80 and math.isfinite(row[k])
                for k in labels) for row in rows) and {row["group"] for row in rows} == expected,
        "Expected one finite record per group with exactly the planned columns")
    means = {k: math.fsum(row[k] for row in rows)/len(rows) for k in labels}
    details = dict(groups=len(rows), scope="Unweighted descriptive group means. No independence assumed.")
    if len(json.dumps(rows)) < 18000:
        details["paired"] = rows
    else:
        details["range"] = {k: [min(row[k] for row in rows), max(row[k] for row in rows)] for k in labels}
    result = dict(metrics=means, details=details)
    research._check_result(result, labels)
    return result


def _round(folder, context, splits, log, previous, retry):
    packet = dict(context)
    if previous:
        packet["tasks"] = previous["tasks"]
        if "direction" in packet:
            lead = packet["direction"]
            packet["tasks"] = [lead["test"], lead["rival"], lead["falsifier"]]
            packet["priority"] = ("Implement the selected direction. Treat earlier budgets and estimates as "
                                  "historical controls. Address new negative evidence and avoid repeating past tests.")
            packet["earlier_ids"] = [s["plan"]["study"] for s in log[:-6]]
        packet["preceding_studies"] = context["preceding_studies"] + [
            dict(study=s["plan"]["study"], protocol=s["protocol"], metrics=s["result"]["metrics"],
                 outcome=s["review"]["outcome"]) for s in (log[-6:] if "direction" in packet else log)]
        packet["caution"] = "The archive was evaluated previously. Treat all further designs as exploratory."
    plan = _plan(folder, packet, retry)
    check(plan["study"] not in packet.get("earlier_ids", []), "Repeated earlier Python study")
    result = _measure(folder, plan, packet, splits, retry)
    study = dict(plan=plan, protocol=plan["protocol"], addresses=plan["addresses"],
                 labels=plan["metrics"], result=result, receipt=digest(folder / "result.json"))
    targets = {k: context["objections"][k] for k in plan["addresses"]}
    from . import review_context
    reading = review_context.for_panel(folder)
    # A partially reviewed experiment can predate a new paper or a theory result.
    # Preserve the earlier readings and key the new panel to one shared snapshot.
    panel = folder/("reading-"+reading["current_science"]["id"][:16]) if reading else folder
    study["review"] = automatic._ask(panel, "review", "research-review", "opus",
        dict(reading,question=packet["question"], study=study, objections=targets, previous=packet["preceding_studies"]),
        lambda r: research._review(r, plan["metrics"], False), retry)
    print(f"[python {folder.name}] {study['review']['outcome']} · independent scientific review", flush=True)
    experiments = [dict(study=s["plan"]["study"], protocol=s["protocol"],
                        prediction=s["plan"]["prediction"], falsifier=s["plan"]["falsifier"],
                        labels=s["labels"], result=s["result"]) for s in [*log, study]]
    def judge(lens, model, name):
        request = dict(reading, question=context["question"], objections=context["objections"], lens=lens,
                       prior=context["preceding_studies"], experiments=experiments[-3:],
                       anchors="Use exact metric keys from the last study only.")
        if context.get("research_update"):
            request["additional_evidence"] = context["research_update"]["summary"]
        return automatic._ask(panel, name, "research-panel", model, request,
                              lambda r: research._review(r, plan["metrics"], True), retry)
    return study, research.scientific_panel(False, judge)


def _route(root, folder, packet, primary):
    """Resolve an elected table by its pinned identifier, never by a model-provided path."""
    name = (packet.get("direction") or {}).get("application","primary")
    if name == "primary":
        return packet, primary
    from . import domains
    tables = packet["research_update"]["tables"]
    check(slug(name) in tables, "No such prepared application")
    selected = tables[name]
    splits = domains._table(root,name,selected)
    automatic._frozen(folder/"application.json",dict(name=name,table=selected))
    return dict(packet,schema=selected["schema"],objectives=selected["brief"],
                selected_application=name), splits


def _bound_splits(root, folder, primary):
    if not (folder/"application.json").exists():
        return primary
    from . import domains
    link = read(folder/"application.json")
    return domains._table(root,slug(link["name"]),link["table"])


def iterate(root, *, live, allow_agy, rounds=None, retry=False, codex_only=False, strategic=None):
    check(live and (agents.GEMINI_PAUSED or allow_agy) and not codex_only and (rounds is None or 1 <= rounds <= 24),
          "Python research requires the live mixed team and an optional limit of 1–24 rounds")
    root = root.resolve()
    check(strategic is None or rounds == 1, "Run one authorized strategic study at a time")
    check(strategic is not None or not (root/"research/strategy/control.json").exists() or
          not read(root/"research/strategy/control.json")["enabled"],
          "Strategic review controls exploration. Resume with pwo strategy --follow or explicitly release it.")
    with research.lock(root):
        parent = research._parent(root)
        check(parent["mode"] == "live" and parent["verdict"] == research.decision.PIVOT and parent["open"],
              "Expected a live scientific pivot with open objections")
        if not (root / CONFIG).exists() and (parent.get("opportunity") or {}).get("route") in ("TABLE", "ARCHIVE"):
            reason = "The reviewers require real observations. Pin a split table in python-study.json."
            status = dict(tag="python", verdict="NEEDS_EVIDENCE", reason=reason, mode="live",
                          cycle=parent["cycle"], tasks=parent["tasks"])
            write(root / "research/python/evidence-request.json", status)
            write(root / "research/python/report.md", reason + "\n" + "\n".join(parent["tasks"]))
            return status
        path, context, splits = _settings(root, parent, "live")
        previous = automatic._resume(path, parent, "live")
        if previous and previous["oral_signal"]:
            return previous
        for model in team.TRIO:
            agents.auth(model)
        log = list(previous["rounds"]) if previous else []
        files = list(previous["files"]) if previous else []
        start = len(log)
        while rounds is None or len(log)-start < rounds:
            folder = path / f"{len(log)+1:03d}"
            if strategic:
                check(previous and strategic["strategy"]==read(root/"research/strategy/control.json")["id"],
                      "Missing authorization for strategic direction")
                if "resume_pending" in strategic:
                    # Complete the existing review only. Never replace its original
                    # election or use a pending name to create another experiment.
                    from . import strategy
                    allocation = strategy._history(root)
                    direction = strategic["resume_pending"]
                    check(direction in allocation["pending"] and allocation["campaign"]==path.name
                          and read(root/strategy.BASE/"control.json")["enabled"]
                          and (folder/"result.json").is_file() and (folder/"rows.json").is_file()
                          and read(folder/"continuation.json")["record"]["selected"]["direction"]==direction,
                          "Expected a measured pending direction from this campaign")
                else:
                    automatic._frozen(folder/"continuation.json",dict(parent=exploration._hash(previous),
                                      record=strategic,sha256=exploration._hash(strategic)))
            packet, stop = continuation.before(root,path,context,previous,rounds is None,retry)
            if stop:
                return stop
            packet, active = _route(root,folder,packet,splits)
            study, panel = _round(folder, packet, active, log, previous, retry)
            _bound_splits(root,folder,splits)
            if "direction" in packet:
                study["direction"] = packet["direction"]
            check(parent == research._parent(root) and path == _settings(root, parent, "live")[0],
                  "Python study inputs changed during execution")
            log.append(study)
            files.append(manifest(folder))
            ready = all(r["recommendation"] == "CONSOLIDATE" and r["oral_case"] for r in panel.values())
            if (rounds is None and (root/"application-branches.json").exists()
                    and not packet.get("research_update",{}).get("tables")):
                # Never close a fresh campaign over a pending application comparison.
                ready = False
            previous = dict(cycle=parent["cycle"], tag="python", mode="live", campaign=path.name,
                            question=context["question"], rounds=list(log), panel=panel, files=list(files),
                            oral_signal=ready, tasks=[r["next_test"] for r in panel.values()],
                            verdict="PLAN_CONFIRMATION" if ready else "EXPLORE",
                            reason="Independent confirmation recommended." if ready else
                            "Research remains open. The next Python design uses the panel's findings.")
            automatic._publish(path, previous)
            continuation.after(root,path,study,previous)
            if ready:
                break
        return previous


def handoff(root, parent, mode, base):
    latest = root / "research/python/latest.json"
    if not latest.is_file():
        return base
    index = read(latest)
    if index.get("cycle") != parent.get("cycle") or index.get("mode") != mode:
        return base
    path, _, _ = _settings(root, parent, mode)
    check(path.name == index["campaign"] and parent == research._parent(root)
          and index == automatic._resume(path, parent, mode), "Python study drift")
    numbers = dict(base["numbers"]) if base else {}
    specs = dict(base["specs"]) if base else {}
    registered = read(root / "project.json")["metrics"]
    for i, record in enumerate(index["rounds"], 1):
        key = f"py{i}"
        check(key not in numbers, "Repeated Python study ID")
        freeze = read(path / f"{i:03d}/freeze.json")
        branch = path / f"{i:03d}" / "application.json"
        if branch.exists():
            check(freeze["data_hash"] == exploration._hash(_bound_splits(root,branch.parent,None)),
                  "Application measurements no longer match the archived table")
        numbers[key] = dict(study=record["plan"]["study"], protocol=record["protocol"],
                            source_hash=freeze["source_hash"], data_hash=freeze["data_hash"],
                            seed=freeze["seed"], **record["result"])
        if branch.exists():
            numbers[key]["application"] = read(branch)["name"]
        for metric, label in record["labels"].items():
            name = key + "_" + metric
            check(name not in specs and name not in registered, "Repeated Python measurement")
            specs[name] = dict(label=label, file="review-tests.json", digits=6,
                               pointer=f"/{key}/metrics/{metric}")
    write(path / "review-tests.json", numbers)
    return dict(numbers=numbers, specs=specs, measurements=evidence.extract(path, specs),
                question=index["question"], tasks=index["tasks"], campaign=path.name)



def _pilot(source, plan, training, simulated):
    # Split the first development group only. No held-out row is used for repairs.
    group = training[0][0]
    sample = [r for r in training if r[0] == group]
    if simulated:
        left = right = training[:2]
    else:
        random.Random(7341).shuffle(sample)
        left, right = sample[::2], sample[1::2]
        check(right, "Need two development rows in the pilot group")
    state = python_guest.execute(source, "fit", left, seed=17041, seconds=60)
    rows = python_guest.execute(source, "score", right, state=state, seconds=60)
    _summary(rows, plan["metrics"], right)
    return dict(ok=True, rows_hash=exploration._hash(rows))


def _code(row):
    check(isinstance(row,dict) and nonempty(row.get("source")) and nonempty(row.get("notes")),
          "Return the complete Python module in source and a nonempty notes string")
    size = len(row["source"].encode())
    check(size <= 48000, f"Source was {size} UTF-8 bytes. Factor out repeated logic and stay under 48000.")


def _author(folder, attempt, spec, retry):
    name = f"code-{attempt}"
    # Legacy receipts predate the explicit size reminder. Preserve their input hashes.
    marker = folder / f"format-{attempt}.json"
    if not marker.exists() and (folder / (name+".json")).exists():
        return automatic._ask(folder, name, "python-code", agents.IMPLEMENTER, spec, _code, retry)
    contract = "Return source and notes. Aim for 24000 UTF-8 bytes of source, maximum 48000. Use compact helpers."
    automatic._frozen(marker, dict(response_contract=contract))
    packet = dict(spec, response_contract=contract)
    def produce():
        row = agents.ask("python-code", folder, packet, agents.IMPLEMENTER, retry)
        try:
            _code(row)
        except Stop as exc:
            return dict(format_error=str(exc))
        return dict(source=row["source"], notes=row["notes"])
    def validate(row):
        if not (isinstance(row,dict) and set(row)=={"format_error"} and nonempty(row["format_error"])):
            _code(row)
    key = ["python-code", agents.IMPLEMENTER, digest(agents.SKILLS / "paper-python-code/SKILL.md"), packet]
    return research._cached(folder / (name+".json"), key, produce, validate)


def _prepare(folder, plan, packet, splits, retry, *, validate_fit=None):
    previous = None
    for attempt in range(1, 5):
        print(f"[python {folder.name}] {agents.IMPLEMENTER.title()} implementation {attempt}", flush=True)
        spec = dict(design=plan, schema=packet["schema"], runtime=CONTRACT, revision=previous)
        code = _author(folder, attempt, spec, retry)
        if "format_error" in code:
            previous = dict(format_error=code["format_error"], revision=previous)
            print(f"[python] rejected author response: {code['format_error']}", flush=True)
            continue
        source = code["source"]
        check_key = [source, plan, exploration._hash(splits[0]), python_guest.engine()]
        def try_pilot():
            try:
                return _pilot(source, plan, splits[0], packet["schema"].startswith("Simulation only."))
            except Stop as exc:
                return dict(ok=False, failure=str(exc)[:1600])
        pilot = research._cached(folder / f"pilot-{attempt}.json", check_key, try_pilot,
                                 lambda x: check(type(x["ok"]) is bool, "Invalid Python pilot"))
        if not pilot["ok"]:
            previous = dict(code=code, pilot=pilot)
            print("[python] development pilot failed, returning diagnostics for repair", flush=True)
            continue
        print(f"[python {folder.name}] Opus implementation audit", flush=True)
        audit = automatic._ask(folder, f"audit-{attempt}", "python-audit", "opus",
                               dict(spec, revision=None, code=code, pilot=pilot), automatic._audit, retry)
        previous = dict(code=code, audit=audit)
        if not audit["pass"]:
            continue
        fitfile = folder / f"fit-{attempt}.json"
        def train():
            seed = secrets.randbits(32)
            try:
                state = python_guest.execute(source, "fit", splits[0], seed=seed, seconds=300)
                check(state == python_guest.execute(source, "fit", splits[0], seed=seed, seconds=300),
                      "Development fit did not replay exactly")
                if validate_fit:
                    validate_fit(state)
                return dict(ok=True, state=state, seed=seed)
            except Stop as exc:
                return dict(ok=False, failure=str(exc)[:1600])
        print(f"[python {folder.name}] fitting and replaying development state", flush=True)
        fit = research._cached(fitfile, [check_key, audit], train,
                               lambda r: check(type(r["ok"]) is bool, "Invalid Python fit"))
        if fit["ok"]:
            if validate_fit:
                validate_fit(fit["state"])
            return attempt, code, audit, fit
        previous["fit"] = fit
    raise Stop("Four Python implementations failed development or audit. Evaluation is still sealed.")


def _measure(folder, plan, packet, splits, retry):
    attempt, code, audit, fit = _prepare(folder, plan, packet, splits, retry)
    return _evaluate(folder, plan, splits, attempt, code, audit, fit)


def _evaluate(folder, plan, splits, attempt, code, audit, fit):
    check(audit["pass"] and fit["ok"], "Require approved source and development fit")
    source = code["source"]
    program = folder / "experiment.py"
    if not program.exists():
        write(program, source)
    check(program.read_bytes() == source.encode(), "Python source changed")
    freeze = folder / "freeze.json"
    frozen = dict(design=plan, attempt=attempt, seed=fit["seed"], data_hash=exploration._hash(splits),
                  source_hash=digest(program), audit_hash=exploration._hash(audit),
                  fit_hash=exploration._hash(fit), runtime=python_guest.engine())
    automatic._frozen(freeze, frozen)
    rowsfile = folder / "rows.json"
    if not rowsfile.exists():
        check(not (folder / "result.json").exists(), "Missing Python outcomes")
        print(f"[python {folder.name}] scoring frozen fit in fresh processes", flush=True)
        rows = python_guest.execute(source, "score", splits[1], state=fit["state"])
        _summary(rows, plan["metrics"], splits[1])
        check(rows == python_guest.execute(source, "score", splits[1], state=fit["state"]),
              "Python score replay mismatch")
        write(rowsfile, rows)
    result = _summary(read(rowsfile), plan["metrics"], splits[1])
    automatic._frozen(folder / "result.json", dict(result=result, raw_sha256=digest(rowsfile),
                                                  freeze_sha256=digest(freeze)))
    return result


def replay(root, number):
    """Recompute the accepted fit and all held-out rows without using any model."""
    root = root.resolve()
    with research.lock(root):
        parent = research._parent(root)
        path, _, splits = _settings(root, parent, parent["mode"])
        status = automatic._resume(path, parent, parent["mode"])
        check(status and 1 <= number <= len(status["rounds"]), "Choose an existing Python study")
        folder = path / f"{number:03d}"
        splits = _bound_splits(root,folder,splits)
        freeze = read(folder / "freeze.json")
        attempt = freeze["attempt"]
        source = (folder / "experiment.py").read_text(encoding="utf8")
        fit = read(folder / f"fit-{attempt}.json")["output"]
        check(freeze["runtime"] == python_guest.engine() and freeze["data_hash"] == exploration._hash(splits)
              and digest(folder / "experiment.py") == freeze["source_hash"]
              and freeze["fit_hash"] == exploration._hash(fit), "Changed Python replay inputs")
        state = python_guest.execute(source, "fit", splits[0], seed=freeze["seed"], seconds=300)
        check(state == fit["state"], "Python replay disagrees with frozen fit")
        rows = python_guest.execute(source, "score", splits[1], state=state)
        plan = freeze["design"]
        check(rows == read(folder / "rows.json") and _summary(rows, plan["metrics"], splits[1])
              == status["rounds"][number-1]["result"], "Python replay disagrees with held-out measurements")
        return dict(study=plan["study"], groups=len(rows), metrics=len(plan["metrics"]))
