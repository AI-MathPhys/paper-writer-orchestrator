"""Plan the whole visual argument once, then produce and critique one figure at a time."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import re
import shutil
from .formal import fingerprint

from . import agents, displays, editorial, lengths, ml_article, narrative, tiles
from .common import Stop, check, digest, manifest, nonempty, read, strings, write

STYLE = Path(__file__).resolve().parents[1] / "writing/FIGURES.md"
ROUTES = {"figure-director": "astra", "figure-maker": "astra-max", "figure-reviewer": "astra"}


def jobs(plan, metrics, findings):
    check(nonempty(plan["opening"]) and nonempty(plan["rationale"]) and
          isinstance(plan["figures"], list) and len(plan["figures"]) <= 4, "Invalid visual plan")
    requests = [dict(id="opening", claim=plan["opening"], keys=[], caption="")]
    main = [spec for spec in plan["figures"] if spec.get("placement") == "main"]
    check(main, "Include at least one numbered main experiment figure tied to a finding. "
          "The graphical abstract, tables and supplementary figures do not count.")
    check(len(main) <= 2 or nonempty(plan.get("exception")),
          "Explain why more than two main figures are indispensable or move secondary figures to the supplement")
    last = 1
    supporting = False
    for i, spec in enumerate(plan["figures"], 1):
        check(spec.get("placement") in ("main", "supplement") and nonempty(spec.get("why_visual")),
              "Give a placement and explain what a figure reveals beyond a table")
        if spec["placement"] == "supplement" and not supporting:
            supporting, last = True, 1
        check(not supporting or spec["placement"] == "supplement", "List main figures before supplementary figures")
        finding, keys = spec["finding"], spec["keys"]
        check(type(finding) is int and last <= finding <= len(findings), "Invalid figure order")
        last = finding
        check(strings(keys) and keys and len(keys) == len(set(keys)) and set(keys) <= metrics.keys(),
              "Use registered figure measurements")
        check(nonempty(spec["claim"]) and strings(spec["panels"]) and 1 <= len(spec["panels"]) <= 4,
              "Specify the claim and one to four panels")
        check(supporting or len(main) < 2 or len(spec["panels"]) <= 2,
              "With multiple main figures keep each to one row of at most two panels")
        caption = spec["caption"]
        check(nonempty(caption) and re.findall(r"\(([a-z])\)", caption) ==
              list("abcd"[:len(spec["panels"])]), "Caption must describe each panel in order")
        check(spec["callout"].count("[[figure]]") == 1, "Interpret each result figure once")
        for s in (caption, spec["callout"]):
            free = re.sub(r"\{\{[^}]+\}\}|\[\[figure\]\]", "", s)
            check(set(re.findall(r"\{\{([^}]+)\}\}", s)) <= set(keys)
                  and ml_article.plain(free) and not re.search(r"[{}\[\]]", free),
                  "Use bound measurements in figure prose")
        requests.append(dict(spec, id=f"figure-{i}"))
    return requests


def placement(plan, candidates, findings):
    """Choose complete, ledger-backed tables. Unselected rows remain in the supplement."""
    available = {t["id"]: t for t in candidates if t["finding"] and t["type"] == "table"}
    selected = {}
    check(isinstance(plan.get("main_tables"), list), "Select the main tables, possibly none")
    for item in plan["main_tables"]:
        key = item["id"]
        check(key in available and key not in selected, "Unknown or duplicate main table")
        check(type(item["finding"]) is int and 1 <= item["finding"] <= len(findings)
              and nonempty(item.get("reason")), "Give a finding and reason for each main table")
        marker = available[key]["marker"]
        sentence = item.get("callout")
        check(nonempty(sentence) and sentence.count(marker) == 1
              and ml_article.plain(sentence.replace(marker, ""))
              and not re.search(r"[{}\[\]]", sentence.replace(marker, "")),
              "Each main table needs an interpretation with its exact marker")
        selected[key] = {field: item[field] for field in ("finding", "reason", "callout")}
        selected[key]["keys"] = available[key]["keys"]
    extra = [t["id"] for t in candidates if t["id"] not in selected]
    extra += [f"figure-{i}" for i, f in enumerate(plan["figures"], 1) if f["placement"] == "supplement"]
    lead = plan.get("supplement_lead", "")
    if extra:
        check(nonempty(lead) and ml_article.plain(lead) and not re.search(r"[{}\[\]]", lead),
              "Introduce the supplementary comparisons with a short declarative statement of purpose")
    groups = plan.get("supplement_groups", [])
    check(isinstance(groups, list) and (len(extra) <= 2 or len(groups) >= 2),
          "Group longer supplements by scientific question and connect the comparisons")
    if groups:
        order = []
        for group in groups:
            check(strings(group["displays"]) and group["displays"] and
                  all(nonempty(group[k]) and ml_article.plain(group[k]) and not re.search(r"[{}\[\]]", group[k])
                      for k in ("heading", "paragraph")), "Explain the scientific role of each display group")
            order.extend(group["displays"])
        check(sorted(order) == sorted(extra), "Include every supplementary display exactly once")
        extra = order
    return dict(main_tables=selected, supplementary=extra, supplement_lead=lead if extra else "", groups=groups,
                rationale=plan["rationale"])


def scripted(role, task):
    if role == "figure-director":
        return dict(opening="Certify a route even when the winner is unknown.",
                    rationale="Keep the contrast in search effort visible and reserve exact lookups for the supplement.",
                    main_tables=[],
                    supplement_lead="The two policies differ in mean search cost. Their reported intervals "
                                    "overlap slightly. Each describes an individual mean, so neither gives "
                                    "the uncertainty in the difference between policies.",
                    figures=[dict(finding=1, claim="Evaluation costs differ at equal completion.",
                                  placement="main", why_visual="Aligned panels show the cost gap relative to the "
                                                               "width of the marginal intervals at equal completion.",
                                  keys=["joint", "joint_lo", "joint_hi", "leaf", "leaf_lo", "leaf_hi",
                                        "completed_joint", "completed_leaf"],
                                  panels=["Completion", "Restricted mean evaluations with intervals"],
                                  caption="Search effort at equal completion. (a) Completed campaigns for "
                                  "each policy on the depth-ten graph. (b) Restricted mean evaluations "
                                  "per campaign with marginal ninety-five percent intervals.",
                                  callout="The intervals in [[figure]] show how far apart the two estimates "
                                          "lie relative to their individual uncertainty.")])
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


def produce(folder, draft, metrics, story, live=False, retry=False, previous=None, tables=None, article=None):
    """Store validated scene data, actual PDF previews, and independent review records."""
    style = STYLE.read_text(encoding="utf-8")
    findings = draft["sections"][2]["subsections"]
    measures = {k: {f: v[f] for f in ("label", "display")} for k, v in metrics.items()}

    def ask(role, task, images=()):
        print(f"[{folder.parent.name}] {role} {task.get('job', {}).get('id', '')}", flush=True)
        if not live:
            return scripted(role, task)
        return agents.ask(role, folder, dict(task, style=style), ROUTES[role], retry, images=images)

    article = article or ml_article.profile()
    brief = dict(draft=draft, findings=findings, story=story, metrics=measures, tables=tables or [],
                 main_pages=article["main_pages"], page_plan=lengths.ml_guide(article["main_pages"]),
                 article_type=article["type"], prior_visual_feedback=previous or {})
    for attempt in range(2):
        plan = ask("figure-director", brief)
        try:
            requests = jobs(plan, metrics, findings)
            layout = placement(plan, tables or [], findings)
            break
        except (Stop, KeyError, TypeError) as exc:
            if not live or attempt:
                raise
            brief.update(correction=str(exc), prior_plan=plan)
    write(folder / "plan.json", plan)
    write(folder / "style.md", style)
    def build_figure(job):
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
        return dict(job=job, review=report, pdf_sha256=digest(pdf), attempts=attempt)

    if live and len(requests) > 1:
        with ThreadPoolExecutor(max_workers=min(4, len(requests))) as pool:
            records = list(pool.map(build_figure, requests))
    else:
        records = [build_figure(job) for job in requests]
    if tables is not None:
        records[0]["layout"] = layout
        write(folder / "placement.json", layout)
    write(folder / "index.json", dict(mode="live" if live else "fixture", routes=ROUTES, records=records,
                                     inputs=fingerprint([draft, metrics])))
    return records


class RenderSet:
    """Keep the ML scene, embedded PDF, review receipts and table layout on the same trial."""
    def __init__(self, snapshot, tables, visuals, metrics, retry):
        self.folder = snapshot/"visuals"
        self.metrics = metrics
        self.items = {t["id"]:deepcopy(t) for t in tables}
        self.original = {t["id"]:t for t in tables}
        self.assets = displays.Assets()
        if visuals:
            self.index = read(self.folder/"index.json")
            self.plan = read(self.folder/"plan.json")
            for row in visuals:
                key = row["job"]["id"]
                self.items[key] = dict(row,scene=read(self.folder/(key+".json")))

        def ask(role,task,model,images):
            return agents.ask(role,snapshot,task,model,retry,images=images)
        def evidence(key,item):
            return {k:{f:metrics[k][f] for f in ("label","display")} for k in item.get("job",item)["keys"]}
        self.repair = displays.Repair(ask,lambda state:state[1],self.prepare,evidence)

    def prepare(self, key, item, previous):
        if "scene" not in item:
            return
        if item["scene"] == previous["scene"]:
            tiles.validate(item["scene"],item["job"],self.metrics)
            return
        def draw(dest):
            tiles.draw(item["scene"],item["job"],self.metrics,dest)
            narrative.render_image(dest/(key+".pdf"),dest/(key+".png"))
        item["pdf_sha256"] = self.assets.stage(self.folder,(key+".pdf",key+".png"),draw)

    def sync(self, items, final=False):
        settings, rows = {}, []
        for key,item in items.items():
            changes = {k:item[k] for k in ("float","wrap","spacing") if k in item}
            if key in self.original and item["caption"] != self.original[key]["caption"]:
                changes["caption"] = item["caption"]
            if changes:
                settings[key] = changes
            if "scene" not in item:
                continue
            self.assets.sync(self.folder,key+".pdf",item["pdf_sha256"])
            row = {k:v for k,v in item.items() if k not in ("scene","float","layout_review")}
            if final and "layout_review" in item:
                review = item["layout_review"]
                check(review["verdict"]=="PASS","Unapproved figure")
                row["review"] = dict(target=key,verdict="PASS",edits=[],takeaway=review["assessment"])
                write(self.folder/f"{key}.json",item["scene"])
                write(self.folder/f"{key}-review.json",row["review"])
                if key != "opening":
                    self.plan["figures"][len(rows)-1]["caption"] = row["job"]["caption"]
            rows.append(row)
        if rows:
            write(self.folder/"index.json",dict(self.index,records=rows))
            if final:
                write(self.folder/"plan.json",self.plan)
        return rows or None, settings


def attach(draft, records):
    result = deepcopy(draft)
    for key, table in records[0].get("layout", {}).get("main_tables", {}).items():
        finding = result["sections"][2]["subsections"][table["finding"]-1]
        marker = "[[" + key + "]]"
        paragraphs = finding["paragraphs"]
        if marker in " ".join(paragraphs):
            continue
        # Attach the lookup to a comparison the author already made when possible.
        for i, text in enumerate(paragraphs):
            matches = [m for m in re.finditer(r"\{\{([^}]+)\}\}", text) if m[1] in table["keys"]]
            if len({m[1] for m in matches}) >= 2:
                stop = text.find(".", matches[-1].end())
                stop = len(text) if stop < 0 else stop
                paragraphs[i] = text[:stop] + " (" + marker + ")" + text[stop:]
                break
        else:
            paragraphs.append(table["callout"])
    for entry in records[1:]:
        job = entry["job"]
        if job["placement"] == "supplement":
            continue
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
    cfg.pop("pwo_schema", None)
    article = read(draft) if draft else demo.reply("writer")
    check((live and draft) or (cfg == read(SAMPLE / "project.json") and not draft and
          manifest(root / "inputs") == manifest(SAMPLE / "inputs")),
          "Provide --draft with --live for custom papers")
    editorial.validate(article)
    check(not output.exists(), "Use a new figure directory")
    if live:
        agents.auth("astra-max")
    metrics = evidence.extract(root / "inputs", cfg["metrics"])
    from .paper import display_plan
    return produce(output, article, metrics, cfg["brief"], live,
                   tables=display_plan(metrics, tables=cfg.get("tables")))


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
    check(draft or {k:v for k,v in cfg.items() if k != "pwo_schema"} == read(SAMPLE / "project.json"), "Use the original draft")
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
