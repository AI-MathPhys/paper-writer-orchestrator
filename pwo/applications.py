"""Look beyond the current domain. Only measured comparisons can justify a paper."""
import re

from . import ambition, branches, datasets
from .common import check, slug, strings, write

IDEAS = ("immediate", "current", "unexpected")
BREADTH_GOAL = 24
FIELDS = ("setting", "decision", "relevance", "prediction", "replay", "baseline", "metric", "failure")


def studies(config, results):
    registry = config.get("application_studies", {})
    check(isinstance(registry, dict), "Expected an application study registry")
    pairs = set()
    for name, s in registry.items():
        slug(name)
        ambition.validate(s, ("setting", "decision", "source", "outcome", "baseline"), (), 160)
        pair = frozenset((s["outcome"], s["baseline"]))
        check(len(pair) == 2 and pair <= results.keys() and pair <= config["metrics"].keys(),
              f"Include distinct observed method and baseline metrics in the headline for {name}")
        check(pair not in pairs, "Repeated application comparison")
        pairs.add(pair)
    return registry


def _key(name):
    return re.sub(r"[\W_]+", "", name.casefold())


def proposed(history, ideas=None):
    """Keep prior proposals visible across rounds, including focused application reviews."""
    names = {}
    for row in history:
        app = row.get("applications", {})
        for name in app.get("proposed_settings", []):
            names[_key(name)] = name
        for idea in app.get("ideas", {}).values():
            names[_key(idea["setting"])] = idea["setting"]
    for idea in (ideas or {}).values():
        names[_key(idea["setting"])] = idea["setting"]
    return list(names.values())


def distinct(studies):
    """Count applications conservatively when the same setting has multiple comparisons."""
    groups = []
    for study in studies.values():
        name = _key(study["setting"])
        group = _key(study["application"])
        if name and group:
            labels = {("setting", name), ("application", group)}
            linked = [g for g in groups if g & labels]
            groups = [g for g in groups if not g & labels]
            groups.append(labels.union(*linked))
    return len(groups)


def validate_ideas(ideas, task):
    check(isinstance(ideas, dict) and set(ideas) == set(IDEAS), "Expected three application settings")
    for p in ideas.values():
        ambition.validate(p, FIELDS, ("anchors", "data"), 180)
        check(strings(p["anchors"]) and p["anchors"] and set(p["anchors"]) <= task["results"].keys(),
              "Application lacks an observed motivation")
        branches.validate_data(p["data"], task["catalog"])
    settings = {_key(p["setting"]) for p in ideas.values()}
    check(all(settings) and len(settings) == len(IDEAS), "Repeated application setting")
    seen = {_key(s) for s in task.get("proposed_settings", [])}
    if task["previous"]:
        previous = task["previous"]["ideas"].values()
        seen.update(_key(p["setting"]) for p in previous)
    check(settings - seen, "Explore at least one new application setting outside the full history")


def validate_review(review, registry):
    ambition.validate(review, ("story", "next"), ("choices", "evidence", "breadth"), 300)
    choices, evidence = review["choices"], review["evidence"]
    check(isinstance(choices, dict) and set(choices) == set(IDEAS), "Account for every proposal")
    for item in choices.values():
        ambition.validate(item, ("why", "role"), (), 100)
        check(item["role"] in ("PRIMARY", "CONTRAST", "PARK"), "Unknown application role")
    roles = [r["role"] for r in choices.values()]
    check(roles.count("CONTRAST") <= roles.count("PRIMARY") <= 1, "Choose one primary application")
    check(isinstance(evidence, dict) and evidence.keys() == registry.keys(),
          "Review exactly the registered application studies")
    for item in evidence.values():
        ambition.validate(item, ("why", "fit", "application"), (), 100)
        slug(item["application"])
        check(item["fit"] in ("FIT", "GAP"), "Invalid application assessment")
    check(review["breadth"] in ("THIN", "STRONG"), "Missing assessment of application depth")


def plan(root, config, packet, history, ask, key, live):
    folder = root / "exploration" / "work"
    task = {k: packet[k] for k in ("round", "question", "results", "context", "limitations", "synthesis")}
    task.update({k: packet[k] for k in ("previous_opportunity", "pilot") if k in packet})
    additional = packet.get("prior", {}).get("consolidation", {}).get("studies", {})
    if additional:
        registered = config.get("application_studies", {})
        check(not registered.keys() & additional.keys(), "Use distinct confirmation study names")
        config = dict(config, application_studies={**registered, **additional},
                      metrics=dict.fromkeys(packet["results"]))
    task.update(proposed_settings=proposed(history), breadth_goal=BREADTH_GOAL,
                catalog=datasets.catalog(config), studies=studies(config, packet["results"]),
                sources=config.get("application_sources", []), previous=None)
    check(strings(task["sources"]), "Application sources must be public descriptions")
    prior = history[-1].get("applications") if history else None
    if prior:
        task["previous"] = {k: prior[k] for k in ("ideas", "review")}
    ideas = branches._cached(folder, key, "applications", task, "applications", ask,
                             lambda data: validate_ideas(data, task))
    review = branches._cached(folder, key, "application-review", dict(task, proposals=ideas),
                              "application-review", ask, lambda r: validate_review(r, task["studies"]))
    selected = {c["role"]: ideas[k] for k, c in review["choices"].items() if c["role"] != "PARK"}
    accepted = {k: dict(task["studies"][k], application=e["application"])
                for k, e in review["evidence"].items() if e["fit"] == "FIT"}
    ready = review["breadth"] == "STRONG" and distinct(accepted) >= 2
    return dict(ideas=ideas, review=review, selected=selected, accepted=accepted, ready=ready,
                proposed_settings=proposed(history, ideas),
                studies=task["studies"],
                downloads=datasets.requested(config, selected, live))


def directions(app):
    """No local paths, download receipts or credentials enter agent context."""
    return dict(selected=app["selected"], story=app["review"]["story"], next=app["review"]["next"],
                ready=app["ready"], evidence=app["review"]["evidence"],
                access={k: row["status"] for k, row in app["downloads"].items()})


def guard(app, decision):
    if decision["verdict"] != "ADVANCE" or app["ready"]:
        return
    decision["guards"].append("Two distinct, complementary real applications need measured support. "
                              + app["review"]["next"])
    primary = app["selected"].get("PRIMARY")
    decision.update(stop=None, verdict="NEEDS_EVIDENCE" if primary else "EXPLORE")
    if primary:
        decision.update(selected_id="application", lead="", selected=dict(
            show=primary["prediction"], payoff=primary["relevance"], test=primary["replay"],
            falsifier=primary["failure"], why=primary["decision"], anchors=primary["anchors"],
            fit="PURSUE", oral_case=False, lead=""))


def publish(folder, app, results):
    review = app["review"]
    lines = ["# Real-world applications", "", review["story"], "",
             f"Proposed settings across rounds · {len(app['proposed_settings'])}. "
             f"Distinct applications with accepted measurements · {distinct(app['accepted'])}.",
             "", "## Next investigation", "",
             review["next"], "", "## Measured comparisons", "",
             "Application breadth is sufficient. The central claim needs a separate assessment." if app["ready"] else
             "Application evidence still needs work before drafting.", ""]
    if not review["evidence"]:
        lines += ["No measured real-world comparisons registered.", ""]
    for name, rating in review["evidence"].items():
        s = app["studies"][name]
        values = " vs ".join(f"{results[s[k]][0]} = {results[s[k]][1]}" for k in ("outcome","baseline"))
        lines += [f"**{name} · {rating['application']} · {rating['fit']}**", "", s["decision"], "", values, "",
                  rating["why"], "", "Source · " + s["source"], ""]
    lines += ["", "## Proposed studies", "",
              "These are research hypotheses. Verify the source and available fields before use.", ""]
    for role in ("PRIMARY", "CONTRAST", "PARK"):
        for k, choice in review["choices"].items():
            if choice["role"] != role:
                continue
            idea = app["ideas"][k]
            data = idea["data"]
            lines += [f"### {role.title()} · {idea['setting']}", "", idea["decision"], "",
                      idea["relevance"], "", "**Prediction**", "", idea["prediction"], "",
                      "**Offline test**", "", idea["replay"], "", "**Comparison and outcome**", "",
                      idea["baseline"], idea["metric"], "", "**What could break the analogy**", "",
                      idea["failure"], "", "**Data · " + data["kind"] + "**", "",
                      data["source"], data["use"], "", "**Reviewer assessment**", "", choice["why"], "",
                      "Motivation · " + ", ".join(f"{x} = {results[x][1]}" for x in idea["anchors"]), ""]
            if data["kind"] == "ACCESS":
                lines += ["Use local sign-in or a manually downloaded archive. Keep credentials private.", ""]
    for k, item in app["downloads"].items():
        lines += [f"- {k} · {item['status']} · {item.get('reason', item.get('citation', ''))}"]
    write(folder / "applications.md", "\n".join(lines) + "\n")
    write(folder / "applications.json", app)


def fixture(role, task):
    if role == "application-review":
        return dict(story="Can shared solutions reduce the cost of deciding which first action to take?",
                    next="Compare routes with matched departure time and identical incident histories.",
                    choices=dict(immediate=dict(role="PRIMARY", why="Recorded journeys support a replay."),
                                 current=dict(role="CONTRAST", why="A different type of shared outcome."),
                                 unexpected=dict(role="PARK", why="The action labels need verification.")),
                    evidence={k: dict(application="demo_" + str(i), fit="FIT", why="Scripted comparison.")
                              for i, k in enumerate(task["studies"])},
                    breadth="STRONG" if len(task["studies"]) >= 2 else "THIN")
    previous = task.get("previous")
    alternate = previous and previous["ideas"]["unexpected"]["setting"] == "Transit connections"
    settings = [("Road routing", "Choose a first turn before identifying the fastest full route.",
                 "T-Drive trajectories", "Time-dependent shortest path"),
                ("Agent workflows", "Choose a tool before finding the best full plan.",
                 "WorFBench task logs", "Best fixed tool chain"),
                (("Delivery dispatch", "Choose a depot before assigning stops.", "Amazon routing challenge",
                  "Closest depot") if alternate else
                 ("Transit connections", "Decide where to board.", "Public GTFS logs", "Earliest arrival"))]
    if all(s in task.get("proposed_settings", []) for s, *_ in settings):
        settings[-1] = (f"Fixture use case {len(task['proposed_settings'])}", *settings[-1][1:])
    return {k: dict(setting=s, decision=d, relevance="Decide sooner when planning time is scarce.",
                    prediction="Shared destinations could reduce the number of evaluations.",
                    replay="Replay held-out tasks, hiding outcomes until selected.", baseline=b,
                    metric="Success at equal evaluation cost.", failure="No savings on matched routes.",
                    anchors=list(task["results"])[:2] if task.get("results") else ["joint", "leaf"],
                    data=dict(kind="REUSE", source=source,
                    use="Check whether alternative plans share a destination.", id=""))
            for k, (s, d, source, b) in zip(IDEAS, settings)}
