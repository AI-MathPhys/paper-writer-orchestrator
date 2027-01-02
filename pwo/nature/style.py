"""Nature-specific structure and feedback, independent of the mathematical paper outline."""
from pathlib import Path
import re
from .. import lengths

from ..common import check, nonempty, read, strings, write
from ..policy import reserved_heading
from ..mathphys.engine import parallel
from ..mathphys.writing import reviewed

PROFILE = Path(__file__).resolve().parents[2] / "profiles/nature-portfolio"
GROUPS = (("results", "result"), ("methods", "methods"), ("supplements", "supplementary"))
EVIDENCE = {
    "derivation": "State the assumptions needed for the mathematical consequence.",
    "simulation": "Describe the generating mechanism and delimit conclusions to the simulated regime.",
    "observation": "Explain the association and state which alternative mechanisms remain possible.",
    "independent_validation": "Identify the independent sample and disclose any reuse for tuning.",
    "prospective_prediction": "Establish when the prediction was fixed and whether any test has run.",
    "intervention": "Name the manipulated variable, control and measured response. Limit causal scope.",
    "proposed_application": "Discuss as a future possibility. It cannot substantiate an observed result.",
}


def guidance(kind):
    parts = re.split(r"^## (.+)$", (PROFILE/"sections.md").read_text(encoding="utf8"), flags=re.M)
    rubrics = dict(zip(parts[1::2], parts[2::2]))
    return parts[0] + rubrics.get(kind.split("-")[0], "")


def validate(outline, count):
    results = outline["results"]
    check(3 <= len(results) <= 5 or nonempty(outline.get("results_reason")),
          "Choose three to five scientific findings or justify a different structure")
    for group, _ in GROUPS:
        parts = outline[group]
        check(isinstance(parts, list) and parts and
              all(nonempty(p["heading"]) and nonempty(p["purpose"]) for p in parts),
              "Each part needs a heading and purpose in " + group)
        check(len({p["heading"].strip().casefold() for p in parts}) == len(parts),
              "Duplicate heading in " + group)
        check(not any(reserved_heading(p["heading"]) for p in parts), "Leave statements to the renderer")
    check(all(isinstance(p["figures"], list) for p in results), "Assign figure lists to findings")
    ids = [i for p in results for i in p["figures"]]
    check(all(type(i) is int for i in ids) and ids == list(range(1, count+1)),
          "Use each figure once in order across Results")
    return outline


def evidence_map(outline, packet, plan):
    """Link every main inference to named sources, including results without a plate."""
    panels = packet["panels"]
    sources = set(packet["documents"]) | set(packet["metrics"]) | set(panels)
    records = {}
    for name, part in units(outline,"results").items():
        check(all(nonempty(part.get(k)) for k in ("role","insight","limit")),
              f"{name} needs a scientific role, insight beyond performance and limit")
        entries = part.get("evidence")
        check(isinstance(entries,list) and entries, f"Classify the evidence in {name}")
        used = set()
        substantive = False
        for row in entries:
            check(isinstance(row,dict) and row.get("kind") in EVIDENCE and nonempty(row.get("supports")),
                  f"Give the evidence kind and inference for {name}")
            keys = row.get("sources")
            check(strings(keys) and keys and set(keys) <= sources, f"Name registered sources for {name}")
            for k in keys:
                panel = panels.get(k,{})
                check(panel.get("kind") != "schematic", "A schematic illustrates the argument. Cite its underlying evidence.")
                check(not panel.get("evidence_kind") or panel["evidence_kind"] == row["kind"],
                      f"Preserve the registered evidence kind for {k}")
            substantive |= row["kind"] != "proposed_application"
            used.update(keys)
        check(substantive, f"Move proposals without evidence in {name} to Discussion")
        required = {k for i in part["figures"] for row in plan["figures"][i-1]["rows"]
                    for k in row if panels[k].get("kind") != "schematic"}
        check(required <= used, f"Classify each displayed evidence source in {name}")
        records[name] = {k:part[k] for k in ("heading","role","insight","limit","evidence","figures")}
    return records


def units(outline, group):
    prefix = dict(GROUPS)[group]
    return {f"{prefix}-{i}":part for i,part in enumerate(outline[group],1)}


CANONICAL_SECTIONS = ("abstract", "introduction", "result", "discussion", "methods")
CANONICAL_ORDER = (*CANONICAL_SECTIONS, "supplementary")
SECTION_LABELS = {
    "abstract": "Abstract",
    "introduction": "Introduction",
    "result": "Results",
    "discussion": "Discussion",
    "methods": "Methods",
    "supplementary": "Supplementary Information",
}
BACKMATTER_HEADINGS = frozenset({
    "references",
    "acknowledgements",
    "acknowledgments",
    "author contributions",
    "competing interests",
    "conflicts of interest",
    "conflict of interest",
    "ethics declarations",
    "ethics statement",
    "funding",
    "correspondence",
    "additional information",
    "reporting summary",
})
_TEX_HEADING = re.compile(r"(?m)^[ \t]*\\(sub)?section\*?\{((?:[^{}\n]|\{[^{}\n]*\})+)\}")
_MINIPAGE_ABSTRACT = re.compile(
    r"(?s)\\begin\{minipage\}\{[^{}]*\}.*?"
    r"(?:\\color\{DrnBlue\}Abstract\}|\\textbf\{Abstract\})\}*\s*(?:\\end\{center\})?\s*"
    r"(?:\\vspace\{[^{}]*\}\s*)?(?:\\noindent\s*\\lettrineabstract\{(.*?)\}|(.*?))\s*\\end\{minipage\}"
)


def _strip_tex_comments(source):
    return re.sub(r"(?m)(?<!\\)%.*$", "", source)


def _is_backmatter(title):
    return title in BACKMATTER_HEADINGS or reserved_heading(title)


def split_existing(source):
    """Recognise starred Atlas sections and unheaded openings in TeX or extracted text."""
    plain = not re.search(r"(?m)^(?:\\(?:begin\{document|section)|#{1,3}\s+)", source)
    if plain:
        # Rejoin a drop cap when Poppler places it on its own line.
        source = re.sub(r"(?m)^ +([A-Z]) *\n +(?=[a-z])", r"\1", source)
    else:
        source = _strip_tex_comments(source)
    source = re.sub(r"(?s)^.*?\\begin\{document\}", "", source)
    source = re.sub(r"(?s)(?:\\noindent\s*)?\\lettrineabstract\{(.*?)\}\s*\\end\{minipage\}",
                    r"\nAbstract\n\1\nIntroduction\n", source)
    source = _MINIPAGE_ABSTRACT.sub(
        lambda m: "\nAbstract\n" + (m[1] or m[2] or "").strip() + "\nIntroduction\n", source
    )
    source = re.sub(r"\\begin\{abstract\}", "\nAbstract\n", source)
    source = re.sub(r"\\end\{abstract\}", "\nIntroduction\n", source)
    source = _TEX_HEADING.sub(lambda m: ("### " if m[1] else "## ") + m[2], source)
    source = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", source, flags=re.S)
    source = source.replace(r"\appendix", "\nSupplementary information\n")
    pattern = re.compile(
        r"(?im)^[ \t]*(?:(#{1,3})\s+([^\n]{1,160})|(?:\d+\.?\s+)?"
        r"(abstract|introduction|results|discussion|outlook|methods|references|"
        r"data availability|code availability|ai use statement|ai generation and scientific provenance|"
        r"research and (?:review|verification) record|supplementary (?:information|materials?)))"
        r"[ \t]*\r?$"
    )
    found = list(pattern.finditer(source))
    group = "introduction"
    titles = {"results": "result", "outlook": "discussion", "supplementary information": "supplementary"}
    for i, match in enumerate(found):
        hashes = match[1] or ""
        level = len(hashes) if hashes else 2
        name = (match[2] or match[3]).strip()
        title = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", name).lower()
        if title in ("supplementary material", "supplementary materials"):
            group = "supplementary"
        elif title in ("abstract", "introduction", "results", "discussion", "outlook",
                       "methods", "supplementary information"):
            group = titles.get(title, title)
        elif _is_backmatter(title):
            group = None
        elif group != "supplementary" and (level <= 2 or group not in ("introduction", "result", "methods")):
            group = "noncanonical"
        body = source[match.end():found[i+1].start() if i+1 < len(found) else None].strip()
        if not body or not group:
            continue
        if group == "abstract" and i+1 < len(found) and "results" in found[i+1][0].lower():
            opening = re.split(r"\n[ \t]*\n", body, maxsplit=1)
            if len(opening) == 2:
                yield "abstract", name, opening[0]
                yield "introduction", "Introduction", opening[1]
                continue
        if plain and group in ("result", "methods"):
            headings = list(re.finditer(
                r"(?m)(?:\A|^[ \t]*\n)((?:\d\.\d+[ \t]+[A-Z][^\n]{5,110}|[A-Z][^\n.]{7,110}[^.,:;?\n]))"
                r"\n(?=(?:[ \t]*\n)?[A-Z])", body))
            if headings and headings[0].start() == 0:
                for j, h in enumerate(headings):
                    chunk = body[h.end():headings[j+1].start() if j+1 < len(headings) else None]
                    if chunk.strip():
                        yield group, h[1], chunk.strip()
                continue
        yield group, name, body
    if not found:
        yield "article", "Supplied article", source


def audit_imported(source, parts, budget):
    """Deterministically verify Nature Portfolio template, 4-section layout and Main-vs-SI triage."""
    active = _strip_tex_comments(source)
    is_tex = bool(re.search(r"\\documentclass\b|\\begin\{document\}", active))
    preamble, _, doc_rest = active.partition(r"\begin{document}")
    body_tex = doc_rest.split(r"\end{document}", 1)[0] if is_tex else ""
    main_tex = re.split(r"\\(?:appendix\b|begin\{thebibliography\}|bibliography\{|printbibliography\b)",
                        body_tex)[0] if is_tex else ""

    template_issues = []
    structure_issues = []
    main_vs_si_issues = []

    has_structure_tex = bool(re.search(r"\\input\s*\{\s*structure(?:\.tex)?\s*\}", active))
    has_atlas_abstract = bool(r"\lettrineabstract" in active or _MINIPAGE_ABSTRACT.search(active))
    numbered_main_sections = []
    main_proofs = 0
    main_figures = 0

    if is_tex:
        if not has_structure_tex:
            template_issues.append(
                "Missing Nature Portfolio Atlas/Wenneker template (\\input{structure.tex}); "
                "migrate to profiles/nature-portfolio/main.tex.in and structure.tex."
            )
        if not has_atlas_abstract:
            template_issues.append(
                "Missing centred Atlas/Wenneker abstract block (\\lettrineabstract or DrnBlue minipage) "
                "from profiles/nature-portfolio/main.tex.in."
            )
        numbered_main_sections = [
            m[1].strip() for m in re.finditer(r"(?m)^[ \t]*\\section\{((?:[^{}\n]|\{[^{}\n]*\})+)\}", main_tex)
            if not _is_backmatter(m[1].strip().lower())
        ]
        if numbered_main_sections:
            sample = ", ".join(numbered_main_sections[:5])
            extra = f" (+{len(numbered_main_sections) - 5} more)" if len(numbered_main_sections) > 5 else ""
            template_issues.append(
                f"Found {len(numbered_main_sections)} numbered main-body \\section{{...}} heading(s) before \\appendix "
                f"({sample}{extra}). Use an unheaded Introduction and starred \\section*{{Results}}, "
                "\\section*{Discussion}, \\section*{Methods}, reserving numbered \\section{...} for Supplementary Information."
            )
        main_proofs = len(re.findall(r"\\begin\{proof\}", main_tex))
        main_figures = len(re.findall(r"\\begin\{figure\*?\}", main_tex))

    section_kinds = [kind for kind, _, _ in parts]
    present = set(section_kinds)
    missing = [SECTION_LABELS[k] for k in CANONICAL_SECTIONS if k not in present]
    if missing:
        structure_issues.append(
            "Missing canonical Nature Portfolio section(s): " + ", ".join(missing)
            + ". Follow the 4-section layout (Introduction, Results, Discussion, Methods) after Abstract."
        )

    noncanonical_headings = [heading for kind, heading, _ in parts if kind in ("noncanonical", "article")]
    if noncanonical_headings:
        sample = ", ".join(noncanonical_headings[:5])
        extra = f" (+{len(noncanonical_headings) - 5} more)" if len(noncanonical_headings) > 5 else ""
        structure_issues.append(
            f"Found {len(noncanonical_headings)} non-canonical top-level section(s) outside the 4-section Nature layout "
            f"({sample}{extra}). Reorganize findings into Results subsections, protocols into Methods, and extended "
            "derivations into Supplementary Information."
        )

    first_pos = {k: section_kinds.index(k) for k in CANONICAL_ORDER if k in present}
    seen_ordered = [k for k in CANONICAL_ORDER if k in first_pos]
    for a, b in zip(seen_ordered, seen_ordered[1:]):
        if first_pos[a] > first_pos[b]:
            structure_issues.append(
                f"Canonical Nature Portfolio section order violated: {SECTION_LABELS[b]} appears before {SECTION_LABELS[a]} "
                "(expected Abstract -> Introduction -> Results -> Discussion -> Methods -> Supplementary Information)."
            )

    word_totals = {k: 0 for k in ("abstract", "introduction", "results", "discussion", "methods",
                                  "supplementary", "noncanonical", "article")}
    for kind, _, body in parts:
        bucket = "results" if kind == "result" else kind
        if bucket in word_totals:
            word_totals[bucket] += lengths.words(body)
    body_words = sum(word_totals[k] for k in ("introduction", "results", "discussion", "noncanonical", "article"))

    if is_tex and main_proofs > 0:
        main_vs_si_issues.append(
            f"Found {main_proofs} formal proof environment(s) in the main text before \\appendix. "
            "Keep concise theorem statements in Results and move full proofs to numbered Supplementary Information sections (A, B, ...)."
        )
    if is_tex and main_figures > 6:
        main_vs_si_issues.append(
            f"Found {main_figures} figures in the main text before \\appendix (Nature Portfolio target: 4–6 main display items). "
            "Keep 4–6 headline figures in Results and move secondary figures to Supplementary Information (Supplementary Fig. S1..)."
        )
    if is_tex and (main_proofs > 0 or main_figures > 6) and "supplementary" not in present:
        main_vs_si_issues.append(
            "Add an \\appendix Supplementary Information section (Sections A, B, ...) for formal proofs and secondary figures."
        )
    advisories = []
    if body_words > budget["review_above"]:
        advisories.append(
            f"Main narrative length (~{body_words} words) exceeds the {budget['journal']} planning ceiling "
            f"({budget['review_above']} words). Check whether technical details can move to Methods or Supplementary Information."
        )

    issues = list(dict.fromkeys([*template_issues, *structure_issues, *main_vs_si_issues]))
    needs_restructure = bool(issues)
    if needs_restructure:
        recommended_action = (
            "Restructure into the Nature Portfolio Atlas/Wenneker template (profiles/nature-portfolio/main.tex.in + "
            "structure.tex) with the 4-section layout (Introduction, Results, Discussion, Methods) and numbered "
            "Supplementary Information (\\appendix Sections A, B, ...), or run full manuscript generation rather than "
            "in-place --goal polish/--goal finalize."
        )
    elif advisories:
        recommended_action = "Manuscript conforms structurally; inspect main-text length advisories alongside balance review."
    else:
        recommended_action = "Manuscript conforms to the Nature Portfolio template and 4-section architecture."

    return dict(
        conforms=not issues,
        needs_restructure=needs_restructure,
        is_tex=is_tex,
        sections_found=list(dict.fromkeys(section_kinds)),
        missing_sections=missing,
        noncanonical_headings=noncanonical_headings,
        numbered_main_sections=numbered_main_sections,
        has_structure_tex=has_structure_tex,
        has_atlas_abstract=has_atlas_abstract,
        main_proofs=main_proofs,
        main_figures=main_figures,
        words=word_totals,
        body_words=body_words,
        template_issues=template_issues,
        structure_issues=structure_issues,
        main_vs_si_issues=main_vs_si_issues,
        issues=issues,
        advisories=advisories,
        recommended_action=recommended_action,
    )


def audit_imported_workspace(root, target="Nature Communications"):
    """Run deterministic template and 4-section architecture checks across imported documents."""
    budget = lengths.nature_plan(target)
    documents = {}
    for key, item in read(root / "intake/sources.json")["artifacts"].items():
        if item["kind"] != "document" or item.get("brief") or item.get("inventory"):
            continue
        path = (root / "inputs" / item["file"]).resolve()
        check(path.parent == root / "inputs", "Invalid article path")
        text = path.read_text(encoding="utf8")
        parts = list(split_existing(text))
        documents[key] = audit_imported(text, parts, budget)
    issues = list(dict.fromkeys(issue for doc in documents.values() for issue in doc["issues"]))
    needs_restructure = any(doc["needs_restructure"] for doc in documents.values())
    conforms = bool(documents) and all(doc["conforms"] for doc in documents.values())
    recommended_action = (
        next((doc["recommended_action"] for doc in documents.values() if doc["needs_restructure"]), "")
        or next((doc["recommended_action"] for doc in documents.values() if doc["issues"]), "")
        or ("Manuscript conforms to the Nature Portfolio template and 4-section architecture."
            if documents else "Import an article with --source for architecture review.")
    )
    return dict(target=target, conforms=conforms, needs_restructure=needs_restructure,
                issues=issues, documents=documents, recommended_action=recommended_action)


def review_existing(session, packet):
    targets = {}
    budget = lengths.nature_plan(packet["target"])
    doc_audits = {}
    outline_groups = dict(results=[], methods=[], supplements=[], noncanonical=[])
    transitions = {}
    word_totals = {k: 0 for k in ("abstract", "introduction", "results", "discussion", "methods",
                                  "supplementary", "noncanonical", "article")}
    for key, item in read(session.root / "intake/sources.json")["artifacts"].items():
        if item["kind"] != "document" or item.get("brief") or item.get("inventory"):
            continue
        path = (session.root / "inputs" / item["file"]).resolve()
        check(path.parent == session.root / "inputs", "Invalid article path")
        source_text = path.read_text(encoding="utf8")
        parts = list(split_existing(source_text))
        doc_audit = audit_imported(source_text, parts, budget)
        doc_audits[key] = doc_audit
        for group_key, count in doc_audit["words"].items():
            word_totals[group_key] += count
        for i, (kind, heading, body) in enumerate(parts, 1):
            estimate = lengths.words(body)
            unit_key = f"{key}-{i}-{kind}"
            transitions[unit_key] = [body[:450], body[-450:]]
            if kind == "result":
                outline_groups["results"].append(dict(heading=heading, words=estimate))
            elif kind == "methods":
                outline_groups["methods"].append(dict(heading=heading, words=estimate))
            elif kind == "supplementary":
                outline_groups["supplements"].append(dict(heading=heading, words=estimate))
            elif kind in ("noncanonical", "article"):
                outline_groups["noncanonical"].append(dict(heading=heading, words=estimate))
            for j in range(0, len(body), 40000):
                task = dict(kind=kind, heading=heading,
                            whole_passage_words=estimate, section_budget=budget,
                            section=body[j:j+40000], target=packet["target"], references=packet["references"],
                            imported=True)
                if not doc_audit["conforms"]:
                    task["architecture"] = dict(
                        conforms=doc_audit["conforms"],
                        needs_restructure=doc_audit["needs_restructure"],
                        issues=doc_audit["issues"],
                    )
                targets[f"{unit_key}-{j//40000+1}"] = task
    check(targets, "Import an article with --source for local reviews")
    issues = list(dict.fromkeys(issue for doc in doc_audits.values() for issue in doc["issues"]))
    needs_restructure = any(doc["needs_restructure"] for doc in doc_audits.values())
    conforms = all(doc["conforms"] for doc in doc_audits.values())
    recommended_action = (
        next((doc["recommended_action"] for doc in doc_audits.values() if doc["needs_restructure"]), "")
        or next((doc["recommended_action"] for doc in doc_audits.values() if doc["issues"]), "")
        or "Manuscript conforms to the Nature Portfolio template and 4-section architecture."
    )
    arch = dict(target=packet["target"], conforms=conforms, needs_restructure=needs_restructure,
                issues=issues, documents=doc_audits, recommended_action=recommended_action)
    reviews = parallel(targets, lambda key: reviewed(session.ask("review", targets[key])))
    balance_task = dict(
        target=packet["target"],
        imported=True,
        outline=outline_groups,
        words=word_totals,
        section_budget=budget,
        architecture=arch,
        transitions=transitions,
    )
    reviews["balance"] = reviewed(session.ask("balance", balance_task, model="opus"))
    write(session.root / "intake/architecture-audit.json", arch)
    write(session.root / "intake/section-reviews.json", reviews)
    return reviews, arch
