"""Review-guided design, coding, blind implementation audit and numerical execution."""
from pathlib import Path
import math
import re
import secrets

from . import agents, applications, decision, evidence, exploration, opportunity, research, team
from .common import Stop, check, digest, manifest, nonempty, read, slug, strings, write


FULL_STUDIES = 8
RUNTIME = ("The host chooses one hidden seed after code approval. It calls run once with a seeded "
           "stream of independent draws for the rows. Use this stream and avoid specifying a manual "
           "per-row seed schedule. The pilot uses n=7. Use function run(job) and destructure job "
           "inside the body. The engine enforces strict mode already. Do not put 'use strict' inside "
           "a function with a destructured parameter. The host computes means, paired SEs from "
           "difference columns, and exact one-sided 95% binomial upper limits for binary columns. "
           "Return rows only. No in-program reports or confidence-interval code are needed.")


def _contract(folder):
    # Keep older frozen prompts replayable, including a restart during implementation.
    file = folder / "contract.json"
    if not file.exists() and not (folder / "design.json").exists():
        write(file, dict(runtime=RUNTIME, breadth=digest(agents.SKILLS / "research-breadth.md")))
    return read(file) if file.exists() else {}


def _runtime(folder, packet):
    contract = _contract(folder)
    if "runtime" in contract:
        packet["runtime"] = contract["runtime"]
    return packet


def study_data(root):
    settings = read(root / "autonomy.json") if (root / "autonomy.json").is_file() else {}
    check(settings.keys() <= {"brief", "data_description", "data_sha256"}, "Unknown autonomy options")
    data = None
    if "data_sha256" in settings:
        file = root / "study-data.json"
        check(file.resolve() == file and file.stat().st_size <= 8_000_000
              and nonempty(settings.get("data_description")) and digest(file) == settings["data_sha256"],
              "Expected a pinned local numeric table")
        data = read(file)
        check(isinstance(data, list) and data and isinstance(data[0], list) and data[0] and
              all(isinstance(row, list) and len(row) == len(data[0]) and
                  all(type(v) in (int, float) and math.isfinite(v) for v in row) for row in data),
              "Expected a finite rectangular numeric table")
    else:
        check("data_description" not in settings, "Pin the described table")
    return settings, data


def _settings(root, parent, mode, base):
    settings, data = study_data(root)
    project = read(root / "project.json")
    prior = []
    if base:
        for key, record in base["numbers"].items():
            prior.append(dict(study=key, protocol=record["protocol"], metrics=record["metrics"]))
        # Keep the latest study's assumptions and limitations when designing a continuation.
        prior[-1]["details"] = list(base["numbers"].values())[-1]["details"]
    context = dict(question=base["question"] if base else project["brief"],
                   objectives=settings.get("brief", ""), objections=parent["open"],
                   tasks=base["tasks"] if base else parent["tasks"], preceding_studies=prior,
                   data_schema=settings.get("data_description"), limitations=project.get("limitations", []))
    if opportunity.active(parent.get("opportunity")):
        context["opportunity"] = parent["opportunity"]
        context["tasks"] = list(dict.fromkeys([opportunity.task(parent["opportunity"]), *context["tasks"]]))
    version = research.campaign_id(root/"research/automatic", [parent, mode, base and base["campaign"], settings, context, agents.MODELS,
                                 *(manifest(agents.SKILLS / ("paper-" + r)) for r in agents.AUTOMATIC),
                                 digest(agents.SKILLS / "research-data.md"), digest(agents.SKILLS / "paper-scope.md")])
    return root / "research/automatic" / version, context, data


def _breadth(log):
    """Count completed cases only. A re-run of a comparison is still a single test."""
    pairs = {}
    unknown = 0
    for record in log:
        plan = record["plan"]
        if not (plan.get("system") and plan.get("contrast")):
            unknown += 1
            continue
        system, contrast = (plan[k].replace("-", "_") for k in ("system", "contrast"))
        pairs.setdefault(system, set()).add(contrast)
    systems = len(pairs)
    return dict(goal=applications.BREADTH_GOAL, completed=len(log), systems=systems,
                comparisons=sum(map(len, pairs.values())), unclassified=unknown,
                tested={k: sorted(v) for k, v in pairs.items()})


def _design(row, objections, *, breadth=False):
    slug(row["study"])
    if breadth:
        for field in ("system", "contrast"):
            label = slug(row.get(field))
            check(not re.search(r"(?:^|[_-])(?:seed|split|fold|repeat|run)[_-]?\d+(?:[_-]|$)", label),
                  "Keep seed, split and run numbers out of exploration identifiers")
    check(strings(row.get("addresses")) and row["addresses"] and set(row["addresses"]) <= objections.keys(),
          "A generated study must address a real review finding")
    check(all(nonempty(row.get(k)) for k in ("question", "why", "protocol", "prediction", "rival",
                                              "falsifier", "checks")), "Incomplete study design")
    check(type(row.get("n")) is int and 64 <= row["n"] <= 4096, "Choose 64–4096 independent rows")
    labels = row.get("metrics")
    check(isinstance(labels, dict) and 3 <= len(labels) <= 32 and
          all(len(slug(k)) <= 32 and nonempty(v) for k, v in labels.items()), "Invalid study metrics")
    if breadth:
        headline = row.get("headline")
        check(strings(headline) and 1 <= len(headline) <= 3 and len(set(headline)) == len(headline)
              and set(headline) <= labels.keys() and nonempty(row.get("pilot_summary"))
              and len(row["pilot_summary"]) <= 500, "Prespecify one to three metrics and a short pilot protocol")


def _ask(folder, name, role, provider, packet, validate, retry):
    key = [role, provider, digest(agents.SKILLS / f"paper-{role}/SKILL.md"), packet]
    def produce():
        if role not in ("research-review", "research-panel"):
            return agents.ask(role, folder, packet, provider, retry)
        # Only repair a fresh answer. Cached responses and measured rows must
        # still pass their original hash and validation checks untouched.
        message = packet
        for attempt in range(3):
            try:
                answer = agents.ask(role, folder, message, provider, retry)
            except Stop as exc:
                if "invalid JSON" not in str(exc) and "must return one object" not in str(exc):
                    raise
                error = exc
            else:
                try:
                    validate(answer)
                    return answer
                except Stop as exc:
                    error = exc
            if attempt == 2:
                raise Stop(f"{name} review failed validation: {error}") from error
            print(f"[review] {name} correcting response · {str(error)[:180]}",flush=True)
            message = dict(packet, correction=str(error)[:350])
    return research._cached(folder / (name + ".json"), key, produce, validate)


def _propose(folder, context, reduced, retry):
    print(f"[autonomous {folder.name}] designing from reviewer feedback", flush=True)
    packet = _runtime(folder, dict(context))
    if not reduced:
        packet["consultation"] = research._cached(folder / "consultation.json",
            [context, team.TRIO, digest(agents.SKILLS / "paper-experiment-plan/SKILL.md")],
            lambda: team.consult("experiment-plan", folder, context, folder, retry),
            lambda x: check(nonempty(x["plan"]) and strings(x["gaps"]), "Invalid consultation"))
    return _ask(folder, "design", "study-design", "astra" if reduced else agents.IMPLEMENTER, packet,
                lambda x: _design(x, context["objections"], breadth="breadth" in packet), retry)


def _author(folder, design, schema, reduced, retry, attempt, previous):
    print(f"[autonomous {folder.name}] implementing {design['study']} attempt {attempt}", flush=True)
    packet = _runtime(folder, dict(design=design, data_schema=schema, revision=previous))
    return _ask(folder, f"code-{attempt}", "study-code", "astra" if reduced else agents.IMPLEMENTER, packet,
                lambda x: check(nonempty(x.get("source")) and len(x["source"].encode()) <= 48000
                                and nonempty(x.get("notes")), "Expected complete numerical study source"), retry)


def _audit(row):
    check(type(row.get("pass")) is bool and nonempty(row.get("findings")) and strings(row.get("repairs"))
          and bool(row["repairs"]) != row["pass"], "Unclear implementation audit")


def _pilot(source, design, data):
    from . import numerics
    try:
        rows = numerics.execute(source, 7, 17041, data, seconds=8)
        numerics.summarize(rows, design, 7)
        check(rows == numerics.execute(source, 7, 17041, data, seconds=8), "Pilot replay mismatch")
        return dict(ok=True, digest=exploration._hash(rows))
    except Stop as exc:
        return dict(ok=False, failure=str(exc))


def _prepare(folder, plan, schema, data, reduced, retry):
    from . import numerics
    runtime = numerics.engine()[1]
    previous = None
    for attempt in range(1, 4):
        code = _author(folder, plan, schema, reduced, retry, attempt, previous)
        source = code["source"]
        packet = _runtime(folder, dict(design=plan, implementation=code, data_schema=schema))
        pilot = research._cached(folder / f"pilot-{attempt}.json", [packet, runtime],
            lambda: _pilot(source, plan, data),
            lambda x: check(type(x.get("ok")) is bool, "Invalid pilot receipt"))
        if not pilot["ok"]:
            previous = dict(source=source, repair=pilot["failure"])
            continue
        print(f"[autonomous {folder.name}] independent implementation audit", flush=True)
        audit = _ask(folder, f"audit-{attempt}", "study-audit", "astra" if reduced else "opus",
                     packet, _audit, retry)
        if audit["pass"]:
            return plan, code, audit, attempt, runtime
        previous = dict(source=source, repair=audit["repairs"], findings=audit["findings"])
    return _correction(folder, plan, schema, data, reduced, retry, runtime)


def _frozen(path, value):
    if path.exists():
        check(read(path) == value, f"Changed locked record {path.name}")
    else:
        write(path, value)


def _measure(folder, plan, code, audit, attempt, runtime, data):
    from . import numerics
    # Bind an independent, undisclosed random stream to the accepted source before observation.
    freeze = folder / "freeze.json"
    seed = read(freeze)["seed"] if freeze.exists() else secrets.randbelow(2**32)
    if plan.get("row_seed") is not None:
        seed = plan["row_seed"]
    check(type(seed) is int and 0 <= seed < 2**32, "Invalid study seed")
    frozen = dict(seed=seed, design=plan, attempt=attempt, source_hash=exploration._hash(code),
                  audit_hash=exploration._hash(audit), runtime=runtime,
                  data_hash=exploration._hash(data))
    _frozen(freeze, frozen)
    js = folder / "experiment.js"
    if not js.exists():
        write(js, code["source"])
    check(js.read_bytes() == code["source"].encode(), "Study source drift")
    file = folder / "rows.json"
    if not file.exists():
        check(not (folder / "result.json").exists(), "Missing experiment records")
        print(f"[autonomous {folder.name}] executing {plan['n']} replicates", flush=True)
        rows = numerics.execute(code["source"], plan["n"], seed, data)
        numerics.summarize(rows, plan, plan["n"])
        write(file, rows)
    else:
        rows = read(file)
    result = numerics.summarize(rows, plan, plan["n"])
    _frozen(folder / "result.json", dict(result=result, raw_sha256=digest(file), freeze_sha256=digest(freeze)))
    return result


def _study(folder, context, data, reduced, retry):
    from . import review_context
    plan = _propose(folder, context, reduced, retry)
    plan, code, audit, attempt, runtime = _prepare(folder, plan, context["data_schema"], data, reduced, retry)
    result = _measure(folder, plan, code, audit, attempt, runtime, data)
    study = dict(plan=plan, addresses=plan["addresses"], protocol=plan["protocol"],
                 labels=plan["metrics"], result=result)
    packet = dict(question=context["question"], objections={k: context["objections"][k] for k in plan["addresses"]},
                  study=study, implementation=code, audit=audit, data_schema=context["data_schema"])
    print(f"[autonomous {folder.name}] reviewing outcomes", flush=True)
    packet.update(review_context.for_panel(folder))
    review = _ask(folder, "review", "research-review", "astra" if reduced else "opus",
                  packet, lambda r: research._review(r, result["metrics"], False), retry)
    return dict(study, review=review, receipt=digest(folder / "result.json"))


def verified_pilot(folder, identity):
    receipt = folder / "pilot-summary.json"
    saved = read(receipt)
    files = manifest(folder)
    files.pop(receipt.name)
    check(saved["identity"] == identity and saved["files"] == files and
          saved["hash"] == exploration._hash(saved["summary"]), "Exploratory pilot drift")
    return saved["summary"]


def early_study(exploration_folder, fingerprint, packet, target, schema, data, reduced, retry):
    """Run an authorized pilot without inventing a manuscript, decision or confirmed result."""
    check(target["route"] in ("SIMULATION", "TABLE"), "Expected a numerical opportunity")
    if target["route"] == "SIMULATION":
        schema, data = None, None
    else:
        check(data is not None and schema, "A real application needs a pinned table")
    identity = exploration._hash([fingerprint, target["route"], target["test"].strip().casefold(),
                                  exploration._hash(data), reduced])
    folder = exploration_folder / "pilots" / identity[:16]
    receipt = folder / "pilot-summary.json"
    if receipt.exists():
        return verified_pilot(folder, identity)
    test = opportunity.task(target)
    context = dict(question=packet["question"], objectives=target["prediction"], opportunity=target,
                   objections={"oral": test}, tasks=[test], limitations=packet["limitations"],
                   data_schema=schema, preceding_studies=[], observations=packet["results"],
                   breadth=_breadth([]), breadth_policy=_contract(folder)["breadth"])
    record = _study(folder, context, data, reduced, retry)
    plan = record["plan"]
    summary = dict(identity=identity, test=target["test"], route=target["route"], protocol=plan["protocol"],
                   prediction=plan["prediction"], falsifier=plan["falsifier"], labels=record["labels"],
                   result=record["result"], outcome=record["review"]["outcome"],
                   limitation=record["review"]["limitation"], receipt=record["receipt"],
                   scope="Exploratory only. Confirm independently before making a manuscript claim.")
    write(receipt, dict(identity=identity, files=manifest(folder), summary=summary,
                        hash=exploration._hash(summary)))
    return summary


def _design_history(log):
    """Retain the latest protocols, all observations and all contrary interpretations."""
    history = []
    for i, item in enumerate(log):
        plan = item["plan"]
        result = item["result"]
        if i < len(log) - 2:
            plan = {k: plan[k] for k in ("study", "question", "system", "contrast", "prediction",
                                         "metrics") if k in plan}
            result = dict(metrics=result["metrics"])
        history.append(dict(plan=plan, result=result, review=item["review"]))
    return history


def _judge(folder, context, rounds, reduced, retry):
    from . import review_context
    reading = review_context.for_panel(folder)
    # Deliberately exclude previous opinions, planner preferences and code audit votes.
    experiments, metrics = [], {}
    compact = "breadth" in context and len(rounds) > FULL_STUDIES
    # Keep the IDs in the complete ledger stable even after older full result
    # packets would overflow the per-provider input limit.
    offset = max(0, len(rounds)-10) if context.get("direction") else 0
    for i, item in enumerate(rounds[offset:], offset+1):
        plan = item["plan"]
        prefix = f"auto{i}_"
        labels = {prefix + k: v for k, v in item["labels"].items()}
        values = {prefix + k: v for k, v in item["result"]["metrics"].items()}
        metrics.update(values)
        protocol = plan["protocol"]
        if compact and i <= len(rounds) - 3:
            if "pilot_summary" in plan:
                protocol = "[Summary] " + plan["pilot_summary"]
            elif len(protocol) > 1200:
                protocol = protocol[:800] + "\n[Middle omitted]\n" + protocol[-400:]
        study = dict(study=plan["study"], question=plan["question"], protocol=protocol,
                     prediction=plan["prediction"], falsifier=plan["falsifier"])
        if "breadth" in context:
            study.update({k: plan[k] for k in ("system", "contrast") if k in plan})
            study["prespecified"] = [prefix + k for k in plan.get("headline", [])]
        details = item["result"]["details"]
        if compact:
            # Marginal normal intervals follow directly from the mean and SE.
            study.update(n=details["n"], measurements={
                prefix + k: [item["labels"][k], value, details["mc_se"][k], details["binary_upper_95"].get(k)]
                for k, value in item["result"]["metrics"].items()})
        else:
            study.update(labels=labels, metrics=values, uncertainty=details,
                         uncertainty_keys="Omit " + prefix + " for interval lookup.")
        experiments.append(study)
    print(f"[autonomous {folder.name}] scientific review", flush=True)

    def assess(lens, model, name):
        packet = dict(reading,question=context["question"], objections=context["objections"], lens=lens,
                      prior=context["preceding_studies"], experiments=experiments,
                      anchors="Cite only keys prefixed auto and the study number, e.g. auto1_name.")
        if offset:
            packet["older_studies_omitted"] = offset
        if context.get("research_update"):
            packet["additional_evidence"] = context["research_update"]["summary"]
        if context.get("opportunity"):
            packet["opportunity"] = context["opportunity"]
        if "breadth" in context:
            packet.update(breadth=_breadth(rounds), breadth_policy=context["breadth_policy"])
        if compact:
            scope = rounds[-1]["result"]["details"]
            packet.update(columns=["label", "mean", "Monte Carlo SE", "binary upper 95% or null"],
                          uncertainty_scope=scope["scope"], binary_scope=scope["binary_scope"])
        return _ask(folder, name, "research-panel", model, packet,
                    lambda r: research._review(r, metrics, True), retry)

    return research.scientific_panel(reduced, assess)


def _resume(path, parent, mode):
    latest = path / "status.json"
    if not latest.is_file():
        return None
    status = read(latest)
    check(status["cycle"] == parent["cycle"] and status["mode"] == mode
          and status["campaign"] == path.name and len(status["rounds"]) == len(status["files"])
          and status["rounds"], "Invalid autonomous campaign")
    for i, (record, hashes) in enumerate(zip(status["rounds"], status["files"]), 1):
        folder = path / f"{i:03d}"
        check(manifest(folder) == hashes and digest(folder / "result.json") == record["receipt"],
              "Autonomous study drift")
        freeze = read(folder / "freeze.json")
        result = read(folder / "result.json")
        check(freeze["design"] == record["plan"] and result["result"] == record["result"] and
              digest(folder / "freeze.json") == result["freeze_sha256"] and
              digest(folder / "rows.json") == result["raw_sha256"], "Changed results")
    check(status == read(path / f"checkpoint-{len(status['rounds'])}.json"), "Changed automatic status")
    return status


def _publish(path, status):
    write(path / f"checkpoint-{len(status['rounds'])}.json", status)
    write(path / "status.json", status)
    write(path.parent / "latest.json", status)
    write(path.parent / "report.md", research._report(status))


def replay(root, index):
    """Re-execute an archived numerical study without invoking any model or host study."""
    from . import numerics
    root = root.resolve()
    with research.lock(root):
        parent = research._parent(root)
        mode = parent["mode"]
        path, _, table = _settings(root, parent, mode, research.registered_handoff(root, parent, mode))
        status = _resume(path, parent, mode)
        check(status and 1 <= index <= len(status["rounds"]), "Choose an existing automatic study number")
        folder = path / f"{index:03d}"
        freeze = read(folder / "freeze.json")
        plan = freeze["design"]
        code = read(folder / f"code-{freeze['attempt']}.json")["output"]
        check(freeze["runtime"] == numerics.engine()[1] and freeze["data_hash"] == exploration._hash(table)
              and freeze["source_hash"] == exploration._hash(code)
              and (folder / "experiment.js").read_bytes() == code["source"].encode(),
              "The recorded runtime, data and source are required for exact replay")
        rows = numerics.execute(code["source"], plan["n"], freeze["seed"], table)
        check(rows == read(folder / "rows.json") and numerics.summarize(rows, plan, plan["n"])
              == status["rounds"][index-1]["result"], "Replay disagrees with the original experiment")
        return dict(study=plan["study"], rows=len(rows), metrics=len(plan["metrics"]))


def iterate(root, *, live, codex_only=False, allow_agy=False, rounds=None, retry=False):
    from . import continuation, numerics
    if rounds is None and codex_only:
        rounds = 3
    check(live and (rounds is None or 1 <= rounds <= 24), "Use --live and an optional limit of 1–24 studies")
    check(codex_only or agents.GEMINI_PAUSED or allow_agy, "Use --allow-agy for mixed research")
    root = root.resolve()
    mode = "codex-only" if codex_only else "live"
    with research.lock(root):
        parent = research._parent(root)
        check(parent["verdict"] == decision.PIVOT and parent["mode"] == mode and parent["open"],
              "Expected a scientific pivot in the same profile with open objections")
        base = research.registered_handoff(root, parent, mode)
        path, context, data = _settings(root, parent, mode, base)
        if context.get("opportunity", {}).get("route") in ("TABLE", "ARCHIVE") and data is None:
            reason = "The decisive comparison needs archived observations. A simulation cannot settle it."
            status = dict(tag="automatic", mode=mode, cycle=parent["cycle"], verdict="NEEDS_EVIDENCE",
                          reason=reason, tasks=context["tasks"], opportunity=context["opportunity"])
            write(path.parent / "evidence-request.json", status)
            write(path.parent / "report.md", reason + "\n" + "\n".join(opportunity.report(status["opportunity"])))
            return status
        previous = _resume(path, parent, mode)
        if previous and previous["oral_signal"]:
            return previous
        numerics.engine()
        for provider in (("codex",) if codex_only else team.TRIO):
            agents.auth(provider)
        log = list(previous["rounds"]) if previous else []
        files = list(previous["files"]) if previous else []
        start = len(log)
        while rounds is None or len(log)-start < rounds:
            index = len(log) + 1
            folder = path / f"{index:03d}"
            packet, stop = continuation.before(root,path,context,previous,rounds is None,retry)
            if stop:
                return stop
            policy = _contract(folder).get("breadth")
            if policy:
                check(policy == digest(agents.SKILLS / "research-breadth.md"), "Changed breadth instructions")
                packet.update(breadth=_breadth(log), breadth_policy=policy)
            if previous:
                lead = packet.get("direction")
                packet["tasks"] = [lead["test"], lead["rival"], lead["falsifier"]] if lead else previous["tasks"]
                packet["new_studies"] = _design_history(log[-10:] if lead else log) if policy else [
                    dict(plan=x["plan"], result=x["result"], review=x["review"]) for x in log]
                packet["last_panel"] = previous["panel"]
            record = _study(folder, packet, data, codex_only, retry)
            if "direction" in packet:
                record["direction"] = packet["direction"]
            log.append(record)
            panel = _judge(folder, packet, log, codex_only, retry)
            ready = all(r["recommendation"] == "CONSOLIDATE" and r["oral_case"] for r in panel.values())
            breadth = _breadth(log)
            early = policy and breadth["systems"] < breadth["goal"]
            limited = all(nonempty(r.get("breadth_limit")) for r in panel.values())
            needs_breadth = ready and early and not limited
            if needs_breadth:
                ready = False
            verdict = "ADVISORY_ONLY" if ready and codex_only else "PLAN_CONFIRMATION" if ready else "EXPLORE"
            reason = {"ADVISORY_ONLY": "Independent mixed-provider assessment is required.",
                      "PLAN_CONFIRMATION": "All scientific reviewers recommend independent confirmation.",
                      "EXPLORE": "The oral case remains open. The next round will use this panel's feedback."}[verdict]
            if needs_breadth:
                reason = "The panel sees promise but has not justified stopping the search for new systems."
            check(parent == research._parent(root) and
                  path == _settings(root, parent, mode, research.registered_handoff(root, parent, mode))[0],
                  "Changed study inputs during research")
            files.append(manifest(folder))
            status = dict(cycle=parent["cycle"], tag="automatic", campaign=path.name, mode=mode,
                          question=context["question"], rounds=list(log), files=list(files), panel=panel, breadth=breadth,
                          oral_signal=ready, verdict=verdict, reason=reason, tasks=[r["next_test"] for r in panel.values()])
            _publish(path, status)
            previous = status
            continuation.after(root,path,record,previous)
            print(f"[autonomous {folder.name}] {record['review']['outcome']} · {verdict}", flush=True)
            if ready:
                break
        return previous


def _observations(record, compact):
    """Project large studies using pre-observation choices only, irrespective of outcomes."""
    plan = record["plan"]
    result = record["result"]
    if not compact or "pilot_summary" not in plan:
        return dict(protocol=record["protocol"], **result)
    keys = plan["headline"]
    details = dict(result["details"])
    for field in ("mc_se", "approximate_95", "binary_upper_95"):
        details[field] = {k: v for k, v in details[field].items() if k in keys}
    return dict(protocol=plan["pilot_summary"], details=details,
                metrics={k: result["metrics"][k] for k in keys},
                scope="Prespecified pilot outcomes only. Secondary measurements remain in the study archive.",
                result_sha256=record["receipt"], total_metrics=len(result["metrics"]))


def handoff(root, parent, mode, base):
    latest = root / "research/automatic/latest.json"
    if not latest.exists():
        return base
    index = read(latest)
    if index.get("cycle") != parent.get("cycle") or index.get("mode") != mode:
        return base
    path, _, _ = _settings(root, parent, mode, base)
    check(path.name == index["campaign"] and parent == research._parent(root),
          "Automatic study inputs changed. Rerun with --autonomous.")
    status = _resume(path, parent, mode)
    check(status == index, "Automatic evidence changed")
    numbers = dict(base["numbers"]) if base else {}
    specs = dict(base["specs"]) if base else {}
    registered = set(read(root / "project.json")["metrics"])
    for i, record in enumerate(status["rounds"], 1):
        key = f"auto{i}"
        check(key not in numbers, "Repeated research study ID")
        freeze = read(path / f"{i:03d}/freeze.json")
        observations = _observations(record, len(status["rounds"]) > FULL_STUDIES)
        numbers[key] = dict(study=record["plan"]["study"],
                             seed=freeze["seed"], source_hash=freeze["source_hash"], data_hash=freeze["data_hash"],
                             **observations)
        if "correction" in record["plan"]:
            numbers[key]["protocol_correction"] = record["plan"]["correction"]
        for metric in observations["metrics"]:
            label = record["labels"][metric]
            name = key + "_" + metric
            check(name not in registered and name not in specs, "Repeated research measurement")
            specs[name] = dict(file="review-tests.json", label=label, pointer=f"/{key}/metrics/{metric}", digits=6)
    write(path / "review-tests.json", numbers)
    return dict(numbers=numbers, specs=specs, measurements=evidence.extract(path, specs),
                question=status["question"], tasks=status["tasks"], campaign=path.name)


def _per_row(source, *, verify=False):
    """Pass a distinct host PRNG stream to each row for a locked consecutive-seed design."""
    from .numerics import WORKER
    # Use the very same generator and seed convention as a whole-study invocation.
    generator = WORKER.read_text(encoding="utf8").split(
        "const __experiment = (run, job) => {", 1)[1].split("return JSON.stringify", 1)[0]
    if verify:
        return ("function run(batch) {\n  function one(i) {\n"
                "    const replicate = (() => {\n" + source + "\nreturn run;\n  })();\n"
                "    const job = {seed:batch.seed+i, n:1, data:batch.data};\n" + generator +
                "\n    const out=replicate({...job, rng, normal});\n"
                "    if (!Array.isArray(out) || out.length!==1) throw Error('One row required');\n"
                "    return out[0];\n  }\n"
                "  const rows=Array.from({length:batch.n}, (_,i)=>one(i));\n"
                "  const mid=Math.floor(batch.n/2), ref=rows[mid], replay=one(mid);\n"
                "  const keys=Object.keys(ref);\n"
                "  if (keys.length!==Object.keys(replay).length || keys.some(k=>!Object.hasOwn(replay,k)"
                " || !Object.is(ref[k],replay[k]))) throw Error('Independent row replay failed');\n"
                "  return rows;\n}")
    return ("function run(batch) {\n  const replicate = (() => {\n" + source +
            "\nreturn run;\n  })();\n  const rows=[];\n"
            "  for (let i=0; i<batch.n; ++i) {\n"
            "    const job = {seed:batch.seed+i, n:1, data:batch.data};\n" + generator +
            "\n    const out=replicate({...job, rng, normal});\n"
            "    if (!Array.isArray(out) || out.length!==1) throw Error('One row required');\n"
            "    rows.push(out[0]);\n  }\n  return rows;\n}")


def _correction(folder, plan, schema, data, reduced, retry, runtime):
    # No change to an observed design. A resumed accepted correction is replayed from receipts.
    check(not (folder / "freeze.json").exists() or (folder / "correction.json").exists(),
          "Cannot revise an observed study")
    attempts = {str(i): dict(code=read(folder / f"code-{i}.json")["output"],
                             audit=read(folder / f"audit-{i}.json")["output"])
                for i in range(1, 4) if (folder / f"audit-{i}.json").exists()}
    check(attempts, f"Three failed pilots in {folder}. No main observations accepted.")

    def validate(row):
        check(type(row.get("allow")) is bool and nonempty(row.get("reason")), "Missing correction decision")
        if row["allow"]:
            seed = row.get("row_seed")
            check(nonempty(row.get("checks")) and type(row.get("attempt")) is int
                  and str(row["attempt"]) in attempts and (seed is None or
                  type(seed) is int and 0 <= seed <= 2**32-plan["n"]), "Invalid pre-observation correction")

    print(f"[autonomous {folder.name}] adjudicating rejected design checks before observation", flush=True)
    change = _ask(folder, "correction", "study-correction", "astra" if reduced else "opus",
                  dict(design=plan, attempts=attempts), validate, retry)
    check(change["allow"], "Three failed pilots or audits. Protocol referee blocked the study.")
    revised = dict(plan, original_checks=plan["checks"], checks=change["checks"],
                   correction=change["reason"], row_seed=change.get("row_seed"))
    original = attempts[str(change["attempt"])]["code"]
    source = original["source"] if revised["row_seed"] is None else _per_row(original["source"])
    code = research._cached(folder / "code-4.json", [original, change],
        lambda: dict(source=source, notes=original["notes"], correction=change["reason"]),
        lambda x: check(x["source"] == source, "Changed approved source"))
    packet = dict(design=revised, implementation=code, data_schema=schema,
                  host="The host computes exact one-sided binomial upper limits on complete binary columns. "
                       "Where row_seed is specified, batch.seed equals row_seed for main data. The deterministic "
                       "host wrapper supplies per-row RNGs. The correction supersedes the original checks only.")
    pilot = research._cached(folder / "pilot-4.json", [packet, runtime], lambda: _pilot(source, revised, data),
                             lambda x: check(x.get("ok"), "Corrected program failed its pilot"))
    audit = _ask(folder, "audit-4", "study-audit", "astra" if reduced else "opus", packet, _audit, retry)
    if audit["pass"] and pilot["ok"]:
        return revised, code, audit, 4, runtime
    # Retry the host adapter once with an independent middle-row replay. The candidate,
    # protocol, outcome schema and all seeds are identical. Retain the rejected audit.
    check(revised["row_seed"] is not None, "Corrected study rejected. No main data collected.")
    source = _per_row(original["source"], verify=True)
    fixed = research._cached(folder / "code-5.json", [code, audit, source],
        lambda: dict(code, source=source, replay="Independent middle row, excluded from aggregation."),
        lambda x: check(x["source"] == source, "Changed replay wrapper"))
    packet = dict(packet, implementation=fixed, prior_objections=audit["repairs"],
                  verification="A fresh closure and generator are initialized for each row and again for "
                  "the middle row. A mismatch invalidates the entire trial. Recheck all objections.")
    research._cached(folder / "pilot-5.json", [packet, runtime], lambda: _pilot(source, revised, data),
                     lambda x: check(x.get("ok"), "Replay wrapper failed its pilot"))
    audit = _ask(folder, "audit-5", "study-audit", "astra" if reduced else "opus", packet, _audit, retry)
    check(audit["pass"], "Corrected study rejected. No main data collected.")
    return revised, fixed, audit, 5, runtime
