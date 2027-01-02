"""Investigate alternatives, then consolidate a dependency-ordered argument."""
import re
from .. import agents, companions, tone
from ..common import Stop, check, nonempty, strings, write
from ..formal import fingerprint
from .engine import parallel, scientific_audit

LENSES = ("conjecture", "stronger theorem and sharpness", "generalization", "counterexample",
          "alternative proof", agents.MATH_CONNECTION, "physical interpretation",
          "computational or exact solvable case", "closest prior theorem and novelty")
RIGOROUS = {"theorem", "proposition", "lemma", "corollary"}
OTHER = {"definition", "assumption", "conjecture", "heuristic"}


def graph(claims):
    check(isinstance(claims, list), "Expected a list of mathematical claims")
    pending = {}
    for c in claims:
        key = c["id"]
        check(re.fullmatch("[a-z][a-z0-9_]{0,53}", key) and key not in pending, "Invalid or repeated claim ID")
        check(c["kind"] in RIGOROUS | OTHER and nonempty(c["statement"]) and strings(c["depends"])
              and len(set(c["depends"])) == len(c["depends"]), f"Incomplete claim {key}")
        check((nonempty(c.get("proof")) if c["kind"] in RIGOROUS else c.get("proof") == ""),
              f"Check the proof status of {key}")
        check(not tone.has_em_dash(c["statement"]) and not tone.has_em_dash(c.get("proof", "")),
              f"Do not use em dashes (— or ---) in claim {key}")
        pending[key] = c
    ordered = {}
    while pending:
        ready = [k for k, c in pending.items() if set(c["depends"]) <= ordered.keys()]
        check(ready, "Cycle or unknown dependency in " + ", ".join(pending))
        for k in ready:
            c = pending.pop(k)
            parents = [ordered[p] for p in c["depends"]]
            speculative = c["kind"] in {"conjecture", "heuristic"} or any(p["speculative"] for p in parents)
            check(not speculative or c["kind"] not in RIGOROUS, f"Unproved dependency of {k}")
            ordered[k] = dict(c, speculative=speculative,
                              revision=fingerprint([c, [p["revision"] for p in parents]]))
    return ordered


def numerical(job, folder, *, data=None):
    """Generated code stays inside the existing disposable numerical worker."""
    from .. import numerics
    n, labels, src = job["n"], job["metrics"], job["source"]
    check(type(n) is int and 2 <= n <= 512 and isinstance(labels, dict) and 1 <= len(labels) <= 12
          and all(nonempty(v) and re.fullmatch("[a-z][a-z0-9_]*", k) for k, v in labels.items())
          and nonempty(src) and len(src) < 48000, "Invalid investigation")
    seed = int(fingerprint(job)[:8], 16)
    record = dict(job=job, seed=seed, runtime=numerics.engine()[1])
    write(folder / "plan.json", record)
    kwargs = {} if data is None else {"data": data}
    rows = numerics.execute(src, n, seed, seconds=15, **kwargs)
    check(rows == numerics.execute(src, n, seed, seconds=15, **kwargs), "Numerical replay mismatch")
    result = numerics.summarize(rows, job, n)
    draws = numerics.draw_summary(rows)
    if draws:
        result["details"].update(draw_summary=draws, draw_scope=(
            "Empirical percentiles of nonconstant aggregate replicates with linear interpolation. "
            "Treat the endpoints as a percentile bootstrap interval only for a valid bootstrap design. "
            "approximate_95 describes precision of a Monte Carlo mean."))
    write(folder / "observations.json", dict(rows=rows, summary=result))
    return dict(labels=labels, result=result, scope="Diagnostic only, no theorem follows.")


def explore(session, packet, folder, prior, feedback, execute, mature=False, memory=None):
    base = dict(packet, previous=prior, objections=feedback, mature=mature, execute=execute)
    lean_ext = (getattr(session, "mode", None) == "mixed" and agents.routing_profile(getattr(session, "cfg", None)) == "lean-external")
    def branch(lens):
        if lean_ext:
            model = ("astra-math" if lens in (LENSES[3], LENSES[8]) else
                     "opus" if lens == agents.MATH_CONNECTION else "neon")
        else:
            model = "astra-math"
            if agents.GEMINI_SELECTIVE and lens == agents.MATH_CONNECTION:
                model = agents.IDEATOR
            elif lens == LENSES[7]:
                model = agents.IMPLEMENTER
        from .. import goal_data
        task = dict(base, lens=lens, scope_review=companions.context(memory))
        public = execute and lens == LENSES[7] and goal_data.available(
            getattr(session,"cfg",{}), getattr(session,"mode",None))
        if public:
            task["public_catalogue"] = goal_data.inventory(session.cfg)
        proposal = session.ask("branch", task, model=model)
        check(all(nonempty(proposal.get(k)) for k in ("direction", "statement", "work", "obstacle", "test", "impact")),
              "Incomplete exploratory branch")
        test = proposal.pop("numerical", None)
        if public and proposal.get("public") is not None:
            proposal.update(goal_data.journal(session, folder, proposal["test"], proposal["public"]))
        elif test:
            target = folder / f"test-{LENSES.index(lens)}"
            write(target / "proposal.json", test)
            try:
                proposal["diagnostic"] = numerical(test, target) if execute and lens == LENSES[7] else "Not executed"
            except (Stop,KeyError,ValueError,TypeError) as exc:
                if not getattr(session,"tracker",None):
                    raise
                proposal["diagnostic"] = "Failed diagnostic, no evidence. " + str(exc)[:180]
                session.tracker.event("diagnostic-failure",agent=lens,error=str(exc)[:180])
                write(target/"failure.json",dict(error=proposal["diagnostic"]))
        inv_model = ("opus" if lens == LENSES[3] else "neon") if lean_ext else None
        detailed = session.ask("investigate", dict(base, proposal=proposal, lens=lens), model=inv_model)
        check(all(type(detailed[k]) is int and 1 <= detailed[k] <= 5 for k in ("impact", "fit"))
              and all(nonempty(detailed[k]) for k in ("work", "risk", "implication")), "Missing investigation")
        return dict(proposal=proposal, assessment=detailed)

    lenses = (LENSES[3], LENSES[4], LENSES[8]) if mature else LENSES
    branches = parallel(lenses, branch)
    ranked = sorted(branches, key=lambda k: branches[k]["assessment"]["impact"] +
                    branches[k]["assessment"]["fit"], reverse=True)
    write(folder / "branches.json", dict(ranked=ranked, branches=branches))
    locked = any(packet.get(k) for k in ("focus","editor_test","repair_only"))
    protected = [k for k in lenses if k in (LENSES[3],LENSES[8])]
    question = dict(original=packet.get("question"),thesis=(prior or {}).get("thesis"),
                    objections=feedback,focus=packet.get("focus"),editor_test=packet.get("editor_test"))
    request = companions.task("mathematical-physics",question,branches,memory,protected,locked or mature)
    scope = (dict(events={},state=memory or {}) if locked else companions.journal(session,folder,request))
    active = companions.eligible(branches,scope)
    synthesis = session.ask("synthesis", dict(base, ranked=[k for k in ranked if k in active],
                             branches=active, scope_review=companions.findings(scope)))
    check(type(synthesis["ready"]) is bool and all(nonempty(synthesis[k]) for k in
          ("thesis", "selection", "deferred", "next", "reason")), "Incomplete synthesis")
    claims = graph(synthesis["claims"])
    synthesis["diagnostics"] = {k: b["proposal"]["diagnostic"] for k,b in active.items()
                                if isinstance(b["proposal"].get("diagnostic"), dict)}
    if not any(c["kind"] in RIGOROUS for c in claims.values()):
        synthesis["ready"] = False
    write(folder / "synthesis.json", synthesis)
    write(folder / "graph.json", claims)
    return synthesis, claims


def audit(session, packet, claims, folder, article=None):
    def referee(lens):
        data = dict(packet, lens=lens, claims=claims)
        if article:
            data.update(article=article)
        return scientific_audit(session, data, claims=claims)
    roles = ["rigor", "physics", "novelty"] + (["exposition"] if article else [])
    reports = parallel(roles, referee)
    write(folder / "referees.json", reports)
    return reports
