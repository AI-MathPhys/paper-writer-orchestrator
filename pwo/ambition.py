"""Scientific exploration decisions. No reviewer can authorize drafting by itself."""
from .common import check, nonempty, strings

LENSES = ("novelty", "impact")
STOPS = ("DISPERSION", "MODEL_LIMIT")


def validate(row, keys, extra, limit):
    check(isinstance(row, dict) and set(row) == set(keys) | set(extra) and
          all(nonempty(row[k]) for k in keys) and
          sum(len(row[k].split()) for k in keys) <= limit, "Invalid or overlong exploration reply")


def pitch(row, observed, available):
    validate(row, ("show", "payoff", "test", "falsifier", "why"),
             ("anchors", "fit", "oral_case", "lead"), 155)
    check(strings(row["anchors"]) and row["anchors"] and set(row["anchors"]) <= observed.keys(),
          "Storyline pitch needs observed evidence")
    check(type(row["oral_case"]) is bool and row["fit"] in ("PURSUE", *STOPS),
          "Expected a scientific assessment")
    check(isinstance(row["lead"], str) and (not row["lead"] or
          (row["fit"] == "PURSUE" and row["lead"] in available)), "Invalid or repeated lead")
    return row


def decide(packet, panel, judge, unchanged=False):
    """Keep live ideas until tested. A resource boundary is never a scientific stop."""
    validate(judge, ("reason",), ("pick", "rescue", "close", "dismiss", "data_barrier"), 70)
    barrier = judge["data_barrier"]
    check(isinstance(barrier, str) and len(barrier.split()) <= 60, "Invalid data barrier")
    observed, available = packet["results"], packet["available"]
    check(set(panel) in (set(LENSES), {*LENSES, "challenge"}), "Missing storyline reviewer")
    reviews = {**panel, "rescue": pitch(judge["rescue"], observed, available)}
    pending = dict(packet["backlog"])
    attempts = list(packet["tested"])
    close, dismiss = judge["close"], judge["dismiss"]
    check(isinstance(close, dict) and set(close) <= pending.keys(), "Can only close earlier pitches")
    for key, closure in close.items():
        check(isinstance(closure, dict), "Invalid pitch closure")
        anchors = closure.get("anchors")
        check(nonempty(closure.get("why")) and strings(anchors) and anchors and
              set(anchors) <= observed.keys() and (set(anchors).intersection(packet["fresh"])
                                                  or packet.get("probe")),
              "Retiring a pitch requires fresh evidence")
        # A new headline measurement can answer a requested study even without a registered lead.
        if not packet["new"] and key == packet["previous"].get("selected_id"):
            fresh = next((k for k in anchors if k in packet["fresh"]), None)
            if fresh:
                attempts.append(dict(key=fresh, test=pending[key]["test"]))
        del pending[key]
    check(isinstance(dismiss, dict) and set(dismiss) <= available.keys()
          and all(nonempty(v) for v in dismiss.values()), "Unexplained lead dismissal")

    current = {}
    for lens, idea in reviews.items():
        if idea["fit"] == "PURSUE":
            key = next((k for k, p in pending.items() if p["test"].strip().casefold() ==
                        idea["test"].strip().casefold() and p["lead"] == idea["lead"]),
                       f"r{packet['round']}-{lens}")
            current[lens] = key
            pending.setdefault(key, idea)
    pick = judge["pick"]
    check(isinstance(pick, str), "Invalid pitch selection")
    pick = current.get(pick, pick)
    if pick in close:
        pick = ""
    check(not pick or pick in pending, "Select a real open storyline pitch")
    actionable = [key for key, idea in pending.items() if idea["lead"] in available]
    if actionable and pick not in actionable:
        pick = actionable[0]
    elif not pick and pending:
        pick = next(iter(pending))
    selected = pending.get(pick)
    consensus = {r["fit"] for r in reviews.values()}
    stop = next(iter(consensus)) if len(consensus) == 1 and not pending else None
    ready = all(r["oral_case"] for r in reviews.values())
    probes = packet.get("probes", []) + ([packet["probe"]] if packet.get("probe") else [])
    blocked = len(probes) >= 2 and all(a["status"] == "BLOCKED" for a in probes[-2:])
    waiting = (bool(barrier.strip()) and len(probes) >= 2 and
               all(a["status"] == "NEEDS_DATA" for a in probes[-2:]))
    analytical_limit = stop == "MODEL_LIMIT" and blocked
    guards = []
    if not pending:
        if not stop:
            guards.append("Reviewers disagree about why exploration should pause.")
        if set(available) - dismiss.keys():
            guards.append("Account for the remaining evidence before consolidating.")
        if not attempts and not analytical_limit:
            guards.append("Test a stronger explanation with fresh evidence first.")
        if stop == "MODEL_LIMIT" and not analytical_limit:
            if len({a["test"].strip().casefold() for a in attempts}) < 2:
                guards.append("A model limit requires at least two distinct attempted tests.")
            tested = {a["key"] for a in attempts}
            if len(tested.intersection(judge["rescue"]["anchors"])) < 2:
                guards.append("The rescue review must connect two tested observations to the barrier.")
    if unchanged:
        guards.append("The scientific panel has open blockers and its evidence is unchanged.")

    if actionable or ((pending or guards) and (not waiting or "challenge" in panel)):
        verdict = "EXPLORE"
    elif pending or guards:
        verdict = "NEEDS_EVIDENCE"
    elif ready and not analytical_limit and not packet.get("probe"):
        verdict = "ADVANCE"
    else:
        verdict = "PAUSE"
    if not selected and verdict in ("EXPLORE", "NEEDS_EVIDENCE"):
        # No claim of scientific closure. Keep the untried rescue visible as a work request.
        selected = judge["rescue"]
    return dict(verdict=verdict, stop=stop if verdict in ("ADVANCE", "PAUSE") else None,
                oral_case=ready, guards=guards, selected_id=pick, selected=selected,
                lead=selected["lead"] if selected else "", pending=pending, tested=attempts)


def report(history, mode):
    last = history[-1]
    lines = [f"# {last['verdict']} · {mode}", "", last["review"]["reason"], ""]
    if last.get("questions"):
        focus = last["questions"]["focus"]
        lines += [f"## Working question · {focus['action']}", "", focus["working"]["question"], "",
                  focus["comparison"], ""]
        if focus.get("audit"):
            lines += ["**Provisional counterexample check**", "", focus["audit"]["work"], ""]
        if focus["challenger"]:
            lines += ["**Rival to test**", "", focus["challenger"]["question"], ""]
    if last["stop"]:
        lines += ["**Scientific reason to pause**  ", last["stop"], last["review"]["rescue"]["why"], ""]
        if last["verdict"] == "PAUSE":
            lines += ["The current evidence does not clear the bar for drafting.", ""]
    if last["panel"].get("challenge", {}).get("fit") == "PURSUE":
        lines += ["**The final challenge reopened exploration.**", "", last["panel"]["challenge"]["why"], ""]
    if last["verdict"] == "NEEDS_EVIDENCE" and last["review"].get("data_barrier"):
        lines += ["**What the remaining ideas need**", "", last["review"]["data_barrier"], ""]
    lines.extend("- " + issue for issue in last["guards"])
    if last["selected"]:
        p = last["selected"]
        lines += ["", "## Highest-priority hypothesis", "", p["show"],
                  "", "**Why it matters**  ", p["payoff"], "", "**Decisive test**  ", p["test"], "",
                  "**What would rule it out**  ", p["falsifier"], ""]
        if last["lead"]:
            lines.append("Next registered observation · " + last["lead"])
        elif last["verdict"] == "EXPLORE":
            lines.append("The next round will work on the prediction or try to refute it. No drafting yet.")
        else:
            lines.append("The test needs new evidence. The research question remains open.")
    lines += ["", "## Current argument", "", last["brief"]["question"], "",
              last["brief"]["claim"], last["brief"]["insight"], "",
              "## Open pitches", ""]
    lines += [f"- {k} · {p['show']}" for k, p in last["pending"].items()] or ["None."]
    for row in reversed(history):
        b, j = row["brief"], row["review"]
        lines += ["", f"## Round {row['round']} · {row['verdict']}", "", b["update"], "",
                  "**Strongest rival**  ", b["rival"], b["adverse"], "",
                  "Evidence · " + ", ".join(f"{k} = {row['results'][k]['display']}" for k in b["anchors"])]
        if row.get("probe"):
            q = row["probe"]
            lines += ["", "### Analytical attempt · " + q["approach"], "",
                      "Provisional reasoning under stated assumptions. No new measurements.", "",
                      q["assumptions"], "", q["work"], "", q["finding"], q["consequence"], q["missing"]]
        if row.get("pilot"):
            pilot = row["pilot"]
            lines += ["", "### Exploratory pilot · " + pilot["outcome"], "", pilot["test"], "",
                      pilot["protocol"], "", pilot["limitation"], pilot["scope"], "",
                      f"[Recorded results](pilots/{pilot['identity'][:16]}/result.json)", ""]
        for name, p in {**row["panel"], "rescue": j["rescue"]}.items():
            lines += ["", f"### {name.title()} · {p['fit']}", "", p["show"],
                      "", p["payoff"], "", p["test"], p["falsifier"], "", p["why"]]
        lines += ["", j["reason"], ""]
        lines += [f"- Retired {k} · {v['why']}" for k, v in j["close"].items()]
        lines += [f"- Set aside {k} · {v}" for k, v in j["dismiss"].items()]
    return "\n".join(lines) + "\n"
