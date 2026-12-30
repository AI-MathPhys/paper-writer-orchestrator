"""Repair disputed mathematics with separate revisions and independent challenges."""
from concurrent.futures import ThreadPoolExecutor
from . import automatic, exploration, research, review_context, team, verification as v
from .common import check, nonempty, read, write

SCOPES = ("UNCHANGED", "NARROWED", "REFUTED", "OPEN")
BASE = "research/disputes"


def _validate(row, audit=False):
    fields = ("argument", "impact", "limitation")
    if audit:
        check(row.get("verdict") in ("ACCEPT", "REVISE"), "Invalid dispute verdict")
    else:
        fields += ("diagnosis", "change", "test")
    check(row.get("scope") in SCOPES and all(nonempty(row.get(k)) for k in fields),
          "Incomplete conflict analysis")


def _challenge(path, packet, fix):
    from .strategy import _ask
    def audit(model):
        return _ask(path, model, "conflict-audit", model, dict(packet, repair=fix),
                    lambda row: _validate(row, True))
    with ThreadPoolExecutor(max_workers=len(team.TRIO)) as workers:
        return dict(zip(team.TRIO, workers.map(audit, team.TRIO)))


def _match(root, key, revision):
    # A new blind reconstruction sees only the extracted mathematical problem.
    problem = v._step(root, key, revision, "statement", run=True)
    separate = v._step(root, key, revision, "derive", problem, run=True)
    comparison = v._step(root, key, revision, "compare", problem, separate, run=True)
    return dict(problem=problem, independent=separate, comparison=comparison)


def _publish(root, key, revision, audits, origin, fix):
    folder = root/v.THEORY/key
    def save(name, row):
        automatic._frozen(folder/(name+".json"), dict(output=row, sha256=exploration._hash(row)))
    author = revision["proposal"]
    save("author", author)
    for model, row in audits.items():
        save(model, row)
    record = dict(study=key, test=revision["test"], outcome="PROVISIONAL REVISION · "+fix["scope"],
                  impact=author["impact"], limitation=author["limitation"],
                  revises=origin, change=fix["change"], diagnosis=fix["diagnosis"],
                  assessments={m:{k:a[k] for k in ("verdict","scope","limitation")} for m,a in audits.items()})
    # The verification watcher discovers a candidate only after every receipt is visible.
    save("result", record)
    review_context.theory_record(folder/"result.json")


def resolve(root, name, record, channel, conflict, *, retry=False):
    from .strategy import _ask
    check(channel in v.LANES and conflict["status"] == "CONFLICT", "Expected an actual conflict")
    if v._paused(root):
        return
    if channel == "formalization" and record["proposal"]["status"] == "REFUTED":
        # A verified counterexample is expected for an explicit refutation.
        return
    token = exploration._hash([name, record, channel, conflict])[:16]
    base = root/BASE/name/(channel+"-"+token)
    check(base.resolve() == base, "Linked dispute directory")
    base.mkdir(parents=True, exist_ok=True)
    state = base/"status.json"
    if (base/".running").exists():
        return
    with research.exclusive(base):
        previous = read(state) if state.exists() else {}
        if previous.get("revision") or (previous.get("status") == "STALLED" and not retry):
            return previous
        def mark(phase, **details):
            row = dict(status=phase, original=name, channel=channel, **details)
            write(state, row)
            print(f"[conflict] {name} {channel} · {phase}", flush=True)
            return row
        try:
            data = dict(original=record, channel=channel, conflict=conflict)
            if channel == "independent":
                data["disputed_check"] = v.findings(root, name, record)["independent"]
            else:
                seed = v._step(root, name, record, "lean")
                path = v.lean_loop.directory(v._folder(root, name, record), seed, v._toolchain(root))
                data["correspondence"] = v.lean_loop._load(path/str(conflict["round"])/"review.json")
            automatic._frozen(base/"input.json", data)
            feedback = None
            seen = set()
            index = 0
            while True:
                if v._paused(root):
                    return mark("PAUSED", attempt=index)
                index += 1
                attempt = base/str(index)
                if (attempt/"objection.json").exists():
                    feedback = v.lean_loop._load(attempt/"objection.json")
                    seen.add(feedback["fingerprint"])
                    continue
                packet = dict(data, previous=feedback)
                mark("REPAIRING", attempt=index)
                fix = _ask(attempt, "repair", "conflict-repair", "astra-math", packet, _validate)
                signature = exploration._hash([fix["test"],fix["argument"]])
                if signature in seen and not (attempt/"retry.json").exists():
                    if not retry:
                        return mark("STALLED", attempt=index, reason="Repeated proposed proof")
                    write(attempt/"retry.json", dict(retry=True))
                issues = dict(repair=fix, fingerprint=signature)
                if fix["scope"] != "OPEN":
                    if v._paused(root):
                        return mark("PAUSED", attempt=index)
                    mark("CHALLENGING", attempt=index)
                    audits = _challenge(attempt, packet, fix)
                    issues["audits"] = audits
                    if all(a["verdict"] == "ACCEPT" and a["scope"] == fix["scope"] for a in audits.values()):
                        key = f"revision_{token}_{index}"
                        author = dict(status="REFUTED" if fix["scope"]=="REFUTED" else "DERIVED",
                                      argument=fix["argument"], impact=fix["impact"], limitation=fix["limitation"])
                        candidate = dict(test=fix["test"], proposal=author)
                        mark("RECONSTRUCTING", attempt=index)
                        fresh = _match(root, key, candidate)
                        issues["check"] = fresh
                        if fresh["comparison"]["status"] == "MATCH" and fresh["independent"]["status"] == author["status"]:
                            _publish(root, key, candidate, audits, name, fix)
                            return mark("RECONCILED" if fix["scope"]=="UNCHANGED" else fix["scope"],
                                        attempt=index, revision=key, change=fix["change"],
                                        formalization="Separate Lean check required")
                seen.add(signature)
                v.lean_loop._save(attempt/"objection.json", issues)
                feedback = issues
                if index % 4 == 0:
                    return mark("STALLED", attempt=index, reason="Four unsuccessful revisions. Review objections and retry.")
        except Exception as exc:
            mark("INTERRUPTED", reason=str(exc)[:320])
            raise


def pending(root):
    for name, record in v._results(root):
        checks = v.findings(root, name, record)
        for lane in v.LANES:
            row = (checks.get("independent", {}).get("comparison", {}) if lane=="independent"
                   else checks.get("formalization", {}))
            if row.get("status") == "CONFLICT":
                yield name, record, lane, row


def summaries(root, name):
    return [read(p) for p in sorted((root/BASE/name).glob("*/status.json"))]
