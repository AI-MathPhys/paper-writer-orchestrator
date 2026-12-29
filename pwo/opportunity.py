"""Keep one high-impact scientific opportunity visible across ML workflow stages."""
from . import agents, ambition, branches, embedded, policy
from .common import check, digest, read, strings, write

ROLE = "oral-opportunity"
TEXT = ("claim", "established", "prediction", "payoff", "rival", "test", "falsifier", "source", "why")
ROUTES = ("LEAD", "TABLE", "ARCHIVE", "SIMULATION", "ANALYSIS", "NONE")


def version():
    return digest(agents.SKILLS / "paper-oral-opportunity/SKILL.md")


def active(row):
    return bool(row and row["route"] != "NONE")


def validate(row, packet):
    ambition.validate(row, TEXT, ("anchors", "support", "route", "lead"), 260)
    anchors = row["anchors"]
    check(strings(anchors) and anchors and set(anchors) <= (
          packet["results"].keys() | packet.get("documents", {}).keys()), "Unknown opportunity evidence")
    check(row["support"] in ("THEORY", "PROXY", "DIRECT", "NEGATIVE")
          and row["route"] in ROUTES, "Invalid opportunity assessment")
    check(isinstance(row["lead"], str) and (row["lead"] in packet.get("available", {})
          if row["route"] == "LEAD" else row["lead"] == ""), "Invalid opportunity lead")
    check(row["route"] != "TABLE" or packet.get("data_schema"), "No pinned table for this test")
    return row


def assess(folder, packet, ask, mode):
    # Bind to the actual observations, profile and instructions. Never reuse another paper's opinion.
    key = [mode, version(), agents.MODELS["astra"]]
    return branches._cached(folder / "work", key, ROLE, packet, ROLE, ask,
                            lambda row: validate(row, packet))


def standalone(folder, source, packet, mode, retry=False):
    def ask(role, route, task):
        return agents.ask(role, source, task, "astra", retry)
    row = assess(folder, packet, ask, mode)
    write(folder / "oral-opportunity.json", row)
    return row


def manuscript(folder, snap, mode, retry=False):
    if mode == "fixture":
        return None
    text = policy.review_text(embedded.prose((snap / "paper/main.tex").read_text(encoding="utf-8")))
    # Leave room for the actual measurements on long imported manuscripts.
    if len(text) > 64000:
        text = text[:48000] + "\n[Excerpt omitted]\n" + text[-16000:]
    metrics = read(snap / "evidence/metrics.json")
    results = {k: [v["label"], v["raw"]] if isinstance(v, dict) and "label" in v and "raw" in v else v
               for k, v in metrics.items()}
    packet = dict(stage="manuscript", documents={"manuscript": text}, results=results)
    return standalone(folder / "reviews", snap, packet, mode, retry)


def task(row):
    return (f"{row['test']} Compare against {row['rival']} "
            f"Evidence needed · {row['source']} Falsifier · {row['falsifier']}")


def report(row):
    if not row:
        return []
    return ["", "## What could change the contribution", "", row["claim"], "", row["established"],
            "", "**Current support** · " + row["support"] + " · " + ", ".join(row["anchors"]),
            "", "**Potential impact**", "", row["prediction"], row["payoff"], "",
            "**Decisive comparison** · " + row["route"], "", row["test"], row["rival"],
            "", "**Evidence and falsifier**", "", row["source"], row["falsifier"], "", row["why"], ""]


def guard(decision, row, packet, previous=None):
    """A promising route outranks paperwork. Changing prose cannot retire a pending test."""
    attempts = [*packet.get("probes", []), packet.get("probe")]

    def repeated(status):
        return len(attempts) >= 2 and all(p and p.get("target") == "oral" and p["status"] == status
                                         for p in attempts[-2:])

    if active(previous):
        cited = set(row["anchors"])
        fresh = cited.intersection(packet["fresh"]) if packet["round"] > 1 else set()
        if previous["route"] in ("ARCHIVE", "TABLE"):
            # A new simulation or unrelated score cannot settle an application claim.
            fresh = row["support"] in ("DIRECT", "NEGATIVE") and any(
                {study["outcome"], study["baseline"]} <= cited and
                {study["outcome"], study["baseline"]} & fresh
                for study in packet.get("comparisons", {}).values())
        pilot = packet.get("pilot")
        targeted = (pilot and pilot["test"] == previous["test"] and pilot["route"] == previous["route"]
                    and pilot["outcome"] != "INCONCLUSIVE")
        if not (fresh or targeted or (repeated("BLOCKED") and previous["route"] == "ANALYSIS")):
            # Preserve the test while allowing newly available data to make it executable.
            if row["route"] != "TABLE" or previous["route"] != "ARCHIVE":
                row = previous
    decision["opportunity"] = row
    if not active(row):
        return
    lead = row["lead"] if row["lead"] in packet["available"] else ""
    if row["route"] == "ARCHIVE" and decision.get("lead") in packet["available"]:
        # Work through relevant registered observations while the archive is unavailable.
        decision.update(stop=None, oral_case=False, verdict="EXPLORE")
        decision["guards"].append("The archived comparison remains open while checking a registered lead.")
        return
    waiting = row["route"] == "ARCHIVE" and (repeated("NEEDS_DATA") or decision["verdict"] == "NEEDS_EVIDENCE")
    decision.update(stop=None, oral_case=False, verdict="NEEDS_EVIDENCE" if waiting else "EXPLORE",
                    selected_id="oral", lead=lead, selected=dict(show=row["prediction"], payoff=row["payoff"],
                    test=row["test"], falsifier=row["falsifier"], why=row["why"], anchors=row["anchors"],
                    lead=lead, fit="PURSUE", oral_case=False, rival=row["rival"], source=row["source"],
                    route=row["route"]))
    decision["guards"].append("The strongest feasible extension remains open. " + row["established"])
