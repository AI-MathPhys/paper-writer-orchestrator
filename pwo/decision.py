"""The chair proposes. These rules determine what can advance."""
from . import opportunity, policy, supervision
from .common import check, nonempty, strings
from .agents import GEMINI_SELECTIVE, PANEL

ACCEPT = "ACCEPT_FOR_SUBMISSION"
REVISE = "REVISE_MANUSCRIPT"
PIVOT = "PIVOT_TO_RESEARCH"


def audit(role, review, references, proofs):
    review = policy.filter_report(review)
    check(review["verdict"] in {"PASS", "BORDERLINE", "REJECT"}, f"{role} verdict")
    check(type(review["score"]) is int and 1 <= review["score"] <= 10, f"{role} score")
    check(strings(review["blockers"]) and strings(review["challenges"])
          and len(review["challenges"]) >= 2, f"{role} challenges")
    check(isinstance(review["claims"], list) and review["claims"] and all(
        nonempty(row["claim"]) and nonempty(row["evidence"]) for row in review["claims"]),
        f"{role} claim trace")
    blockers = list(review["blockers"])
    if role == "novelty":
        check(set(review["citations"]) == set(references), "Incomplete citation audit")
        for key, record in review["citations"].items():
            check(nonempty(record["location"]), f"Missing citation location for {key}")
            if record["status"] != "supported":
                blockers.append(f"Resolve citation support for {key} at {record['location']}")
    if role == "theory":
        check(set(review["proofs"]) == set(proofs), "Incomplete proof ledger")
        for key, row in review["proofs"].items():
            check(nonempty(row["test"]), f"Missing counterexample attempt for {key}")
            if row["status"] != "valid":
                blockers.append(f"Resolve proof {key}. {row['test']}")
    if role == "empirical":
        visual = review["visual"]
        if isinstance(visual, dict):
            check(strings(visual["findings"]) and visual["findings"], "Missing visual findings")
            review = dict(review, pdf_checked=visual.get("pdf_checked"),
                          visual="\n".join(visual["findings"]), pages=visual.get("pages_inspected"))
        check(nonempty(review["visual"]), "Missing page inspection")
        if review.get("pdf_checked") is not True:
            blockers.append("Inspect rendered pages alongside the source.")
    return dict(review, blockers=list(dict.fromkeys(blockers)),
                verdict="REJECT" if blockers else review["verdict"])


def validate_proposal(proposal, previous):
    proposal = policy.filter_report(proposal)
    check("tier" not in proposal or proposal["tier"] in supervision.TIERS, "Invalid scientific ambition rating")
    check(proposal["verdict"] in {ACCEPT, PIVOT} and nonempty(proposal["reason"])
          and strings(proposal["tasks"]) and len(proposal["tasks"]) <= 3
          and isinstance(proposal["resolved"], dict), "Invalid chair response")
    check(proposal["verdict"] != PIVOT or proposal["tasks"], "A pivot needs a task")
    pending = policy.previous_work(previous).get("open", {})
    for key, proof in proposal["resolved"].items():
        check(key in pending and nonempty(proof["why"]) and nonempty(proof["path"]),
              "Untraceable closure request")
    return proposal


def decide(reviews, proposal, previous, current_hashes, cycle, mode, best, verified=False,
           editorial=None, *, prospect=None):
    proposal = validate_proposal(proposal, previous)
    reviews = {key: policy.filter_report(review) for key, review in reviews.items()}
    editorial = policy.previous_work({"editorial": editorial or {}})["editorial"]
    check(set(reviews) == set(PANEL), "Missing panel member")
    pending = policy.previous_work(previous).get("open", {})
    changed = {p for p, digest in current_hashes.items() if p.startswith("evidence/raw/")
               and previous.get("hashes", {}).get(p) != digest}
    closed = {}
    for key, proof in proposal["resolved"].items():
        if proof["path"] in changed:
            closed[key] = proof
            del pending[key]
    for role, review in reviews.items():
        for index, item in enumerate(review["blockers"], 1):
            if item not in pending.values():
                pending[f"{cycle}-{role}-{index}"] = item
    if proposal["verdict"] == PIVOT and not pending:
        for index, item in enumerate(proposal["tasks"], 1):
            pending[f"{cycle}-chair-{index}"] = item
    if opportunity.active(prospect):
        next_test = opportunity.task(prospect)
        if next_test not in pending.values():
            pending[f"{cycle}-oral-1"] = next_test

    score = sum(r["score"] for r in reviews.values())
    regression = score < best.get("score", 0)
    reasons = []
    if pending:
        reasons.append("Open blocking items")
    for role, row in reviews.items():
        if row["verdict"] != "PASS":
            reasons.append(f"Resolve the {role} review ({row['verdict']})")
    if regression:
        reasons.append("Panel score fell. Keep the previous draft.")
    if mode != "live":
        reasons.append("Independent model-family review required")
    if not verified:
        reasons.append("Run with --refresh to verify citation metadata online")
    if proposal["verdict"] != ACCEPT:
        reasons.append("Chair requested research")
    tasks = proposal["tasks"] or list(pending.values())[:3] or reasons[:3]
    if opportunity.active(prospect):
        reasons.append("A feasible test could materially strengthen the central claim.")
        tasks = list(dict.fromkeys([next_test, *tasks]))[:3]
    verdict = PIVOT if reasons else ACCEPT
    if editorial:
        reasons.append("Revise manuscript sections · " + ", ".join(editorial))
        if verdict == ACCEPT:
            verdict = REVISE
    votes = {role: row["votes"] for role, row in {**reviews, "chair": proposal}.items()
             if mode == "live" and "votes" in row}
    skipped = {role:row["skipped"] for role,row in {**reviews,"chair":proposal}.items()
               if role in votes and row.get("skipped")}
    # Keep the opportunity ledger and historical task order replayable. A
    # potential advance is distinct from a defect in the present result.
    defects = [task for key,task in pending.items() if "-oral-" not in key
               and not ("-chair-" in key and opportunity.active(prospect))]
    defects.extend(f"Resolve the {role} review." for role,r in reviews.items() if r["verdict"]!="PASS")
    item = None
    if defects:
        item = supervision.investment(defects[0], "Establish the scope of the claim under review.",
            "Resolve the objection with new evidence or narrow the claim.", blocker=True)
        # Pre-tier reports replay their original task order. In new hearings,
        # retain the extension in the open ledger while scheduling repairs first.
        if "tier" in proposal and opportunity.active(prospect):
            tasks = list(dict.fromkeys([*defects, *tasks]))[:3]
    elif opportunity.active(prospect):
        item = supervision.investment(next_test, prospect["payoff"], prospect["falsifier"], headline=True)
    assessment = supervision.assessment(
        supervision.ML, verdict, mode=mode, tier=proposal.get("tier"), blockers=defects, reviewed=verified,
        next_round=item, reason=proposal["reason"])
    if proposal.get("tier_votes"):
        assessment["tier_votes"] = proposal["tier_votes"]
    return {"cycle": cycle, "mode": mode, "score": score, "regression": regression,
            "supervision": assessment,
            **({"skipped":skipped} if skipped else {}),
            **({"selective_gemini": True} if mode == "live" and GEMINI_SELECTIVE else {}),
            "votes": votes, "opportunity": prospect,
            "verdict": verdict, "reason": proposal["reason"],
            "guards": reasons, "tasks": tasks if reasons else [], "open": pending,
            "closed": closed, "hashes": current_hashes, "editorial": editorial or {}}
