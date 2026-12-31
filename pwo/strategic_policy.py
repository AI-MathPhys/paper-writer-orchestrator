"""Deterministic allocation of exploratory effort from independent scientific judgments."""
from statistics import median

from . import agents, supervision, team
from .applications import _key
from .common import check, nonempty, slug, strings

ROLES = {"ambition":"astra", "consolidation":"opus", "coherence":"astra", "investment":agents.RECONSTRUCTOR}
TIERS = supervision.TIERS
SCOPES = {"CORE", "EXTENSION", "WILDCARD", "SPINOFF", "DISTRACTION"}
VALUES = ("NONE", "LOW", "MODERATE", "HIGH", "TRANSFORMATIVE")
COSTS = ("LOW", "MEDIUM", "HIGH")
LIMIT = 5


def _anchored(row, packet):
    keys = row.get("anchors")
    check(strings(keys) and keys and set(keys) <= packet["evidence"].keys(), "Anchor the assessment to measured studies")


def specialist(row, role, packet):
    _anchored(row, packet)
    check(nonempty(row.get("brief")) and isinstance(row.get("bets"), list)
          and len(row["bets"]) <= (3 if role == "ambition" else 2), "Invalid strategy brief")
    if role == "coherence":
        check(isinstance(row.get("placements"), dict) and row["placements"].keys() == packet["leads"].keys(),
              "Classify each outstanding lead")
        for item in row["placements"].values():
            check(item.get("scope") in SCOPES and nonempty(item.get("reason")), "Unclear scope")
    if role == "investment":
        check(isinstance(row.get("returns"), dict) and row["returns"].keys() == packet["evidence"].keys(),
              "Assess every completed study")
        for item in row["returns"].values():
            check(slug(item.get("family")) and item.get("value") in VALUES and nonempty(item.get("reason")),
                  "Unclear scientific return")
    for b in row["bets"]:
        check(isinstance(b,dict) and all(len(slug(b.get(k))) <= 32 for k in ("direction","domain","family"))
              and b.get("application") in packet["routes"] and b.get("scope") in SCOPES
              and type(b.get("value")) is int and 1 <= b["value"] <= 5 and b.get("cost") in COSTS
              and all(nonempty(b.get(k)) for k in ("why","test","rival","falsifier","positive","negative")),
              "Each strategy bet needs an available route, mechanism, comparison and falsifier")


def ballot(row, packet):
    _anchored(row, packet)
    check(row.get("tier") in TIERS and row.get("vote") in ("EXPLORE","CONSOLIDATE","WAIT","REFRAME")
          and all(type(row.get(k)) is bool for k in ("coherent","diminishing"))
          and all(nonempty(row.get(k)) for k in ("claim","risk","reason","stop_when")), "Incomplete strategy vote")
    funded = row.get("fund")
    check(strings(funded) and set(funded) <= packet["candidates"].keys() and len(set(funded)) == len(funded)
          and bool(funded) == (row["vote"] == "EXPLORE"), "Vote must identify specific funded bets")
    if row.get("reopen") is not None:
        change = row["reopen"]
        check(isinstance(change,dict) and change.get("evidence") in packet["new_evidence"]
              and nonempty(change.get("reason")), "An extension requires a new measured finding")


def returns(evidence, rows):
    """Count mechanisms once, preserving a later change of understanding on a repeated test."""
    unique = {}
    for key in evidence:
        item = rows[key]
        family = _key(item["family"])
        value = VALUES.index(item["value"])
        if family not in unique or value >= 3:
            unique.pop(family, None)
            unique[family] = key
    recent = list(unique.values())[-6:]
    return dict(distinct=len(unique), recent=recent,
                trigger=len(unique) >= 12 and all(VALUES.index(rows[k]["value"]) < 3 for k in recent))


def shortlist(packet, briefs):
    spent = {_key(s["direction"]) for s in packet["history"]}
    tests = {_key(s["test"]) for s in packet["history"]}
    out, backlog = {}, {}
    placements = briefs["coherence"]["placements"]
    for k, item in placements.items():
        if item["scope"] == "SPINOFF":
            backlog[k] = dict(packet["leads"][k], reason=item["reason"])
    for role in ROLES:
        for i, idea in enumerate(briefs[role]["bets"], 1):
            b = dict(idea)
            key = b["direction"]
            if key in placements:
                b["scope"] = placements[key]["scope"]
            if b["scope"] == "SPINOFF":
                backlog[key] = b
            if (b["scope"] in ("SPINOFF","DISTRACTION") or _key(key) in spent or _key(b["test"]) in tests
                    or packet["leads"].get(key, {}).get("phase","QUEUED") != "QUEUED"):
                continue
            out[f"{role}_{i}"] = b
    return out, backlog


def decide(packet, votes, *, milestone=False, skipped=None):
    panel = team.MILESTONE_PANEL if milestone else team.TRIO
    check(team.matches(panel,votes,skipped or {}), "Require a vote from every active strategy reviewer")
    for row in votes.values():
        ballot(row,packet)
    rows = list(votes.values())
    tier = int(median(TIERS.index(v["tier"]) for v in rows))
    coherent = sum(v["coherent"] for v in rows) >= 2
    diminishing = sum(v["diminishing"] for v in rows) >= 2
    ready = sum(v["coherent"] and TIERS.index(v["tier"]) >= 3 for v in rows) >= 2
    challenge = packet["challenge"]
    active = ready or challenge["started"]
    reopen = next((k for k in packet["new_evidence"]
                   if sum((v.get("reopen") or {}).get("evidence")==k and v["vote"]=="EXPLORE"
                          for v in rows) >= 2), None)
    remaining = max(0, LIMIT - challenge["spent"])
    extension = None
    if active and not remaining and reopen:
        extension, remaining = reopen, 1
    size = min(remaining, 2) if active else (5 if tier <= 1 else 4)
    floor = 5 if active else (4 if tier==2 else 3)
    ranked = []
    investments = {}
    repairs = []
    for k,b in packet["candidates"].items():
        support = [v["fund"].index(k) for v in rows if k in v["fund"]]
        # The specialist contract reserves level 3 for a real blocker. A
        # second independent vote is required to override diminishing returns.
        repair = b["scope"] == "CORE" and b["value"] == 3 and len(support) >= 2
        item = investments[k] = supervision.investment(
            b["test"], b["positive"], b["falsifier"], cost=b["cost"], blocker=repair,
            headline=b["value"] >= 4 and b["scope"] not in ("DISTRACTION", "WILDCARD"),
            discovery=b["value"] >= 3 and b["scope"] != "DISTRACTION",
            separate=b["scope"] == "SPINOFF", remaining=remaining if active else None)
        if repair:
            repairs.append(k)
        if not supervision.actionable(item) or len(support) < (2 if active or tier>=2 else 1):
            continue
        if not repair and b["value"] < floor:
            continue
        if (active or not coherent) and b["scope"] == "WILDCARD":
            continue
        rank = (not repair, -len(support), -b["value"], sum(support), COSTS.index(b["cost"]), k)
        ranked.append((rank, k))
    selected = []
    occupied = set()
    for _, k in sorted(ranked):
        if repairs and k not in repairs:
            continue
        b = packet["candidates"][k]
        lane = "public_"+_key(b["domain"]) if b["application"]=="public" else (
            "theory" if b["application"]=="theory" else "primary")
        keys = {lane, "family_"+_key(b["family"]), "id_"+_key(b["direction"]), "test_"+_key(b["test"])}
        if b["scope"]=="WILDCARD":
            keys.add("wildcard")
        if len(selected) < size and not occupied.intersection(keys):
            selected.append(k)
            occupied.update(keys)
    # Confirmation measures a coherent claim. The final challenge keeps the higher bar.
    mature = sum(v["vote"]=="CONSOLIDATE" and v["coherent"]
                 and TIERS.index(v["tier"])>=2 for v in rows) >= 2
    exhausted = coherent and tier >= 2 and diminishing and not any(v["fund"] for v in rows)
    pending = packet["pending"]
    # A vote to investigate one more idea is compatible with diminishing
    # returns. Count the panel's judgment even when it still proposes bets.
    majority = sum(v["diminishing"] and v["coherent"] for v in rows) >= 2
    mature_record = (packet.get("previous_diminishing") or packet["saturation"]["trigger"]
                     or any(key.startswith("confirmation_") for key in packet["evidence"]))
    stop = majority and tier >= 2 and bool(mature_record) and not repairs
    if repairs and not selected:
        action, reason = "WAIT", "A core objection remains open. Supply new evidence before another challenge."
    elif stop:
        selected = []
        extension = None
        remaining = max(0, LIMIT - challenge["spent"])
        action = "WAIT" if pending else "CONSOLIDATE"
        reason = ("Finish the pending studies before confirmation." if pending else
                  "A coherent majority reports diminishing returns. Close discovery and consolidate the supported claim.")
    elif repairs:
        action, reason = "EXPLORE", "Resolve the supported core objections before investing in another extension."
    elif selected:
        action, reason = "EXPLORE", "Fund the named tests, then assess their realized scientific return."
    elif pending:
        action, reason = "WAIT", "Review the outstanding work before starting or retiring any direction."
    elif (mature or exhausted) and not ranked and not any(v["vote"]=="WAIT" for v in rows):
        action, reason = "CONSOLIDATE", "Confirm the coherent working claim before judging submission readiness."
    else:
        action, reason = "REFRAME", "Insufficient support to consolidate or fund a further test. Revisit the claim."
    phase = ("CONFIRMATION" if action=="CONSOLIDATE" else "FINAL_CHALLENGE" if active else
             "TARGETED" if tier>=2 else "OPEN")
    # Separate assessed value from what the panel actually authorized.
    for key, item in investments.items():
        if key not in selected and supervision.actionable(item):
            item["disposition"] = "HOLD" if key in repairs else "DEFER"
    next_item = investments[(selected or repairs)[0]] if selected or repairs else None
    supervision_record = supervision.assessment(
        supervision.ML, action, mode="live", tier=TIERS[tier], achieved=ready, blockers=repairs,
        reason=reason, next_round=next_item)
    return dict(action=action, reason=reason, tier=TIERS[tier], phase=phase, coherent=coherent,
                supervision=supervision_record, investments=investments,
                diminishing=diminishing, spotlight_ready=ready, funded=selected, extension=extension,
                challenge=dict(started=active, spent=challenge["spent"], available=remaining),
                saturation=packet["saturation"], pending=pending, close_exploration=stop)
