"""A core objection can reopen research. An optional extension gets one attempt."""
from .. import supervision
from ..common import check, nonempty, read, strings, write
from .research import RIGOROUS


def initial(prior):
    """Persist across reviews and restarts. A changed input signature has no prior."""
    if "agenda" in prior:
        return prior["agenda"]
    # A pre-policy challenge is an outstanding assignment, never a retroactive pass.
    old = (prior.get("synthesis") or {}).get("challenge") or {}
    active = None
    if prior.get("verdict") == "EXPLORE" and old.get("decision") == "EXPLORE":
        active = dict(question=old["opportunity"], test=old["test"], criterion=old["test"],
                      origin=prior["cycle"], legacy=True)
    return dict(active=active, completed=None, follow_ups=[])


def research_input(previous, plan, objections):
    """Separate the active assignment from proposals archived in earlier reviews."""
    if not previous or plan["active"]:
        return previous, False
    verdict = previous.get("challenge") or {}
    repair = bool(objections and (verdict.get("action") == "repair" or
                                  verdict.get("decision") == "CONSOLIDATE"))
    if not verdict:
        return previous, repair
    # Preserve full receipts on disk. Downstream branches used to interpret the
    # previous opportunity and test as instructions even after consolidation.
    core = {k: v for k, v in verdict.items() if k not in ("opportunity", "test")}
    return dict(previous, challenge=core), repair


def validate(role, task, answer):
    def fields(obj, *keys):
        check(isinstance(obj, dict) and all(nonempty(obj.get(k)) for k in keys),
              "Expected nonempty " + ", ".join(keys))
    if role == "opportunity":
        fields(answer, "question", "test", "criterion", "falsifier", "change", "reason")
        for k in ("feasible", "coherent", "untested"):
            check(type(answer.get(k)) is bool, "Expected boolean " + k)
        check(answer["change"] in ("title", "abstract", "reader", "none"),
              "Specify title, abstract, reader, or none")
        if answer["change"] != "none":
            fields(answer, "before", "after")
            check(answer["before"].strip() != answer["after"].strip(), "Show a substantive change")
        return
    fields(answer, "reason", "evidence")
    check(type(answer["progress"]) is bool, "Use a boolean for progress")
    check(isinstance(answer["blockers"], list), "Expected list of core blockers")
    claims = {c["id"]:c for c in task["synthesis"]["claims"]}
    for b in answer["blockers"]:
        fields(b, "kind", "claim", "evidence", "repair")
        check(b["kind"] in ("proof", "prior_work", "physical_scope"), "Invalid core blocker type")
        check(b["claim"] == "headline" or b["claim"] in claims, "Unknown affected claim")
    result = answer["result"]
    allowed = ("met", "refuted", "unresolved") if task["focus"] else ("none",)
    check(result in allowed, "Assess the assigned test using " + ", ".join(allowed))
    if task["focus"]:
        fields(answer, "assessment")
        ids = answer["support"]
        check(strings(ids) and all(k in claims for k in ids), "Identify existing supporting claims")
        if result == "met":
            check(any(claims[k]["kind"] in RIGOROUS for k in ids),
                  "A successful extension requires a proved result in the submitted graph")


def decide(plan, synthesis, critique, proposal, origin):
    """The opportunity reviewer never votes on scientific readiness."""
    focus, completed = plan["active"], plan["completed"]
    pending = list(plan["follow_ups"])
    if focus:
        completed = dict(focus, result=critique["result"], assessment=critique["assessment"],
                         support=critique["support"], evaluated=origin)
        if completed["result"] == "unresolved":
            pending.append(completed)
    active = None
    blockers = critique["blockers"]
    if blockers:
        action = "repair"
        reason = " ".join(f"{b['claim']} ({b['kind']}) {b['evidence']} {b['repair']}" for b in blockers)
        investment = supervision.investment(reason, "Resolve a defect in the central claim.",
            "Recheck the affected result and its dependencies.", blocker=True)
    elif not synthesis["ready"]:
        action, reason = "develop", synthesis["next"]
        investment = supervision.investment(reason, synthesis.get("thesis", critique["reason"]),
            "Return the revised argument to the independent challenger.", discovery=True)
    else:
        candidate = dict(proposal, origin=origin)
        investment = supervision.investment(
            proposal.get("test",""), proposal.get("after") or proposal.get("reason",""),
            proposal.get("criterion",""), headline=proposal["change"] != "none",
            feasible=proposal["feasible"], separate=not proposal["coherent"],
            repeated=not proposal["untested"], remaining=0 if completed else 1)
        if supervision.actionable(investment):
            active, action = candidate, "focus"
            reason = (f"One focused round. {candidate['question']} Test. {candidate['test']} "
                      f"Success requires {candidate['criterion']} Falsifier. {candidate['falsifier']}")
        else:
            pending.append(candidate)
            action, reason = "consolidate", critique["reason"]
    return dict(active=active, completed=completed, follow_ups=pending, investment=investment), action, reason


def challenge(session, packet, last, feedback, history, folder, plan):
    branches = read(folder / "branches.json")["branches"]
    rivals = {k:dict(direction=b["proposal"]["direction"], assessment=b["assessment"])
              for k,b in branches.items()}
    if (folder/"companions.json").exists():
        from .. import companions
        review = read(folder/"companions.json")
        rivals = companions.eligible(rivals,review)
        packet = dict(packet,scope_review=companions.findings(review))
    request = dict(packet, previous=history[-4:], objections=feedback, synthesis=last,
                   rivals=rivals, focus=plan["active"])
    critique = session.ask("challenge", request, model="astra-math")
    write(folder/"core-review.json", critique)
    proposal = None
    if last["ready"] and not critique["blockers"]:
        proposal = session.ask("opportunity", dict(request, result=critique["result"],
                               completed=plan["completed"]), model="astra-math")
        write(folder/"opportunity.json", proposal)
    tracker = session.tracker
    origin = f"{tracker.cycle}.{tracker.round}"
    plan, action, reason = decide(plan, last, critique, proposal, origin)
    verdict = dict(decision="CONSOLIDATE" if action=="consolidate" else "EXPLORE",
                   action=action, reason=reason, progress=critique["progress"], evidence=critique["evidence"],
                   result=critique["result"], blockers=critique["blockers"],
                   opportunity=proposal["question"] if proposal else "", test=proposal["test"] if proposal else "")
    write(folder/"agenda.json", plan)
    write(folder/"challenge.json", verdict)
    if action != "consolidate":
        last.update(ready=False, next=reason)
    last["challenge"] = verdict
    write(folder/"synthesis.json", last)
    tracker.event("challenge", verdict=verdict["decision"], reason=reason, action=action,
                  evidence=critique["evidence"], result=critique["result"],
                  opportunity=verdict["opportunity"], test=verdict["test"],
                  criterion=proposal["criterion"] if proposal else "", follow_ups=len(plan["follow_ups"]))
    return plan
