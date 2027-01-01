"""Focused reviews for extracted manuscript text, including incomplete and non-TeX drafts."""
import re

from . import agents, editorial, embedded, formal, ml_article, narrative, policy, team
from .common import Stop, check, nonempty, read, write

KINDS = {
    "abstract": "Abstract", "summary": "Abstract",
    "introduction": "Introduction", "background": "Introduction", "motivation": "Introduction",
    "method": "Methods", "methods": "Methods", "methodology": "Methods", "theory": "Methods",
    "approach": "Methods", "model": "Methods", "framework": "Methods",
    "benchmark design": "Methods", "benchmark": "Methods", "evaluation protocol": "Methods",
    "learning objective": "Methods", "scientific framework": "Methods",
    "results": "Experiments", "experiments": "Experiments", "evaluation": "Experiments",
    "experimental results": "Experiments", "empirical evaluation": "Experiments",
    "discussion": "Discussion", "outlook": "Outlook", "future work": "Outlook", "conclusion": "Discussion",
    "conclusions": "Discussion", "limitations": "Discussion", "discussion and outlook": "Discussion",
    "related work": "Extended related work", "proofs": "Extended theory",
    "extended related work": "Extended related work", "extended theory": "Extended theory",
    "complete benchmark comparisons": "Supplement", "supporting comparisons": "Supplement",
    "appendix": "Supplement", "supplementary material": "Supplement",
    "reproducibility": "Reproducibility", "reproducibility and software availability": "Reproducibility",
    "data and experimental details": "Reproducibility",
    "references": "references", "bibliography": "references"
}
HEAD = re.compile(r"^(?:#{1,6}\s*)?(?:(?:[0-9]+(?:\.[0-9]+)*|[IVX]+|[A-Z])[.)]?\s+)?("
                  + "|".join(sorted(KINDS, key=len, reverse=True))
                  + r")\s*(?:[:.—–-]\s*(.*))?$", re.I)


def opening_question(text, parts):
    """Show the author's opening question or title without guessing a scientific claim."""
    abstract = next((p["body"] for p in parts if p["kind"] == "Abstract"), "")
    question = re.match(r"[^.!?]{4,298}\?", abstract or text.split("\n", 1)[0])
    if question:
        return " ".join(question[0].split())
    title = re.search(r"\\title\{([^{}]+)\}", text)
    if title:
        return " ".join(title[1].replace("\\\\", " ").split())[:300]
    return next((line.strip().lstrip("# ")[:300] for line in text.splitlines()
                 if line.strip().lstrip("# ") and not line.lstrip().startswith(("%", "\\", "---"))), "")


def sections(text):
    text = policy.review_text(embedded.prose(text))
    text = re.sub(r"(?m)^[ \t]*%.*$", "", text)
    text = re.sub(r"\\begin\{abstract\}", "\nAbstract\n", text)
    text = re.sub(r"\\end\{abstract\}", "\n", text)
    text = re.sub(r"\\(?:begin\{thebibliography\}|bibliography\{[^{}]*\})", "\nReferences\n", text)
    text = re.sub(r"\\appendix\b", "\n## Appendix\n", text)
    text = re.sub(r"\\paragraph\*?\{(?:Outlook|Future work)\.?\}", "\n## Outlook\n", text, flags=re.I)
    text = re.sub(r"(?im)^\s*(?:#+\s*)?(?:Outlook|Future work)\.\s+", "\n## Outlook\n", text)
    text = re.sub(r"\\(sub)?section\*?\{((?:[^{}]|\{[^{}]*\})+)\}",
                  lambda m: ("\n### " if m[1] else "\n## ") + " ".join(m[2].split()) + "\n", text)
    result = []
    kind, title, lines = None, "", []
    appendix = False

    def save():
        body = "\n".join(lines).strip()
        if not kind or kind == "references":
            return
        chunks = re.split(r"(?m)^### (.+)$", body) if kind == "Methods" and len(body) > 24000 else [body]
        for heading, prose in zip([title, *chunks[1::2]], chunks[::2]):
            if re.sub(r"\\(?:label\{[^{}]*\}|clearpage|newpage|end\{document\})", "", prose).strip():
                result.append(dict(kind=kind, title=heading, body=prose.strip()))

    # A named method may be the only top-level heading between Introduction and Results.
    # Keep the source title and do not turn nested introduction headings into methods.
    headings = re.findall(r"(?m)^## (.+)$", text)
    named = next((h for a,h,b in zip(headings,headings[1:],headings[2:])
                  if a.casefold()=="introduction" and b.casefold() in ("experiments","results","evaluation")
                  and ml_article.framework(h)), None)
    for line in text.splitlines():
        clean = re.sub(r"\s+", " ", line.strip().strip("*"))
        match = HEAD.fullmatch(clean)
        if re.fullmatch(r"(?:#{1,6}\s*)?(?:code availability|data availability|ai use|ai use statement|reproducibility statement|"
                        r"(?:neurips )?(?:paper )?checklist)", clean, re.I):
            save()
            kind, lines = "references", []
            continue
        if match:
            save()
            kind = KINDS[match[1].lower()]
            appendix |= kind == "Supplement"
            title, lines = match[1], [match[2] or ""]
        elif named and kind=="Introduction" and clean=="## "+named:
            save()
            kind,title,lines = "Methods", named, []
        elif appendix and (clean.startswith("## ") or re.match(r"^[A-Z][.)]?\s+(?:Proof|Extended|Supplementary)\b", clean)):
            save()
            title, lines = clean.lstrip("# "), []
            kind = "Supplement"
            if re.search(r"\b(proofs?|theorems?|corollaries|lemmas?|theory)\b", title, re.I):
                kind = "Extended theory"
            elif re.search(r"provenance|reproducibility|preprocessing|hyperparameters", title, re.I):
                kind = "Reproducibility"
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
    marker = "\n[Middle omitted]\n"
    room = limit - len(marker)
    if room < 3:
        return text[:limit]
    tail = room // 3
    return text[:room - tail] + marker + text[-tail:]


def sample(text, parts, limit):
    """Give the intake agent a cross-section of long papers, including results and limitations."""
    if len(text) <= limit or not parts:
        return excerpt(text, limit)
    grouped = {}
    for part in parts:
        grouped.setdefault(part["kind"], []).append(part["body"])
    label = "[Selected passages from the manuscript]\n"
    room = (limit - len(label)) // len(grouped)
    return label + "".join(f"\n{kind}\n" + excerpt("\n".join(bodies), room - len(kind) - 2)
                           for kind, bodies in grouped.items())


def polish(content, response):
    changes = response.get("changes")
    check(isinstance(changes, list) and len(changes) <= 3, "Invalid editorial changes")
    protected = re.compile(r"[-+−]?\d+(?:[.,]\d+)*%?|\\[a-zA-Z]+(?:\{[^{}]*\})?|\$[^$]*\$|\[[^\]]+\]")
    edits = []
    for pair in changes:
        check(isinstance(pair, dict) and nonempty(pair.get("before")) and nonempty(pair.get("after")),
              "Missing source or replacement")
        before, after = pair["before"], pair["after"]
        check(not policy.administrative(before) and not policy.administrative(after),
              "Keep administrative statements unchanged")
        check(content.count(before) == 1 and protected.findall(before) == protected.findall(after),
              "Ambiguous source or changed numbers, formulas or citations")
        from .revision_science import assert_preserved
        assert_preserved(before,after)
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
    text = policy.review_text(embedded.prose(path.read_text(encoding="utf-8")))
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
        budget = max(100, min(4000, 54000 // len(named)))
        body = {key: excerpt(p["body"], budget) for key, p in named.items() if p["kind"] != "Abstract"}
        anchors = [*body, *facts]
        task = dict(body=body, measurements=facts, available_anchors=anchors,
                    brief=scope + " Section IDs identify passages, not verified observations.")
        data = agents.ask("storyline", snap, task, routes["storyline"])
        story = narrative.validate("storyline", data, anchors=anchors)
        write(snap / "narrative/storyline.json", story)
        write(snap / "narrative/opening.json", dict(abstract=excerpt(abstract), introduction=excerpt(intro),
                                                     figure_caption=""))
        alignment = narrative.compare(output, mode, routes)

    method_title = next((p["title"] for p in parts if p["kind"]=="Methods"),"")
    cfg = read(root/"project.json") if (root/"project.json").exists() else {}
    article = ml_article.profile(cfg,imported=method_title if ml_article.framework(method_title) else "")
    rules, items = editorial.guide(article), {}
    for key, part in named.items():
        task = dict(target=key, title=part["title"], kind=part["kind"], content=excerpt(part["body"], 24000),
                    story={k: story[k] for k in ("question", "contribution")}, scope=scope,
                    measurements=facts if part["kind"] in ("Experiments", "Discussion", "Abstract") else {})
        items[key] = dict(task=task, style=rules["STYLE"], rubric=editorial.rubric(rules["RUBRICS"], part["kind"]))
    support = [p for p in parts if p["kind"] in ("Supplement", "Extended theory", "Reproducibility",
                                                "Extended related work") and p["title"] != "Supplied prose"]
    editorial.supplement_target(items, rules, support)
    reviews = editorial.review_all(output, mode, routes["section"], False, False, items=items)
    titles = {k: p["title"] for k, p in named.items()}
    if "supplement-flow" in items:
        titles["supplement-flow"] = "Supplementary narrative"
    write(output / "parts.json", titles)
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
        length = policy.length_edit(artifact["layout"].get("main_pages"),*article["main_pages"])
        if length:
            row["guards"].append(length)
        if path.suffix == ".tex":
            try:
                formal.run(path, output / "formal")
                performed.append("math inventory")
            except Stop as error:
                row["guards"].append(f"Math inventory incomplete. {error}")
        if mode == "live":
            task = dict(manuscript=excerpt(text, 64000), layout=artifact["layout"] or {"status": "unknown"},
                        scope=scope)
            risk = team.consult("risk", snap, task, output)
            write(output / "risk.json", risk)
            performed.append("desk and reviewer risk")
        else:
            row["guards"].append("Codex-only review omits the three-model desk and reviewer risk check.")
    return performed
