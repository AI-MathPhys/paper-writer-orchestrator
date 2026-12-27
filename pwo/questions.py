"""Keep one provisional question and at most one independently tested alternative."""
from . import ambition
from .common import check, strings

ANGLES = ("deepen", "reframe", "wildcard")


def _key(question):
    return " ".join(question.casefold().split()).rstrip("?.! ")


def context(history, original):
    last = history[-1] if history else {}
    focus = last.get("questions", {}).get("focus", {})
    working = focus.get("working")
    if not working and last.get("synthesis"):  # Continue pre-v0.7 campaigns in place.
        working = dict(id="previous", question=last["synthesis"]["question"])
    return dict(original=original, question=working["question"] if working else original,
                working=working, challenger=focus.get("challenger"),
                previous_thesis=last.get("synthesis", {}).get("thesis"),
                recent=[p["question"] for r in history[-2:]
                        for p in r.get("questions", {}).get("ideas", {}).values()])


def validate_ideas(ideas, task):
    check(isinstance(ideas, dict) and set(ideas) == set(ANGLES), "Expected three creative questions")
    for item in ideas.values():
        ambition.validate(item, ("question", "bridge", "upside"), ("anchors",), 90)
        anchors = item["anchors"]
        check(strings(anchors) and anchors and set(anchors) <= task["results"].keys(),
              "Creative question needs observed evidence")
    keys = {_key(p["question"]) for p in ideas.values()}
    live = {_key(p["question"]) for p in (task["working"], task["challenger"]) if p}
    check(len(keys) == len(ANGLES) and not keys.intersection(live), "Repeated research question")
    check(keys - {_key(q) for q in task["recent"]}, "Explore a new research question")


def validate_review(review, task):
    ambition.validate(review, ("comparison",), ("analysis", "order", "action", "evidence"), 120)
    rows, order = review["analysis"], review["order"]
    check(isinstance(rows, dict) and set(rows) == set(ANGLES) and strings(order)
          and sorted(order) == sorted(ANGLES), "Develop and rank every question exactly once")
    for row in rows.values():
        ambition.validate(row, ("work", "test", "falsifier", "risk", "why"), ("fit",), 155)
        check(row["fit"] in ("COMPETE", "PARK", "SUPPORT"), "Invalid question disposition")
    check(len({_key(row["work"]) for row in rows.values()}) == len(ANGLES),
          "Investigate each question separately")
    actions = ("SEED",) if not task["working"] else (
        ("HOLD", "RETEST", "PIVOT", "REFRAME") if task["challenger"] else ("HOLD",))
    check(review["action"] in actions, "Compare only an assigned challenger")
    keys = review["evidence"]
    check(strings(keys) and set(keys) <= set(task["fresh"]), "Use only changed observations")
    if review["action"] == "REFRAME":
        check(not keys and task["branches"]["rival"].get("tested_id") == task["challenger"]["id"],
              "Reframing requires a tested analytical challenge")


def choose(task, ideas, review):
    """New questions must survive a separate round before displacing an incumbent."""
    action, working, challenger = review["action"], task["working"], task["challenger"]
    queue = []
    for name in review["order"]:
        row = review["analysis"][name]
        if row["fit"] == "COMPETE":
            proposal = ideas[name]
            queue.append(dict(id=f"r{task['round']}-{name}", question=proposal["question"],
                              bridge=proposal["bridge"], test=row["test"], falsifier=row["falsifier"]))
    guard = ""
    if action == "PIVOT":
        if not review["evidence"]:
            guard = "Keep testing the challenger until a changed observation favors it."
            action = "RETEST"
        else:
            working = challenger
    elif action == "SEED":
        working = queue.pop(0) if queue else dict(id="original", question=task["original"])
    if action not in ("RETEST", "REFRAME"):
        challenger = queue[0] if queue else None
    focus = dict(working=dict(id=working["id"], question=working["question"]),
                 challenger=challenger, action=action, comparison=review["comparison"],
                 evidence=review["evidence"], guard=guard)
    return dict(ideas=ideas, review=review, focus=focus)


def reconcile(focus, story):
    """A checked counterexample can change the research target, never the evidence."""
    if focus["action"] != "REFRAME":
        return focus
    audit = story["counterexample"]
    if audit["verdict"] == "CONFIRM":
        rival = focus["challenger"]
        return dict(focus, working=dict(id=rival["id"], question=rival["question"]),
                    challenger=None, audit=audit)
    return dict(focus, action="RETEST", audit=audit,
                guard="The synthesis review did not confirm the proposed counterexample.")


def report(history):
    lines = ["# Research questions", "", "These are hypotheses and provisional calculations.", "",
             "[Next test](brief.md) · [Independent investigations](branches.md)", ""]
    for rec in reversed(history):
        batch = rec.get("questions")
        if not batch:
            continue
        focus, review = batch["focus"], batch["review"]
        working, rival = focus["working"], focus["challenger"]
        lines += [f"## Round {rec['round']} · {focus['action']}", "",
                  "**Working question** · " + working["id"], "", working["question"], ""]
        tested = rec.get("branches", {}).get("rival", {})
        if tested.get("tested_id"):
            lines += ["**Rival investigation** · " + tested["tested_id"], "", tested["work"], ""]
        lines += ["**Decision**", "", focus["comparison"], ""]
        if focus.get("audit"):
            lines += ["**Counterexample review** · " + focus["audit"]["verdict"], "",
                      focus["audit"]["work"], ""]
        if focus["guard"]:
            lines += [focus["guard"], ""]
        if focus["evidence"]:
            lines += ["Changed observations · " + ", ".join(
                f"{k} = {rec['results'][k]['display']}" for k in focus["evidence"]), ""]
        if rival:
            lines += ["**Next rival investigation** · " + rival["id"], "", rival["question"], "",
                      rival["test"], "", rival["falsifier"], ""]
        for rank, name in enumerate(review["order"], 1):
            idea, row = batch["ideas"][name], review["analysis"][name]
            key = f"r{rec['round']}-{name}"
            label = ("WORKING" if key == working["id"] else "CHALLENGER" if rival and key == rival["id"]
                     else "DEFERRED" if row["fit"] == "COMPETE" else row["fit"])
            lines += [f"### {rank}. {idea['question']}", "", f"{key} · {label}", "",
                      idea["bridge"], "", idea["upside"], "", "**Analysis**", "", row["work"], "",
                      "**Test and falsifier**", "", row["test"], "", row["falsifier"], "",
                      "**Risk and priority**", "", row["risk"], "", row["why"], "",
                      "Motivating observations · " + ", ".join(idea["anchors"]), ""]
    return "\n".join(lines) + "\n"


def fixture(role, task):
    first = not task["working"]
    question, upside, work, test, falsifier, risk, why = (
        ("Can redundant routes protect a planner from outages?", "Connect search cost with resilience.",
         "Two edge-disjoint paths survive one edge deletion.", "Remove an edge.",
         "No reachable optimum survives.", "Outages are outside the excerpt.", "Revisit with failure logs."),
        ("Can the slower policy finish more campaigns before a deadline?", "Reveal a ranking reversal.",
         "Costs of 1 and 9 average 5. Two costs of 4 average 4, yet neither meets a budget of 3.",
         "Compare completion curves.", "The faster policy dominates at every deadline.",
         "Means conceal the tails.", "Revisit with uncensored traces."),
        ("Can pairwise agreement hide a collective conflict?", "Expose a misleading overlap statistic.",
         "Sets AB, AC and BC intersect pairwise but have no common move.",
         "Hold pairwise overlap fixed and change the common intersection.", "Performance is unchanged.",
         "Sampling can confound the comparison.", "Revisit with a controlled graph construction."),
        ("Could announcing two acceptable moves remove all ambiguity?", "Change the decision contract.",
         "If either A or B wins with equal odds, naming both succeeds surely but naming one succeeds half the time.",
         "Compare one move against a shortlist at matched cost.", "The second move gives no coverage gain.",
         "This changes the outcome.", "Revisit when the application permits fallback moves.")
    )[(task["round"] - 1) % 4]
    if role == "questioner":
        return dict(
            deepen=dict(question="Can earlier discovery alone explain the cost gap?" if first else
                        "Would matched discovery times remove the cost gap?",
                        bridge="Both leaders finish at different costs.", anchors=["leaf", "joint"],
                        upside="Separate discovery from verification."),
            reframe=dict(question="Which search policies can reliably certify a first move?" if first else
                         "How much can two complete policies tell us about the next policy?",
                         bridge="Both leaders certify every case.", anchors=["completed_joint", "completed_leaf"],
                         upside="Identify what distinguishes reliable search from cheap search."),
            wildcard=dict(question=question, bridge="The cost comparison depends on the decision being certified.",
                          anchors=["joint"], upside=upside))
    analysis = dict(
        deepen=dict(work="If verification costs are equal, discovery must differ by 111.23 evaluations.",
                    test="Match discovery histories.", falsifier="The cost gap persists.",
                    risk="Missing per-run histories.", why="A direct alternative to a structural effect.",
                    fit="COMPETE" if first else "SUPPORT"),
        reframe=dict(work="Two policies at full completion leave the failure rate of a third unconstrained.",
                     test="Compare an additional policy's completion count.", falsifier="All finish.",
                     risk="Policy differences are confounded.", why="Partial completion would change the comparison.",
                     fit="COMPETE" if first else "SUPPORT"),
        wildcard=dict(work=work, test=test, falsifier=falsifier, risk=risk, why=why, fit="PARK"))
    pivot = (task["challenger"] and "marginal" in task["fresh"] and
             task["branches"]["rival"]["status"] != "EXHAUSTED")
    return dict(order=list(ANGLES), analysis=analysis, action="SEED" if first else "PIVOT" if pivot else "HOLD",
                comparison="A third policy finishes only twice. Compare reliability before explaining speed."
                if pivot else "Matched observations are needed to isolate discovery cost.",
                evidence=["marginal"] if pivot else [])
