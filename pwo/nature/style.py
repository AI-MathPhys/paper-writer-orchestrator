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


def split_existing(source):
    """Recognise starred Atlas sections and unheaded openings in TeX or extracted text."""
    plain = not re.search(r"(?m)^(?:\\(?:begin\{document|section)|#{1,3}\s+)",source)
    if plain:
        # Rejoin a drop cap when Poppler places it on its own line.
        source = re.sub(r"(?m)^ +([A-Z]) *\n +(?=[a-z])",r"\1",source)
    source = re.sub(r"(?s)^.*?\\begin\{document\}", "", source)
    source = re.sub(r"(?s)\\noindent\s*\\lettrineabstract\{(.*?)\}\s*\\end\{minipage\}",
                    r"\nAbstract\n\1\nIntroduction\n", source)
    source = re.sub(r"\\begin\{abstract\}", "\nAbstract\n", source)
    source = re.sub(r"\\end\{abstract\}", "\nIntroduction\n", source)
    source = re.sub(r"(?m)^\\(?:sub)?section\*?\{([^{}\n]+)\}", r"## \1", source)
    source = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", source, flags=re.S)
    source = source.replace(r"\appendix", "\nSupplementary information\n")
    pattern = re.compile(r"(?im)^[ \t]*(?:#{1,3}\s+([^\n]{1,160})|(?:\d+\.?\s+)?"
                         r"(abstract|introduction|results|discussion|outlook|methods|references|"
                         r"data availability|code availability|ai use statement|ai generation and scientific provenance|"
                         r"research and (?:review|verification) record|supplementary (?:information|materials?)))"
                         r"[ \t]*\r?$")
    found = list(pattern.finditer(source))
    group = "introduction"
    titles = {"results":"result", "outlook":"discussion", "supplementary information":"supplementary"}
    for i, match in enumerate(found):
        name = (match[1] or match[2]).strip()
        title = name.lower()
        if title in ("supplementary material","supplementary materials"):
            group = "supplementary"
        elif title in ("abstract","introduction","results","discussion","outlook","methods","supplementary information"):
            group = titles.get(title,title)
        elif title == "references" or reserved_heading(title):
            group = None
        body = source[match.end():found[i+1].start() if i+1<len(found) else None].strip()
        if not body or not group:
            continue
        if group == "abstract" and i+1<len(found) and "results" in found[i+1][0].lower():
            opening = re.split(r"\n[ \t]*\n",body,maxsplit=1)
            if len(opening)==2:
                yield "abstract", name, opening[0]
                yield "introduction", "Introduction", opening[1]
                continue
        if plain and group in ("result","methods"):
            headings = list(re.finditer(
                r"(?m)(?:\A|^[ \t]*\n)((?:\d\.\d+[ \t]+[A-Z][^\n]{5,110}|[A-Z][^\n.]{7,110}[^.,:;?\n]))"
                r"\n(?=(?:[ \t]*\n)?[A-Z])", body))
            if headings and headings[0].start()==0:
                for j,h in enumerate(headings):
                    chunk = body[h.end():headings[j+1].start() if j+1<len(headings) else None]
                    if chunk.strip():
                        yield group, h[1], chunk.strip()
                continue
        yield group, name, body
    if not found:
        yield "article", "Supplied article", source


def review_existing(session, packet):
    targets = {}
    budget = lengths.nature_plan(packet["target"])
    for key, item in read(session.root/"intake/sources.json")["artifacts"].items():
        if item["kind"] != "document" or item.get("brief") or item.get("inventory"):
            continue
        path = (session.root/"inputs"/item["file"]).resolve()
        check(path.parent == session.root/"inputs", "Invalid article path")
        for i,(kind,heading,body) in enumerate(split_existing(path.read_text(encoding="utf8")),1):
            estimate = lengths.words(body)
            for j in range(0,len(body),40000):
                targets[f"{key}-{i}-{kind}-{j//40000+1}"] = dict(kind=kind, heading=heading,
                    whole_passage_words=estimate, section_budget=budget,
                    section=body[j:j+40000], target=packet["target"], references=packet["references"],
                    imported=True)
    check(targets, "Import an article with --source for local reviews")
    reviews = parallel(targets, lambda key: reviewed(session.ask("review",targets[key])))
    write(session.root/"intake/section-reviews.json",reviews)
