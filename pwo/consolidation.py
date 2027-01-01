"""A resumable confirmation study, independent of manuscript cycles."""
import ast
from pathlib import Path
import re
import subprocess
import tempfile

from . import agents, applications, benchmarks, evidence, exploration, team
from .common import Stop, check, clean_env, digest, manifest, nonempty, read, strings, write

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/consolidation"
COMPLETE = ("REASSESS", "RETURN_TO_EXPLORATION")
ROLES = ("experiment-plan", "benchmark-code", "confirmation-review")


def strategy_config(root):
    """Keep the imported review's project binding immutable."""
    cfg = read(root/"project.json")
    extra = root/"strategy-confirmation.json"
    if extra.exists():
        check(extra.resolve() == extra and "consolidation" not in cfg,
              "Use one local confirmation configuration")
        cfg["consolidation"] = read(extra)
    return cfg


def sources(root, settings):
    names = settings.get("sources", [])
    check(strings(names), "Specify non-secret research source files")
    out = {}
    for name in names:
        check(re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.(py|toml|md|txt|jl|R|yaml|yml)", name),
              "Use relative paths to declared source files")
        path = root / name
        check(path.is_file() and path.resolve() == path and path.stat().st_size <= 120_000,
              f"Missing, linked or oversized source {name}")
        out[name] = path.read_text(encoding="utf-8-sig")
    return out


def identity(root, cfg, mode):
    settings = cfg.get("consolidation", {})
    check(isinstance(settings, dict), "Expected consolidation settings")
    code = sources(root, settings)
    base = exploration._hash([cfg, mode, manifest(root / "inputs"),
                              {name: digest(root / name) for name in code}, agents.MODELS,
                              digest(agents.SKILLS / "research-data.md"),
                              *(digest(agents.SKILLS / f"paper-{r}/SKILL.md") for r in ROLES),
                              digest(EXAMPLE / "runner.py") if mode == "fixture" else None,
                              digest(EXAMPLE / "protocol.json")])
    return base, code


def location(root, cfg, mode):
    return root / "consolidation" / exploration._campaign(cfg, mode)[:16]


def current(root, cfg, mode):
    path = location(root, cfg, mode) / "current.json"
    if path.exists():
        status = read(path)
        if status["base"] == identity(root, cfg, mode)[0]:
            return status


def feedback(root, cfg, status):
    """Recompute every promoted observation from the frozen matched jobs."""
    folder = location(root, cfg, status["mode"]) / status["study"]
    check(status["hashes"] == manifest(folder / "jobs") and
          status["package"] == manifest(folder / "package") and
          status["review_hash"] == digest(folder / "review.json") and
          status["replay_hash"] == digest(folder / "replay.json") and
          status["result_hash"] == digest(folder / "confirmation.json"), "Confirmation evidence drift")
    plan = read(folder / "package/protocol.json")
    records = _records(folder, plan, status["study"])
    summary = benchmarks.analyze(plan, records)
    review = read(folder / "review.json")
    supported = review["verdict"] == "SUPPORT" and not summary["issues"]
    check(status["verdict"] == ("REASSESS" if supported else "RETURN_TO_EXPLORATION"),
          "Confirmation verdict drift")
    numbers, specs, _ = benchmarks.measures(plan, summary)
    check(numbers == read(folder / "confirmation.json") and specs == status["specs"]
          and summary == status["summary"], "Mismatched confirmation summary")
    check(not specs.keys() & cfg["metrics"].keys() and
          "confirmation.json" not in {s.get("file") for s in cfg["metrics"].values() if isinstance(s,dict)} and
          "confirmation.json" not in cfg.get("support_files", []), "Reserved confirmation metric or file")
    measured = evidence.extract(folder, specs)
    context = dict(study=status["study"], question=status["question"], thesis=status["thesis"],
                   verdict=status["verdict"], review=status["reason"], tasks=status["tasks"],
                   protocol=plan, studies=status["studies"], measurements=measured)
    return context, dict(protocol=plan, records=records, numbers=numbers, specs=specs,
                         summary=summary, replay=read(folder / "replay.json"), code=status["package"])


def _protocol(root, cfg, mode, screened, folder, code, retry):
    settings = cfg.get("consolidation", {})
    fixed = settings.get("protocol")
    if fixed is not None:
        benchmarks.validate(fixed)
    if mode == "fixture":
        return read(EXAMPLE / "protocol.json"), dict(status="READY", files={},
            rationale="Synthetic smoke test. It cannot support the DAG-Cert paper.",
            reproduction="Run the bundled standard-library classifier with each saved job.")
    if settings.get("reviewed_sources"):
        check(fixed and settings.get("runner") and code and
              settings["reviewed_sources"] == {k:digest(root/k) for k in code} and
              settings.get("protocol_hash") == exploration._hash(fixed) and
              nonempty(settings.get("reproduction")), "Changed registered confirmation package")
        return fixed, dict(status="READY", files={}, rationale=settings.get("scope","Registered comparison"),
                           reproduction=settings["reproduction"])
    packet = dict(stage="consolidation", brief=cfg["brief"], limitations=cfg.get("limitations",[]),
                  retrospective=screened.get("retrospective"),
                  story=screened["synthesis"], headline=screened["results"],
                  applications=applications.directions(screened["applications"]) if screened.get("applications") else {},
                  protocol=fixed, scope=settings.get("scope", ""))
    packet.update({k:cfg[k] for k in ("author_instructions","prior_work","notes_coverage") if k in cfg})
    if "ml_article" in cfg:
        from . import ml_article
        packet["ml_article"] = ml_article.profile(cfg)
    plans_path = folder / "plans.json"
    if not plans_path.exists():
        plans = team.consult("experiment-plan", folder, packet, folder, retry)
        write(plans_path, plans)
    packet.update(plans=read(plans_path), sources=code,
                  example=read(EXAMPLE / "protocol.json"), registered_runner=bool(settings.get("runner")))
    row = agents.ask("benchmark-code", folder, packet, team.ROUTES["benchmark-code"], retry)
    plan = benchmarks.validate(row["protocol"])
    check(fixed is None or plan == fixed, "Cannot change a registered protocol")
    if fixed is None and "ml_article" in cfg:
        check("comparisons" in plan, "Record every comparator and training stage for a new ML protocol")
    check(row.get("status") in ("READY", "REVISE") and isinstance(row.get("files"), dict)
          and nonempty(row.get("rationale")) and nonempty(row.get("reproduction")),
          "Missing implementation review")
    check(row["status"] == "READY" or row["files"], "Supply the proposed code repair")
    check(code or any(name.endswith(".py") for name in row["files"]), "Supply the missing implementation")
    for name, content in row["files"].items():
        check(re.fullmatch(r"(?:src/|tests/)?[A-Za-z0-9_-]+\.(py|md|txt|toml)", name)
              and nonempty(content), "Invalid proposed source")
        if name.endswith(".py"):
            ast.parse(content, filename=name)
    return plan, {k: row[k] for k in ("status", "files", "rationale", "reproduction")}


def _freeze(root, cfg, mode, screened, folder, code, retry):
    path = folder / "protocol.json"
    if path.exists():
        locked = read(path)
        check(locked["sha256"] == manifest(folder / "package"), "Frozen benchmark package changed")
        return benchmarks.validate(read(folder / "package/protocol.json")), locked["implementation"]
    plan, implementation = _protocol(root, cfg, mode, screened, folder, code, retry)
    benchmarks.validate(plan)
    package = folder / "package"
    write(package / "protocol.json", plan)
    for name in code:
        target = package / "sources" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / name).read_bytes())
    if mode == "fixture":
        write(package / "sources/runner.py", (EXAMPLE / "runner.py").read_text(encoding="utf-8"))
    for name, content in implementation.pop("files").items():
        write(package / "proposed" / name, content)
    write(package / "README.md", "# Reproduction\n\n" + implementation["reproduction"] +
          "\n\nThe sources directory records the evaluated implementation. Files in proposed are "
          "unexecuted suggestions for review. The protocol lists the full evaluation grid.\n")
    write(path, dict(sha256=manifest(package), implementation=implementation))
    return plan, implementation


def _execute(root, cfg, mode, plan, job):
    request = dict(job=job, protocol=plan)
    if mode == "fixture":
        from examples.consolidation.runner import run as classify
        row = classify(job)
    else:
        cmd = cfg["consolidation"]["runner"]
        check(strings(cmd) and cmd, "Register a trusted benchmark runner argument vector")
        with tempfile.TemporaryDirectory(prefix="pwo-study-") as temp:
            src, dst = Path(temp) / "job.json", Path(temp) / "result.json"
            write(src, request)
            proc = subprocess.run([*cmd, str(src), str(dst)], cwd=root, env=clean_env(),
                                  stdin=subprocess.DEVNULL, timeout=cfg.get("experiment_timeout", 1800))
            check(proc.returncode == 0 and dst.is_file(), f"Job {job['id']} failed")
            row = read(dst)
    benchmarks.validate_result(row, job, plan)
    return row


def _publish(root, campaign, state):
    lines = ["# Consolidation · " + state["verdict"], "", state["question"], "", state["reason"], "",
             " → ".join(state["phases"]), "",
             f"Matched jobs completed · {state['completed']} of {state['total']}", ""]
    if state.get("summary"):
        plan = read(campaign / state["study"] / "package/protocol.json")
        lines += ["## Results", "", f"Each paired unit is a {plan['unit']}. " + plan["rationale"],
                  "", "Positive gain favors " + plan["method"] + ". SD describes paired gains across units. "
                  "A dash indicates no estimate.", "",
                  "| Benchmark | Comparator | Units | Mean gain | SD | Wins / losses / ties | Holm p |",
                  "|---|---|---:|---:|---:|---:|---:|"]
        for name, item in state["summary"]["benchmarks"].items():
            for ref, c in item["comparisons"].items():
                sd = "-" if c["sd"] is None else f"{c['sd']:.5g}"
                p = "-" if "holm" not in c else f"{c['holm']:.5g}"
                lines.append(f"| {name} | {ref} | {item['units']} | {c['gain']:.5g} | {sd} | "
                             f"{c['wins']} / {c['losses']} / {c['ties']} | {p} |")
        lines += ["", "## Method means", ""]
        for name, values in state["summary"]["benchmarks"].items():
            spec = plan["benchmarks"][name]
            lines += [f"**{name} · {spec['metric']} · {spec['direction']} is better**", "",
                      " · ".join(f"{k} {v:.6g}" for k, v in values["means"].items()), ""]
    lines += ["## Next steps", "", *("- " + task for task in state.get("tasks", [])), ""]
    folder = campaign / state["study"]
    link = folder.relative_to(root / "consolidation").as_posix()
    lines += [f"[Frozen protocol]({link}/package/protocol.json) · [Research code]({link}/package/) · "
              f"[Job receipts]({link}/jobs/)", ""]
    write(folder / "status.json", state)
    write(campaign / "current.json", state)
    write(root / "consolidation/latest.json", state)
    write(root / "consolidation/report.md", "\n".join(lines))
    return state


def study(root, cfg, mode, screened, *, execute=False, limit=None, retry=False, strategic=False):
    check(mode in ("live", "fixture"), "Consolidation requires the mixed team or the offline example")
    check(limit is None or type(limit) is int and limit > 0, "Choose a positive batch size")
    campaign = location(root, cfg, mode)
    base, code = identity(root, cfg, mode)
    story = screened["synthesis"]
    key = exploration._hash([base, screened["rounds"], story])[:16]
    folder = campaign / key
    settings = cfg.get("consolidation", {})
    previous = folder / "status.json"
    phases = read(previous)["phases"] if previous.exists() else []
    state = dict(mode=mode, tag="consolidation", base=base, study=key, question=story["question"],
                 thesis=story["thesis"], rounds=screened["rounds"], completed=0, total=0, phases=phases)

    def save(verdict, reason, tasks=(), **changes):
        if not phases or phases[-1] != verdict:
            phases.append(verdict)
        state.update(verdict=verdict, reason=reason, tasks=list(tasks), **changes)
        return _publish(root, campaign, state)

    def unchanged():
        local = strategy_config(root) if strategic else read(root / "project.json")
        check(local == cfg and identity(root, cfg, mode)[0] == base,
              "Study inputs or code changed. Replan before resuming.")
        check(read(folder / "protocol.json")["sha256"] == manifest(folder / "package"),
              "Frozen benchmark package changed")

    if previous.exists() and read(previous)["verdict"] in ("REPAIR", "NEEDS_CODE"):
        unchanged()
        return _publish(root, campaign, read(previous))
    if previous.exists() and read(previous)["verdict"] in COMPLETE:
        unchanged()
        completed = read(previous)
        feedback(root,cfg,completed)
        return _publish(root,campaign,completed)
    if not (folder / "protocol.json").exists():
        save("PLANNING", "Reconcile the scientific question, evaluation design and implementation.")
    plan, implementation = _freeze(root, cfg, mode, screened, folder, code, retry)
    jobs = list(benchmarks.grid(plan))
    state["total"] = len(jobs)
    unchanged()
    if not benchmarks.attainable(plan):
        return save("REPAIR", "Even unanimous signs cannot clear the planned Holm cutoff.",
                    ["Revisit the independent units and inferential claim before collecting scores."])
    real = settings.get("real_world", {})
    check(isinstance(real, dict) and set(real) <= plan["benchmarks"].keys() and
          all(nonempty(x) for x in real.values()), "Identify the real-world decision for each declared benchmark")
    if mode == "live" and (implementation["status"] != "READY" or not code or not settings.get("runner")):
        return save("NEEDS_CODE", implementation["rationale"],
                    ["Review the proposed implementation and register the evaluated sources and runner."])
    records = _records(folder, plan, key)
    state["completed"] = len(records)
    if mode == "live" and not execute:
        return save("RUNNING" if records else "READY_TO_RUN", "The evaluation grid is fixed. No commands ran.",
                    ["Continue with --experiments to execute the registered benchmark runner."])
    save("RUNNING", "Complete all matched jobs before inspecting effects.")
    start = len(records)
    try:
        for job in jobs[start:]:
            if strategic and any((root/p/"PAUSE").exists() for p in ("research", "research/branches")):
                return save("PAUSED", "Paused between matched jobs.")
            if limit and len(records) - start >= limit:
                unchanged()
                return save("RUNNING", "Batch saved. Resume the same protocol to finish the grid.")
            row = _execute(root, cfg, mode, plan, job)
            write(folder / "jobs" / (job["id"] + ".json"),
                  dict(result=row, sha256=exploration._hash([key, row])))
            records.append(row)
            state["completed"] = len(records)
        unchanged()
        save("REPRODUCIBILITY", "Replay a matched job for each benchmark.")
        tolerance = settings.get("replay_tolerance", 0)
        check(type(tolerance) in (float, int) and 0 <= tolerance < float("inf"), "Invalid replay tolerance")
        replays = {}
        for row in records:
            name = row["job"]["benchmark"]
            if name not in replays:
                again = _execute(root, cfg, mode, plan, row["job"])
                error = max(abs(v - again["scores"][k]) for k, v in row["scores"].items())
                replays[name] = dict(result=again, max_error=error)
        write(folder / "replay.json", replays)
        unchanged()
    except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as error:
        detail = str(error) if isinstance(error, Stop) else type(error).__name__
        save("BLOCKED", f"Execution failed. Completed receipts are retained. {detail}")
        raise Stop(f"Incomplete benchmark execution. {detail}") from error
    if any(item["max_error"] > tolerance for item in replays.values()):
        return save("REPAIR", "Replay exceeded the declared tolerance.",
                    ["Check randomization, preprocessing and data versions before interpreting the results."])
    save("ANALYSIS", "Compute all planned contrasts from the complete paired records.")
    summary = benchmarks.analyze(plan, records)
    write(folder / "summary.json", summary)
    save("REVIEWING", "Check fairness, assumptions and support for the working hypothesis.", summary=summary)
    review = _review(mode, folder, screened, summary, plan, implementation, retry)
    unchanged()
    write(folder / "review.json", review)
    if review["verdict"] == "REPAIR":
        return save("REPAIR", review["reason"], review["tasks"])
    numbers, specs, keys = benchmarks.measures(plan, summary)
    write(folder / "confirmation.json", numbers)
    studies = {}
    for name, decision in real.items():
        spec = plan["benchmarks"][name]
        ref = spec["target"] or next((b for b in plan["baselines"] if benchmarks.matched(plan,name,b)),None)
        check(ref, "An application needs a matched comparator")
        studies[name] = dict(setting=spec["task"], source=spec["source"], decision=decision,
                             outcome=keys[name][plan["method"]], baseline=keys[name][ref])
    failed = bool(summary["issues"]) or review["verdict"] == "REOPEN"
    return save("RETURN_TO_EXPLORATION" if failed else "REASSESS", review["reason"],
                [*summary["issues"], *review["tasks"]], specs=specs, studies=studies,
                hashes=manifest(folder / "jobs"), package=manifest(folder / "package"),
                review_hash=digest(folder / "review.json"), replay_hash=digest(folder / "replay.json"),
                result_hash=digest(folder / "confirmation.json"))


def _records(folder, plan, identity_key):
    records = []
    for job in benchmarks.grid(plan):
        path = folder / "jobs" / (job["id"] + ".json")
        if not path.exists():
            break
        receipt = read(path)
        check(isinstance(receipt, dict) and receipt.get("sha256") ==
              exploration._hash([identity_key, receipt.get("result")]),
              "Changed benchmark receipt")
        benchmarks.validate_result(receipt["result"], job, plan)
        records.append(receipt["result"])
    check(len(records) == len(list((folder / "jobs").glob("*.json"))), "Missing or unexpected job receipt")
    return records


def _review(mode, folder, screened, summary, plan, implementation, retry):
    if mode == "fixture":
        return dict(verdict="REOPEN", reason="This synthetic exercise has no bearing on the original claim.",
                    tasks=["Collect matched decision and discovery traces for the actual question."])
    task = dict(story=screened["synthesis"], headline=screened["results"], protocol=plan,
                results=summary, code=implementation, replay=read(folder / "replay.json"))
    if screened.get("strategy") and (folder/"package/sources").is_dir():
        task["evaluated_sources"] = {p.relative_to(folder/"package/sources").as_posix():p.read_text(encoding="utf8")
                                     for p in (folder/"package/sources").rglob("*") if p.is_file()}
    return team.consult("confirmation-review", folder, task, folder, retry, resume=True)
