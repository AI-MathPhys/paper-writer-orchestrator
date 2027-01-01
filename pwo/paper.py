"""Small trusted renderer. Agent strings are data, never arbitrary TeX programs."""
from decimal import Decimal
import re
import subprocess
import shutil

from . import benchmarks, displays, embedded, lengths, ml_article, provenance
from .common import Stop, check, clean_env, digest, nonempty, read, slug, strings, write
from .evidence import extract
from .editorial import WRITING, validate
from .policy import AI_USE, length_edit, PLACEHOLDER, reserved_heading

STYLE = WRITING / "neurips_2026.sty"

ESCAPE = {c: "\\" + c for c in "#$%&_{}"}
ESCAPE.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})
MARK = re.compile(r"\{\{([a-z][a-z0-9_-]*)\}\}|\[@([a-z][a-z0-9_-]*)\]|\[\[(figure(?:-\d+)?|table-\d+)\]\]")
MATH = set(("alpha beta gamma delta epsilon varepsilon eta theta lambda mu nu pi rho sigma tau "
            "phi psi omega Delta Sigma Phi Psi Omega sqrt frac sum prod min max inf sup log exp "
            "le leq ge geq ne neq pm cdot times to in subset subseteq forall exists mathbb "
            "mathrm mathcal text left right mid approx infty quad Rightarrow").split())


def escape(text):
    check(nonempty(text) and "\x00" not in text, "Missing or invalid text")
    return "".join(ESCAPE.get(char, char) for char in text)


def publication_text(publication, key, default):
    check(isinstance(publication, dict), "Use a publication object in project.json")
    value = publication.get(key, default)
    check(nonempty(value) and not re.search(r"[\x00-\x1f\x7f]", value), f"Use plain text for publication.{key}")
    return escape(value.strip())


def publication_url(publication, key):
    """Only typeset public links. Do not infer a paper repository from a Git remote or fetch it."""
    check(isinstance(publication, dict), "Use a publication object in project.json")
    value = publication.get(key)
    if value in (None, "", PLACEHOLDER):
        return PLACEHOLDER
    check(isinstance(value, str) and re.fullmatch(
          r"https://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/[A-Za-z0-9_./+~:-]+", value),
          f"Use a public HTTPS link without credentials or query parameters for publication.{key}")
    return r"\url{" + value + "}"


def email_url(address):
    check(isinstance(address, str) and re.fullmatch(r"[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", address),
          "Supply a plain correspondence address")
    return r"\url{mailto:" + address + "}"


def ai_use_statement(publication, record=None):
    if provenance.enabled(publication):
        if record is None:
            return provenance.disclosure_heading(pub=publication) + "\n" + (
                escape(provenance.identity(publication)["system"]) + " generated this provisional draft. Automated review is pending. "
                "No human manuscript review has been declared.")
        return provenance.disclosure(record)
    links = provenance.release_links(publication)
    lines = [r"\section*{AI use statement}", publication_text(publication, "ai_use", AI_USE),
             r"\par\noindent Paper Writer Orchestrator \quad\url{" + provenance.REPO + "}"]
    for label, address in provenance.project_links(links):
        lines.append(r"\par\noindent " + label + r" \quad " + address)
    for label, key in (("Scientific review report", "report_url"), ("Verification records", "verification_url")):
        if links[key]:
            lines.append(r"\par\noindent " + label + r" \quad " + publication_url(links, key))
    return "\n".join(lines)


def code_line(publication):
    return (r"{\centering\small\textbf{Code:} " + publication_url(publication, "code_url")
            + r"\write16{PWO-CODE-PAGE:\thepage}\par}")


def formula(eq):
    eq = eq.translate(str.maketrans({"−": "-", "∈": r"\in ", "⊆": r"\subseteq ",
                                     "≤": r"\le ", "≥": r"\ge ", "≠": r"\ne ",
                                     "×": r"\times ", "±": r"\pm ", "∞": r"\infty "}))
    eq = re.sub(r"(?<![\\\w])(max|min)\s*\{([^{}]*\|[^{}]*)\}",
                lambda m: "\\" + m[1] + r"\{" + m[2] + r"\}", eq)
    check(re.fullmatch(r"[A-Za-z0-9 +/*=<>.,:;()|^_{}\[\]\\-]+", eq)
          and all(x in MATH for x in re.findall(r"\\([A-Za-z]+)", eq))
          and not re.search(r"\\(?![A-Za-z{}])|\^\^", eq), "Unsupported formula")
    depth = 0
    for c in re.sub(r"\\[{}]", "", eq):
        depth += (c == "{") - (c == "}")
        check(depth >= 0, "Unbalanced formula")
    check(depth == 0, "Unbalanced formula")
    return r"\[" + eq + r"\]"


def plot(metrics, keys, spec=None):
    """Horizontal bars for a predeclared group of non-negative, same-unit estimates."""
    check(2 <= len(keys) <= 8 and len(keys) == len(set(keys)), "Invalid plot group")
    values = [Decimal(metrics[k]["display"]) for k in keys]
    check(min(values) >= 0 and max(values) > 0, "Bars need nonnegative data")
    rows = []
    for key, val in zip(keys, values):
        width = float(val / max(values)) * 135
        rows.append(displays.cell(metrics[key]["label"],spec or {},escape) + r" & \rule{" + f"{width:.3f}"
                    + r"pt}{7pt} & " + metrics[key]["display"] + r"\\")
    return "\n".join([r"\begin{tabular}{l l r}", *rows, r"\end{tabular}"])


def cell_keys(cell):
    if cell is None:
        return []
    if isinstance(cell, str):
        return [cell]
    if isinstance(cell, dict) and set(cell) == {"counts"}:
        check(strings(cell["counts"]) and len(cell["counts"]) == 3, "Expected three count keys")
        return cell["counts"]
    check(isinstance(cell, dict) and len(cell) == 1 and set(cell) <= {"interval", "ratio"},
          "Use a metric key, interval or ratio in a table cell")
    pair = next(iter(cell.values()))
    check(strings(pair) and len(pair) == 2, "Expected a pair of metric keys")
    return pair


def cell_text(metrics, cell):
    if cell is None:
        return "--"
    values = [metrics[k]["display"] for k in cell_keys(cell)]
    if isinstance(cell, str):
        return values[0]
    if "counts" in cell:
        check(all(v.isdecimal() for v in values), "Expected nonnegative counts")
        return "/".join(values)
    if "interval" in cell:
        check(Decimal(values[0]) <= Decimal(values[1]), "Reversed interval")
        return "[" + ", ".join(values) + "]"
    check(Decimal(values[1]) != 0, "Invalid denominator")
    return "/".join(values)


def split_tables(tables):
    """Keep the row labels when splitting a wide comparison into groups of four values."""
    for spec in tables:
        if "columns" not in spec and "rows" not in spec:
            yield spec
            continue
        columns, rows = spec.get("columns"), spec.get("rows")
        check("keys" not in spec and strings(columns) and len(columns) >= 2
              and len(set(columns)) == len(columns) and isinstance(rows, dict)
              and 0 < len(rows) <= 12 and strings(list(rows)), "Check comparison table headers")
        check(all(isinstance(cells, list) and len(cells) == len(columns) - 1 for cells in rows.values()),
              "One entry per comparison cell required")
        for start in range(0, len(columns) - 1, 4):
            chunk = {name: keys[start:start + 4] for name, keys in rows.items()}
            yield dict(spec, columns=[columns[0], *columns[start + 1:start + 5]], rows=chunk,
                       keys=list(dict.fromkeys(k for cells in chunk.values() for cell in cells
                                              for k in cell_keys(cell))))


def supplement(snapshot):
    path = snapshot / "consolidation/records.json"
    if not path.exists():
        return []
    record = read(path)
    return benchmarks.tables(record["protocol"], record["summary"])


def display_plan(metrics, chart=None, tables=None, appendix=()):
    """Use operator-approved measurements and split wide or long tables before typesetting."""
    if tables is None:
        extra = {k for spec in split_tables(appendix) for k in spec["keys"]}
        keys = [k for k in metrics if k not in extra]
        tables = [{"caption": "Recorded measurements.", "keys": keys[i:i + 12]}
                  for i in range(0, len(keys), 12)]
    check(isinstance(tables, list), "Expected an array of tables")
    tables = list(split_tables(tables))
    main_count = len(tables)
    tables.extend(split_tables(appendix))
    plan = []
    for i, spec in enumerate(tables + ([chart] if chart else []), 1):
        is_chart = i > len(tables)
        key = "figure" if is_chart else f"table-{i}"
        keys = spec["keys"]
        finding = spec.get("finding", 1)
        check(isinstance(keys, list) and 0 < len(keys) <= (96 if "columns" in spec else 12)
              and len(set(keys)) == len(keys)
              and set(keys) <= set(metrics), f"Check or split rows for {key}")
        check(nonempty(spec["caption"]) and type(finding) is int and finding > 0,
              f"Missing caption or finding for {key}")
        plan.append(dict(id=key, type="figure" if is_chart else "table",
                         marker="[[" + key + "]]", keys=keys,
                         caption=spec["caption"], finding=finding if is_chart or i <= main_count else 0))
        if not is_chart and "columns" in spec:
            plan[-1].update(columns=spec["columns"], rows=spec["rows"])
    check(set(metrics) == {k for d in plan for k in d["keys"]},
          "Every declared metric needs a table or figure")
    return plan


def tabular(metrics, spec):
    columns = spec.get("columns", ["Quantity", "Estimate"])
    rows = spec.get("rows")
    if rows is None:
        lines = [(metrics[k]["label"], [k]) for k in spec["keys"]]
    else:
        lines = rows.items()
    cells = [displays.cell(label,spec,escape) + " & " + " & ".join(cell_text(metrics, cell) for cell in keys) + r"\\"
             for label, keys in lines]
    return "\n".join([r"\begin{tabular}{l" + "r" * (len(columns) - 1) + r"}\hline",
                      " & ".join(displays.cell(c,spec,escape) for c in columns) + r"\\\hline", *cells,
                      r"\hline\end{tabular}"])


def visual_displays(visuals):
    return [dict(row["job"], type="figure", marker="[[" + row["job"]["id"] + "]]",
                 pdf_sha256=row["pdf_sha256"]) for row in (visuals or [])[1:]]


def arrange(items, visuals):
    """Use stable ledger IDs even when print order or section assignment changes."""
    layout = visuals[0].get("layout", {}) if visuals else {}
    arranged = []
    for item in items + visual_displays(visuals):
        key = item["id"]
        if key in layout.get("main_tables", {}):
            choice = layout["main_tables"][key]
            item = dict(item, finding=choice["finding"], reason=choice["reason"])
        if key in layout.get("supplementary", []) or item.get("placement") == "supplement":
            item = dict(item, finding=0)
        arranged.append(dict(item, placement="main" if item["finding"] else "supplement"))
    order = {key: i for i, key in enumerate(layout.get("supplementary", []))}
    arranged.sort(key=lambda item: (not item["finding"], item["finding"], order.get(item["id"], 0)))
    return arranged


def bibliography(order, refs):
    """Typeset one numeric entry per key in source order, including appendix-only citations."""
    from .publications import edition
    check(set(order) == set(refs), "Every registered reference must be cited")
    lines = [r"\begin{thebibliography}{" + str(len(order)) + "}"]
    for key in order:
        row = refs[slug(key)]
        authors = ", ".join(escape(a) for a in row["authors"])
        title = escape(row["title"])
        venue = escape(row["venue"])
        _, url = edition(row)
        link = url or "https://doi.org/"+row["id"][4:]
        label = escape(row["id"])
        if url and row["id"].startswith("doi:"):
            label += " (open text)"
        link = link.replace("%",r"\%")
        lines += [r"\bibitem{" + key + "}", authors + ". " + title.rstrip(".") + ". "
                  + r"\emph{" + venue + "}, " + str(row["year"]) + ". "
                  + r"\href{" + link + "}{" + label + "}."]
    return "\n".join([*lines, r"\end{thebibliography}"])


def styled(items, settings):
    for item in items:
        changes = settings.get(item["id"], {})
        if changes:
            if "pdf_sha256" in item:
                check(set(changes)=={"float"} and changes["float"] in displays.PLACES, "Invalid figure placement")
                item.update(changes)
            else:
                displays.edit(item["id"],item,{item["type"]},changes)
    return items


def render(paper, draft, metrics, refs, chart=None, tables=None, visuals=None, publication=None, record=None,
           settings=None):
    publication = {} if publication is None else publication
    validate(draft)
    check(not (chart and visuals), "Use one figure planner")
    all_items = styled(arrange(display_plan(metrics, chart, tables, supplement(paper.parent)), visuals),settings or {})
    if settings or (paper/"display-settings.json").exists():
        write(paper/"display-settings.json",settings or {})
    plan = [item for item in all_items if item["finding"]]
    if visuals is not None:
        check(any(item["type"] == "figure" for item in plan),
              "The directed draft needs a numbered main experiment figure")
    display_refs = {d["id"]: ("" if d["finding"] else "Supplementary ") + d["type"].title()
                    + r"~\ref{" + d["id"] + "}" for d in all_items}
    mentioned = set()
    check(all(d["finding"] <= len(draft["sections"][2]["subsections"]) for d in plan),
          "Display refers to missing finding")
    paper.mkdir(parents=True, exist_ok=True)
    used, cited, proofs = set(), {}, []
    bindings = []

    def inline(text, location):
        check(nonempty(text), f"Missing text at {location}")
        pieces, start = [], 0
        for match in MARK.finditer(text):
            plain = text[start:match.start()]
            if plain:
                pieces.append(literal(plain))
            key, ref, display = match.groups()
            if display:
                check(display in display_refs, f"Unknown display {display}")
                mentioned.add(display)
                pieces.append(display_refs[display])
            elif key:
                check(key in metrics, f"Unbound metric {key}")
                used.add(key)
                pieces.append(metrics[key]["display"])
            else:
                check(ref in refs, f"Unknown citation {ref}")
                cited[ref] = None
                pieces.append(r"\cite{" + ref + "}")
            bindings.append({"location": location, "metric": key, "citation": ref, "display": display})
            start = match.end()
        if text[start:]:
            pieces.append(literal(text[start:]))
        return "".join(pieces)

    def literal(s):
        check("{{" not in s and "[@" not in s and "}}" not in s and "[[" not in s, "Malformed source marker")
        check(ml_article.plain(s), "Bind numeric prose to a metric, including integers")
        return escape(s) if s.strip() else " "

    shutil.copyfile(STYLE, paper / STYLE.name)
    tex = [r"\documentclass{article}", r"\usepackage[T1]{fontenc}",
           r"\usepackage[preprint,nonatbib]{neurips_2026}", r"\usepackage{amsmath,amssymb,graphicx}",
           r"\usepackage{xurl}", r"\usepackage[hidelinks,bookmarks=false]{hyperref}", r"\urlstyle{same}",
           r"\newsavebox{\displaybox}",
           r"\newcommand{\fitdisplay}{\ifdim\wd\displaybox>1.03\linewidth"
           r"\typeout{PWO-WIDE:\pwodisplayid}\usebox{\displaybox}\else"
           r"\ifdim\wd\displaybox>\linewidth\resizebox{\linewidth}{!}{\usebox{\displaybox}}"
           r"\else\usebox{\displaybox}\fi\fi}",
           r"\newcommand{\displaytype}{\fontsize{10}{12}\selectfont}",
           r"\newtheorem{theorem}{Theorem}", r"\newtheorem{lemma}{Lemma}",
           r"\setlength{\emergencystretch}{2em}"]
    if visuals:
        tex.append(embedded.PREAMBLE)
        for row in visuals:
            key = row["job"]["id"]
            check(re.fullmatch(r"opening|figure-[1-4]", key), "Unexpected asset name")
            src = paper.parent / "visuals" / (key + ".pdf")
            check(digest(src) == row["pdf_sha256"], "Reviewed figure changed")
            tex.append(embedded.definition(key, src))
    auto = provenance.enabled(publication)
    title = inline(draft["title"], "title")
    if auto:
        tex += [r"\usepackage{booktabs,tabularx}",
                r"\hypersetup{pdftitle={" + title + r"},pdfauthor={" + provenance.pdf_author(record, publication)
                + r"},pdfcreator={Paper Writer Orchestrator}}"]
    author = provenance.byline(record, publication) if auto else "Anonymous authors"
    tex.extend([r"\title{" + title + "}", r"\author{" + author + "}",
                r"\begin{document}", r"\maketitle", code_line(publication),
                r"\begin{abstract}" + inline(draft["abstract"], "abstract") + r"\end{abstract}"])
    if visuals:
        tex.append(r"\par\noindent\hbox{\pwoGraphic{opening}" + displays.marker("opening") +
                   r"\write16{PWO-OPENING-PAGE:\thepage}}\par")

    def display(item):
        kind, key = item["type"], item["id"]
        tex.append(displays.begin(key,item) + displays.spacing(item) + r"\def\pwodisplayid{" + key + "}")
        content = (inline(item["caption"], key + " caption") if "pdf_sha256" in item
                   else escape(item["caption"]))
        caption = (r"\caption{" + content + r"}\label{" + key + "}")
        if kind == "table":
            tex.extend([caption, r"\smallskip", r"\sbox{\displaybox}{\displaytype%",
                        tabular(metrics, item) + r"}\fitdisplay"])
        elif "pdf_sha256" in item:
            tex.extend([r"\pwoGraphic{" + key + "}", caption])
        else:
            tex.extend([r"\sbox{\displaybox}{\displaytype\sffamily%", plot(metrics, item["keys"],item),
                        r"}\fitdisplay", caption])
        tex.append(r"\end{" + kind + "}")

    def section(block, location, level="section"):
        heading = "Data and experimental details" if location == "appendix 3" else block["heading"]
        title = inline(heading, f"{location} heading")
        tex.append("\\" + level + "{" + title + "}")
        tex.append(lengths.marker(lengths.ml_key(location)))
        for j, para in enumerate(block["paragraphs"], 1):
            tex.append(inline(para, f"{location} paragraph {j}") + r"\par")
        for eq in block.get("equations", []):
            tex.extend([formula(eq["formula"]), inline(eq["explanation"], location) + r"\par"])
        for item in block.get("proofs", []):
            key, kind = slug(item["id"]), item["kind"]
            check(key not in proofs and kind in ("theorem", "lemma"), "Bad proof id or kind")
            proofs.append(key)
            if item.get("motivation"):
                tex.append(inline(item["motivation"], key + " motivation") + r"\par")
            tex.extend([r"\begin{" + kind + r"}\label{proof:" + key + "}",
                        inline(item["statement"], key), formula(item["formula"]),
                        r"\end{" + kind + "}", r"\textit{Proof.} " + inline(item["proof"], key) + r"\par"])
        for i, child in enumerate(block.get("subsections", []), 1):
            section(child, f"{location}.{i}", "subsection")
            if location == "main 3":
                for item in plan:
                    if item["finding"] == i:
                        display(item)
        if location == "main 1":
            tex.append(r"\paragraph{Our contribution.} " + lengths.marker("contribution") +
                       inline(block["contribution"], "contribution") + r"\par")
        if location == "main 4":
            tex.append(r"\paragraph{Outlook.}" + lengths.marker("outlook"))
            tex.extend(inline(p, "outlook") + r"\par" for p in block["outlook"])

    for i, block in enumerate(draft["sections"], 1):
        section(block, f"main {i}")
    check(used, "The paper does not discuss any evidence")
    check({d["id"] for d in plan} <= mentioned, "Interpret all displays in the main text using their markers")
    tex += [r"\clearpage", r"\typeout{PWO-MAIN-PAGES:\number\numexpr\value{page}-1\relax}"]
    tex += [ai_use_statement(publication, record), r"\clearpage"]
    reference_position = len(tex)
    tex += [r"\clearpage", r"\appendix", r"\section*{Guide to the appendices}",
            inline(draft["appendix_intro"], "appendix introduction") + r"\par"]
    for i, block in enumerate(draft["appendix"], 1):
        section(block, f"appendix {i}")
        if i == 2:
            tex.append(lengths.marker("theory-end"))
    extra = [item for item in all_items if not item["finding"]]
    if extra:
        layout = visuals[0].get("layout", {}) if visuals else {}
        tex.append(r"\section{Supporting comparisons}" if layout else r"\clearpage\section{Complete benchmark comparisons}")
        lead = layout.get("supplement_lead") or (
            "The following comparisons show how the findings vary across settings. "
            "Each estimate should be read alongside its baseline and the units of evaluation.")
        tex.append(inline(lead, "supplementary comparisons") + r"\par")
        starts = {g["displays"][0]: g for g in layout.get("groups", [])}
        for item in extra:
            group = starts.get(item["id"])
            if group:
                tex.append(r"\subsection{" + inline(group["heading"], "supplementary heading") + "}")
                tex.append(inline(group["paragraph"], "supplementary interpretation") + r"\par")
            if item["type"] == "figure":
                text = item["callout"].replace("[[figure]]", item["marker"])
                tex.append(inline(text, "supplementary figure") + r"\par")
            display(item)
    tex.insert(reference_position, bibliography(cited, refs))
    tex.append(lengths.marker("supp-end"))
    tex.append(r"\end{document}")
    write(paper / "main.tex", "\n".join(tex) + "\n")
    write(paper / "bindings.json", bindings)
    write(paper / "obligations.json", proofs)
    return proofs


def main_pages(log):
    found = re.findall(r"^PWO-MAIN-PAGES:(\d+)\s*$", log, re.MULTILINE)
    check(len(found) == 1 and int(found[0]) > 0, "Cannot measure main text")
    pages = int(found[0])
    return pages


class LayoutLimit(Stop):
    """A compiled candidate that still fails the final page requirements."""


def compile_pdf(paper, pages=None):
    minimum, maximum = ml_article.pages(ml_article.DEFAULT_PAGES if pages is None else pages)
    env = clean_env()
    env.update({"openin_any": "p", "openout_any": "p", "MIKTEX_ENABLEINSTALLER": "0"})
    latex = ["pdflatex", "-no-shell-escape", "-halt-on-error",
             "-interaction=nonstopmode", "main.tex"]
    for command in (latex, latex, latex):
        proc = subprocess.run(command, cwd=paper, capture_output=True, timeout=90,
                              env=env, stdin=subprocess.DEVNULL)
        output = (proc.stdout + proc.stderr).decode(errors="replace")
        check(proc.returncode == 0, f"{command[0]} failed\n{output[-1200:]}")
    log = (paper / "main.log").read_text(errors="replace")
    check(not re.search(r"undefined|multiply defined|Rerun to get|^! |Missing character:",
                        log, re.MULTILINE | re.I), "Unresolved TeX reference, glyph or error")
    tex = (paper / "main.tex").read_text(encoding="utf-8")
    if "PWO-CODE-PAGE:" in tex:
        check(re.findall(r"^PWO-CODE-PAGE:(\d+)", log, re.M) == ["1"], "Code link must fit on page one")
    errors = [f"Display too wide for the text block ({key})" for key in displays.oversized(log)]
    if r"\pwoGraphic{opening}" in tex and re.findall(r"^PWO-OPENING-PAGE:(\d+)", log, re.M) != ["1"]:
        errors.append("Graphical abstract must fit on page one")
    pages = main_pages(log)
    warning = length_edit(pages, minimum, maximum)
    if pages > maximum:
        errors.append(warning)
    markers = lengths.pages(log)
    end = markers.pop("supp-end", None)
    # The theory boundary is a measurement marker, not a section start.
    first, last = markers.get("appendix-2"), markers.pop("theory-end", None)
    theory_pages = last-first+1 if first and last else None
    write(paper / "layout.json", {"main_pages": pages, "main_min": minimum, "main_limit": maximum,
                                  "theory_pages": theory_pages, "review_theory_scope": (theory_pages or 0)>100,
                                  "displays": displays.pages(log),
                                  "oversized": displays.oversized(log),
                                  "section_pages": {k:v for k,v in markers.items() if k in (*lengths.ML_KEYS,"outlook")},
                                  "starts": dict(abstract=1, **markers), "errors": errors, "supp_end": end,
                                  "main_figures": tex.partition(r"\appendix")[0].count(r"\begin{figure}"),
                                  "in_range": not warning})
    pdf = paper / "main.pdf"
    check(pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-"), "No PDF produced")
    if errors:
        raise LayoutLimit(" ".join(errors))
    for ext in ["aux", "log", "blg", "bbl"]:
        (paper / f"main.{ext}").unlink(missing_ok=True)
    return [s for s in log.splitlines() if s.startswith("Overfull")] + ([warning] if pages < minimum else [])


def verify_inputs(snapshot, config):
    evidence = snapshot / "evidence"
    metrics = extract(evidence / "raw", config["metrics"])
    check(metrics == read(evidence / "metrics.json"), "Result drift since capture")
    tex = (snapshot / "paper/main.tex").read_text(encoding="utf-8")
    check(digest(snapshot / "paper" / STYLE.name) == digest(STYLE), "NeurIPS style drift")
    order = dict.fromkeys(re.findall(r"\\cite\{([^}]+)\}", tex))
    check(bibliography(order, config["references"]) in tex, "Reference order or metadata drift")
    publication = config.get("publication", {})
    headings = re.findall(r"\\(?:sub)*section\*?\{([^{}]*)\}", tex)
    expected = "AI generation and scientific provenance" if provenance.enabled(publication) else "AI use statement"
    opening = tex.partition(r"\begin{thebibliography}")[0]
    statement_ok = ai_use_statement(publication) in opening
    if not statement_ok and not provenance.enabled(publication) and "ai_use" not in publication:
        from .policy import LEGACY_AI_USE
        statement_ok = ai_use_statement(dict(publication,ai_use=LEGACY_AI_USE)) in opening
    check([s for s in headings if reserved_heading(s)] == [expected]
          and statement_ok
          and re.search(r"\\end\{thebibliography\}\s*\\clearpage\s*\\appendix\s*"
                        r"\\section\*\{Guide to the appendices\}",tex)
          and tex.count("PWO-CODE-PAGE:") == 1
          and code_line(publication) in tex.partition(r"\begin{abstract}")[0], "Publication statement drift")
    plan = display_plan(metrics, config.get("chart"), config.get("tables"), supplement(snapshot))
    if (snapshot / "visuals/index.json").exists():
        plan = arrange(plan, read(snapshot / "visuals/index.json")["records"])
    settings = snapshot/"paper/display-settings.json"
    if settings.is_file():
        styled(plan,read(settings))
    tables = re.findall(r"\\begin\{tabular\}.*?\\end\{tabular\}", tex, re.DOTALL)
    expected = [tabular(metrics, d) for d in plan if d["type"] == "table"]
    if config.get("chart"):
        chart = plot(metrics, config["chart"]["keys"], next(d for d in plan if d["id"]=="figure"))
        check(tex.count(chart) == 1, "Plot drift")
        tables.remove(chart)
    check(tables == expected, "Table does not match the ledger")
    if (snapshot / "visuals/index.json").exists():
        for row in read(snapshot / "visuals/index.json")["records"]:
            key = row["job"]["id"]
            path = snapshot / "visuals" / (key + ".pdf")
            check(digest(path) == row["pdf_sha256"] and embedded.definition(key, path) in tex
                  and tex.count(r"\pwoGraphic{" + key + "}") == 1,
                  "Figure does not match the reviewed artifact")
