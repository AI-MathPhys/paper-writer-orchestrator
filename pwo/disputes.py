"""Repair disputed mathematics with separate revisions and independent challenges."""
from concurrent.futures import ThreadPoolExecutor
from . import automatic, exploration, research, review_context, team, verification as v
from .common import check, nonempty, read, slug, write

SCOPES = ("UNCHANGED", "NARROWED", "REFUTED", "OPEN")
BASE = "research/disputes"
ORDINARY = 4
RECOVERY = 2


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


def _accepted(audits, fix):
    return set(audits) == set(team.TRIO) and all(
        a["verdict"] == "ACCEPT" and a["scope"] == fix["scope"] for a in audits.values())


def _reuse(root, base, name, data, feedback):
    """Another channel may already have repaired the same original result.

    Never treat that as covering this objection without an independent match
    and a new challenge against this channel's exact disputed evidence.
    """
    for state in sorted(base.parent.glob("*/status.json")):
        if state.parent == base:
            continue
        check(state.resolve() == state.absolute(), "Linked dispute state")
        sibling = read(state)
        if not sibling.get("revision") or sibling.get("reused") or sibling["channel"] == data["channel"]:
            continue
        if read(state.parent/"input.json")["original"] != data["original"]:
            continue
        key = slug(sibling["revision"])
        result = root/v.THEORY/key/"result.json"
        check(result.resolve() == result.absolute(), "Linked sibling result")
        candidate = review_context.theory_record(result)
        check(candidate.get("revises") == name, "Mismatched dispute origin")
        existing = v.findings(root, key, candidate).get("independent", {})
        if (existing.get("comparison", {}).get("status") != "MATCH"
                or existing["reconstruction"]["status"] != candidate["proposal"]["status"]):
            continue
        fix = v.lean_loop._load(state.parent/str(int(sibling["attempt"]))/"repair.json")
        _validate(fix)
        check(fix["test"] == candidate["test"] and fix["scope"] != "OPEN"
              and all(fix[k] == candidate["proposal"][k] for k in ("argument","impact","limitation"))
              and all(fix[k] == candidate[k] for k in ("change","diagnosis"))
              and all(a["scope"] == fix["scope"] and a["verdict"] == "ACCEPT"
                      for a in candidate["audits"].values()), "Changed sibling repair")
        packet = dict(data, previous=feedback, task=(
            "Check this separate revision against every objection in this channel. Require a complete "
            "answer to the disputed claim, preserving all qualifications. Reject uncovered obligations."))
        audits = _challenge(base/"crosscheck"/key, packet, fix)
        if _accepted(audits, fix):
            return key, fix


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
        if previous.get("revision"):
            return previous
        limit = previous.get("limit", ORDINARY + RECOVERY)
        if previous.get("status") == "STALLED":
            if retry:
                limit = max(limit, previous["attempt"] + RECOVERY)
            elif previous["attempt"] != ORDINARY or not (base/str(ORDINARY)/"objection.json").exists():
                return previous
        def mark(phase, **details):
            row = dict(status=phase, original=name, channel=channel, limit=limit, **details)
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
                if index >= limit:
                    return mark("STALLED", attempt=index,
                                reason="Targeted recovery exhausted. Inspect objections before retrying.")
                index += 1
                attempt = base/str(index)
                if (attempt/"objection.json").exists():
                    feedback = v.lean_loop._load(attempt/"objection.json")
                    seen.add(feedback["fingerprint"])
                    continue
                packet = dict(data, previous=feedback)
                if index == ORDINARY + 1:
                    mark("CROSSCHECKING", attempt=index-1)
                    reused = _reuse(root, base, name, data, feedback)
                    if reused:
                        key, fix = reused
                        return mark("RECONCILED" if fix["scope"]=="UNCHANGED" else fix["scope"],
                                    attempt=index-1, revision=key, change=fix["change"], reused=True,
                                    formalization="See separate revision verification")
                    if v._paused(root):
                        return mark("PAUSED", attempt=index-1)
                if index > ORDINARY:
                    packet["recovery"] = (
                        "Resolve the specific remaining objections in previous.check.comparison and the "
                        "audits. Separate extraction leaks from failures of the claim. Give a standalone "
                        "question with complete hypotheses and subclaims. For assertions of existence, "
                        "sharpness and impossibility, keep all candidate constructions and extremizers in "
                        "argument alone. The solver must discover them independently. Include the defining "
                        "data of fixed instances. Check competing bounds, attainment, and endpoint cases.")
                mark("REPAIRING", attempt=index)
                fix = _ask(attempt, "repair", "conflict-repair", "astra-math", packet, _validate)
                signature = exploration._hash([fix["test"],fix["argument"]])
                # A repeated proof may still merit a first genuinely blind
                # reconstruction if the previous extraction disclosed a witness.
                reseal = index == ORDINARY + 1 and "check" in feedback and fix["scope"] != "OPEN"
                if signature in seen and not reseal and not (attempt/"retry.json").exists():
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
                    if _accepted(audits, fix):
                        key = f"revision_{token}_{index}"
                        if index > ORDINARY:
                            key = "sealed_" + key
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
