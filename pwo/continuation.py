"""Schedule fresh research while a scientifically useful, executable test remains."""
from concurrent.futures import ThreadPoolExecutor
import re

from . import agents, exploration, research, team
from .common import check, digest, nonempty, read, slug, strings, write

ROLE = "research-continuation"


def _proposal(row):
    check(isinstance(row, dict) and row.get("action") in ("CONTINUE", "EXHAUSTED", "NEEDS_EVIDENCE")
          and nonempty(row.get("reason")), "Missing scientific continuation rationale")
    if row["action"] == "CONTINUE":
        slug(row.get("direction"))
        check(type(row.get("value")) is int and 1 <= row["value"] <= 5
              and all(nonempty(row.get(k)) for k in ("test", "rival", "falsifier")),
              "A continuation requires a test, rival and falsifier")


def _norm(s):
    return re.sub(r"[\W_]+", "", s.casefold())


def select(votes, history, *, prefer_transfer=False):
    """Retain dissent. A single viable, novel direction can warrant another experiment."""
    spent = {_norm(x["direction"]) for x in history}
    tests = {_norm(x["test"]) for x in history}
    candidates = []
    for model, row in votes.items():
        _proposal(row)
        if (row["action"] == "CONTINUE" and _norm(row["direction"]) not in spent
                and _norm(row["test"]) not in tests):
            candidates.append(dict(row, model=model))
    if candidates:
        # Keep the best decisive primary test, but give a comparably valuable
        # transfer a turn when primary-table work has dominated the recent history.
        if prefer_transfer:
            threshold = max(4, max(x["value"] for x in candidates)-1)
            alternatives = [x for x in candidates if x.get("application","primary") != "primary"
                            and x["value"] >= threshold]
            candidates = alternatives or candidates
        return max(candidates, key=lambda x: (x["value"], sum(
            _norm(x["direction"]) == _norm(y["direction"]) for y in candidates)))
    needs = any(r["action"] == "NEEDS_EVIDENCE" for r in votes.values())
    why = " ".join(model + " — " + row["reason"] for model,row in votes.items()
                   if row["action"] != "CONTINUE")
    if any(r["action"] == "CONTINUE" for r in votes.values()):
        why = "The proposed comparisons have already been tested. " + why
    return dict(action="NEEDS_EVIDENCE" if needs else "STALLED", reason=why.strip())


def update(root):
    file = root / "research-update.json"
    if not file.exists():
        return None
    check(file.resolve() == file and file.stat().st_size <= 24000, "Invalid research update")
    data = read(file)
    check(isinstance(data, dict) and set(data) == {"summary","sources","suggestions"}
          and nonempty(data["summary"]) and strings(data["sources"]) and data["sources"]
          and strings(data["suggestions"]), "Use a sourced research update with a summary and suggestions")
    return data


def progress(root, path, n, phase, reason, **more):
    status = dict(campaign=path.name, backend=path.parent.name, completed=n, phase=phase,
                  reason=reason, report=(path.parent/"report.md").relative_to(root).as_posix(), **more)
    write(root/"research/progress.json", status)
    print(f"[{path.parent.name} {n} complete] {phase} · {reason}", flush=True)


def _history(log):
    out = []
    for item in log:
        p = item["plan"]
        lead = item.get("direction", {})
        out.append(dict(direction=lead.get("direction", p["study"]),
                        application=lead.get("application","primary"),
                        test=lead.get("test", p["question"]), study=p["study"],
                        finding=item["review"]["finding"], outcome=item["review"]["outcome"]))
    return out


def _decide(path, ctx, previous, additions, retry):
    from . import automatic, review_context
    log = previous["rounds"]
    history = _history(log)
    packet = dict(review_context.for_panel(path),question=ctx["question"], objectives=ctx["objectives"],
                  runtime=ctx.get("runtime", automatic.RUNTIME),
                  schema=ctx.get("schema",ctx.get("data_schema")), objections=ctx["objections"],
                  prior=[dict(study=x["study"], metrics=x["metrics"]) for x in ctx["preceding_studies"]],
                  completed=len(log), history=history[-15:], earlier=[r["direction"] for r in history[:-15]],
                  recent=[dict(question=s["plan"]["question"], metrics=s["result"]["metrics"],
                               limitation=s["review"]["limitation"]) for s in log[-3:]],
                  panel=previous["panel"], update=additions)
    alternatives = (additions or {}).get("tables",{}) if path.parent.name == "python" else {}
    diversify = bool(alternatives) and all(x["application"] == "primary" for x in history[-2:])
    if alternatives:
        packet["alternate_tables"] = alternatives
        packet["seek_transfer"] = diversify
    key = exploration._hash([packet, agents.MODELS, digest(agents.SKILLS/f"paper-{ROLE}/SKILL.md")])
    directory = path / f"next-{len(log)}-{key[:12]}"
    def assess(model):
        def validate(row):
            _proposal(row)
            if row["action"] == "CONTINUE":
                check(row.get("application","primary") in ("primary", *alternatives),
                      "Choose a prepared application table")
        request = packet
        if diversify and model in ("astra","neon"):
            request = dict(packet,assignment="Find the strongest outside-domain test or explain why none is viable.")
        return automatic._ask(directory,model,ROLE,model,request,validate,retry)
    with ThreadPoolExecutor(max_workers=3) as pool:
        votes = dict(zip(team.TRIO, pool.map(assess, team.TRIO)))
    lead = select(votes,history,prefer_transfer=diversify)
    decision = dict(input=key, votes=votes, selected=lead, update=additions)
    automatic._frozen(directory/"decision.json",decision)
    return decision


def before(root, path, ctx, previous, continuous, retry):
    """Return (next study context, stop outcome). Never change a measured checkpoint."""
    n = len(previous["rounds"]) if previous else 0
    folder = path / f"{n+1:03d}"
    bound = folder / "continuation.json"
    packet = dict(ctx)
    if not continuous and not bound.exists():
        return packet, None
    if (root / "research/PAUSE").exists():
        return packet, stop(root,path,ctx,previous,"PAUSED","Paused between studies by research/PAUSE.")
    # A partially completed experiment must see the original request even on a bounded restart.
    if bound.exists():
        decision = read(bound)
        check(decision["parent"] == exploration._hash(previous) and
              decision["sha256"] == exploration._hash(decision["record"]), "Continuation receipt changed")
        record = decision["record"]
    elif folder.exists() and any(folder.iterdir()):
        return packet, None  # A bounded or legacy round was already in progress.
    else:
        additions = update(root)
        if previous:
            # Pinned tables cannot change under a running experiment. Search for
            # complementary decisions between studies, outside its sealed ledger.
            if n >= 2 or (root / "application-branches.json").is_file():
                from . import domains
                additions = domains.expand(root, path, ctx, previous, additions, retry)
                if (root/"research/PAUSE").exists():
                    return packet, stop(root,path,ctx,previous,"PAUSED","Paused after application review.")
            progress(root,path,n,"ASSESSING","Checking the panel's next tests for feasibility and novelty.")
            record = _decide(path,ctx,previous,additions,retry)
            if record["selected"]["action"] != "CONTINUE":
                choice = record["selected"]
                return packet, stop(root,path,ctx,previous,choice["action"],choice["reason"])
        else:
            record = dict(update=additions, selected=None)
        if (root / "research/PAUSE").exists():
            return packet, stop(root,path,ctx,previous,"PAUSED","Paused before the next experiment.")
        write(bound,dict(parent=exploration._hash(previous), record=record, sha256=exploration._hash(record)))
    lead = record["selected"]
    if record["update"]:
        packet["research_update"] = record["update"]
    if lead:
        packet["direction"] = lead
    progress(root,path,n,"EXPLORING",lead["test"] if lead else "Testing the initial scientific objections.",
             next_study=n+1, direction=lead)
    return packet,None


def stop(root,path,ctx,previous,verdict,reason):
    result = dict(previous or dict(tag=path.parent.name, mode="live", campaign=path.name,
                  question=ctx["question"], tasks=ctx["tasks"], rounds=[], panel={}, oral_signal=False,
                  cycle=research._parent(root)["cycle"]), verdict=verdict, reason=reason)
    write(path.parent/"report.md",research._report(result))
    progress(root,path,len(result["rounds"]),verdict,reason)
    return result


def after(root,path,record,status):
    progress(root,path,len(status["rounds"]),status["verdict"],status["reason"],
             study=record["plan"]["study"], outcome=record["review"]["outcome"])
