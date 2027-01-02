"""Research first. Each round tests a stronger story, without drafting sections."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json

from . import agents, ambition, applications, branches, companions, discovery, evidence, opportunity, questions, supervision
from .common import check, digest, manifest, read, strings, write


def _hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def fingerprint(root, config, mode, prior):
    research = {k: v for k, v in config.items() if k != "consolidation"}
    settings = root / "autonomy.json"
    data = [research, manifest(root / "inputs"), mode, prior, agents.MODELS, opportunity.version(),
            digest(settings) if settings.is_file() else None,
            digest(agents.SKILLS / "research-data.md"),
            *(manifest(agents.SKILLS / ("paper-" + r))
              for r in ("explorer", "story-pitch", "story-probe", "triage", "branch", "synthesis",
                        "applications", "application-review", "questioner", "investigator"))]
    return _hash(data)


def fixture(role, packet):
    """The real public excerpt falls short of a causal claim, even after both extra rows."""
    if role == companions.ROLE:
        return companions.fixture(packet)
    if role == opportunity.ROLE:
        from . import demo
        # The existing storyline pitch already pursues the demonstration in this example.
        return dict(demo.reply(role), route="NONE", why="No separate extension beyond the active placement test.")
    if role in ("questioner", "investigator"):
        return questions.fixture(role, packet)
    if role in ("applications", "application-review"):
        return applications.fixture(role, packet)
    if role in ("branch", "synthesis"):
        return branches.fixture(role, packet)
    new = packet["new"]
    if role == "story-probe":
        work = {
            "construct": "If a winning leaf is reachable through both actions, either initial action "
                         "achieves the optimum. If it is exclusive, choosing the wrong action loses value.",
            "attack": "Relabel which action reaches the runner-up while preserving the number of "
                      "winning paths. Optimal value stays fixed but the cost of ruling out a rival may change.",
            "reframe": "Even a cost difference of 111.23 can be entirely due to discovery, or entirely "
                       "due to work after discovery. Both decompositions match the observed difference.",
        }
        return dict(status="NEEDS_DATA", assumptions="Two actions lead to deterministic terminal values.",
                    work=work[packet["approach"]], finding="Reachability affects the decision problem.",
                    consequence="Separate finding the winner from certifying the action.",
                    missing="Matched observations of discovery and certification costs by placement.")
    if role == "explorer":
        return dict(question=packet.get("question", "When does sharing reachable outcomes reduce the cost of a decision?"),
                    claim="Both leading policies certify every campaign at different mean costs.",
                    insight="Completion and search cost answer different questions.",
                    rival="Placement of the best terminal might explain the cost gap.",
                    adverse="The excerpt cannot isolate that effect.",
                    update=("Another policy rarely certifies. The search objective alone is insufficient."
                            if new else "Compare policy means at equal completion."),
                    anchors=["joint", "leaf", "completed_joint", "completed_leaf"] + ([new] if new else []))
    if role == "story-pitch":
        lens = packet["lens"]
        lead = "marginal" if lens == "novelty" else "gp"
        if lead in packet["available"]:
            return dict(show="Targeting an initial action alone may fail to explain reliable completion.",
                        payoff="This would separate the objective from the search strategy.",
                        test=f"Check whether {lead} also completes every campaign.",
                        falsifier="Equal completion would remove this counterexample.",
                        fit="PURSUE", lead=lead, anchors=["completed_joint"], oral_case=False,
                        why="Another policy can challenge an explanation of the same decision.")
        return dict(show="Shared reachability may predict which search policy saves work.",
                    payoff="A structural criterion could guide the choice of search policy before sampling.",
                    test="Relocate the winning terminal across shared and exclusive positions on matched graphs.",
                    falsifier="A cost gap invariant to placement would undermine this explanation.",
                    fit="PURSUE", lead="", anchors=["joint", "leaf"], oral_case=False,
                    why="Aggregate rows cannot answer this question.")
    pending = packet["backlog"]
    close = {k: dict(why="The observed policy count settles this descriptive check.", anchors=[new])
             for k in pending if new and k in packet["targeted"]}
    rescue = dict(show="The same structural criterion could predict a reversal in the cost ordering.",
                  payoff="This would identify where direct certification loses its advantage.",
                  test="Change only how the strongest terminal is shared between actions.",
                  falsifier="The same policy always wins.", anchors=["joint", "leaf"],
                  fit="PURSUE", lead="", oral_case=False, why="The mechanism remains unresolved.")
    return dict(pick=next((k for k, p in packet["candidates"].items() if p["lead"]), "novelty"),
                reason="Test a competing explanation first, then isolate the mechanism.",
                close=close, dismiss={}, rescue=rescue,
                data_barrier="All surviving tests need matched discovery and certification traces."
                if packet.get("probe") else "")


def _selector(spec):
    return _hash({k: spec.get(k) for k in ("file", "where", "column", "pointer")})


def _campaign(config, mode):
    # Never carry a private pitch between provider profiles or unrelated questions.
    return _hash(["story-v2", mode, config.get("source"), config["brief"],
                  config.get("exploration", {}).get("question")])


def handoff(screened, metrics):
    """Keep proposals and provisional reasoning out of manuscript generation."""
    brief = screened["brief"]
    results = {k: v for k, v in screened["results"].items() if k in metrics}
    out = dict(question=brief["question"], results=results)
    story = screened.get("synthesis")
    if story and set(story["anchors"]) <= results.keys():
        out.update(question=story["question"], observation=story["observed"])
    if screened.get("applications"):
        out["application_studies"] = {k: s for k, s in screened["applications"]["accepted"].items()
                                      if {s["outcome"], s["baseline"]} <= results.keys()}
    if set(brief["anchors"]) <= results.keys():
        out.update({k: brief[k] for k in ("claim", "insight", "rival", "adverse")})
    return out


def _with_focus(folder, history):
    path = folder / "focus.json"
    if history and path.exists():
        focus = read(path)
        if focus["round"] == history[-1]["round"]:
            return [*history[:-1], dict(history[-1], applications=focus["applications"])]
    return history


def next_test(root, config, mode):
    folder = root / "exploration" / _campaign(config, mode)
    path = folder / "rounds.json"
    if path.exists():
        last = _with_focus(folder, read(path))[-1]
        target = last["selected"]
        if last.get("applications"):
            return dict(target or {}, applications=applications.directions(last["applications"]))
        return target


def saved(root, config, mode, prior):
    campaign = _campaign(config, mode)
    folder = root / "exploration" / campaign
    if (folder / "rounds.json").exists():
        history = _with_focus(folder, read(folder / "rounds.json"))
        if history and history[-1]["fingerprint"] == fingerprint(root, config, mode, prior):
            return _publish(root / "exploration", history, mode, campaign)


def _round(root, config, history, head, leads, prior):
    cfg = config.get("exploration", {})
    previous = history[-1] if history else {}
    specs = {k: config["metrics"][k] for k in head}
    opened = {row["new"] for row in history if row["new"]}
    specs.update({k: v for k, v in leads.items() if k in opened})
    new = previous.get("lead", "")
    if new not in leads or new in specs:
        new = ""
    if new:
        specs[new] = leads[new]
    metrics = evidence.extract(root / "inputs", specs) if specs else {}
    confirmation = prior.get("consolidation", {})
    research = prior.get("research", {})
    if research:
        check(not research["measurements"].keys() & (metrics.keys() | leads.keys()),
              "Repeated research measurement")
        metrics.update(research["measurements"])
        prior = dict(prior, research={k: v for k, v in research.items() if k != "measurements"})
    extra = confirmation.get("measurements", {})
    check(not extra.keys() & (metrics.keys() | leads.keys()), "Repeated confirmation measurement")
    metrics.update(extra)
    if confirmation:
        prior = dict(prior, consolidation={k: v for k, v in confirmation.items() if k != "measurements"})
    check(len({_selector(v) for v in metrics.values()}) == len(metrics), "Repeated evidence selector")
    old = previous.get("results", {})
    fresh = [k for k, v in metrics.items() if k not in old or old[k]["raw"] != v["raw"]
             or _selector(old[k]) != _selector(v)]
    available = {k: v["label"] for k, v in leads.items() if k not in specs}
    backlog = {k: dict(p, lead=p["lead"] if p["lead"] in available else "")
               for k, p in previous.get("pending", {}).items()}
    targets = [k for k, p in previous.get("pending", {}).items() if new and p["lead"] == new]
    tested = [a for a in previous.get("tested", []) if a["key"] in metrics and a["key"] not in fresh]
    if new:
        tested.append(dict(key=new, test=previous["selected"]["test"]))
    probes = []
    if not fresh:
        for row in reversed(history):
            if not row.get("probe") or len(probes) == 3:
                break
            probes.insert(0, row["probe"])
    packet = dict(round=len(history)+1, brief=config["brief"], limitations=config["limitations"],
                  context=cfg.get("context", ""), question=cfg.get("question", config["brief"]),
                  prior=prior, references={k: v["title"] for k, v in config["references"].items()},
                  results={k: [row["label"], row["raw"]] for k, row in metrics.items()},
                  new=new, fresh=fresh, available=available, tested=tested,
                  targeted=targets, backlog=backlog, probes=probes, probe=None,
                  previous={k: previous[k] for k in ("brief", "selected", "selected_id") if previous})
    packet.update({k:config[k] for k in ("author_instructions","prior_work","notes_coverage") if k in config})
    prospect = previous.get("opportunity") or cfg.get("opportunity")
    if prior.get("opportunity") and previous.get("parent_cycle") != prior.get("cycle"):
        prospect = prior["opportunity"]
    if prospect:
        packet["previous_opportunity"] = prospect
    return packet, metrics


def _publish(folder, history, mode, campaign):
    last = history[-1]
    result = dict(mode=mode, tag="exploration", rounds=len(history), campaign=campaign,
                  results={k: [v["label"], v["raw"]] for k, v in last["results"].items()},
                  **{k: last[k] for k in ("verdict", "fingerprint", "brief", "review", "panel",
                     "selected", "selected_id", "lead", "pending", "stop", "oral_case", "guards",
                     "branches", "synthesis", "datasets", "applications")})
    if "questions" in last:
        result["questions"] = last["questions"]
        write(folder / "questions.md", questions.report(history))
    if last.get("opportunity"):
        result["opportunity"] = last["opportunity"]
        write(folder / "oral-opportunity.json", last["opportunity"])
    if last.get("pilot"):
        result["pilot"] = last["pilot"]
    pitch = last["selected"]
    item = None
    if pitch and last["verdict"] in ("EXPLORE", "NEEDS_EVIDENCE"):
        item = supervision.investment(pitch["test"], pitch["payoff"], pitch["falsifier"],
                                      headline=last["selected_id"]=="oral", discovery=True,
                                      feasible=last["verdict"]=="EXPLORE")
    result["supervision"] = supervision.assessment(
        supervision.ML, last["verdict"], mode=mode, next_round=item, reason=last["review"]["reason"])
    write(folder / "latest.json", result)
    write(folder / "branches.md", branches.report(history))
    applications.publish(folder, result["applications"], result["results"])
    write(folder / "brief.md", "[Ranked questions](questions.md) · [Parallel directions](branches.md) · "
          "[Applications](applications.md)\n\n" +
          ambition.report(history, mode) + "\n".join(opportunity.report(last.get("opportunity"))) +
          "\n".join(supervision.lines(result["supervision"])) +
          f"\n[Evidence and decisions]({campaign}/rounds.json)\n")
    return result


def screen(root, config, mode, providers, prior, rounds=3, retry=False, applications_only=False, *,
           pilot=False, public_lookup=False):
    check(1 <= rounds <= 24, "Choose 1 to 24 exploration rounds")
    cfg = config.get("exploration", {})
    head = cfg.get("headline", list(config["metrics"]))
    leads = cfg.get("leads", {})
    check(head or prior.get("consolidation", {}).get("measurements"),
          "Exploration needs observations. Use intake to plan a first test or register measured results.")
    check(strings(head) and set(head) <= config["metrics"].keys()
          and not set(leads).intersection(config["metrics"]), "Invalid exploration measurements")
    folder = root / "exploration"
    key = fingerprint(root, config, mode, prior)
    campaign = _campaign(config, mode)
    path = folder / campaign / "rounds.json"
    history = read(path) if path.exists() else []
    if applications_only:
        check(history, "Explore at least one round with this provider profile first")
    elif history and history[-1]["fingerprint"] == key and history[-1]["verdict"] != "EXPLORE" and not (
            pilot and opportunity.active(history[-1].get("opportunity"))):
        return _publish(folder, history, mode, campaign)
    schema, table = None, None
    if pilot:
        from . import automatic
        settings, table = automatic.study_data(root)
        schema = settings.get("data_description")
    search = discovery.for_project(root, config, live=mode != "fixture" and not applications_only,
                                   lookup=public_lookup)
    for _ in range(rounds):
        state = history
        if applications_only:
            state = [*history[:-1], dict(history[-1], lead="")]
        packet, metrics = _round(root, config, state, head, leads, prior)
        if history and history[-1].get("pilot") and history[-1]["fingerprint"] == key:
            from .automatic import verified_pilot
            identity = history[-1]["pilot"]["identity"]
            check(isinstance(identity, str) and len(identity) == 64 and
                  all(ch in "0123456789abcdef" for ch in identity), "Invalid pilot identity")
            packet["pilot"] = verified_pilot(folder / "pilots" / identity[:16], identity)
            check(packet["pilot"] == history[-1]["pilot"], "Changed pilot history")

        def ask(role, route, task):
            print(f"[{root.name}/explore {packet['round']}] {route}", flush=True)
            if mode == "fixture":
                return fixture(role, task)
            if not applications_only:
                from .research_exchange import attach
                task = attach(config, mode, role, task)
            return agents.ask(role, folder, task, providers[route], retry)

        if applications_only:
            packet["synthesis"] = history[-1]["synthesis"]
            packet["question"] = packet["synthesis"]["question"]
            focus_path = path.parent / "focus.json"
            focus = read(focus_path) if focus_path.exists() else {}
            if focus.get("round") == history[-1]["round"] and focus.get("fingerprint") == key:
                app = focus["applications"]
            else:
                app = applications.plan(root, config, packet, _with_focus(path.parent, history),
                                        ask, key, mode != "fixture")
            check(key == fingerprint(root, config, mode, prior), "Exploration inputs changed")
            write(focus_path, dict(round=history[-1]["round"], applications=app, fingerprint=key))
            applications.publish(folder, app, packet["results"])
            return dict(mode=mode, tag="applications", verdict="REVIEWED", applications=app)
        directions = _with_focus(path.parent, history)
        research = branches.investigate(root, config, directions, packet, ask, key, mode != "fixture",
                                        mode=mode, retry=retry)
        if "public_study" in research:
            packet["public_study"] = research["public_study"]
        packet["focus"] = research["questions"]["focus"]
        packet["original"] = packet["question"]
        packet["question"] = packet["focus"]["working"]["question"]
        packet["synthesis"] = research["synthesis"]
        packet["branches"] = companions.eligible(research["branches"],research["companions"])
        packet["scope_review"] = companions.findings(research["companions"])
        app = applications.plan(root, config, packet, directions, ask, key, mode != "fixture")
        research["applications"] = app
        research["datasets"].update(app["downloads"])
        packet["applications"] = applications.directions(app)
        if (not packet["fresh"] and packet["previous"].get("selected") and
                history[-1]["verdict"] in ("EXPLORE", "NEEDS_EVIDENCE")):
            approaches = ("construct", "attack", "reframe")
            probes = packet["probes"]
            approach = approaches[(approaches.index(probes[-1]["approach"]) + 1) % 3] if probes else approaches[0]
            probe = ask("story-probe", "probe", dict(packet, approach=approach))
            ambition.validate(probe, ("assumptions", "work", "finding", "consequence", "missing"),
                              ["status"], 320)
            check(probe["status"] in ("PROGRESS", "NEEDS_DATA", "BLOCKED") and
                  all(probe["work"].strip().casefold() != p["work"].strip().casefold() for p in probes),
                  "Invalid or repeated analytical attempt")
            packet["probe"] = dict(probe, approach=approach, target=history[-1]["selected_id"])
        brief = ask("explorer", "explorer", packet)
        ambition.validate(brief, ("question", "claim", "insight", "rival", "adverse", "update"),
                          ["anchors"], 180)
        anchors = brief["anchors"]
        check(strings(anchors) and anchors and set(anchors) <= metrics.keys()
              and (not packet["new"] or packet["new"] in anchors), "Ungrounded exploration")
        packet["brief_to_challenge"] = brief
        review_packet = dict(stage="exploration", round=packet["round"], question=packet["question"],
                             synthesis=packet["synthesis"],
                             argument=brief, studies=app["studies"], applications=packet["applications"],
                             results=packet["results"], available=packet["available"], fresh=packet["fresh"],
                             context=packet["context"], limitations=packet["limitations"], data_schema=schema,
                             previous=packet.get("previous_opportunity"), pilot=packet.get("pilot"),
                             attempted=packet["tested"], prior=packet["prior"],
                             analytical_attempts=[p for p in [*packet["probes"], packet["probe"]] if p])
        prospect = opportunity.assess(folder, review_packet, ask, mode)
        packet["opportunity"] = prospect

        def review(lens):
            task = dict(packet, lens=lens)
            if search and lens == "novelty":
                task["literature_search"] = search
            idea = ask("story-pitch", lens, task)
            return ambition.pitch(idea, metrics, packet["available"])

        with ThreadPoolExecutor(max_workers=2) as pool:
            panel = dict(zip(ambition.LENSES, pool.map(review, ambition.LENSES)))
        judge = ask("triage", "triage", dict(packet, candidates=panel))
        unchanged = mode != "fixture" and prior.get("unchanged")
        decision = ambition.decide(packet, panel, judge, unchanged)
        if packet["focus"]["guard"]:
            decision["guards"].append(packet["focus"]["guard"])
        branches.guard(packet, decision)
        if decision["stop"]:
            # A fresh session gets the attempted tests and proposed limit, without peer votes.
            challenge = ask("story-pitch", "probe", dict(packet, lens="challenge",
                            proposed_limit=judge["rescue"]["why"], dismiss=judge["dismiss"],
                            closed=judge["close"], tested=decision["tested"]))
            panel["challenge"] = ambition.pitch(challenge, metrics, packet["available"])
            decision = ambition.decide(packet, panel, judge, unchanged)
        applications.guard(app, decision)
        packet["comparisons"] = app["accepted"]
        opportunity.guard(decision, prospect, packet, packet.get("previous_opportunity"))
        if pilot and decision["selected_id"] == "oral":
            target = decision["opportunity"]
            if target["route"] == "SIMULATION" or (target["route"] == "TABLE" and table is not None):
                decision["pilot"] = automatic.early_study(folder, key, packet, target, schema, table,
                                                          mode == "codex-only", retry)
                decision["guards"].append("Inspect the exploratory pilot before confirmation.")
        check(key == fingerprint(root, config, mode, prior), "Exploration inputs changed")
        history.append(dict(round=packet["round"], fingerprint=key, brief=brief, review=judge,
                            parent_cycle=prior.get("cycle"),
                            new=packet["new"], results=metrics, panel=panel, probe=packet["probe"],
                            providers=providers if mode != "fixture" else {}, **research, **decision))
        write(path, history)
        result = _publish(folder, history, mode, campaign)
        if result["verdict"] != "EXPLORE":
            break
    return result
