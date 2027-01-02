"""Editorial targets and measurements. No acceptance, exploration or release decisions."""
import re

from .policy import MIN_PAGES, MAX_PAGES

ABSTRACT_TIGHTEN = 175
ABSTRACT_MAX = 200
ADVICE = ("Use these as planning ranges. Assess flow, missing reasoning and repetition. "
          "Never require revision for length alone (except abstracts exceeding 175 words, which require tightening), "
          "pad, shrink type or cut a decisive argument.")
ML = {
    "abstract": [130, 170], "introduction": [550, 800], "methods": [1050, 1550],
    "experiments": [950, 1450], "discussion": [80, 160], "outlook": [100, 160],
}
ML_GUIDE = (
    "Use pages 1–2 for the title, abstract, captionless graphical abstract and introduction including "
    "Our contribution. Pages 3–5 develop the general method and central math. Pages 6–8 carry the "
    "experiments, including setup, all findings, figures and tables. Allow a short interpretation and "
    "about one third of page 9 for Outlook (one or two paragraphs). After interpretation, spend the "
    "balance of the remaining two thirds where the method or the evidence benefits most. A tenth page "
    "is available for essential content. Never force page breaks. Rendered space takes priority over "
    "prose estimates. Experiment targets are shared across findings. " + ADVICE
)
ML_KEYS = ("introduction", "methods", "experiments", "discussion")
MATH = {
    "abstract": [110, 165], "introduction": [850, 1500], "conclusion": [350, 750],
}
MATH_GUIDE = (
    "Aim for 18–32 main pages including figures and proofs, through the interpretation. A short "
    "complete argument can finish earlier. Allow 33–40 or more for an indispensable proof chain. "
    "Reconsider scope above 40. Usually 3–5 mathematical sections, often four. Start with 2–4 pages "
    "of introduction, 3–5 for setup, 8–15 across the main results and proofs, 2–4 for implications "
    "or examples when useful, and 1–2 for interpretation, separate or integrated. Redistribute by "
    "dependency and difficulty. Keep the central statements, proofs and decisive intermediate steps "
    "together in the body. Move only auxiliary estimates, variants and routine checks to appendices. "
    "The page allowances include the host-inserted mathematics. " + ADVICE
)


def words(parts):
    """Estimate prose words independently of citation, figure and equation markup."""
    text = parts if isinstance(parts, str) else " ".join(parts)
    text = re.sub(r"\$\$[^$]*\$\$|\$[^$]*\$|\[@[^]]+\]|\[fig:\d+\]|\[\[.*?\]\]|"
                  r"\{\{(?:subsection|paragraph):.*?\}\}|\\(?:cite|ref|label)\{[^{}]*\}", " ", text)
    text = re.sub(r"\{\{[\w-]+\}\}", " value ", text)
    return len(re.findall(r"[^\W_]+(?:[-'’][^\W_]+)*", text))


def abstract_words(text):
    """Count abstract prose words plus 1 per $...$ math span so dense formulas cannot evade limits."""
    if not text:
        return 0
    raw = text if isinstance(text, str) else " ".join(text)
    math_spans = len(re.findall(r"\$\$[^$]+\$\$|\$[^$\n]+\$", raw))
    return words(raw) + math_spans


def line(value, band):
    if not band:
        return {"words": value}
    return dict(words=value, target_words=band,
                position="below" if value < band[0] else "above" if value > band[1] else "within")


def marker(key):
    """Defer the page number until shipout. Only pass fixed host keys."""
    return r"\write16{PWO-SECTION:" + key + r":\thepage}"


def pages(log):
    return {name: int(page) for name, page in re.findall(r"^PWO-SECTION:([a-z0-9-]+):(\d+)", log, re.M)}


def ml_key(location):
    group, position = location.split()
    index, _, child = position.partition(".")
    key = ML_KEYS[int(index)-1] if group == "main" else "appendix-" + index
    if not child:
        return key
    return ("finding" if key == "experiments" else key) + "-" + child


def ml_counts(draft):
    def total(block):
        prose = [*block["paragraphs"], block.get("contribution", "")]
        prose.extend(e["explanation"] for e in block.get("equations", []))
        for proof in block.get("proofs", []):
            prose.extend(proof.get(k, "") for k in ("motivation", "statement", "proof"))
        return words(prose) + sum(total(s) for s in block.get("subsections", []))

    counts = {key: total(block) for key, block in zip(ML_KEYS, draft["sections"])}
    counts.update(abstract=words(draft["abstract"]), outlook=words(draft["sections"][3]["outlook"]))
    counts.update({f"finding-{i}": total(s)
                   for i, s in enumerate(draft["sections"][2]["subsections"], 1)})
    return counts


def ml_guide(pages):
    if pages==[MIN_PAGES, MAX_PAGES]:
        return ML_GUIDE
    return (f"Use the project budget of {pages[0]}–{pages[1]} pages including the abstract, graphical "
            "abstract, numbered figures and tables. End the count before references. Reserve most space "
            "for the main contribution and its decisive evidence. Keep the outlook concise. " + ADVICE)


def ml_report(draft, layout):
    target_pages = [layout.get("main_min",MIN_PAGES),layout.get("main_limit",MAX_PAGES)]
    starts = layout.get("section_pages", {})
    house = target_pages == [MIN_PAGES,MAX_PAGES]
    sections = {k: line(v, ML.get(k) if house or k=="abstract" else None)
                for k, v in ml_counts(draft).items()}
    for key, page in starts.items():
        if key in sections:
            sections[key]["starts_on"] = page
    notes = []
    schedule = (("methods", 3), ("experiments", 6), ("outlook", 9)) if house else ()
    for key, target in schedule:
        if key in starts:
            sections[key]["typical_start"] = target
            if abs(starts[key] - target) > 1:
                notes.append(f"{key.capitalize()} starts on page {starts[key]}. Check the preceding "
                             "argument and display space before redistributing the flexible pages.")
    return dict(track="machine-learning", guidance=ml_guide(target_pages), main_pages=layout["main_pages"],
                target_pages=target_pages, sections=sections, observations=notes)


def math_counts(unit, claims):
    assigned = unit.get("claims")
    if assigned is None:
        assigned = [p[2:-2] for p in unit["paragraphs"] if p.startswith("{{") and p[2:-2] in claims]
    prose = (abstract_words(unit["paragraphs"]) if unit.get("kind") == "abstract"
             else words([p for p in unit["paragraphs"] if not p.startswith("{{")]))
    statements = sum(words(claims[k]["statement"]) for k in assigned)
    proofs = sum(words(claims[k].get("proof", "")) for k in assigned)
    return dict(line(prose + statements + proofs, MATH.get(unit["kind"])),
                exposition_words=prose, statement_words=statements, proof_words=proofs)


def math_report(article, claims, starts):
    sections = {"abstract": line(abstract_words(article["abstract"]), MATH["abstract"])}
    for i, unit in enumerate(article["units"], 1):
        sections[f"section-{i}"] = dict(math_counts(unit, claims), kind=unit["kind"],
            heading=unit["heading"], starts_on=starts.get(f"section-{i}"), claims=unit.get("claims", []))
    last = starts.get("body-end")
    notes = []
    if last and last > 32:
        notes.append("Check for auxiliary arguments that can move intact. Preserve every central proof.")
    if last and last > 40:
        notes.append("Consider whether a secondary question deserves a separate paper.")
    return dict(track="mathematical-physics", guidance=MATH_GUIDE, target_pages=[18, 32], main_pages=last,
                sections=sections, observations=notes)


# Article planning references. npj and Biomedical Engineering are house targets.
NATURE_BASE = {
    3000: ("Physics", "Materials", "Photonics", "Nanotechnology", "Astronomy", "Chemistry", "Methods",
           "Energy", "Climate Change", "Biotechnology", "Geoscience"),
    3500: ("Computational Science", "Machine Intelligence", "Electronics", "Sustainability"),
    4500: ("Neuroscience", "Biomedical Engineering"),
    5000: ("Communications",),
}
NATURE_TARGETS = {"Nature " + name: n for n, names in NATURE_BASE.items() for name in names}
NATURE_TARGETS["npj Quantum Information"] = 4500


def nature_plan(target, figures=None):
    """Reserve the summary within Nature's indicative print space. Other targets count body only."""
    flagship = target == "Nature"
    summary = 200 if flagship else 0
    reference = (2500 if figures == 4 else 4300) if flagship else NATURE_TARGETS.get(target, 3500)
    body = reference - summary
    abstract = [150, 200] if flagship or target in (
        "Nature Physics", "Nature Photonics", "Nature Astronomy", "Nature Geoscience") else [130, 150]
    def fraction(low, high):
        return [round(body * low / 100), round(body * high / 100)]
    return dict(journal=target, reference_words=reference, summary_in_reference=flagship,
                basis="house" if target in ("npj Quantum Information", "Nature Biomedical Engineering")
                else "typical print length" if flagship else "article guidance",
                body_target=body, review_above=round(reference * 1.05),
                ranges=dict(abstract=abstract, introduction=fraction(10, 15), results=fraction(65, 78),
                            discussion=fraction(12, 22), methods=[1500, 3500]),
                guidance="Count Introduction + Results + Discussion. Reserve the summary separately for Nature. "
                "Aim near 12/72/16 percent. Use the ranges together, never all maxima. Put 3–5 findings "
                "in Results. Give the decisive finding more space. Keep limitations and outlook in Discussion. "
                "Methods follow Discussion and may expand for reproducibility. Exclude Methods, captions, "
                "references, declarations and supplements. A 5% drafting allowance is internal only. " + ADVICE)


def nature_unit(plan, key, outline):
    group = {"result": "results"}.get(key.split("-")[0], key.split("-")[0])
    band = plan["ranges"].get(group)
    if not band:
        return "Provide a connected, self-contained supplement. No main-text word allocation."
    if group in ("results", "methods"):
        n = len(outline[group])
        return (f"Share {band[0]}–{band[1]} words across {n} {group} subsections. "
                f"An even share is about {round(sum(band)/(2*n))} words. "
                "Vary by scientific importance and complexity.")
    return f"Aim for {band[0]}–{band[1]} words."


def nature_report(plan, outline, sections, leads):
    counts = {k: words([*paras, *leads[k]]) for k, paras in sections.items()}
    totals = {k: counts[k] for k in ("abstract", "introduction", "discussion")}
    for group, prefix in (("results", "result-"), ("methods", "methods-"), ("supplements", "supplementary-")):
        totals[group] = sum(v for k, v in counts.items() if k.startswith(prefix))
    body = sum(totals[k] for k in ("introduction", "results", "discussion"))
    counted = body + (totals["abstract"] if plan["summary_in_reference"] else 0)
    notes = []
    if counted > plan["review_above"]:
        notes.append("Above the drafting allowance. Check repeated interpretation and secondary findings first.")
    elif counted > plan["reference_words"]:
        notes.append("Slightly over the planning reference. Check the selected journal before submission.")
    if body and not 0.65 <= totals["results"] / body <= 0.78:
        notes.append("Check how much of the argument is carried by Results and whether Discussion interprets it.")
    return dict(track="nature-portfolio", plan=plan, body_words=body, counted_words=counted,
                totals=totals, sections={k: line(v, plan["ranges"].get(k)) for k, v in totals.items()},
                units={k: dict(words=v, guidance=nature_unit(plan, k, outline)) for k,v in counts.items()},
                observations=notes)
