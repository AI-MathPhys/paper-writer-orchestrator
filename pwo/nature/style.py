"""Nature-specific structure and feedback, independent of the mathematical paper outline."""
from pathlib import Path
import re
from .. import lengths

from ..common import check, nonempty, read, write
from ..policy import reserved_heading
from ..mathphys.engine import parallel
from ..mathphys.writing import reviewed

PROFILE = Path(__file__).resolve().parents[2] / "profiles/nature-portfolio"
GROUPS = (("results", "result"), ("methods", "methods"), ("supplements", "supplementary"))


def guidance(kind):
    parts = re.split(r"^## (.+)$", (PROFILE/"sections.md").read_text(encoding="utf8"), flags=re.M)
    rubrics = dict(zip(parts[1::2], parts[2::2]))
    return parts[0] + rubrics.get(kind.split("-")[0], "")


def validate(outline, count):
    results = outline["results"]
    check(3 <= len(results) <= 5, "Choose three to five scientific findings")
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
                         r"research and verification record|supplementary (?:information|materials?)))"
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
