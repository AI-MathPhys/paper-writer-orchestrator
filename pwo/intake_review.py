"""Focused reviews for extracted manuscript text, including incomplete and non-TeX drafts."""
import re

from . import agents, editorial, formal, narrative, team
from .common import Stop, check, nonempty, strings, write

KINDS = {
    "abstract": "Abstract", "summary": "Abstract",
    "introduction": "Introduction", "background": "Introduction", "motivation": "Introduction",
    "method": "Methods", "methods": "Methods", "methodology": "Methods", "theory": "Methods",
    "approach": "Methods", "model": "Methods", "framework": "Methods",
    "results": "Experiments", "experiments": "Experiments", "evaluation": "Experiments",
    "experimental results": "Experiments", "empirical evaluation": "Experiments",
    "discussion": "Discussion", "outlook": "Discussion", "conclusion": "Discussion",
    "conclusions": "Discussion", "limitations": "Discussion", "discussion and outlook": "Discussion",
    "related work": "Extended related work", "proofs": "Extended theory",
    "extended related work": "Extended related work", "extended theory": "Extended theory",
    "complete benchmark comparisons": "Supplement",
    "appendix": "Supplement", "supplementary material": "Supplement",
    "reproducibility": "Reproducibility", "references": "references", "bibliography": "references"
}
HEAD = re.compile(r"^(?:#{1,6}\s*)?(?:(?:[0-9]+(?:\.[0-9]+)*|[IVX]+|[A-Z])[.)]?\s+)?("
                  + "|".join(sorted(KINDS, key=len, reverse=True))
                  + r")\s*(?:[:.—–-]\s*(.*))?$", re.I)


def sections(text):
    text = re.sub(r"\\begin\{abstract\}", "\nAbstract\n", text)
    text = re.sub(r"\\end\{abstract\}", "\n", text)
    text = re.sub(r"\\(sub)?section\*?\{([^{}]+)\}", r"\n## \2\n", text)
    result = []
    kind, title, lines = None, "", []

    def save():
        body = "\n".join(lines).strip()
        if kind and kind != "references" and body:
            result.append(dict(kind=kind, title=title, body=body))

    for line in text.splitlines():
        clean = re.sub(r"\s+", " ", line.strip().strip("*"))
        match = HEAD.fullmatch(clean)
        if match:
            save()
            kind = KINDS[match[1].lower()]
            title, lines = match[1], [match[2] or ""]
        elif kind == "Experiments" and (clean.startswith("#") or re.match(r"^\d+\.\d+ +[a-zA-Z]", clean)):
            save()
            title, lines = clean.lstrip("# "), []
        else:
            lines.append(line)
    save()
    return result


def excerpt(text, limit=12000):
    if len(text) <= limit:
        return text
    return text[:limit * 2 // 3] + "\n[Middle omitted]\n" + text[-(limit // 3):]


def polish(content, response):
    changes = response.get("changes")
    check(isinstance(changes, list) and len(changes) <= 3, "Invalid editorial changes")
    protected = re.compile(r"[-+−]?\d+(?:[.,]\d+)*%?|\\[a-zA-Z]+(?:\{[^{}]*\})?|\$[^$]*\$|\[[^\]]+\]")
    edits = []
    for pair in changes:
        check(isinstance(pair, dict) and nonempty(pair.get("before")) and nonempty(pair.get("after")),
              "Missing source or replacement")
        before, after = pair["before"], pair["after"]
        check(content.count(before) == 1 and protected.findall(before) == protected.findall(after),
              "Ambiguous source or changed numbers, formulas or citations")
        start = content.index(before)
        edits.append((start, start + len(before), after))
    end = len(content)
    for start, stop, after in sorted(edits, reverse=True):
        check(stop <= end, "Overlapping edits")
        content = content[:start] + after + content[stop:]
        end = start
    return content


def review(root, output, row, packet, mode):
    artifact = packet["artifacts"][row["primary"]]
    path = root / "inputs" / artifact["file"]
    text = path.read_text(encoding="utf-8")
    parts = sections(text) or [dict(kind="Supplement", title="Supplied prose", body=text)]
    routes = team.schedule(mode == "codex-only")
    snap = output / "snapshot"
    scope = ("Existing text only. Claims have not been reproduced. Check the original for equations, "
             "figures, citations and layout. Long excerpts indicate omissions.")
    facts = {k: packet["measurements"][k] for k in row["anchors"]}
    named = {f"part{i}": p for i, p in enumerate(parts, 1)}
    abstract = next((p["body"] for p in parts if p["kind"] == "Abstract"), "")
    intro = next((p["body"] for p in parts if p["kind"] == "Introduction"), "")
    story = dict(question=row["question"], contribution=row["thesis"])
    alignment = None
    if abstract and intro:
        body = {key: excerpt(p["body"], 4000) for key, p in named.items() if p["kind"] != "Abstract"}
        anchors = [*body, *facts]
        task = dict(body=body, measurements=facts, available_anchors=anchors,
                    brief=scope + " Section IDs identify passages, not verified observations.")
        data = agents.ask("storyline", snap, task, routes["storyline"])
        story = narrative.validate("storyline", data, anchors=anchors)
        write(snap / "narrative/storyline.json", story)
        write(snap / "narrative/opening.json", dict(abstract=excerpt(abstract), introduction=excerpt(intro),
                                                     figure_caption=""))
        alignment = narrative.compare(output, mode, routes)

    rules, items = editorial.guide(), {}
    for key, part in named.items():
        task = dict(target=key, title=part["title"], kind=part["kind"], content=excerpt(part["body"], 24000),
                    story={k: story[k] for k in ("question", "contribution")}, scope=scope,
                    measurements=facts if part["kind"] in ("Experiments", "Discussion", "Abstract") else {})
        items[key] = dict(task=task, style=rules["STYLE"], rubric=editorial.rubric(rules["RUBRICS"], part["kind"]))
    reviews = editorial.review_all(output, mode, routes["section"], False, False, items=items)
    write(output / "parts.json", {k: p["title"] for k, p in named.items()})
    coherence = dict(takeaway=alignment["takeaway"] if alignment else scope,
                     edits=[e["action"] for e in alignment["edits"]] if alignment else [])
    editorial.summarize(output, reviews, coherence, mode)
    performed = ["section review"]
    if row["route"] == "POLISH":
        revised = []
        for key, part in named.items():
            body = part["body"]
            if reviews[key]["verdict"] == "REVISE":
                task = dict(section=items[key]["task"], review=reviews[key], style=rules["STYLE"])
                proposed = agents.ask("polish", snap, task, routes["polish"])
                try:
                    body = polish(body, proposed)
                    write(output / "changes" / (key + ".json"), proposed)
                except Stop as problem:
                    row["guards"].append(f"{key} kept unchanged. {problem}")
            revised.extend(["## " + part["title"], "", body, ""])
        write(output / "reviewed-sections.md", "\n".join(revised))
        performed.append("reviewed section text")
    if alignment:
        performed.append("blind opening and alignment")
    if row["route"] == "FINALIZE":
        if artifact["layout"].get("main_pages", 0) and artifact["layout"]["main_pages"] > 9:
            row["guards"].append("Main text exceeds the nine-page target.")
        if path.suffix == ".tex":
            try:
                formal.run(path, output / "formal")
                performed.append("math inventory")
            except Stop as error:
                row["guards"].append(f"Math inventory incomplete. {error}")
        if mode == "live":
            task = dict(manuscript=excerpt(text, 64000), layout=artifact["layout"] or {"status": "unknown"},
                        scope=scope)
            risk = agents.ask("risk", snap, task, routes["risk"])
            check(nonempty(risk.get("assessment")) and all(strings(risk.get(k))
                  for k in ("desk", "reviewer", "blockers")), "Invalid final risk review")
            write(output / "risk.json", risk)
            performed.append("desk and reviewer risk")
        else:
            row["guards"].append("Codex-only review omits the independent Claude desk and reviewer risk check.")
    return performed
