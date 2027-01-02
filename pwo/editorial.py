"""One small, independently reviewable manuscript unit per request."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re

from . import agents, hygiene, lengths, ml_article, policy, tone
from .common import SCHEMA, Stop, check, nonempty, read, schema, strings, write

WRITING = Path(__file__).resolve().parents[1] / "writing"
MAIN = ["Introduction", "Methods", "Experiments", "Discussion"]
APPENDIX = ["Extended related work", "Extended theory", "Reproducibility"]
REPRO = ["Data sources", "Preprocessing", "Quality control"]
DISPLAY_KINDS = {"Graphical abstract", "Figures", "Supporting figure", "Tables"}


def guide(article=None, *, choose=False):
    article = article or ml_article.profile()
    rules = {name: (WRITING / (name + ".md")).read_text(encoding="utf-8")
             for name in ("STYLE", "RUBRICS")}
    estimates = ", ".join(f"{k} {a}–{b}" for k, (a,b) in lengths.ML.items())
    rules["ml_article"] = article
    rules["STYLE"] += "\n\n" + ml_article.instructions(article, choose) + "\n" + lengths.ml_guide(article["main_pages"])
    if article["main_pages"] == ml_article.DEFAULT_PAGES:
        rules["STYLE"] += "\nApproximate prose words by section — " + estimates + "."
    if choose:
        rules["RUBRICS"] = re.sub(r"(?ms)^## Methods\n.*?(?=^## )",
            "## Methods\n\nApply the section-two guidance of the selected ML type.\n\n",rules["RUBRICS"])
    elif article["type"] in ml_article.DESIGN:
        rules["RUBRICS"] = re.sub(r"(?ms)^## Methods\n.*?(?=^## )",
            "## Methods\n\nCheck that task definitions, curation and split design address the stated "
            "evaluation gap. Require clear eligibility, metrics, leakage controls and reference models. "
            "Keep measured performance and empirical conclusions in Experiments.\n\n",rules["RUBRICS"])
    return rules


def rubric(text, heading):
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    rows = dict(zip(parts[1::2], parts[2::2]))
    check(heading in rows and rows[heading].strip(), f"Missing review rubric for {heading}")
    prompt = rows[heading].strip()
    if heading not in DISPLAY_KINDS:
        unit = "this finding" if heading == "Experiments" else f"this {heading.lower()} passage"
        prompt += (f"\n\nHow is the flow of {unit}? How could it be improved? "
                   "Give a specific transition and a concrete suggestion in flow.assessment "
                   "and flow.improvement, including on PASS.")
    return prompt


def validate(draft, *, historical=False, article=None):
    check(nonempty(draft.get("title")) and nonempty(draft.get("abstract")), "Title and abstract required")
    check(ml_article.plain(draft["abstract"]) and not re.search(r"\{\{|\[\[|\[@", draft["abstract"]),
          "Keep individual measurements, citations and display references out of the abstract")
    if not historical:
        wc = lengths.abstract_words(draft["abstract"])
        check(wc <= lengths.ABSTRACT_MAX,
              f"Abstract is too long ({wc} words; hard limit {lengths.ABSTRACT_MAX}, target 110–165). "
              "Compress or cut elsewhere rather than appending so the abstract stays within 110–165 words.")
        check(not tone.has_em_dash(draft["title"]) and not tone.has_em_dash(draft["abstract"]),
              "Do not use em dashes (— or ---) in the title or abstract")

    def headings(nodes):
        check(isinstance(nodes, list), "Expected section list")
        names = [s["heading"] for s in nodes]
        check(strings(names) and len(set(names)) == len(names), "Missing or duplicate heading")
        return names

    main, appendix = draft.get("sections"), draft.get("appendix")
    titles = headings(main)
    check(len(titles)==4 and titles[0]==MAIN[0] and titles[2:]==MAIN[2:]
          and ml_article.framework(titles[1]), "Expected Introduction, framework, Experiments, Discussion")
    if article:
        check(titles[1]==article["heading"], "Use the agreed second section heading "+article["heading"])
    contribution = main[0].get("contribution")
    check(nonempty(contribution) and "\n" not in contribution and not re.search(r"\{\{|\[\[", contribution),
          "End the introduction with one high-level contribution paragraph")
    outlook = main[3].get("outlook")
    check(strings(outlook) and 1 <= len(outlook) <= 2 and all("\n" not in p for p in outlook),
          "Outlook requires one or two forward-looking paragraphs")
    check(headings(appendix)[:3] == APPENDIX, "Expected extended related work, theory, reproducibility")
    opening = draft.get("appendix_intro")
    check((historical and "appendix_intro" not in draft) or
          (nonempty(opening) and "\n" not in opening and policy.PLACEHOLDER not in opening),
          "Write appendix_intro as one paragraph connecting the main finding to the supporting argument")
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
            check(not re.search(r"(?i)\bchecklist\b", block["heading"]) and not policy.reserved_heading(block["heading"]),
                  "Leave fixed statements and the checklist out of the draft")
            check(strings(block.get("paragraphs")) and block["paragraphs"], "Empty prose block")
            check(not any(policy.PLACEHOLDER in p or re.match(r"(?i)^(?:code availability|data availability|"
                      r"AI use statement|reproducibility statement|(?:NeurIPS )?checklist)\s*[:.]", p.strip())
                      for p in block["paragraphs"]),
                  "Leave administrative statements to the renderer")
            check(block is section or "subsections" not in block, "Use a single subsection level")
            if not historical:
                texts = [block["heading"], *block["paragraphs"], block.get("contribution", ""),
                         *(block.get("outlook") or ())]
                texts.extend(e.get("explanation", "") for e in block.get("equations", []))
                for proof in block.get("proofs", []):
                    texts.extend(proof.get(k, "") for k in ("motivation", "statement", "proof"))
                check(not any(tone.has_em_dash(t) for t in texts if isinstance(t, str)),
                      "Do not use em dashes (— or ---) anywhere in manuscript text")
    if not historical and isinstance(opening, str):
        check(not tone.has_em_dash(opening), "Do not use em dashes (— or ---) in appendix_intro")


def save_inputs(snapshot, draft, outline, displays, rules, studies=None, comparisons=None):
    validate(draft, article=rules.get("ml_article"))
    story = {k: outline[k] for k in ("question", "contribution", "visual")}
    check(all(nonempty(x) for x in story.values()), "Incomplete story")
    spec = dict(pwo_schema=SCHEMA, draft=draft, story=story, displays=displays)
    if rules.get("ml_article"):
        spec["ml_article"] = rules["ml_article"]
    if comparisons:
        spec["comparisons"] = comparisons
    if studies is not None:
        spec["application_studies"] = studies
    write(snapshot / "editorial/input.json", spec)
    write(snapshot / "editorial/guide.json", rules)


def scope_edits(spec):
    """Check verifiable bindings. Leave the meaning of the prose to the reviewers."""
    from .applications import distinct
    edits = {}
    methods, experiments = spec["draft"]["sections"][1:3]
    prose = "\n".join(p for block in [methods, *methods.get("subsections", [])] for p in block["paragraphs"])
    design = spec.get("ml_article",{}).get("design_metrics",[])
    markers = set(re.findall(r"\{\{([a-z][a-z0-9_-]*)\}\}", prose))
    if markers.difference(design) or re.search(r"\[\[(?:figure|table)", prose):
        edits["methods"] = [dict(location=methods["heading"], problem="Empirical evidence appears in the framework.",
                                 action="Move measured results and experimental displays to Experiments.")]
    abs_check = hygiene.check_abstract_length(spec["draft"].get("abstract", ""))
    if abs_check["blocker"]:
        edits["abstract"] = [dict(location="Abstract", problem=abs_check["blocker"],
                                  action="Compress or cut secondary clauses so the abstract stays within 110–165 words.")]
    if "application_studies" not in spec:
        return edits
    covered = {}
    for i, finding in enumerate(experiments["subsections"], 1):
        keys = set(re.findall(r"\{\{([a-z][a-z0-9_-]*)\}\}", "\n".join(finding["paragraphs"])))
        for display in spec["displays"]:
            if display["finding"] == i:
                keys.update(display["keys"])
        for name, study in spec["application_studies"].items():
            if {study["outcome"], study["baseline"]} <= keys:
                covered[name] = study
    if distinct(covered) < 2:
        edits["experiments"] = [dict(location="Experiments",
            problem="Fewer than two distinct reviewed applications have a grounded main-text comparison.",
            action="Show the method and baseline for each in its finding or main display. "
                   "Request more evidence if needed.")]
    return edits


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
    legacy = schema(spec) == 1
    rules = read(snapshot / "editorial/guide.json")
    frozen = draft is None
    if frozen:
        draft = spec["draft"]
    # Archived cycles keep their original contract and section names for feedback.
    if not frozen or not legacy or "## Outlook" in rules["RUBRICS"]:
        validate(draft, historical=frozen and legacy, article=rules.get("ml_article"))
    evidence = snapshot / "evidence"
    scope = read(evidence / "scope.json")
    metrics = read(evidence / "metrics.json")
    refs = read(evidence / "references.json")
    displays = spec["displays"]
    question = {k: spec["story"][k] for k in ("question", "contribution")}
    main, appendix = draft["sections"], draft["appendix"]
    items = {}
    budget_file = snapshot / "paper/section-budget.json"
    measured = read(budget_file)["sections"] if frozen and budget_file.is_file() else {}

    def add(key, kind, content, *, data=False, literature=False):
        task = dict(target=key, kind=kind, title=draft["title"], story=question,
                    scope=scope, content=content)
        if key in measured:
            task["section_budget"] = measured[key]
            if kind == "Experiments":
                task["all_experiments_including_setup"] = measured["experiments"]
        if data:
            task["measurements"] = metrics
        if kind in ("Experiments","Reproducibility","Discussion","Tables") and spec.get("comparisons"):
            task["comparisons"] = spec["comparisons"]
        if literature:
            task["references"] = refs
        if key in ("introduction","discussion"):
            from .framing import LENSES
            task["literature_focus"] = LENSES[key]
            task["abstract"] = draft["abstract"]
            if key == "discussion":
                task["opening"] = main[0]
        items[key] = {"task": task, "style": rules["STYLE"],
                      "rubric": rubric(rules["RUBRICS"], kind)}

    add("abstract", "Abstract", {"text": draft["abstract"],
                                "words": lengths.abstract_words(draft["abstract"])}, data=True)
    add("introduction", MAIN[0], main[0], literature=True)
    add("methods", MAIN[1], main[1], literature=rules.get("ml_article",{}).get("type") in ml_article.DESIGN)
    design = rules.get("ml_article",{}).get("design_metrics",[])
    if design:
        check(set(design)<=metrics.keys(),"Unknown benchmark design metric")
        items["methods"]["task"]["measurements"] = {k:metrics[k] for k in design}
    setup = {k: v for k, v in main[2].items() if k != "subsections"}
    for i, finding in enumerate(main[2]["subsections"], 1):
        add(f"finding-{i}", MAIN[2], dict(setup=setup, finding=finding,
            displays=[d for d in displays if d["finding"] == i]), data=True)
    add("discussion", MAIN[3], {k: v for k, v in main[3].items() if k != "outlook"}, data=True, literature=True)
    if "## Outlook" in rules["RUBRICS"]:
        add("outlook", "Outlook", main[3]["outlook"])
    add("related-work", APPENDIX[0], appendix[0], literature=True)
    add("theory", APPENDIX[1], appendix[1])
    add("reproducibility", APPENDIX[2], appendix[2], data=True)
    for i, section in enumerate(appendix[3:], 1):
        add(f"supplement-{i}", "Supplement", section, data=True)
    parts = [*appendix, *[d for d in displays if not d["finding"]]]
    if draft.get("appendix_intro"):
        parts.insert(0, draft["appendix_intro"])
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


def needs_flow(item):
    return item["task"]["kind"] not in DISPLAY_KINDS


def validate_report(key, row, *, require_flow=False):
    check(isinstance(row, dict) and row.get("target") == key, f"Wrong review target for {key}")
    edits = row.get("edits")
    check(row.get("verdict") in ("PASS", "REVISE") and nonempty(row.get("takeaway"))
          and isinstance(edits, list) and len(edits) <= 3
          and (row["verdict"] == "PASS" or edits), f"Invalid editorial report for {key}")
    for edit in edits:
        check(isinstance(edit, dict) and all(nonempty(edit.get(k)) for k in
              ("location", "problem", "action")), f"Incomplete edit for {key}")
    if require_flow or "flow" in row:
        flow = row.get("flow")
        check(isinstance(flow, dict) and all(nonempty(flow.get(k)) for k in ("assessment", "improvement")),
              f"Missing flow assessment or improvement for {key}")
        row = dict(row, flow={k: policy.scoped_text(flow[k]) for k in ("assessment", "improvement")})
        check(all(row["flow"].values()), f"Focus flow feedback on the prose for {key}")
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
        prose = needs_flow(items[key])
        if resume and path.is_file():
            try:
                return validate_report(key, read(path), require_flow=prose)
            except (ValueError, Stop):
                pass
        print(f"[{folder.parents[1].name}/{folder.name}] review {key}", flush=True)
        if mode == "fixture":
            row = {"target": key, "verdict": "PASS", "takeaway": "Scripted example only.",
                   "edits": []}
            if prose:
                row["flow"] = dict(assessment="Scripted example only.", improvement="No live review.")
        else:
            pictures = (images or {}).get(key)
            options = {"images": pictures} if pictures else {}
            row = agents.ask("section", folder / "snapshot", items[key], provider, retry, **options)
        row = validate_report(key, row, require_flow=prose)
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
        if row.get("flow"):
            lines.extend(["**How is the flow?** " + row["flow"]["assessment"], "",
                          "**How could it be improved?** " + row["flow"]["improvement"], ""])
        for edit in row["edits"]:
            lines.extend([f"- **{edit['location']}** — {edit['problem']} {edit['action']}"])
        if row["verdict"] == "REVISE":
            changes[key] = list(row["edits"])
        lines.append("")
    spec = folder / "snapshot/editorial/input.json"
    if spec.is_file():
        for key, required in scope_edits(read(spec)).items():
            changes.setdefault(key, []).extend(required)
            lines.extend([f"## Required evidence placement · {key}", "",
                          required[0]["problem"] + " " + required[0]["action"], ""])
    lines.extend(["## Coherence", "", coherence["takeaway"], ""])
    lines.extend(f"- {edit}" for edit in coherence["edits"])
    if coherence["edits"]:
        changes["coherence"] = coherence["edits"]
    write(folder / "editorial/coherence.json", coherence)
    write(folder / "editorial/index.md", "\n".join(lines) + "\n")
    return changes
