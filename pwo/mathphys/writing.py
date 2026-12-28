"""Separate writing sessions, local critical readings and rendered figure checks."""
import re
from ..common import check, nonempty, strings, write, read
from . import render
from .engine import parallel


def validate_plan(plan, claims):
    body, apps = plan["sections"], plan["appendices"]
    check(isinstance(body, list) and body and isinstance(apps, list) and type(plan["conclusion"]) is bool
          and all(nonempty(plan[k]) for k in ("title", "rationale", "notation")), "Incomplete outline")
    seen = set()
    for s in body + apps:
        check(nonempty(s["heading"]) and nonempty(s["purpose"]) and strings(s["claims"]), "Incomplete section")
        for key in s["claims"]:
            check(key in claims and key not in seen and set(claims[key]["depends"]) <= seen,
                  "Order the claims by their dependencies and place each once")
            seen.add(key)
    check(seen == claims.keys(), "Outline did not place all claims")
    check(any(claims[k]["kind"] in ("theorem", "lemma", "proposition", "corollary")
              for s in body for k in s["claims"]), "Keep the main result in the body")


def reviewed(row):
    check(row["verdict"] in ("PASS", "REVISE") and nonempty(row["assessment"]) and nonempty(row["improvement"])
          and strings(row["edits"]) and bool(row["edits"]) == (row["verdict"] == "REVISE"),
          "Expected flow assessment, improvement and consistent required edits")
    return row


def split_existing(content):
    """Identify major journal sections without imposing an experimental-paper outline."""
    content = re.sub(r"\\begin\{abstract\}", "\n## Abstract\n", content)
    content = content.replace(r"\end{abstract}", "\n").replace(r"\appendix", "\n## Appendix\n")
    content = re.sub(r"\\section\*?\{([^{}]+)\}", r"\n## \1\n", content)
    content = re.sub(r"(?im)^[ \t]*abstract[.:]?[ \t]+(?=\S)", "## Abstract\n", content)
    content = re.split(r"(?im)^[ \t]*(?:\\begin\{thebibliography\}|\\bibliography\{|(?:#+ +)?references\s*$)", content)[0]
    parts = re.split(r"(?im)^[ \t]*(?:#{1,2} +|(?:\d{1,2}|[A-Z])\. +(?=[A-Z]))"
                     r"([^\n]{1,118})[ \t]*$|^[ \t]*(abstract|introduction|conclusions?|outlook)[. ]*$", content)
    result = []
    appendix = False
    for i in range(1, len(parts), 3):
        heading = (parts[i] or parts[i+1]).strip()
        body = parts[i+2].strip()
        appendix |= heading.lower().startswith("appendix")
        kind = ("appendix" if appendix else "abstract" if heading.lower() == "abstract" else
                "introduction" if heading.lower().startswith("intro") else
                "conclusion" if re.search(r"conclusion|outlook", heading, re.I) else "mathematics")
        if body:
            result.append((kind, heading, body))
    return result or [("mathematics", "Supplied text", content)]


def review_existing(session, packet):
    index = read(session.root / "intake/sources.json")["artifacts"]
    targets = {}
    for key, item in index.items():
        if item["kind"] != "document" or item.get("brief") or item.get("inventory"):
            continue
        path = (session.root / "inputs" / item["file"]).resolve()
        check(path.parent == session.root / "inputs", "Invalid article path")
        for i, (kind, heading, body) in enumerate(split_existing(path.read_text(encoding="utf8")), 1):
            for j in range(0, len(body), 40000):
                targets[f"{key}-{i}-{kind}-{j//40000+1}"] = dict(kind=kind, heading=heading,
                    section=body[j:j+40000], question=packet["question"], references=packet["references"])
    check(targets, "Import an article with --source for local reviews")
    reviews = parallel(targets, lambda key: reviewed(session.ask("review", targets[key])))
    destination = session.root / "intake/section-reviews.json"
    write(destination, reviews)
    return dict(verdict="REVIEWED", output=str(destination))


def validate_unit(unit):
    paras = unit["paragraphs"]
    check(strings(paras) and paras, "Empty manuscript section")
    markers = [m[1] for p in paras if (m := re.fullmatch(r"\{\{([a-z][a-z0-9_]*)\}\}", p))]
    check(markers == unit["claims"], "Keep every assigned claim in the agreed position")
    if unit["kind"] == "abstract":
        check(len(paras) == 1 and not re.search(r"\[@|\[\[|\{\{", paras[0]), "Use a standalone abstract")


def build(session, packet, thesis, claims, folder, feedback):
    context = dict(packet, thesis=thesis, claims=claims, feedback=feedback)
    plan = session.ask("outline", context)
    validate_plan(plan, claims)
    write(folder / "outline.json", plan)
    units = [dict(kind="introduction", heading="Introduction", purpose=thesis, claims=[])]
    units += [dict(s, kind="mathematics") for s in plan["sections"]]
    if plan["conclusion"]:
        units.append(dict(kind="conclusion", heading="Conclusion", purpose=thesis, claims=[]))
    units += [dict(s, kind="appendix") for s in plan["appendices"]]
    reports, targets = {}, {}
    shared = dict(thesis=thesis, title=plan["title"], notation=plan["notation"])
    def compose(spec, key, full=None):
        kind = spec["kind"]
        task = dict(context, outline=plan, assigned=spec, target=key)
        if full:
            task["completed"] = full
        for attempt in range(2):
            result = session.ask(kind, task, model="neon" if not attempt else "astra")
            unit = dict(spec, paragraphs=result["paragraphs"])
            validate_unit(unit)
            target = dict(shared, target=key, kind=kind, section=unit, claims={k: claims[k] for k in spec["claims"]},
                          references=packet["references"])
            review = reviewed(session.ask("review", target))
            write(folder / "reviews" / f"{key}-{attempt}.json", review)
            if review["verdict"] == "PASS":
                break
            task.update(previous=unit, revision=review)
        targets[key], reports[key] = target, review
        return unit
    def one(i):
        k = units[i]["kind"]
        return compose(units[i], "math-" + str(i) if k == "mathematics" else
                       "appendix-" + str(i - len(units) + len(plan["appendices"]) + 1) if k == "appendix" else k)
    body = list(parallel(range(len(units)), one).values())
    abstract = compose(dict(kind="abstract", heading="Abstract", claims=[], purpose=thesis), "abstract", body)
    article = dict(title=plan["title"], abstract=abstract["paragraphs"][0], units=body, figures=[])
    opening = dict(title=article["title"], abstract=article["abstract"], introduction=body[0]["paragraphs"])
    first = session.ask("reader", opening)
    check(all(nonempty(first.get(k)) for k in ("question", "claim", "scope", "consequence", "uncertainty")),
          "Incomplete independent reading")
    write(folder / "reading.json", first)
    targets["alignment"] = dict(opening=opening, reading=first, claims=claims, thesis=thesis)
    reports["alignment"] = reviewed(session.ask("alignment", targets["alignment"], model="fable"))
    director = session.ask("director", dict(article=article, claims=claims))
    jobs = director["figures"]
    check(nonempty(director["reason"]) and isinstance(jobs, list) and len(jobs) <= 3, "Select up to three figures")
    write(folder / "figures.json", director)
    tasks = []
    for job in jobs:
        i = job["section"]
        check(type(i) is int and 1 <= i <= len(plan["sections"]) and job["claim"] in units[i]["claims"]
              and nonempty(job["purpose"]), "Ground the illustration in a body result")
        tasks.append(dict(job=job, section=body[i], claim=claims[job["claim"]]))
    def make(i):
        return dict(job=jobs[i], scene=session.ask("figure", tasks[i]))
    article["figures"] = list(parallel(range(len(tasks)), make).values())
    for attempt in range(2):
        images = render.compile_paper(folder / "paper", article, claims, packet["references"])
        rejected = []
        for i, image in enumerate(images):
            key = f"figure-{i+1}"
            target = dict(tasks[i], scene=article["figures"][i]["scene"])
            review = reviewed(session.ask("figure-review", target, image=image))
            write(folder / "reviews" / f"{key}-{attempt}.json", review)
            targets[key], reports[key] = target, review
            if review["verdict"] == "REVISE":
                rejected.append(i)
                tasks[i].update(previous=target["scene"], revision=review)
        if not rejected or attempt:
            break
        for i in rejected:
            article["figures"][i] = make(i)
    write(folder / "article.json", article)
    sequence = ["abstract", "introduction", *[f"math-{i}" for i in range(1, len(plan["sections"])+1)]]
    sequence += ["conclusion", *[f"appendix-{i}" for i in range(1, len(plan["appendices"])+1)], "alignment"]
    sequence.extend(f"figure-{i}" for i in range(1, len(jobs)+1))
    targets = {k:targets[k] for k in sequence if k in targets}
    write(folder / "targets.json", targets)
    write(folder / "reviews.json", reports)
    lines = ["# Independent section and figure reviews", ""]
    for k in targets:
        row = reports[k]
        lines += ["## " + k + " · " + row["verdict"], "", row["assessment"], "", row["improvement"], ""]
        lines.extend("- " + edit for edit in row["edits"])
    write(folder / "feedback.md", "\n".join(lines) + "\n")
    return article, [edit for r in reports.values() for edit in r["edits"]]
