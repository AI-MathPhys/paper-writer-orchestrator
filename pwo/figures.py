"""Plan the whole visual argument once, then produce and critique one figure at a time."""
from copy import deepcopy
from pathlib import Path
import re
import shutil
from .formal import fingerprint

from . import agents, editorial, narrative, tiles
from .common import Stop, check, digest, manifest, nonempty, read, strings, write

STYLE = Path(__file__).resolve().parents[1] / "writing/FIGURES.md"
ROUTES = {"figure-director": "astra", "figure-maker": "astra-max", "figure-reviewer": "astra"}


def jobs(plan, metrics, findings):
    check(nonempty(plan["opening"]) and nonempty(plan["rationale"]) and
          isinstance(plan["figures"], list) and len(plan["figures"]) <= 4, "Invalid visual plan")
    requests = [dict(id="opening", claim=plan["opening"], keys=[], caption="")]
    last = 1
    for i, spec in enumerate(plan["figures"], 1):
        finding, keys = spec["finding"], spec["keys"]
        check(type(finding) is int and last <= finding <= len(findings), "Invalid figure order")
        last = finding
        check(strings(keys) and keys and len(keys) == len(set(keys)) and set(keys) <= metrics.keys(),
              "Use registered figure measurements")
        check(nonempty(spec["claim"]) and strings(spec["panels"]) and 1 <= len(spec["panels"]) <= 4,
              "Specify the claim and one to four panels")
        caption = spec["caption"]
        check(nonempty(caption) and re.findall(r"\(([a-z])\)", caption) ==
              list("abcd"[:len(spec["panels"])]), "Caption must describe each panel in order")
        check(spec["callout"].count("[[figure]]") == 1, "Interpret each result figure once")
        for s in (caption, spec["callout"]):
            check(set(re.findall(r"\{\{([^}]+)\}\}", s)) <= set(keys)
                  and not re.search(r"[\d{}\[\]]", re.sub(r"\{\{[^}]+\}\}|\[\[figure\]\]", "", s)),
                  "Use bound measurements in figure prose")
        requests.append(dict(spec, id=f"figure-{i}"))
    return requests


def scripted(role, task):
    if role == "figure-director":
        return dict(opening="Certify a route even when the winner is unknown.",
                    rationale="Pair completion with search effort to explain the comparison.",
                    figures=[dict(finding=1, claim="Evaluation costs differ at equal completion.",
                                  keys=["joint", "joint_lo", "joint_hi", "leaf", "leaf_lo", "leaf_hi",
                                        "completed_joint", "completed_leaf"],
                                  panels=["Completion", "Restricted mean evaluations with intervals"],
                                  caption="Search effort at equal completion. (a) Completed campaigns for "
                                  "each policy on the depth-ten graph. (b) Restricted mean evaluations "
                                  "per campaign with marginal ninety-five percent intervals.",
                                  callout="The cost comparison in [[figure]] concerns policies with "
                                  "the same observed completion count.")])
    key = task["job"]["id"]
    if role == "figure-reviewer":
        return dict(target=key, verdict="PASS", edits=[], takeaway="Scripted test only.")
    if key == "opening":
        return dict(id=key, panels=[
            dict(title="Possible winners", left=["Case A", "Case B"], right=["Leaf X", "Leaf Y"],
                 links=[[0, 0], [1, 1]], note="Either leaf could still be best."),
            dict(title="Shared route", left=["Move A", "Move B"], right=["Leaf X", "Leaf Y"],
                 links=[[0, 0], [0, 1], [1, 1]], note="Move A reaches both candidates."),
            dict(title="First decision", left=["Case A", "Case B"], right=["Move A"],
                 links=[[0, 0], [1, 0]], note="Both cases justify the same first move.")])
    return dict(id=key, panels=[
        dict(title="Certification", unit="Completed campaigns", kind="bar",
             rows=[dict(label="CD-Joint", value="completed_joint"), dict(label="Best-Leaf", value="completed_leaf")]),
        dict(title="Search effort", unit="Mean evaluations", kind="interval",
             rows=[dict(label="CD-Joint", value="joint", low="joint_lo", high="joint_hi"),
                   dict(label="Best-Leaf", value="leaf", low="leaf_lo", high="leaf_hi")])])


def assess(job, claim, data, image, ask):
    key = job["id"]
    reviewed = dict(job)
    for metric, row in data.items():
        for field in ("caption", "callout"):
            if field in reviewed:
                reviewed[field] = reviewed[field].replace("{{" + metric + "}}", row["display"])
    report = ask("figure-reviewer", dict(job=reviewed, local_text=claim, metrics=data), (image,))
    report = editorial.validate_report(key, report)
    check((report["verdict"] == "PASS") == (not report["edits"]), "Inconsistent figure review")
    return report


def produce(folder, draft, metrics, story, live=False, retry=False, previous=None):
    """Store validated scene data, actual PDF previews, and independent review records."""
    style = STYLE.read_text(encoding="utf-8")
    findings = draft["sections"][2]["subsections"]
    measures = {k: {f: v[f] for f in ("label", "display")} for k, v in metrics.items()}

    def ask(role, task, images=()):
        print(f"[{folder.parent.name}] {role} {task.get('job', {}).get('id', '')}", flush=True)
        if not live:
            return scripted(role, task)
        return agents.ask(role, folder, dict(task, style=style), ROUTES[role], retry, images=images)

    plan = ask("figure-director", dict(draft=draft, findings=findings, story=story, metrics=measures,
                                      prior_visual_feedback=previous or {}))
    requests = jobs(plan, metrics, findings)
    write(folder / "plan.json", plan)
    write(folder / "style.md", style)
    records = []
    for job in requests:
        key = job["id"]
        claim = draft["abstract"] if key == "opening" else findings[job["finding"]-1]
        data = {k: measures[k] for k in job["keys"]}
        task = dict(job=job, local_text=claim, metrics=data)
        pdf, image = folder / (key+".pdf"), folder / (key+".png")
        for attempt in range(1, 4):
            scene = ask("figure-maker", task)
            history = folder / "attempts" / f"{key}-{attempt}"
            write(history / "scene.json", scene)
            try:
                tiles.draw(scene, job, metrics, folder)
            except (Stop, ValueError, KeyError, TypeError) as exc:
                if not live or attempt == 3:
                    raise
                task.update(feedback=str(exc), prior_scene=scene)
                continue
            narrative.render_image(pdf, image)
            report = assess(job, claim, data, image, ask)
            write(history / "review.json", dict(report, pdf_sha256=digest(pdf)))
            if report["verdict"] == "PASS" or attempt == 3:
                break
            task.update(feedback=report["edits"], prior_scene=scene)
        write(folder / f"{key}.json", scene)
        write(folder / f"{key}-review.json", report)
        records.append(dict(job=job, review=report, pdf_sha256=digest(pdf), attempts=attempt))
    write(folder / "index.json", dict(mode="live" if live else "fixture", routes=ROUTES, records=records,
                                     inputs=fingerprint([draft, metrics])))
    return records


def attach(draft, records):
    result = deepcopy(draft)
    for entry in records[1:]:
        job = entry["job"]
        paragraphs = result["sections"][2]["subsections"][job["finding"]-1]["paragraphs"]
        marker = "[[" + job["id"] + "]]"
        # A reference can live in an existing comparison. Never restate the same measurements.
        placeholders = set(re.findall(r"\{\{[^}]+\}\}", job["callout"]))
        existing = next((i for i, text in enumerate(paragraphs)
                         if placeholders and all(k in text for k in placeholders)), None)
        if existing is None:
            paragraphs.append(job["callout"].replace("[[figure]]", marker))
        else:
            text = paragraphs[existing]
            end = max(text.index(k) + len(k) for k in placeholders)
            stop = text.find(".", end)
            if stop == -1:
                stop = len(text)
            paragraphs[existing] = text[:stop] + " (" + marker + ")" + text[stop:]
    return result


def standalone(root, output, live, draft=None):
    from . import demo, evidence
    from .cycle import SAMPLE
    cfg = read(root / "project.json")
    article = read(draft) if draft else demo.reply("writer")
    check((live and draft) or (cfg == read(SAMPLE / "project.json") and not draft and
          manifest(root / "inputs") == manifest(SAMPLE / "inputs")),
          "Provide --draft with --live for custom papers")
    editorial.validate(article)
    check(not output.exists(), "Use a new figure directory")
    if live:
        agents.auth("astra-max")
    metrics = evidence.extract(root / "inputs", cfg["metrics"])
    return produce(output, article, metrics, cfg["brief"], live)


def recheck(root, output, scene_path, draft=None, note=None):
    """Re-render one saved production scene and request a fresh independent assessment."""
    index = read(output / "index.json")
    check(index["mode"] == "live" and index["routes"] == ROUTES, "Use an existing live figure set")
    check(scene_path.resolve().is_relative_to((output / "attempts").resolve()),
          "Select a saved maker attempt")
    scene = read(scene_path)
    record = next((r for r in index["records"] if r["job"]["id"] == scene["id"]), None)
    check(record, "Unknown figure")
    key = scene["id"]
    job = record["job"]
    from . import demo, evidence
    from .cycle import SAMPLE
    cfg = read(root / "project.json")
    check(draft or cfg == read(SAMPLE / "project.json"), "Use the original draft")
    article = read(draft) if draft else demo.reply("writer")
    metrics = evidence.extract(root / "inputs", cfg["metrics"])
    check(index["inputs"] == fingerprint([article, metrics]), "Changed inputs require a new plan")
    agents.auth(ROUTES["figure-reviewer"])
    attempt = record["attempts"] + 1
    work = output / "attempts" / f"{key}-{attempt}"
    data = {k: {f: metrics[k][f] for f in ("label", "display")} for k in job["keys"]}
    local = article["abstract"] if key == "opening" else article["sections"][2]["subsections"][job["finding"]-1]
    if note:
        task = dict(job=job, local_text=local, metrics=data, style=STYLE.read_text(encoding="utf-8"),
                    feedback=note, prior_scene=scene)
        scene = agents.ask("figure-maker", work, task, ROUTES["figure-maker"])
        write(work / "feedback.txt", note)
    write(work / "scene.json", scene)
    tiles.draw(scene, job, metrics, work)
    pdf, image = work / (key+".pdf"), work / (key+".png")
    narrative.render_image(pdf, image)
    report = assess(job, local, data, image, lambda role, task, images: agents.ask(
        role, work, dict(task, style=STYLE.read_text(encoding="utf-8")), ROUTES[role], images=images))
    write(work / "review.json", dict(report, pdf_sha256=digest(pdf)))
    for file in (pdf, image):
        shutil.copyfile(file, output / file.name)
    write(output / f"{key}.json", scene)
    write(output / f"{key}-review.json", report)
    record.update(review=report, attempts=attempt, pdf_sha256=digest(pdf))
    write(output / "index.json", index)
    return [record]
