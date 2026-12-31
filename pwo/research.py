"""Trusted catalogue studies and an optional handoff to isolated Python research."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import math
import operator
from pathlib import Path
import shutil
import subprocess
import sys

from . import agents, decision, evidence, exploration, opportunity, policy, team
from .common import check, clean_env, digest, git, manifest, nonempty, read, slug, strings, write
from .cycle import exclusive, lock as project_lock

ROLES = ("research-plan", "research-review", "research-panel")
OUTCOMES = ("SUPPORTED", "REFUTED", "INCONCLUSIVE")
COMPARE = {"lt": operator.lt, "le": operator.le, "gt": operator.gt, "ge": operator.ge}


def _imported(root):
    return (root.name == "research-workspace" and (root / "import.json").is_file()
            and not (root / ".git").exists() and not (root / "state.json").exists())


@contextmanager
def lock(root):
    from .research_archive import checkpoint
    with exclusive(root) if _imported(root) else project_lock(root):
        yield
        checkpoint(root)


def _parent(root):
    if _imported(root):
        from .review_tex import imported_parent
        return imported_parent(root)
    last = read(root / "state.json")["last"]
    cycle = last["cycle"]
    check(cycle.isdecimal(), "Invalid paper cycle")
    directory = root / "cycles" / cycle
    check(last == read(directory / "decision.json"), "State differs from the paper decision")
    check(not git(root, "diff", "HEAD", "--name-only", "--", f"cycles/{cycle}/decision.json"),
          "Paper decision has uncommitted changes")
    tag = f"cycle-{cycle}-rc1"
    check(last["tag"] == tag and git(root, "rev-parse", tag) == last["commit"]
          and not git(root, "diff", tag, "--name-only", "--", f"cycles/{cycle}/snapshot")
          and last["hashes"] == manifest(directory / "snapshot"), "Reviewed paper changed")
    return policy.previous_work(last)


def _files(root, row):
    names = row.get("sources", [])
    check(strings(names) and nonempty(row.get("runner")) and row["runner"].endswith(".py"),
          "Specify a local Python runner and its source dependencies")
    files = {}
    for name in [row["runner"], *names]:
        path = root / name
        check(not Path(name).is_absolute() and path.resolve() == path and path.is_file()
              and path.is_relative_to(root / "studies"), "Use regular files inside studies/")
        files[name] = digest(path)
    return files


def _catalog(root, parent, registry):
    studies = registry.get("studies")
    check(nonempty(registry.get("question")) and isinstance(studies, dict) and studies,
          "Define a research question and studies")
    keys = set(read(root / "project.json")["metrics"])
    entries = {}
    for key, row in studies.items():
        slug(key)
        targets = row["addresses"]
        check(strings(targets) and targets and nonempty(row["protocol"]), "Missing target or protocol")
        # A reusable protocol may target a discipline before the next cycle IDs exist.
        resolved = [k for k in parent["open"] if k in targets or
                    any(t in targets and f"-{t}-" in k for t in (*agents.PANEL, "chair"))]
        if not resolved:
            continue
        after = row.get("after", [])
        check(strings(after) and key not in after and set(after) <= studies.keys(), "Bad prerequisite")
        labels = row["metrics"]
        check(isinstance(labels, dict) and labels and all(nonempty(v) for v in labels.values()),
              "Declare all numeric outcomes")
        for name in labels:
            check(slug(name) not in keys, "Repeated measurement name")
            keys.add(name)
        check(isinstance(row.get("parameters", {}), dict), "Expected fixed parameters")
        entries[key] = dict(row, addresses=targets if set(targets) == set(resolved) else resolved,
                            files=_files(root, row))
    reached = set()
    for _ in entries:
        reached.update(k for k, v in entries.items() if set(v.get("after", [])) <= reached)
    check(reached == set(entries), "Unreachable study prerequisite")
    for row in entries.values():
        prior_keys = {name for k in row.get("after", []) for name in entries[k]["metrics"]}
        for guard in row.get("when", []):
            check(isinstance(guard, list) and len(guard) == 3 and guard[0] in prior_keys
                  and guard[1] in COMPARE and type(guard[2]) in (int, float) and math.isfinite(guard[2]),
                  "Conditional studies may test only a declared prerequisite measurement")
    return entries


def _available(entries, used, metrics):
    return {k: {field: row[field] for field in ("protocol", "addresses", "metrics")}
            for k, row in entries.items() if k not in used and set(row.get("after", [])) <= used
            and all(COMPARE[op](metrics[name], threshold) for name, op, threshold in row.get("when", []))}


def _cached(file, request, produce, validate):
    key = exploration._hash(request)
    if file.exists():
        entry = read(file)
        check(entry["input"] == key and entry["sha256"] == exploration._hash(entry["output"]),
              f"Stale or changed receipt {file.name}")
        value = entry["output"]
    else:
        value = produce()
    validate(value)
    if not file.exists():
        write(file, dict(input=key, output=value, sha256=exploration._hash(value)))
    return value


def _check_result(result, labels):
    check(isinstance(result, dict) and set(result) == {"metrics", "details"}
          and isinstance(result["metrics"], dict) and result["metrics"].keys() == labels.keys(),
          "Expected every registered measurement exactly once")
    check(all(type(x) in (int, float) and math.isfinite(x) for x in result["metrics"].values()),
          "Expected finite numeric measurements")
    check(isinstance(result["details"], dict) and result["details"]
          and len(json.dumps(result, allow_nan=False).encode()) <= 35000,
          "Include a compact study breakdown and limitations")


def _measure(root, folder, key, spec, timeout):
    # The command and parameters are entirely operator-owned, even after an adverse result.
    request = dict(study=key, parameters=spec.get("parameters", {}))
    receipt_path = folder / "receipt.json"
    if receipt_path.is_file():
        dirname = read(receipt_path)["output"].get("directory", "experiment")
        check(dirname == "experiment" or (dirname.startswith("attempt-") and dirname[8:].isdecimal()),
              "Invalid attempt directory")
        job = folder / dirname
    else:
        job = folder / "experiment"
        attempt = 1
        while job.exists():
            # Never accept a partial result from a failed or interrupted process.
            attempt += 1
            job = folder / f"attempt-{attempt}"
    job.mkdir(exist_ok=True)
    control = job / "request.json"
    result = job / "result.json"

    def execute():
        check(_files(root, spec) == spec["files"], "Study source changed")
        write(control, request)
        proc = subprocess.run([sys.executable, "-B", str(root / spec["runner"]), str(control), str(result)],
                              cwd=root, env=clean_env(), timeout=timeout, stdin=subprocess.DEVNULL)
        check(proc.returncode == 0 and result.is_file() and not result.is_symlink(), f"Study failed: {key}")
        return dict(result=read(result), files=manifest(job), directory=job.name)

    def validate(receipt):
        check(_files(root, spec) == spec["files"] and receipt["files"] == manifest(job)
              and read(control) == request and read(result) == receipt["result"], "Experiment drift")
        _check_result(receipt["result"], spec["metrics"])

    return _cached(receipt_path, spec, execute, validate)["result"]


def _review(row, metrics, panel):
    check(isinstance(row,dict) and all(nonempty(row.get(k)) for k in ("finding","limitation","next_test")),
          "Review needs a finding, a limitation and a next test")
    check(strings(row.get("anchors")) and row["anchors"] and set(row["anchors"]) <= metrics.keys(),
          "Choose at least one anchor using only these metric keys: "+", ".join(metrics))
    if panel:
        check(row.get("recommendation") in ("CONSOLIDATE", "EXPLORE")
              and type(row.get("oral_case")) is bool, "Invalid research recommendation")
    else:
        check(row.get("outcome") in OUTCOMES, "Invalid experiment outcome")


def scientific_panel(reduced, ask):
    """Preserve each vote and receipt. A single dissent keeps the research open."""
    def assess(lens):
        if reduced:
            return ask(lens, "astra", lens)
        rows = {m: ask(lens, m, f"{lens}-{m}") for m in team.TRIO}
        def combine(field):
            return "\n".join(dict.fromkeys(r[field] for r in rows.values()))
        ready = all(r["recommendation"] == "CONSOLIDATE" for r in rows.values())
        result = dict(recommendation="CONSOLIDATE" if ready else "EXPLORE",
                      oral_case=all(r["oral_case"] for r in rows.values()),
                      finding=combine("finding"), limitation=combine("limitation"),
                      next_test=combine("next_test"),
                      anchors=list(dict.fromkeys(a for r in rows.values() for a in r["anchors"])),
                      votes={m: [r["recommendation"], r["oral_case"]] for m, r in rows.items()})
        if all(nonempty(r.get("breadth_limit")) for r in rows.values()):
            result["breadth_limit"] = combine("breadth_limit")
        return result
    with ThreadPoolExecutor(max_workers=3) as group:
        return dict(zip(agents.PANEL, group.map(assess, agents.PANEL)))


def _plan(row, offered):
    check(row.get("study") in offered and all(nonempty(row.get(k)) for k in
          ("why", "prediction", "rival", "falsifier")), "Choose an available study and a falsifiable prediction")


def _report(status):
    lines = ["# Research after cycle " + status["cycle"], "", status["question"], "",
             "**" + status["verdict"] + "**", "", status["reason"], "",
             "The paper decision remains in force. These results are exploratory.", ""]
    if "breadth" in status:
        b = status["breadth"]
        lines += ["## Exploration coverage", "",
                  f"{b['completed']} completed studies across {b['systems']} distinct systems. "
                  f"{b['comparisons']} distinct system and test pairs. Target · {b['goal']} systems.",
                  "", "Counts use declared study IDs for systems and contrasts. Repetitions do not add breadth. "
                  f"Older studies without these labels · {b['unclassified']}. "
                  "These counts do not establish real-world coverage.", ""]
    for item in status["rounds"]:
        plan, review = item["plan"], item["review"]
        if "system" in plan and "contrast" in plan:
            lines += [f"**{plan['system']} · {plan['contrast']}**", ""]
        lines += ["## " + plan["study"] + " · prediction " + review["outcome"].lower(), "",
                  "Responds to " + ", ".join(item["addresses"]), "", plan["why"], "",
                  "**Prediction**  " + plan["prediction"], "", "**Falsifier**  " + plan["falsifier"],
                  "", review["finding"], "", review["limitation"], "", "**Next test**  " + review["next_test"], "",
                  "| Measurement | Value |", "|---|---:|"]
        for k, n in item["result"]["metrics"].items():
            lines.append(f"| {item['labels'][k]} | {n:g} |")
        lines += [""]
        if plan.get("correction"):
            lines += ["**Pre-observation correction**", "", plan["correction"], ""]
    for lens, row in status["panel"].items():
        lines += [f"## {lens.title()} · {row['recommendation']}", "", row["finding"], "",
                  row["limitation"], "", "**Next test**  " + row["next_test"], ""]
        if row.get("breadth_limit"):
            lines += ["**Reason to stop broadening**  " + row["breadth_limit"], ""]
    return "\n".join(lines)


def _publish(root, status):
    folder = root / "research"
    write(folder / "latest.json", status)
    write(folder / "report.md", _report(status))
    return status


def _catalogue_status(latest):
    # Historical projects have a single, unwrapped catalogue checkpoint.
    status = read(latest)
    return status.get("catalogue", status)


def _transition(root, catalogue, status):
    """Expose the actual scheduler outcome while preserving the exact native receipt."""
    folder = root / "research"
    if status.get("tag") == "python":
        report = ("# Review-driven Python research\n\n**" + status["verdict"] + "**\n\n"
                  + status["reason"] + "\n\n[Python studies and reviews](python/report.md)\n")
    else:
        report = _report(status)
    with lock(root):
        latest = folder / "latest.json"
        check(_catalogue_status(latest) == catalogue, "Catalogue changed during Python handoff")
        write(latest, dict(status, catalogue=catalogue))
        write(folder / "report.md", report)
    return status


def _version(parent, mode, registry, entries, *, models=None):
    return exploration._hash([parent, mode, registry, entries, models or agents.MODELS,
        *(manifest(agents.SKILLS / ("paper-" + r)) for r in ROLES),
        digest(agents.SKILLS / "research-data.md"), digest(agents.SKILLS / "paper-scope.md")])


def campaign_id(folder, inputs):
    """Resume a measured campaign across the Claude upgrade only for an exact match."""
    current = exploration._hash(inputs)
    if (folder/current).exists():
        return current
    prior = exploration._hash([agents.PREVIOUS_MODELS if v is agents.MODELS else v for v in inputs])
    # The caller still validates every measurement and checkpoint in _resume.
    return prior if (folder/prior/"status.json").is_file() else current


def _extend(root, campaign, parent, mode, registry, entries):
    """Reuse a completed prefix only if every earlier planner had exactly the same choices."""
    latest = root / "research/latest.json"
    if campaign.exists() or not latest.is_file():
        return
    previous = _catalogue_status(latest)
    rows = previous.get("rounds", [])
    if not rows or previous["mode"] != mode or previous["cycle"] != parent["cycle"]:
        return
    old = ({row["plan"]["study"] for row in rows} | set(previous["untested"])
           | set(previous.get("skipped", [])))
    if not old < entries.keys():
        return
    subset = {k: entries[k] for k in old}
    former = dict(registry, studies={k: registry["studies"][k] for k in old})
    if _version(parent, mode, former, subset) != previous["campaign"]:
        return
    source = root / "research" / previous["campaign"]
    check(previous == read(source / f"panel-{len(rows)}/status.json"), "Changed research history")
    used, metrics = set(), {}
    for row in rows:
        if _available(entries, used, metrics) != _available(subset, used, metrics):
            return
        used.add(row["plan"]["study"])
        metrics.update(row["result"]["metrics"])
    # Retain the original input hashes. The ordinary resume path validates each model
    # request, program, output, raw artifact and receipt before it can inform a new round.
    for index in range(1, len(rows)+1):
        name = f"{index:03d}"
        shutil.copytree(source / name, campaign / name)
        old_panel = source / f"panel-{index}/status.json"
        if old_panel.is_file():
            write(campaign / f"panel-{index}/status.json", read(old_panel))


def handoff(root, parent, mode):
    from . import automatic, python_research
    base = automatic.handoff(root, parent, mode, registered_handoff(root, parent, mode))
    return python_research.handoff(root, parent, mode, base)


def registered_handoff(root, parent, mode):
    """Reconstruct the measured evidence from receipts, without handing reviewer votes to the writer."""
    latest = root / "research/latest.json"
    if not latest.is_file():
        return None
    status = _catalogue_status(latest)
    if (not status.get("rounds") or status["mode"] != mode or status["cycle"] != parent.get("cycle")):
        return None
    registry = read(root / "research.json")
    entries = _catalog(root, parent, registry)
    version = _version(parent, mode, registry, entries)
    if status["campaign"] != version:
        version = _version(parent, mode, registry, entries, models=agents.PREVIOUS_MODELS)
    check(status["campaign"] == version and parent == _parent(root), "Research inputs changed. Rerun iterate.")
    campaign = root / "research" / version
    size = len(status["rounds"])
    check(status == read(campaign / f"panel-{size}/status.json"), "Research status changed")
    data, specs = {}, {}
    for index, item in enumerate(status["rounds"], 1):
        folder = campaign / f"{index:03d}"
        key = item["plan"]["study"]
        spec = entries[key]
        path = folder / "receipt.json"
        check(path.exists() and digest(path) == item["receipt"], "Missing or altered study receipt")
        receipt = read(path)
        job = folder / receipt["output"].get("directory", "experiment")
        check(job.resolve() == job and job.parent == folder, "Invalid evidence directory")
        result = read(job / "result.json")
        check(receipt["input"] == exploration._hash(spec) and receipt["output"]["files"] == manifest(job)
              and result == receipt["output"]["result"] == item["result"], "Experiment drift")
        _check_result(result, spec["metrics"])
        data[key] = dict(protocol=spec["protocol"], parameters=spec.get("parameters", {}),
                         source_hashes=spec["files"], **result)
        for name, label in spec["metrics"].items():
            specs[name] = dict(file="review-tests.json", label=label,
                               pointer=f"/{key}/metrics/{name}", digits=6)
    # A single stable raw file makes a fresh observation eligible for the usual closure audit.
    packet = campaign / f"panel-{size}"
    write(packet / "review-tests.json", data)
    return dict(numbers=data, specs=specs, measurements=evidence.extract(packet, specs),
                question=status["question"], tasks=status["tasks"], campaign=version)


def iterate(root, *, live, local_runners, codex_only=False, allow_agy=False, rounds=None, retry=False,
            registered_only=False):
    """Exhaust the trusted catalogue before asking the team to implement new experiments."""
    consumed = []
    if rounds is None and (codex_only or registered_only):
        rounds = 3
    status = _registered(root, live=live, local_runners=local_runners, codex_only=codex_only,
                         allow_agy=allow_agy, rounds=rounds, retry=retry, consumed=consumed)
    if registered_only or codex_only or status["verdict"] != "NEEDS_RUNNER":
        return status
    root = root.resolve()
    remaining = rounds - len(consumed) if rounds is not None else None
    if remaining == 0:
        return _transition(root, status, dict(status, verdict="EXPLORE",
                           reason="Round budget reached. Resume for a new Python study."))
    from . import python_research
    print("Catalogue exhausted. Continuing with review-driven Python research.", flush=True)
    _transition(root, status, dict(status, verdict="EXPLORING", reason="The Python team is continuing research."))
    try:
        result = python_research.iterate(root, live=live, allow_agy=allow_agy, rounds=remaining, retry=retry)
    except (Exception, KeyboardInterrupt):
        _transition(root, status, dict(status, verdict="INTERRUPTED",
                    reason="Resume the Python studies to continue from verified checkpoints."))
        raise
    if result["verdict"] == "NEEDS_EVIDENCE":
        result = dict(status, **result)
    return _transition(root, status, result)


def _registered(root, *, live, local_runners, codex_only, allow_agy, rounds, retry, consumed):
    """One invocation runs at most 'rounds' new experiments. Reuse completed work on restart."""
    root = root.resolve()
    check(live and local_runners, "Use --live --local-runners for trusted registered studies")
    check(rounds is None or 1 <= rounds <= 24, "Choose 1 to 24 research rounds or omit the limit")
    mode = "codex-only" if codex_only else "live"
    with lock(root):
        parent = _parent(root)
        check(parent["verdict"] == decision.PIVOT, "Research requires a scientific pivot")
        check(parent["mode"] == mode, "Use the original review profile")
        base = dict(cycle=parent["cycle"], mode=mode, tag="research", rounds=[], panel={},
                    question=read(root / "project.json")["brief"], verdict="NEEDS_RUNNER")
        registry_path = root / "research.json"
        if not registry_path.exists() or not parent["open"]:
            return _publish(root, dict(base, reason="No registered response to a scientific finding.",
                                       tasks=parent["tasks"]))
        registry = read(registry_path)
        entries = _catalog(root, parent, registry)
        if not entries:
            return _publish(root, dict(base, reason="No study addresses the current blockers.",
                                       tasks=parent["tasks"]))
        timeout = registry.get("timeout", 1800)
        check(type(timeout) is int and timeout > 0, "Invalid study timeout")
        routes = team.schedule(codex_only)
        planner = routes["engineer"] if codex_only else routes["experimenter"]
        check(codex_only or not agents.GEMINI_FULL or allow_agy, "Use --allow-agy for mixed-provider research")
        for provider in sorted({"codex"} if codex_only else {agents.family(k) for k in team.TRIO}):
            agents.auth(provider)
        question = registry["question"]
        context = dict(question=question, tasks=parent["tasks"], objections=parent["open"],
                       scope=registry.get("context", ""))
        if opportunity.active(parent.get("opportunity")):
            context["opportunity"] = parent["opportunity"]
        version = _version(parent, mode, registry, entries)
        latest = root/"research/latest.json"
        if latest.is_file():
            prior = _catalogue_status(latest)
            if (prior.get("verdict") == "NEEDS_RUNNER" and prior.get("rounds")
                    and prior.get("campaign") == _version(parent, mode, registry, entries, models=agents.PREVIOUS_MODELS)):
                check(registered_handoff(root, parent, mode), "Missing historical catalogue evidence")
                return prior
        campaign = root / "research" / version
        _extend(root, campaign, parent, mode, registry, entries)
        log, metrics, used = [], {}, set()
        remaining = len(entries) if rounds is None else rounds

        def ask(file, role, provider, packet, validate):
            # Archived catalogue decisions are replayed under their original
            # inputs. Every new reading gets the current paper and history.
            if role in ("research-review","research-panel"):
                from . import review_context
                binding = file.with_suffix(".basis.json")
                if file.exists() and binding.exists():
                    packet = dict(packet,current_science=read(binding))
                elif not file.exists():
                    reading = review_context.for_panel(file.parent)
                    if reading:
                        write(binding,reading["current_science"])
                        packet = dict(packet,**reading)
            return _cached(file, [role, provider, packet],
                           lambda: agents.ask(role, campaign, packet, provider, retry), validate)

        for index in range(1, len(entries) + 1):
            folder = campaign / f"{index:03d}"
            offered = _available(entries, used, metrics)
            if not offered:
                break
            fresh = not (folder / "receipt.json").exists()
            if fresh and remaining == 0:
                break
            print(f"[{root.name}/research {index}] exploration", flush=True)
            prior = [dict(study=s["plan"]["study"], metrics=s["result"]["metrics"], review=s["review"])
                     for s in log]
            packet = dict(context, available=offered, previous=prior)
            panel_path = campaign / f"panel-{index-1}/status.json"
            if panel_path.is_file():
                packet["follow_up"] = read(panel_path)["tasks"]
            if not codex_only:
                advice = _cached(folder / "consultation.json",
                    [packet, team.TRIO, digest(agents.SKILLS / "paper-experiment-plan/SKILL.md")],
                    lambda: team.consult("experiment-plan", campaign, packet, folder, retry, resume=True),
                    lambda x: check(nonempty(x["plan"]) and strings(x["gaps"]), "Invalid consultation"))
                packet["consultation"] = advice
            plan = ask(folder / "plan.json", "research-plan", planner, packet, lambda p: _plan(p, offered))
            key = plan["study"]
            spec = entries[key]
            print(f"[{root.name}/research {index}] {key}" + ("" if fresh else " (verified cache)"), flush=True)
            result = _measure(root, folder, key, spec, timeout)
            if fresh:
                consumed.append(key)
            remaining -= int(fresh)
            targets = {k: parent["open"][k] for k in spec["addresses"] if k in parent["open"]}
            study = dict(plan=plan, addresses=list(targets), protocol=spec["protocol"],
                         labels=spec["metrics"], result=result)
            feedback = ask(folder / "review.json", "research-review", routes["triage"],
                           dict(question=question, objections=targets, study=study, previous=prior),
                           lambda r: _review(r, result["metrics"], False))
            log.append(dict(study, review=feedback, receipt=digest(folder / "receipt.json")))
            used.add(key)
            metrics.update(result["metrics"])
            print(f"[{root.name}/research {index}] prediction {feedback['outcome']}", flush=True)

        # Independent readers see the evidence, never the planner's preferences or reviewer votes.
        experiments = [{k: v for k, v in item.items() if k not in ("review", "plan", "receipt")}
                       | {"study": item["plan"]["study"], "prediction": item["plan"]["prediction"],
                          "falsifier": item["plan"]["falsifier"]} for item in log]

        def judge(lens, model, name):
            return ask(campaign / f"panel-{len(log)}" / (name + ".json"), "research-panel", model,
                       dict(context, lens=lens, experiments=experiments),
                       lambda r: _review(r, metrics, True))

        panel = scientific_panel(codex_only, judge)
        check(parent == _parent(root) and registry == read(registry_path)
              and entries == _catalog(root, parent, registry), "Study inputs changed during review")
        ready = all(r["recommendation"] == "CONSOLIDATE" and r["oral_case"] for r in panel.values())
        untested = sorted(_available(entries, used, metrics))
        skipped = sorted(entries.keys() - used - set(untested))
        if ready and not untested and not codex_only:
            verdict, reason = "PLAN_CONFIRMATION", "All lenses recommend independent confirmation."
        elif untested:
            verdict, reason = "EXPLORE", "Budget reached. Remaining tests include " + ", ".join(untested)
        else:
            verdict = "NEEDS_RUNNER"
            reason = "Registered tests exhausted. Use the panel's next tests to extend the research."
            if ready and codex_only:
                verdict, reason = "ADVISORY_ONLY", "A mixed-provider assessment is required before confirmation."
        status = dict(base, campaign=version, question=question, rounds=log, panel=panel,
                      verdict=verdict, reason=reason, untested=untested, skipped=skipped, oral_signal=ready,
                      tasks=[r["next_test"] for r in panel.values()])
        write(campaign / f"panel-{len(log)}" / "status.json", status)
        return _publish(root, status)
