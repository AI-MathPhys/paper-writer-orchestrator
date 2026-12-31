"""Scientific triage shared by the three publication tracks.

The host classifies an investment before dispatch. Track-specific scientific
reviews retain the authority to block it or require stronger evidence.
"""
from .common import check


ML = "machine-learning"
MATH = "mathematical-physics"
NATURE = "nature-portfolio"
ML_TARGET = "Spotlight or oral"
TIERS = ("BELOW_ACCEPTANCE", "ACCEPTANCE", "STRONG_ACCEPTANCE", "SPOTLIGHT", "ORAL")


def investment(test, gain, stop, *, blocker=False, headline=False, separate=False,
               discovery=False, feasible=True, remaining=None, repeated=False, cost=None):
    """Assess the marginal contribution of one test, without invented probabilities.

    A core defect can never be retired by declaring the optional budget spent.
    Repeated, infeasible repairs remain open for a different remedy.
    """
    if blocker:
        kind, value = "CORE_REPAIR", "ESSENTIAL"
    elif separate:
        kind, value = "INDEPENDENT", "SEPARATE_PAPER"
    elif headline:
        kind, value = "HEADLINE", "HIGH"
    elif discovery:
        kind, value = "DISCOVERY", "UNCERTAIN"
    else:
        kind, value = "INCREMENTAL", "LOW"
    if kind == "INDEPENDENT":
        disposition = "ARCHIVE"
    elif kind == "INCREMENTAL":
        disposition = "DEFER"
    elif not feasible:
        disposition = "NEEDS_EVIDENCE"
    elif repeated:
        disposition = "CHANGE_TEST"
    elif not blocker and remaining is not None and remaining <= 0:
        disposition = "DEFER"
    else:
        disposition = "REPAIR" if blocker else "TEST"
    return dict(kind=kind, expected_value=value, disposition=disposition,
                test=test, gain=gain, stop_condition=stop, cost=cost, remaining=remaining)


def actionable(item):
    return item["disposition"] in ("TEST", "REPAIR")


def no_progress(history, limit):
    """A missing verdict, quota pause or interrupted call never counts as a failed test."""
    check(type(limit) is int and limit >= 2, "Require multiple failed attempts")
    return len(history) >= limit and all(row.get("progress") is False for row in history[-limit:])


def assessment(track, verdict, *, mode="", target=None, tier=None, recommended=None,
               blockers=(), reviewed=False, next_round=None, reason="", achieved=None):
    """Record independent judgments. Never infer a venue rating from a passing chair."""
    check(track in (ML, MATH, NATURE), "Unknown supervision track")
    check(tier is None or tier in TIERS, "Unknown impact tier")
    if track == ML:
        target = target or ML_TARGET
    live = mode in ("mixed", "live")
    if mode in ("fixture", "example"):
        validity = "EXAMPLE"
    elif blockers:
        validity = "OPEN_ISSUES"
    elif reviewed:
        validity = "PANEL_PASS" if live else "ADVISORY_ONLY"
    else:
        validity = "UNASSESSED"

    ready = {"ACCEPT_FOR_SUBMISSION", "READY_FOR_AUTHOR_REVIEW", "AUTOMATED_REVIEW_COMPLETE"}
    if verdict in ready and validity == "PANEL_PASS":
        readiness = verdict
    elif verdict in ("REVISE_MANUSCRIPT", "REVISE", "REPAIR", "LEAN_PENDING"):
        readiness = "REVISIONS_REQUIRED"
    elif verdict in ("ADVANCE", "CONSOLIDATE", "CONSOLIDATED", "SCREENED", "DRAFT"):
        readiness = "PRE_MANUSCRIPT"
    elif verdict in ("WAIT", "NEEDS_EVIDENCE", "PAUSED", "PAUSE", "STALLED"):
        readiness = "ON_HOLD"
    elif verdict in ("EXPLORE", "REFRAME", "PIVOT_TO_RESEARCH"):
        readiness = "RESEARCH"
    else:
        readiness = "UNCONFIRMED"

    if not live:
        ambition = "ADVISORY_ONLY" if mode == "codex-only" else "UNASSESSED"
    elif track == ML and tier:
        ambition = "TARGET_SUPPORTED" if tier in ("ORAL", "SPOTLIGHT") else "BELOW_TARGET"
        if achieved is False and ambition == "TARGET_SUPPORTED":
            ambition = "UNRESOLVED"
    elif recommended and target and recommended != target:
        ambition = "ALTERNATIVE_VENUE"
    elif achieved is True:
        ambition = "TARGET_SUPPORTED"
    elif achieved is False:
        ambition = "UNRESOLVED"
    else:
        ambition = "UNASSESSED"
    return dict(version=1, track=track, action=verdict, validity=validity, readiness=readiness,
                ambition=ambition, target=target, recommended=recommended, tier=tier,
                next_round=next_round, reason=reason)


def lines(record):
    """Public-facing Markdown. An old record has no implied assessment."""
    if not record:
        return []
    def label(value):
        return value.replace("_", " ").lower()
    out = ["", "## Scientific supervision", "",
           "- Scientific validity · " + label(record["validity"]),
           "- Manuscript readiness · " + label(record["readiness"]),
           "- Scientific ambition · " + label(record["ambition"])]
    for key, title in (("target","Target"), ("tier","Panel assessment"), ("recommended","Journal fit")):
        if record.get(key):
            out.append("- " + title + " · " + record[key])
    for reviewer, rating in record.get("tier_votes", {}).items():
        out.append(f"- {reviewer} · {label(rating)}")
    item = record.get("next_round")
    if item:
        out += ["", "### Value of another round", "",
                f"{label(item['kind']).capitalize()} · {label(item['expected_value'])} · "
                f"{label(item['disposition'])}", "",
                item["gain"], "", "**Test** · " + item["test"], "",
                "**Stopping condition** · " + item["stop_condition"]]
        if item.get("cost"):
            out.extend(["", "**Estimated cost** · " + label(item["cost"])])
    elif record.get("reason"):
        out.extend(["", record["reason"]])
    return [*out, ""]
