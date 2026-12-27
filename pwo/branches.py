"""Parallel investigations with private histories and a single research question."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json

from . import ambition, datasets
from .common import check, read, strings, write

NAMES = ("mechanism", "rival", "transfer")
FIELDS = ("title", "hypothesis", "payoff", "work", "objection", "test", "falsifier")


def _anchored(row, results):
    keys = row["anchors"]
    check(strings(keys) and keys and set(keys) <= results.keys(), "Unknown research evidence")


def validate_branch(row, task):
    ambition.validate(row, FIELDS, ("status", "data", "anchors"), 340)
    _anchored(row, task["results"])
    check(row["status"] in ("ACTIVE", "NEEDS_DATA", "EXHAUSTED"), "Invalid branch status")
    validate_data(row["data"], task["catalog"])
    if task["own_history"]:
        check(row["work"].strip().casefold() != task["own_history"][-1]["work"].strip().casefold(),
              "Research branch repeated its previous work")


def validate_data(data, catalog):
    ambition.validate(data, ("source", "use"), ("kind", "id"), 120)
    check(data["kind"] in ("PUBLIC", "ACCESS", "REUSE") and isinstance(data["id"], str)
          and (not data["id"] or data["kind"] == "PUBLIC" and data["id"] in catalog),
          "Invalid dataset request")


def validate_story(row, reports, results):
    ambition.validate(row, ("question", "observed", "thesis", "conflict", "test", "reversal"),
                      ("anchors", "roles"), 350)
    _anchored(row, results)
    roles = row["roles"]
    check(isinstance(roles, dict) and roles.keys() == reports.keys(), "Account for each branch")
    for item in roles.values():
        ambition.validate(item, ("why",), ("role",), 100)
        check(item["role"] in ("CORE", "SUPPORT", "RIVAL", "PARK"), "Invalid branch disposition")
    check(sum(item["role"] == "CORE" for item in roles.values()) == 1, "Select one core branch")


def _cached(folder, fingerprint, role, task, route, ask, validate):
    # A failed sibling must not cost another successful call on resume.
    key = sha256(json.dumps([fingerprint, role, route, task], sort_keys=True).encode()).hexdigest()
    path = folder / (key + ".json")
    if path.exists():
        result = read(path)
        validate(result)
    else:
        result = ask(role, route, task)
        validate(result)
        write(path, result)
    return result


def investigate(root, config, history, packet, ask, key, live):
    cfg = config.get("exploration", {})
    count = cfg.get("branches", 3)
    check(type(count) is int and count in (2, 3), "Use two or three research branches")
    shared = {k: packet[k] for k in ("round", "brief", "limitations", "question", "context",
                                     "references", "results", "fresh")}
    folder = root / "exploration" / "work"
    catalog = datasets.catalog(config)
    article = ""
    if cfg.get("manuscript"):
        base = (root / "inputs").resolve()
        path = (base / cfg["manuscript"]).resolve()
        check(path.parent == base and path.suffix in (".tex", ".txt", ".md") and path.stat().st_size <= 150_000,
              "Use an excerpt of at most 150 kB from inputs")
        article = path.read_text(encoding="utf-8-sig")
    names = NAMES[:count]

    def work(name):
        prior = [r["branches"][name] for r in history[-2:] if name in r.get("branches", {})]
        phase = "discover" if not prior else ("attack" if len(history) % 2 else "refine")
        task = dict(shared, branch=name, phase=phase, own_history=prior, manuscript=article, catalog=catalog)
        if name == "transfer" and history and history[-1].get("applications"):
            app = history[-1]["applications"]
            task["application_leads"] = app["selected"]
            task["application_question"] = app["review"]["next"]
        return _cached(folder, key, "branch", task, name, ask, lambda r: validate_branch(r, task))

    with ThreadPoolExecutor(max_workers=count) as pool:
        reports = dict(zip(names, pool.map(work, names)))
    check(len({r["hypothesis"].strip().casefold() for r in reports.values()}) == count,
          "Branches collapsed onto the same hypothesis")
    downloads = datasets.requested(config, reports, live)
    task = dict(shared, branches=reports, previous_story=history[-1].get("synthesis") if history else None,
                data_status={k: v["status"] for k, v in downloads.items()})
    story = _cached(folder, key, "synthesis", task, "synthesis", ask,
                    lambda s: validate_story(s, reports, shared["results"]))
    return dict(branches=reports, synthesis=story, datasets=downloads)


def guard(packet, decision):
    """A viable branch gets a chance to attack its premise before any stop."""
    active = [name for name, r in packet["branches"].items()
              if packet["synthesis"]["roles"][name]["role"] != "PARK" and r["status"] != "EXHAUSTED"]
    if decision["verdict"] == "EXPLORE":
        return
    reason = None
    if packet["round"] == 1:
        reason = "Stress-test the independent directions before consolidating."
    elif any(packet["branches"][k]["status"] == "ACTIVE" for k in active):
        reason = "A coherent branch still has analytical work to do."
    elif active and decision["stop"]:
        reason = "A coherent branch still needs an offline test."
    if reason:
        decision["guards"].append(reason)
        decision.update(verdict="EXPLORE", stop=None)
        if not decision["selected"]:
            s = packet["synthesis"]
            decision.update(selected_id="synthesis", selected=dict(show=s["thesis"], payoff=s["question"],
                            test=s["test"], falsifier=s["reversal"], anchors=s["anchors"], lead="",
                            fit="PURSUE", why=s["conflict"], oral_case=False))


def report(history):
    last = history[-1]
    s = last["synthesis"]
    lines = ["# " + s["question"], "", "## Proposed contribution", "", s["thesis"], "",
             "## Observed evidence", "", s["observed"], "", "## Competing explanations", "",
             s["conflict"], "", "## Decisive test", "", s["test"], "", s["reversal"], "",
             "## How the ideas fit together", ""]
    for name, item in s["roles"].items():
        lines += [f"**{name.title()} · {item['role']}**  ", item["why"], ""]
    lines += ["[Real-world applications](applications.md) · [Research decision and next action](brief.md)", "",
              "Branch calculations are provisional. Only the registered observations are measurements."]
    for row in reversed(history):
        if not row.get("branches"):
            continue
        lines += ["", f"## Round {row['round']}", "", row["synthesis"]["thesis"], ""]
        for name, b in row["branches"].items():
            d = b["data"]
            lines += [f"### {name.title()} · {b['title']}", "", b["hypothesis"], "", b["payoff"], "",
                      "**Analysis**", "", b["work"], "", "**Strongest objection**", "", b["objection"],
                      "", "**Test and falsifier**", "", b["test"], "", b["falsifier"], "",
                      "**Existing data · " + d["kind"] + "**", "", d["source"], d["use"], "",
                      "Evidence · " + ", ".join(f"{k} = {row['results'][k]['display']}" for k in b["anchors"]), ""]
        for name, rec in row["datasets"].items():
            lines += [f"- {name} · {rec['status']} · {rec.get('reason', rec.get('citation', ''))}"]
        if any(b["data"]["kind"] == "ACCESS" for b in row["branches"].values()):
            lines += ["", "For restricted archives, sign in locally or provide a manually downloaded "
                      "file. Keep keys and credentials out of chat and project files."]
    return "\n".join(lines) + "\n"


def fixture(role, task):
    if role == "synthesis":
        roles = {"mechanism": dict(role="CORE", why="Shared access defines the decision to certify."),
                 "rival": dict(role="RIVAL", why="Discovery time alone could explain the difference."),
                 "transfer": dict(role="PARK", why="Revisit transfer after testing the mechanism.")}
        return dict(question="When is resolving a tie unnecessary?", anchors=["joint", "leaf"],
                    observed="Mean costs differ at equal completion.",
                    thesis="Shared access may eliminate the need to rank contenders.",
                    conflict="Earlier discovery can also lower cost.",
                    test="Match discovery histories and change reachability.",
                    reversal="If the effect disappears, investigate discovery instead.",
                    roles={k: roles[k] for k in task["branches"]})
    name = task["branch"]
    title, hypothesis, work = {
        "mechanism": ("Shared access", "One action reaching both leaders could avoid ranking them.",
                      "With two tied leaves and a common action, either winner leaves that action optimal."),
        "rival": ("Discovery order", "Earlier discovery alone could explain the reported savings.",
                  "A discovery delay of 111.23 evaluations would explain the entire mean cost gap."),
        "transfer": ("Routing", "Alternate routes to a common goal could reduce planning cost.",
                     "Two paths to the same optimum give equal utility despite distinct intermediate states.")
    }[name]
    change = dict(discover="Consider the simplest case.", attack="A third contender could defeat this.",
                  refine="Condition on ruling out every outside contender.")[task["phase"]]
    return dict(title=title, hypothesis=hypothesis, work=work+" "+change, anchors=["joint", "leaf"],
                test="Compare matched instances.", payoff="Predict when ranking is wasted work.",
                objection="Discovery is uncontrolled.", falsifier="No effect after matching.",
                status="NEEDS_DATA", data=dict(kind="REUSE", source="DAG-Cert results",
                                                use="Check existing search traces.", id=""))
