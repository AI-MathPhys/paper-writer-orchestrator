"""Decide what the project needs from its artifacts and the author's requested scope."""
from pathlib import Path
import shutil
import tempfile

from . import agents, ambition, cycle, embedded, evidence, exploration, ingest, intake_review, policy, team
from .common import check, digest, manifest, nonempty, read, strings, write
from . import opportunity, prior as background_notes

STAGES = ("IDEA", "PROPOSAL", "PILOT", "STUDY", "DRAFT", "FINAL")
ROUTES = ("PLAN", "EXPLORE", "CONSOLIDATE", "POLISH", "FINALIZE")
GOALS = ["auto", *(r.lower() for r in ROUTES)]
MANUSCRIPT_GOALS = ("auto", "explore", "consolidate", "finalize")
STORY = ("question", "thesis", "observed", "conflict", "test", "reversal")
FIRST_ACTION = {
    "PLAN": "Frame the question and design the smallest experiment that could change the answer.",
    "EXPLORE": "Compare competing explanations and identify the next decisive measurement.",
    "CONSOLIDATE": "Plan matched benchmarks, ablations, independent repeats and reproducibility checks.",
    "POLISH": "Review individual sections and stage edits separately from the source.",
    "FINALIZE": "Check the opening, consistency across sections and remaining submission risks.",
    "NEEDS_MANUSCRIPT": "Provide the manuscript for editorial review.",
}


def _packet(root, index, goal):
    metrics = evidence.extract(root / "inputs", index["candidates"]) if index["candidates"] else {}
    docs, items = {}, {}
    budget = max(500, 27000 // max(1, len(index["artifacts"])))
    for key, item in index["artifacts"].items():
        info = dict(item)
        if item["kind"] == "document":
            content = policy.review_text(embedded.prose((root / "inputs" / item["file"]).read_text(encoding="utf-8")))
            parts = intake_review.sections(content)
            headings = list(dict.fromkeys(p["kind"] for p in parts))
            info.update(sections=headings, excerpt=intake_review.sample(content, parts, budget),
                        words=len(content.split()))
            if not item.get("inventory"):
                info["opening"] = intake_review.opening_question(content, parts)
                docs[key] = (not item.get("brief"), len(headings), len(content.split()))
        else:
            info["dimensions"] = [v.get("where", {}) for v in metrics.values() if v["file"] == item["file"]]
        items[key] = info
    primary = max(docs, key=docs.get, default="")
    return dict(artifacts=items, goal=goal, primary=primary, notices=index["notices"],
                measurements={k: [v["label"], v["raw"]] for k, v in metrics.items()})


def _local(packet):
    key = packet["primary"]
    doc = packet["artifacts"].get(key, {})
    kinds = set(doc.get("sections", []))
    anchors = list(packet["measurements"])[:16]
    dimensions = [d for item in packet["artifacts"].values() for d in item.get("dimensions", [])]

    def varies(keys):
        return any(len({d[k] for d in dimensions if k in d}) > 1 for k in keys)

    if {"Abstract", "Introduction", "Methods", "Experiments", "Discussion"} <= kinds:
        stage, route = "FINAL", "FINALIZE"
    elif len(kinds) >= 2 and ("Abstract" in kinds or "Introduction" in kinds):
        stage, route = "DRAFT", "POLISH"
    elif anchors and varies(("method", "model", "policy")) and varies(("seed", "split", "fold")):
        stage, route = "STUDY", "CONSOLIDATE"
    elif anchors:
        stage, route = "PILOT", "EXPLORE"
    elif doc.get("words", 0) > 60 or kinds or not key:
        stage, route = "PROPOSAL", "PLAN"
    else:
        stage, route = "IDEA", "PLAN"
    source = key or next(iter(packet["artifacts"]))
    sources = list(dict.fromkeys([source, *(k.split("_")[0] for k in anchors)]))
    gaps = ["Scientific maturity, provenance and readiness still need assessment."]
    if stage in ("DRAFT", "FINAL") and not anchors:
        gaps.append("Manuscript numbers are reported claims. No separate measurement records were matched.")
    return dict(stage=stage, route=route, primary=key, sources=sources, anchors=anchors,
                reason=f"Local inspection found {len(kinds)} section types and {len(anchors)} candidate measurements.",
                gaps=gaps,
                question=doc.get("opening") or "Which question do these observations address?",
                thesis="No scientific thesis has been assessed.", observed="Source inventory only.",
                conflict="Alternative explanations have not been assessed.",
                test="Identify a discriminating test.", reversal="Define the outcome that would overturn the claim.")


def decide(packet, response):
    ambition.validate(response, ("reason", *STORY), ("stage", "route", "sources", "primary", "anchors", "gaps"), 450)
    row = dict(response)
    check(row["stage"] in STAGES and row["route"] in ROUTES and strings(row["gaps"]),
          "Unknown intake stage, action or gaps")
    check(strings(row["sources"]) and row["sources"] and set(row["sources"]) <= packet["artifacts"].keys(),
          "Intake must cite supplied artifacts")
    keys = row["anchors"]
    check(strings(keys) and len(set(keys)) == len(keys) and set(keys) <= packet["measurements"].keys(),
          "Unregistered intake evidence")
    key = row["primary"]
    check(isinstance(key, str) and (not key or (key in packet["artifacts"]
          and packet["artifacts"][key]["kind"] == "document"
          and not packet["artifacts"][key].get("inventory"))), "Unknown primary manuscript")
    action = packet["goal"].upper() if packet["goal"] != "auto" else row["route"]
    row.update(recommended=row["route"], goal=packet["goal"], route=action, guards=[])
    if not key and action in ("POLISH", "FINALIZE"):
        key = row["primary"] = packet["primary"]
    if action in ("POLISH", "FINALIZE"):
        if not key or packet["artifacts"][key].get("brief") or (
                action == "FINALIZE" and len(packet["artifacts"][key].get("sections", [])) < 2
                and row["stage"] not in ("DRAFT", "FINAL")):
            row["route"] = "NEEDS_MANUSCRIPT"
            row["guards"].append("This request needs manuscript prose. No experiment or draft was started.")
    elif action == "EXPLORE" and not keys:
        row["route"] = "PLAN"
        row["guards"].append("Design a first test before evidence-based exploration.")
    elif action == "CONSOLIDATE" and not keys and row["stage"] not in ("STUDY", "DRAFT", "FINAL"):
        row["route"] = "PLAN"
        row["guards"].append("Clarify the proposed claim and design the first comparison.")
    return row


def _workspace(root, sources, idea, background=None):
    check(not root.exists(), "Use a new output directory. Run intake without input flags to reuse an import.")
    for source in sources:
        if not source.startswith("https://"):
            check(not root.is_relative_to(Path(source).expanduser().resolve()),
                  "Keep the output outside the source project")
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".pwo-") as temp:
        stage = Path(temp) / "project"
        index = ingest.collect(stage, sources, idea)
        background_notes.attach(stage,index,background,idea)
        index["inputs"] = manifest(stage / "inputs")
        write(stage / "intake/sources.json", index)
        shutil.copytree(cycle.SAMPLE / "lean", stage / "lean")
        write(stage / "references.lock.json", index["references"])
        provisional = _packet(stage, index, "auto")
        provisional.update(background_notes.context(stage,index,False,{}))
        write(stage / "project.json", {})
        _configure(stage, index, _local(provisional), provisional)
        cycle.initialize_git(stage, "intake/sources.json")
        stage.rename(root)


def _configure(root, index, row, packet):
    path = root / "project.json"
    previous = root / "intake/generated.json"
    current = read(path)
    publication = current.pop("publication", None)
    if current and (not previous.exists() or current != {k:v for k,v in read(previous).items() if k!="publication"}):
        return  # Preserve operator-added selectors, commands, goals and reference registries.
    doc = packet["artifacts"].get(row["primary"], {})
    context = intake_review.excerpt(doc.get("excerpt", ""), 4500)
    from .common import SCHEMA
    cfg = dict(pwo_schema=SCHEMA, brief=row["question"], source=" · ".join(index["origins"]),
               limitations=["Imported claims and provenance require independent verification.", *row["gaps"]],
               metrics={k: index["candidates"][k] for k in row["anchors"]},
               references=index.get("references", {}), parameters={},
               exploration=dict(question=row["question"], context=context),
               lean=read(cycle.SAMPLE / "project.json")["lean"])
    if doc and (root / "inputs" / doc["file"]).stat().st_size <= 150000:
        cfg["exploration"]["manuscript"] = doc["file"]
    if opportunity.active(row.get("opportunity")):
        cfg["exploration"]["opportunity"] = row["opportunity"]
    for key in ("author_instructions","prior_work","notes_coverage"):
        if key in packet:
            cfg[key] = packet[key]
    if publication is not None:
        cfg["publication"] = publication
    write(path, cfg)
    write(previous, cfg)


def _report(root, row, mode, actions):
    lines = ["# Project intake", "", f"**{row['stage']} → {row['route']}** · {mode}", "",
             row["reason"], "", f"Author goal · {row['goal']} · Recommended route · {row['recommended']}",
             "", "## Working question", "", row["question"], "", "## Evidence and gaps", "",
             row["observed"], "", *("- " + gap for gap in [*row["gaps"], *row["guards"]]),
             "", "## First action", "", FIRST_ACTION[row["route"]], ""]
    if mode != "local" and row["route"] != "NEEDS_MANUSCRIPT":
        lines += ["## Proposed scientific check", "", row["test"], ""]
    lines.extend(opportunity.report(row.get("opportunity")))
    lines += ["Completed · " + ", ".join(actions), ""]
    links = {"plan.md": "Research plan", "editorial/index.md": "Section feedback",
             "narrative/index.md": "Reader simulation", "reviewed-sections.md": "Edited text",
             "risk.json": "Final risks", "formal/coverage.json": "Math inventory"}
    if mode == "local":
        lines += ["Provisional assessment from file structure and candidate values. No model ran.", ""]
    if len(actions) > 1:
        if row["route"] == "EXPLORE":
            lines.append("[Research brief](../exploration/brief.md)")
        elif "consolidation planning" in actions:
            lines.append("[Study status](../consolidation/report.md)")
        else:
            route = f"{mode}/{row['goal']}"
            lines.extend(f"- [{label}]({route}/{path})" for path, label in links.items()
                         if (root / "intake" / route / path).is_file())
            if "section review" in actions:
                parts = read(root / "intake" / route / "parts.json")
                lines += ["", "## Reviewed sections", ""]
                lines.extend(f"- [{title}]({route}/editorial/{key}.json)" for key, title in parts.items())
    lines += ["", "## Source inventory", ""]
    index = read(root / "intake/sources.json")
    lines += [f"- {key} · {item['name']}" for key, item in index["artifacts"].items()]
    lines.extend("- " + note for note in index["notices"])
    if index.get("notes") and mode != "local":
        lines.append("[Prior research and open questions](../.pwo-notes/report.md)")
    write(root / "intake/report.md", "\n".join(lines) + "\n")


def _plan(root, folder, row, packet, mode):
    from . import goal_data
    cfg = read(root / "project.json")
    role = "engineer" if row["stage"] == "IDEA" else "experiment-plan"
    task = dict(brief=row["question"], intake=row, measurements=packet["measurements"],
                context={k: packet["artifacts"][k].get("excerpt", "") for k in row["sources"]})
    task.update({k:packet[k] for k in ("author_instructions","prior_work","notes_coverage") if k in packet})
    if row["goal"] in ("auto","explore") and goal_data.available(cfg, mode):
        task["public_catalogue"] = goal_data.inventory(cfg)
    if mode == "live":
        data = team.consult(role, folder, task, folder, False)
    else:
        data = agents.ask(role, folder, task, "astra")
    check(nonempty(data.get("plan")) and strings(data.get("gaps")), "Invalid starting research plan")
    pilot = ""
    if "public_catalogue" in task and data.get("public"):
        study = goal_data.native(root, cfg, mode, folder/"public-study", row["question"], data["public"])
        data["public_study"] = study
        pilot = "\n## Exploratory public study\n\n" + study["status"] + " · " + study["finding"] + "\n"
    write(folder / "plan.json", data)
    write(folder / "plan.md", "# Initial research plan\n\n" + data["plan"] +
          "\n\n## Missing evidence\n\n" + "\n".join("- " + g for g in data["gaps"]) + "\n" + pilot)
    return [role]


def seed(root, cfg, mode):
    path = root / "intake" / mode / "seed.json"
    if path.exists():
        saved = read(path)
        if saved["fingerprint"] == exploration.fingerprint(root, cfg, mode, {}):
            return saved


def _dispatch(root, folder, row, packet, mode):
    if row["route"] == "NEEDS_MANUSCRIPT":
        return []
    if row["route"] in ("POLISH", "FINALIZE"):
        if mode == "live":
            agents.auth("opus")
            if agents.GEMINI_FULL:
                agents.auth("neon")
        return intake_review.review(root, folder, row, packet, mode)
    if row["route"] == "PLAN" or (row["route"] == "CONSOLIDATE" and mode == "codex-only"):
        if mode == "live":
            for provider in team.TRIO:
                agents.auth(provider)
        if row["route"] == "CONSOLIDATE":
            row["guards"].append("Codex-only mode supplies an advisory plan. Benchmark implementation requires the mixed team.")
        return _plan(root, folder, row, packet, mode)
    options = dict(live=True, codex_only=mode == "codex-only", allow_agy=mode == "live")
    if row["route"] == "EXPLORE":
        result = cycle.run(root, explore_only=True, rounds=1, **options)
        return ["one exploration round", result["verdict"]]
    cfg = read(root / "project.json")
    check(set(row["anchors"]) <= cfg["metrics"].keys(), "Reconcile the workspace's edited metric registry")
    candidate = dict(synthesis={k: row[k] for k in STORY}, rounds=0,
                     results={k: packet["measurements"][k] for k in row["anchors"]},
                     fingerprint=exploration.fingerprint(root, cfg, mode, {}))
    write(folder.parent / "seed.json", candidate)
    result = cycle.run(root, consolidate_only=True, **options)
    return ["consolidation planning", result["verdict"]]


def start(root, *, sources=(), idea="", goal=None, live=False, codex_only=False, allow_agy=False,
          assess_only=False,background=None,share_notes=False,publication_args=None):
    root = root.resolve()
    check(not (codex_only and allow_agy), "Choose one provider profile")
    check(live or not (codex_only or allow_agy), "Use --live for provider calls")
    check(not live or codex_only or agents.GEMINI_PAUSED or allow_agy, "Choose --codex-only or --allow-agy for live intake")
    if sources or idea:
        _workspace(root, sources, idea, background)
    check((root / "intake/sources.json").is_file(), "Supply --idea or --source for a new intake workspace")
    mode = ("codex-only" if codex_only else "live") if live else "local"
    from . import provenance
    pub = provenance.configure(root, publication_args) if publication_args else {}
    if publication_args is not None and live and not assess_only:
        from . import goals
        completed_goal = goals.dispatch(root, publication_args)
        if completed_goal is not None:
            return completed_goal
    with cycle.lock(root):
        index = read(root / "intake/sources.json")
        check(manifest(root / "inputs") == index["inputs"], "Imported inputs changed. Start a new assessment.")
        prior = root / "intake/decision.json"
        goal = goal or (read(prior)["goal"] if prior.exists() else "auto")
        check(goal in GOALS, "Unknown intake goal")
        folder = root / "intake" / mode / goal
        packet = _packet(root, index, goal)
        packet.update(background_notes.context(root,index,live,
                      {k:v.get("excerpt","") for k,v in packet["artifacts"].items()},share=share_notes))
        identity = exploration._hash([mode, packet, opportunity.version(), digest(agents.SKILLS / "paper-intake/SKILL.md"),
                                      digest(agents.SKILLS / "paper-scope.md"), agents.MODELS])
        saved = folder / "assessment.json"
        if saved.exists() and read(saved)["identity"] == identity:
            reply = read(saved)["reply"]
        else:
            if live:
                agents.auth("astra")
                reply = agents.ask("intake", folder, packet, team.ROUTES["intake"])
            else:
                reply = _local(packet)
        row = decide(packet, reply)
        if live and goal == "auto" and row["route"] in ("CONSOLIDATE", "POLISH", "FINALIZE"):
            task = dict(stage="intake", question=row["question"], claim=row["thesis"],
                        results=packet["measurements"], limitations=row["gaps"],
                        documents={k: v["excerpt"] for k, v in packet["artifacts"].items() if v.get("excerpt")})
            prospect = row["opportunity"] = opportunity.standalone(folder, folder, task, mode)
            if opportunity.active(prospect):
                row.update(route="EXPLORE" if row["anchors"] else "PLAN", test=prospect["test"],
                           reversal=prospect["falsifier"])
                row["guards"].append("A feasible extension could change the main conclusion. " + prospect["why"])
        write(saved, dict(identity=identity, reply=reply))
        if live and not any((root / name).exists() for name in ("exploration", "consolidation", "cycles")):
            _configure(root, index, row, packet)
        write(prior, dict(row, mode=mode, identity=identity))
        actions = ["assessment"]
        _report(root, row, mode, actions)
    completed = folder / "completed.json"
    if live and not assess_only:
        if completed.exists() and read(completed)["identity"] == identity:
            done = read(completed)
            actions = done["actions"]
            row["guards"] = done.get("guards", row["guards"])
        else:
            actions += _dispatch(root, folder, row, packet, mode)
            write(completed, dict(identity=identity, actions=actions, guards=row["guards"]))
        write(prior, dict(row, mode=mode, identity=identity, actions=actions))
        _report(root, row, mode, actions)
    if goal in ("polish", "finalize") or row["route"] in ("POLISH", "FINALIZE"):
        provenance.polish(root/"intake", pub, mode)
    return dict(row, mode=mode, actions=actions)
