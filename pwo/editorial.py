"""One small, independently reviewable manuscript unit per request."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re

from . import agents, policy
from .common import Stop, check, nonempty, read, strings, write

WRITING = Path(__file__).resolve().parents[1] / "writing"
MAIN = ["Introduction", "Methods", "Experiments", "Discussion"]
APPENDIX = ["Extended related work", "Extended theory", "Reproducibility"]
REPRO = ["Data sources", "Preprocessing", "Quality control"]


def guide():
    return {name: (WRITING / (name + ".md")).read_text(encoding="utf-8")
            for name in ("STYLE", "RUBRICS")}


def rubric(text, heading):
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    rows = dict(zip(parts[1::2], parts[2::2]))
    check(heading in rows and rows[heading].strip(), f"Missing review rubric for {heading}")
    return rows[heading].strip()


def validate(draft):
    check(nonempty(draft.get("title")) and nonempty(draft.get("abstract")), "Title and abstract required")
    check(not re.search(r"\d|\{\{|\[\[|\[@", draft["abstract"]),
          "Keep individual measurements, citations and display references out of the abstract")

    def headings(nodes):
        check(isinstance(nodes, list), "Expected section list")
        names = [s["heading"] for s in nodes]
        check(strings(names) and len(set(names)) == len(names), "Missing or duplicate heading")
        return names

    main, appendix = draft.get("sections"), draft.get("appendix")
    check(headings(main) == MAIN, "Expected Introduction, Methods, Experiments, Discussion")
    contribution = main[0].get("contribution")
    check(nonempty(contribution) and "\n" not in contribution and not re.search(r"\{\{|\[\[", contribution),
          "End the introduction with one high-level contribution paragraph")
    outlook = main[3].get("outlook")
    check(strings(outlook) and 1 <= len(outlook) <= 2 and all("\n" not in p for p in outlook),
          "Outlook requires one or two forward-looking paragraphs")
    check(headings(appendix)[:3] == APPENDIX, "Expected extended related work, theory, reproducibility")
    check(main[2].get("subsections"), "Give each experimental finding a subsection")
    check(headings(appendix[2].get("subsections", []))[:3] == REPRO,
          "Reproducibility needs Data sources, Preprocessing, Quality control")
    for section in main + appendix:
        children = section.get("subsections", [])
        headings(children)
        for block in [section, *children]:
            check(not re.fullmatch(r"(?i)(?:our contribution[s]?|outlook)\.?", block["heading"].strip()),
                  "Use the dedicated contribution and outlook fields")
            for proof in block.get("proofs", []):
                if section in appendix and len(block["proofs"]) > 1:
                    check(nonempty(proof.get("motivation")), "Connect each supplementary result to the argument")
            check(not re.search(r"(?i)\bchecklist\b", block["heading"]) and not re.fullmatch(
                  r"(?i)(?:code|data|code and data|data and code) availability(?: statement)?|"
                  r"(?:AI use|use of AI|AI disclosure)(?: statement)?", block["heading"].strip()),
                  "Leave fixed statements and the checklist out of the draft")
            check(strings(block.get("paragraphs")) and block["paragraphs"], "Empty prose block")
            check(not any(policy.PLACEHOLDER in p or re.match(r"(?i)^(?:code availability|data availability|"
                      r"AI use statement|(?:NeurIPS )?checklist)\s*[:.]", p.strip()) for p in block["paragraphs"]),
                  "Leave administrative statements to the renderer")
            check(block is section or "subsections" not in block, "Use a single subsection level")


def save_inputs(snapshot, draft, outline, displays, rules):
    validate(draft)
    story = {k: outline[k] for k in ("question", "contribution", "visual")}
    check(all(nonempty(x) for x in story.values()), "Incomplete story")
    write(snapshot / "editorial/input.json", dict(draft=draft, story=story, displays=displays))
    write(snapshot / "editorial/guide.json", rules)


def supplement_target(items, rules, parts):
    """A reader who sees only the supplement can detect missing definitions and transitions."""
    if not parts or "## Supplementary narrative" not in rules["RUBRICS"]:
        return
    texts = [p if isinstance(p, str) else json.dumps(p, ensure_ascii=False) for p in parts]
    # Keep both sides of every transition when a long supplement needs excerpts.
    budget = 51000 // len(texts)
    def excerpt(text):
        return text if len(text) <= budget else text[:budget//2] + "\n[Middle omitted]\n" + text[-(budget//2):]
    kind = "Supplementary narrative"
    task = dict(target="supplement-flow", kind=kind, title="Supplementary material",
                scope="Independent reading. Judge continuity and meaning using only these passages.",
                content=[excerpt(t) for t in texts])
    items["supplement-flow"] = dict(task=task, style=rules["STYLE"], rubric=rubric(rules["RUBRICS"], kind))


def targets(snapshot, draft=None):
    """Build an allowlist of fields. Never copy the entire paper to a local reviewer."""
    spec = read(snapshot / "editorial/input.json")
    rules = read(snapshot / "editorial/guide.json")
    frozen = draft is None
    if frozen:
        draft = spec["draft"]
    # Archived cycles keep their original contract and section names for feedback.
    if "## Outlook" in rules["RUBRICS"]:
        validate(draft)
    evidence = snapshot / "evidence"
    scope = read(evidence / "scope.json")
    metrics = read(evidence / "metrics.json")
    refs = read(evidence / "references.json")
    displays = spec["displays"]
    question = {k: spec["story"][k] for k in ("question", "contribution")}
    main, appendix = draft["sections"], draft["appendix"]
    items = {}

    def add(key, kind, content, *, data=False, literature=False):
        task = dict(target=key, kind=kind, title=draft["title"], story=question,
                    scope=scope, content=content)
        if data:
            task["measurements"] = metrics
        if literature:
            task["references"] = refs
        items[key] = {"task": task, "style": rules["STYLE"],
                      "rubric": rubric(rules["RUBRICS"], kind)}

    add("abstract", "Abstract", {"text": draft["abstract"],
                                "words": len(draft["abstract"].split())}, data=True)
    add("introduction", MAIN[0], main[0], literature=True)
    add("methods", MAIN[1], main[1])
    setup = {k: v for k, v in main[2].items() if k != "subsections"}
    for i, finding in enumerate(main[2]["subsections"], 1):
        add(f"finding-{i}", MAIN[2], dict(setup=setup, finding=finding,
            displays=[d for d in displays if d["finding"] == i]), data=True)
    add("discussion", MAIN[3], {k: v for k, v in main[3].items() if k != "outlook"}, data=True)
    if "## Outlook" in rules["RUBRICS"]:
        add("outlook", "Outlook", main[3]["outlook"])
    add("related-work", APPENDIX[0], appendix[0], literature=True)
    add("theory", APPENDIX[1], appendix[1])
    add("reproducibility", APPENDIX[2], appendix[2], data=True)
    for i, section in enumerate(appendix[3:], 1):
        add(f"supplement-{i}", "Supplement", section, data=True)
    parts = [*appendix, *[d for d in displays if not d["finding"]]]
    tex = snapshot / "paper/main.tex"
    if frozen and tex.is_file():
        tail = policy.review_text(tex.read_text(encoding="utf-8")).partition(r"\appendix")[2]
        if tail:
            parts = [s for s in re.split(r"(?m)(?=^\\section\{)", tail) if s.strip()]
    supplement_target(items, rules, parts)
    add("figures", "Figures", {"proposal": spec["story"]["visual"], "displays": displays,
                              "findings": [s["heading"] for s in main[2]["subsections"]]}, data=True)
    for display in displays:
        if display["type"] == "table":
            add(display["id"], "Tables", display, data=True)
    return items


def validate_report(key, row):
    check(isinstance(row, dict) and row.get("target") == key, f"Wrong review target for {key}")
    edits = row.get("edits")
    check(row.get("verdict") in ("PASS", "REVISE") and nonempty(row.get("takeaway"))
          and isinstance(edits, list) and len(edits) <= 3
          and (row["verdict"] == "PASS" or edits), f"Invalid editorial report for {key}")
    for edit in edits:
        check(isinstance(edit, dict) and all(nonempty(edit.get(k)) for k in
              ("location", "problem", "action")), f"Incomplete edit for {key}")
    scoped = policy.filter_report(row)
    if edits and not scoped["edits"]:
        scoped["verdict"] = "PASS"
    return scoped


def review_all(folder, mode, provider, retry, resume, *, items=None, images=None):
    if items is None:
        items = targets(folder / "snapshot")
    out = folder / "editorial"

    def review(key):
        path = out / f"{key}.json"
        if resume and path.is_file():
            try:
                return validate_report(key, read(path))
            except (ValueError, Stop):
                pass
        print(f"[{folder.parents[1].name}/{folder.name}] review {key}", flush=True)
        if mode == "fixture":
            row = {"target": key, "verdict": "PASS", "takeaway": "Scripted example only.",
                   "edits": []}
        else:
            pictures = (images or {}).get(key)
            options = {"images": pictures} if pictures else {}
            row = agents.ask("section", folder / "snapshot", items[key], provider, retry, **options)
        row = validate_report(key, row)
        write(path, row)
        return row

    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(zip(items, pool.map(review, items)))


def review_warning(reviews):
    if len(reviews) >= 4 and all(r["verdict"] == "REVISE" and len(r["edits"]) == 3
                                 for r in reviews.values()):
        return ("Every reviewer requested the maximum number of edits. Check for repeated "
                "objections and misplaced expectations before acting on the recommendations.")
    return ""


def summarize(folder, reviews, coherence, mode):
    coherence = policy.filter_report(coherence)
    check(nonempty(coherence["takeaway"]) and strings(coherence["edits"])
          and len(coherence["edits"]) <= 3, "Missing coherence check")
    lines = ["# Section feedback", "", f"Review mode · {mode}", ""]
    warning = review_warning(reviews)
    if warning:
        lines.extend(["**Review quality warning**", "", warning, ""])
    changes = {}
    for key, row in reviews.items():
        lines.extend([f"## [{key}]({key}.json) · {row['verdict']}", "", row["takeaway"], ""])
        for edit in row["edits"]:
            lines.extend([f"- **{edit['location']}** — {edit['problem']} {edit['action']}"])
        if row["verdict"] == "REVISE":
            changes[key] = row["edits"]
        lines.append("")
    lines.extend(["## Coherence", "", coherence["takeaway"], ""])
    lines.extend(f"- {edit}" for edit in coherence["edits"])
    if coherence["edits"]:
        changes["coherence"] = coherence["edits"]
    write(folder / "editorial/coherence.json", coherence)
    write(folder / "editorial/index.md", "\n".join(lines) + "\n")
    return changes
