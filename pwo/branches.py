"""Parallel investigations with private histories and a single research question."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json

from . import agents, ambition, companions, datasets, questions
from .common import check, digest, read, strings, write

NAMES = ("mechanism", "rival", "transfer")
FIELDS = ("title", "hypothesis", "payoff", "work", "objection", "test", "falsifier")


def _anchored(row, results):
    keys = row["anchors"]
    check(strings(keys) and keys and set(keys) <= results.keys(), "Unknown research evidence")


def validate_branch(row, task):
    extra = ["status", "data", "anchors"]
    if task.get("assignment"):
        extra.append("tested_id")
        check(isinstance(row, dict) and row.get("tested_id") == task["assignment"]["id"],
              "Rival must test the assigned alternative")
    ambition.validate(row, FIELDS, extra, 340)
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


def validate_story(row, reports, results, question=None, alternative=None):
    extra = ["anchors", "roles"]
    if alternative:
        extra.append("counterexample")
    ambition.validate(row, ("question", "observed", "thesis", "conflict", "test", "reversal"),
                      extra, 350)
    _anchored(row, results)
    if alternative:
        audit = row["counterexample"]
        ambition.validate(audit, ("work", "verdict"), (), 135)
        check(audit["verdict"] in ("CONFIRM", "REJECT"), "Review the proposed counterexample")
        check(audit["work"].strip().casefold() != reports["rival"]["work"].strip().casefold(),
              "Check the counterexample independently")
        if audit["verdict"] == "CONFIRM":
            question = alternative
    if question:
        check(" ".join(row["question"].split()) == " ".join(question.split()),
              "Synthesis changed the working question")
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


def public_diagnostic(root, config, mode, active, downloads, folder, retry):
    """Choose at most one active public test. Keep its audit separate from registered results."""
    from . import goal_data
    if not goal_data.available(config, mode):
        return None
    for name, branch in active.items():
        data = branch["data"]
        if data["kind"] != "PUBLIC" or branch["status"] == "EXHAUSTED":
            continue
        key = data["id"]
        if key and downloads.get(key, {}).get("status") != "CACHED":
            continue
        if not key and config.get("public_query") is False:
            continue
        cfg = dict(config, public_query=False, datasets={key:config["datasets"][key]}) if key else config
        request = dict(criterion=branch["falsifier"], terms=[] if key else [data["source"][:100]])
        audit = goal_data.native(root, cfg, mode, folder, branch["test"], request, retry=retry)
        return dict(branch=name, audit=audit, scope="Pilot only. Never a registered measurement.")


def investigate(root, config, history, packet, ask, key, live, *, mode=None, retry=False):
    cfg = config.get("exploration", {})
    count = cfg.get("branches", 3)
    check(type(count) is int and count in (2, 3), "Use two or three research branches")
    shared = {k: packet[k] for k in ("round", "brief", "limitations", "question", "context",
                                     "references", "results", "fresh")}
    state = questions.context(history, packet["question"])
    shared.update({k: state[k] for k in ("original", "question")})
    shared.update({k: packet[k] for k in ("previous_opportunity", "pilot") if k in packet})
    if packet.get("prior", {}).get("consolidation"):
        shared["consolidation"] = packet["prior"]["consolidation"]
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
    memory = history[-1].get("companions",{}).get("state",{}) if history else {}
    shared["scope_review"] = companions.context(memory)

    def work(name):
        prior = []
        for row in history[-2:]:
            event = row.get("companions", {}).get("events", {}).get(name, {})
            if event.get("action") == "PARK":
                prior.clear()
            elif name in row.get("branches", {}):
                prior.append(row["branches"][name])
        phase = "discover" if not prior else ("attack" if len(history) % 2 else "refine")
        task = dict(shared, branch=name, phase=phase, own_history=prior, manuscript=article, catalog=catalog)
        if name == "rival" and state["challenger"]:
            task["assignment"] = state["challenger"]
            task["previous_comparison"] = history[-1]["questions"]["focus"]["comparison"]
        if name == "transfer" and history and history[-1].get("applications"):
            app = history[-1]["applications"]
            task["application_leads"] = app["selected"]
            task["application_question"] = app["review"]["next"]
        return _cached(folder, key, "branch", task, name, ask, lambda r: validate_branch(r, task))

    creative = dict(shared, **state)
    with ThreadPoolExecutor(max_workers=count + 1) as pool:
        proposed = pool.submit(_cached, folder, key, "questioner", creative, "questioner", ask,
                               lambda r: questions.validate_ideas(r, creative))
        reports = dict(zip(names, pool.map(work, names)))
        ideas = proposed.result()
    check(len({r["hypothesis"].strip().casefold() for r in reports.values()}) == count,
          "Branches collapsed onto the same hypothesis")
    investigation = dict(creative, proposals=ideas, branches=reports, available=packet["available"])
    review = _cached(folder, key, "investigator", investigation, "investigator", ask,
                     lambda r: questions.validate_review(r, investigation))
    batch = questions.choose(creative, ideas, review)
    focus = batch["focus"]
    shared["question"] = focus["working"]["question"]
    request = companions.task("machine-learning",dict(original=shared["original"],
                            working=shared["question"],focus=focus,results=shared["results"]),
                            reports,memory,protected=["rival"])

    def scout(task):
        task = dict(task, round=packet["round"])
        route = "mechanism" if "bridge_test" in task else "triage"
        version = digest(agents.SKILLS/"paper-companion-scout/SKILL.md")
        return _cached(folder,[key,version],companions.ROLE,task,route,ask,lambda r:companions.validate(r,task))

    scope = companions.record(request,scout(request),scout)
    active = companions.eligible(reports,scope)
    downloads = datasets.requested(config,active,live)
    task = dict(shared, branches=active, scope_review=companions.findings(scope),
                focus=focus, ranked_questions=batch["review"], proposals=ideas,
                previous_story=history[-1].get("synthesis") if history else None,
                data_status={k: v["status"] for k, v in downloads.items()})
    if live:
        pilot = public_diagnostic(root, config, mode, active, downloads,
                                  folder.parent/"public-studies"/key/str(packet["round"]), retry)
        if pilot:
            task["public_study"] = pilot
    alternative = focus["challenger"]["question"] if focus["action"] == "REFRAME" else None
    fixed = shared["question"]
    if focus["action"] == "SEED" and focus["working"]["id"] == "original" and not cfg.get("question"):
        # A writing brief can be a list of instructions. Never promote it to a paper question.
        task["infer_question"] = True
        fixed = None
    story = _cached(folder, key, "synthesis", task, "synthesis", ask,
                    lambda s: validate_story(s, active, shared["results"], fixed, alternative))
    story = dict(story,roles=dict(story["roles"]))
    for name in reports.keys()-active.keys():
        event = scope["events"][name]
        story["roles"][name] = dict(role="PARK",why=event.get("assessment",event["review"])["reason"])
    if task.get("infer_question"):
        focus = dict(focus, working=dict(id="original", question=story["question"]))
    batch["focus"] = questions.reconcile(focus, story)
    result = dict(branches=reports, synthesis=story, datasets=downloads, questions=batch,companions=scope)
    if "public_study" in task:
        result["public_study"] = task["public_study"]
    return result


def guard(packet, decision):
    """A viable branch gets a chance to attack its premise before any stop."""
    active = [name for name, r in packet["branches"].items()
              if packet["synthesis"]["roles"][name]["role"] != "PARK" and r["status"] != "EXHAUSTED"]
    if decision["verdict"] == "EXPLORE":
        return
    reason = None
    focus = packet.get("focus", {})
    if packet["round"] == 1:
        reason = "Stress-test the independent directions before consolidating."
    elif focus.get("action") in ("PIVOT", "REFRAME"):
        reason = "Stress-test the revised working question before consolidating."
    elif focus.get("challenger") and (decision["stop"] or focus["action"] != "RETEST"):
        reason = "Investigate the assigned alternative before consolidating."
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
        if "public_study" in row:
            audit = row["public_study"]["audit"]
            lines += ["", "Public pilot · " + audit["status"], "", audit["finding"]]
        if any(b["data"]["kind"] == "ACCESS" for b in row["branches"].values()):
            lines += ["", "For restricted archives, sign in locally or provide a manually downloaded "
                      "file. Keep keys and credentials out of chat and project files."]
    return "\n".join(lines) + "\n"


def fixture(role, task):
    if role == "synthesis":
        roles = {"mechanism": dict(role="CORE", why="Shared access defines the decision to certify."),
                 "rival": dict(role="RIVAL", why="Discovery time alone could explain the difference."),
                 "transfer": dict(role="PARK", why="Revisit transfer after testing the mechanism.")}
        story = dict(question=task.get("question", "When is resolving a tie unnecessary?"), anchors=["joint", "leaf"],
                    observed="Mean costs differ at equal completion.",
                    thesis="Shared access may eliminate the need to rank contenders.",
                    conflict="Earlier discovery can also lower cost.",
                    test="Match discovery histories and change reachability.",
                    reversal="If the effect disappears, investigate discovery instead.",
                    roles={k: roles[k] for k in task["branches"]})
        if task.get("focus", {}).get("working", {}).get("id") == "r1-reframe" and "marginal" in task["results"]:
            story.update(observed="Two leading policies complete all campaigns. Marginal completes two of thirty.",
                         anchors=["completed_joint", "completed_leaf", "marginal"],
                         thesis="Reliable certification may depend on how search allocates effort across rivals.",
                         conflict="Discovery alone could explain both the failures and the difference in speed.",
                         test="Match discovery histories and compare completion under a common decision rule.",
                         reversal="If completion then matches, investigate discovery first.")
        return story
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
    assignment = task.get("assignment")
    if assignment:
        work = "Two of thirty completions would leave twenty-eight censored costs."
    return dict(title=title, hypothesis=hypothesis, work=work+" "+change, anchors=["joint", "leaf"],
                **({"tested_id": assignment["id"]} if assignment else {}),
                test="Compare matched instances.", payoff="Predict when ranking is wasted work.",
                objection="Discovery is uncontrolled.", falsifier="No effect after matching.",
                status="NEEDS_DATA", data=dict(kind="REUSE", source="DAG-Cert results",
                                                use="Check existing search traces.", id=""))
