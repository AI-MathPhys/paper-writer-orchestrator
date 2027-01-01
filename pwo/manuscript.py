"""Read a single-file LaTeX article and pre-rendered PDFs. Never execute the imported source."""
import re
import subprocess

from . import editorial, embedded, formal, ml_article, narrative, policy
from .common import check, clean_env, digest, nonempty, read, slug, write
from .evidence import select

FLOAT = re.compile(r"\\begin\{(figure|table)\*?\}(.*?)\\end\{\1\*?\}", re.S)


def uncomment(text):
    return re.sub(r"(?<!\\)%[^\n]*", "", text)


def parts(tex, level):
    starts = list(re.finditer(r"(?m)^\s*\\" + level + r"\*?\{", tex))
    return [tex[m.start():starts[i + 1].start() if i + 1 < len(starts) else None].strip()
            for i, m in enumerate(starts)]


def argument(text, command):
    match = re.search(r"\\" + command + r"\*?\s*(?:\[[^\]]*\])?\s*\{", text)
    check(match, f"Missing {command}")
    level = 1
    for i in range(match.end(), len(text)):
        if text[i-1] != "\\":
            level += (text[i] == "{") - (text[i] == "}")
            if not level:
                return text[match.end():i].strip()
    check(False, f"Unclosed {command}")


def article_text(raw):
    tex = uncomment(embedded.prose(raw))
    tex = re.sub(r"\\iffalse\b.*?\\fi\b", "", tex, flags=re.S)
    check(r"\begin{document}" in tex and r"\end{document}" in tex, "Expected a complete article")
    tex = tex.partition(r"\end{document}")[0]
    title = argument(tex, "title")
    doc = policy.review_text(tex.partition(r"\begin{document}")[2])
    return title, doc


def review_article(raw):
    """Retain the scientific content without forwarding preamble or trailing notes."""
    title, doc = article_text(raw)
    start = doc.find(r"\begin{abstract}")
    check(start >= 0, "Expected abstract")
    return (r"\title{" + title + "}\n" + r"\begin{document}" + "\n"
            + doc[start:].rstrip() + "\n" + r"\end{document}" + "\n")


def parse(raw):
    title, doc = article_text(raw)
    check(not re.search(r"\\(?:input|include|subfile)\s*\{", doc), "Provide a flattened article")
    abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", doc, re.S)
    check(abstract, "Expected abstract")
    main, _, appendix = doc.partition(r"\appendix")
    main = re.split(r"\\(?:begin\{thebibliography\}|bibliography\{|printbibliography)", main)[0]
    main = main[abstract.start():].strip()
    blocks = parts(main, "section")
    headings = [argument(b, "section").casefold().strip() for b in blocks]
    check(len(blocks) >= 4 and headings[0] == "introduction"
          and ml_article.framework(headings[1])
          and headings[2] in ("results", "experiments")
          and headings[3] in ("discussion", "discussion and outlook", "outlook", "conclusion", "conclusions"),
          "Expected Introduction, a named framework, Results or Experiments, and a closing discussion")
    intro = FLOAT.sub("", blocks[0])
    intro = re.sub(r"\\label\{[^}]*\}", "", intro)
    check(not re.search(r"\\(?:includegraphics|begin\{(?:table|figure))", intro),
          "Check introductory floats before blind review")
    opening = dict(abstract=abstract.group(1).strip(), introduction=intro.strip(), figure_caption="")
    preface = FLOAT.sub("", main[main.find(r"\end{abstract}") + len(r"\end{abstract}"):].split(
        r"\section", 1)[0])
    def graphic(source):
        if r"\begin{tikzpicture}" in source:
            return "@inline-tikz"
        if r"\pwoGraphic{" in source:
            return argument(source, "pwoGraphic") + ".pdf"
        return argument(source, "includegraphics")

    graphical = graphic(preface) if re.search(r"\\(?:pwoGraphic|includegraphics|begin\{tikzpicture\})", preface) else None
    figures, tables = [], []
    for m in FLOAT.finditer(main):
        if m[1] == "figure" and r"\begin{tabular}" not in m[2]:
            figures.append((graphic(m[2]), argument(m[2], "caption")))
        else:
            tables.append(m[0])
    if figures and not graphical:
        opening["figure_caption"] = figures[0][1]
    return dict(opening=opening, graphical=graphical, main=main, blocks=blocks, appendix=parts(appendix, "section"),
                figures=figures, tables=tables, title=title,
                bibliography=re.findall(r"\\bibitem(?:\[[^\n]+?\])?\{([^}]+)\}", doc),
                proofs=re.findall(r"\\label\{((?:thm|lem|prop):[^}]+)\}", main))


def page_info(text):
    pages = text.rstrip("\n\r\f ").split("\f")
    refs = [(i, j) for i, page in enumerate(pages) for j, line in enumerate(page.splitlines())
            if "".join(line.split()).lower() in ("references", "bibliography")]
    check(refs, "Could not locate references in the supplied PDF")
    i, j = refs[0]
    before = pages[i].splitlines()[:j]
    for page_index, content in enumerate(pages[:i+1]):
        lines = content.splitlines() if page_index < i else before
        start = next((n for n,line in enumerate(lines) if " ".join(line.lower().split()) in
                      ("ai use statement","ai generation and scientific provenance")),None)
        if start is not None:
            before = lines[:start]
            i_body = page_index
            break
    else:
        i_body = i
    # Ignore running headers and a page number if references start on a fresh page.
    page = i_body + int(any(len(line.strip()) > 4 for line in before[1:]))
    first = next((i for i, p in enumerate(pages, 1) if re.search(r"Figure\s+1[.:]", p)), None)
    return {"total_pages": len(pages), "main_pages": page, "first_figure_page": first,
            "references_start": i + 1, "main_min": policy.MIN_PAGES, "main_limit": policy.MAX_PAGES}


def prepare(config, folder):
    cfg, snap = read(config), folder / "snapshot"
    base = config.parent
    sources = {}

    def track(path):
        path = path.resolve()
        check(path.is_file(), f"Missing source {path.name}")
        sources[str(path)] = digest(path)
        return path

    tex = track(base / cfg["tex"])
    pdf = track(base / cfg["pdf"])
    check(tex.suffix == ".tex" and pdf.suffix == ".pdf", "Expected .tex and .pdf")
    raw = tex.read_text(encoding="utf-8-sig")
    article = parse(raw)
    text = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
                          capture_output=True, check=True, timeout=90, env=clean_env()).stdout.decode()
    layout = page_info(text)
    article_profile = ml_article.profile(cfg,imported=argument(article["blocks"][1],"section"))
    layout["main_min"],layout["main_limit"] = article_profile["main_pages"]
    layout["article_type"] = article_profile["type"]
    check(layout["main_pages"] > 0, "Check PDF section boundaries")
    words = re.findall(r"[A-Za-z]{4,}", article["opening"]["abstract"])[:12]
    normalized = re.sub(r"\W", "", text[:12000].lower())
    check(len(words) >= 3 and sum(w.lower() in normalized for w in words) >= len(words) * .75,
          "Opening does not match the supplied PDF")
    layout.update(abstract_tokens=len(article["opening"]["abstract"].split()),
                  main_figures=len(article["figures"]), main_tables=len(article["tables"]),
                  appendix_sections=len(article["appendix"]), bibliography_keys=len(article["bibliography"]))
    write(snap / "narrative/opening.json", article["opening"])
    def image_source(name):
        key = name.removesuffix(".pdf")
        if re.fullmatch(r"opening|figure-[1-4]", key) and r"\pwoGraphic{" + key + "}" in raw:
            target = snap / "figures" / name
            embedded.restore(raw, key, target)
            return target
        target = (tex.parent / name).resolve()
        check(target.is_relative_to(tex.parent) and target.suffix == ".pdf",
              "Use standalone figure PDFs inside the manuscript folder")
        return track(target)

    inline = {}
    def render(key, name, output):
        if name == "@inline-tikz":
            inline[key] = output
        else:
            narrative.render_image(image_source(name),output)
    if article.get("graphical"):
        render("opening",article["graphical"],snap / "narrative/opening.png")
    for i, (name, _) in enumerate(article["figures"], 1):
        image = snap / ("narrative/figure.png" if i == 1 else f"figures/figure-{i}.png")
        render(f"figure-{i}",name,image)
    if inline:
        from . import inline_figures
        regions = inline_figures.render(pdf,layout["main_pages"],inline)
        write(snap/"inline-figures.json",regions)

    selected = {}
    for key, spec in cfg["evidence"].items():
        slug(key)
        src = track(base / spec["file"])
        check(src.suffix in (".json", ".md", ".txt", ".csv"), "Expected a named evidence file")
        if "pointer" in spec or "where" in spec:
            value = select(src, spec)
        else:
            value = read(src) if src.suffix == ".json" else src.read_text(encoding="utf-8-sig")
        selected[key] = {"selector": spec, "value": value}
    check(selected, "Select evidence for the storyline")
    check(set(article_profile["design_metrics"]) <= set(selected),
          "Select evidence for every benchmark design metric")
    refs = cfg.get("review_citations", article["bibliography"])
    check(set(refs) <= set(article["bibliography"]), "Unknown bibliography key")
    check(nonempty(cfg.get("scope")), "Describe source coverage and limitations")
    evidence = snap / "evidence"
    write(evidence / "scope.json", {"coverage": cfg["scope"], "layout": layout,
          "audit": "Existing paper. Selected evidence and citations only. No raw-data rerun. "
                   "Use exactly the citation keys in references.json. Full texts may be missing."})
    comparison_records = ml_article.comparisons(cfg)
    if comparison_records:
        write(evidence / "comparisons.json", comparison_records)
    write(evidence / "metrics.json", selected)
    write(evidence / "references.json", {k: "Inspect attribution in the manuscript" for k in refs})
    # All scientific reviewers see the supplement and bibliography. The separate
    # first-impression exercise remains limited to the opening and optional graphic.
    write(snap / "paper/main.tex", review_article(raw))
    write(snap / "paper/obligations.json", article["proofs"])
    formal.run(tex, snap / "formal")
    write(snap / "manuscript.json", article)
    write(snap / "guide.json", editorial.guide(article_profile))
    from .common import SCHEMA
    shared = {k:v for k,v in cfg.items() if k not in ("writing_preferences","personal_preferences","writing_history")}
    write(snap / "sources.json", {"pwo_schema":SCHEMA,"sha256": sources, "config": shared, "layout": layout})
    return layout


def appendix_kind(part):
    title = argument(part, "section").casefold()
    if any(x in title for x in ("proof", "theory", "corollar", "formalization", "certificates")):
        return "Extended theory"
    if any(x in title for x in ("reproduc", "preprocess", "provenance", "quality control", "data and experimental details")):
        return "Reproducibility"
    if "related work" in title:
        return "Extended related work"
    return "Supplement"


def tasks(snap, story):
    article = read(snap / "manuscript.json")
    cfg = read(snap / "sources.json")["config"]
    guide = read(snap / "guide.json")
    metrics = read(snap / "evidence/metrics.json")
    items, images = {}, {}

    def add(key, kind, content):
        task = dict(target=key, kind=kind, title=article["title"], content=content,
                    scope=cfg["scope"], story={k: story[k] for k in ("question", "contribution")})
        if kind in ("Experiments","Discussion","Tables","Reproducibility") and (snap/"evidence/comparisons.json").exists():
            task["comparisons"] = read(snap/"evidence/comparisons.json")
        keys = cfg.get("target_evidence", {}).get(key, [])
        if kind=="Methods":
            keys = [*cfg.get("ml_article",{}).get("design_metrics",[]), *keys]
        task["measurements"] = {k: metrics[k] for k in keys}
        items[key] = dict(task=task, style=guide["STYLE"], rubric=editorial.rubric(guide["RUBRICS"], kind))

    intro, methods, results, discussion, *extras = article["blocks"]
    add("abstract", "Abstract", article["opening"]["abstract"])
    add("introduction", "Introduction", intro)
    add("methods", "Methods", methods)
    findings = parts(results, "subsection")
    setup = results.split(r"\subsection", 1)[0] if findings else ""
    for index, part in enumerate(findings or [results], 1):
        add(f"finding-{index}", "Experiments", setup + "\n" + part)
    split = re.split(r"\\(?:paragraph|subsection)\*?\{(?:outlook|future work)\.?\}", discussion,
                     maxsplit=1, flags=re.I)
    if argument(discussion,"section").casefold().strip()=="outlook" and "## Outlook" in guide["RUBRICS"]:
        add("outlook","Outlook",discussion)
    else:
        add("discussion", "Discussion", split[0] if "## Outlook" in guide["RUBRICS"] else discussion)
    if len(split) == 2 and "## Outlook" in guide["RUBRICS"]:
        add("outlook", "Outlook", split[1])
    for index, part in enumerate(extras, 1):
        add(f"additional-{index}", appendix_kind(part), part)
    for index, part in enumerate(article["appendix"], 1):
        add(f"appendix-{index}", appendix_kind(part), part)
    editorial.supplement_target(items, guide, article["appendix"])
    if article.get("graphical"):
        add("opening", "Graphical abstract", {"abstract": article["opening"]["abstract"]})
        images["opening"] = (snap / "narrative/opening.png",)
    for i, (_, caption) in enumerate(article["figures"], 1):
        key = f"figure-{i}"
        if i == 1 or "## Supporting figure" not in guide["RUBRICS"]:
            add(key, "Figures", {"figure": i, "caption": caption, "intended_visual": story["visual"]})
        else:
            add(key, "Supporting figure", {"figure": i, "caption": caption})
            items[key]["task"].pop("story")
        images[key] = (snap / ("narrative/figure.png" if i == 1 else f"figures/figure-{i}.png"),)
    if not article["figures"]:
        add("figures", "Figures", {"caption": None, "intended_visual": story["visual"]})
    for i, table in enumerate(article["tables"], 1):
        add(f"table-{i}", "Tables", table)
    check(set(cfg.get("target_evidence", {})) <= set(items), "Unknown editorial target")
    return items, images
