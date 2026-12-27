"""Small trusted renderer. Agent strings are data, never arbitrary TeX programs."""
from decimal import Decimal
import re
import subprocess
import shutil

from . import benchmarks
from .common import check, clean_env, digest, nonempty, read, slug, strings, write
from .evidence import extract
from .editorial import validate

ESCAPE = {c: "\\" + c for c in "#$%&_{}"}
ESCAPE.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})
MARK = re.compile(r"\{\{([a-z][a-z0-9_-]*)\}\}|\[@([a-z][a-z0-9_-]*)\]|\[\[(figure(?:-\d+)?|table-\d+)\]\]")
MATH = set(("alpha beta gamma delta epsilon varepsilon eta theta lambda mu nu pi rho sigma tau "
            "phi psi omega Delta Sigma Phi Psi Omega sqrt frac sum prod min max inf sup log exp "
            "le leq ge geq ne neq pm cdot times to in subset subseteq forall exists mathbb "
            "mathrm mathcal text left right mid approx infty").split())


def escape(text):
    check(nonempty(text) and "\x00" not in text, "Missing or invalid text")
    return "".join(ESCAPE.get(char, char) for char in text)


def formula(eq):
    eq = eq.translate(str.maketrans({"−": "-", "∈": r"\in ", "⊆": r"\subseteq ",
                                     "≤": r"\le ", "≥": r"\ge ", "≠": r"\ne ",
                                     "×": r"\times ", "±": r"\pm ", "∞": r"\infty "}))
    eq = re.sub(r"(?<![\\\w])(max|min)\s*\{([^{}]*\|[^{}]*)\}",
                lambda m: "\\" + m[1] + r"\{" + m[2] + r"\}", eq)
    check(re.fullmatch(r"[A-Za-z0-9 +/*=<>.,:()|^_{}\[\]\\-]+", eq)
          and all(x in MATH for x in re.findall(r"\\([A-Za-z]+)", eq))
          and not re.search(r"\\(?![A-Za-z{}])|\^\^", eq), "Unsupported formula")
    depth = 0
    for c in re.sub(r"\\[{}]", "", eq):
        depth += (c == "{") - (c == "}")
        check(depth >= 0, "Unbalanced formula")
    check(depth == 0, "Unbalanced formula")
    return r"\[" + eq + r"\]"


def plot(metrics, keys):
    """Horizontal bars for a predeclared group of non-negative, same-unit estimates."""
    check(2 <= len(keys) <= 8 and len(keys) == len(set(keys)), "Invalid plot group")
    values = [Decimal(metrics[k]["display"]) for k in keys]
    check(min(values) >= 0 and max(values) > 0, "Bars need nonnegative data")
    rows = []
    for key, val in zip(keys, values):
        width = float(val / max(values)) * 135
        rows.append(escape(metrics[key]["label"]) + r" & \rule{" + f"{width:.3f}"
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
    cells = [escape(label) + " & " + " & ".join(cell_text(metrics, cell) for cell in keys) + r"\\"
             for label, keys in lines]
    return "\n".join([r"\begin{tabular}{l" + "r" * (len(columns) - 1) + r"}\hline",
                      " & ".join(map(escape, columns)) + r"\\\hline", *cells,
                      r"\hline\end{tabular}"])


def visual_displays(visuals):
    return [dict(row["job"], type="figure", marker="[[" + row["job"]["id"] + "]]",
                 pdf_sha256=row["pdf_sha256"]) for row in (visuals or [])[1:]]


def render(paper, draft, metrics, refs, chart=None, tables=None, visuals=None):
    validate(draft)
    check(not (chart and visuals), "Use one figure planner")
    all_items = display_plan(metrics, chart, tables, supplement(paper.parent))
    plan = [item for item in all_items if item["finding"]] + visual_displays(visuals)
    display_refs = {d["id"]: d["type"].title() + r"~\ref{" + d["id"] + "}" for d in plan}
    mentioned = set()
    check(all(d["finding"] <= len(draft["sections"][2]["subsections"]) for d in plan),
          "Display refers to missing finding")
    paper.mkdir(parents=True, exist_ok=True)
    used, cited, proofs = set(), set(), []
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
                cited.add(ref)
                pieces.append(r"\cite{" + ref + "}")
            bindings.append({"location": location, "metric": key, "citation": ref, "display": display})
            start = match.end()
        if text[start:]:
            pieces.append(literal(text[start:]))
        return "".join(pieces)

    def literal(s):
        check("{{" not in s and "[@" not in s and "}}" not in s and "[[" not in s, "Malformed source marker")
        check(not re.search(r"\d", s), "Bind numeric prose to a metric, including integers")
        return escape(s) if s.strip() else " "

    tex = [r"\documentclass[11pt]{article}", r"\usepackage{amsmath,amssymb,graphicx}",
           r"\newsavebox{\displaybox}",
           r"\newcommand{\fitdisplay}{\ifdim\wd\displaybox>1.03\linewidth"
           r"\PackageError{pwo}{Display too wide. Split columns or shorten labels}{}\fi"
           r"\ifdim\wd\displaybox>\linewidth\resizebox{\linewidth}{!}{\usebox{\displaybox}}"
           r"\else\usebox{\displaybox}\fi}",
           r"\newcommand{\displaytype}{\fontsize{10}{12}\selectfont}",
           r"\setlength{\textwidth}{6.2in}\setlength{\oddsidemargin}{0.15in}",
           r"\setlength{\textheight}{9in}\setlength{\topmargin}{-0.55in}",
           r"\setlength{\parskip}{3pt}\setlength{\parindent}{0pt}",
           r"\newtheorem{theorem}{Theorem}", r"\newtheorem{lemma}{Lemma}",
           r"\setlength{\emergencystretch}{2em}", r"\begin{document}",
           r"\title{\vspace{-2em}\sffamily\bfseries " + inline(draft["title"], "title") + "}",
           r"\author{Anonymous authors}\date{}\maketitle",
           r"\begin{abstract}" + inline(draft["abstract"], "abstract") + r"\end{abstract}"]

    if visuals:
        for row in visuals:
            key = row["job"]["id"]
            check(re.fullmatch(r"opening|figure-[1-4]", key), "Unexpected asset name")
            src = paper.parent / "visuals" / (key + ".pdf")
            check(digest(src) == row["pdf_sha256"], "Reviewed figure changed")
            shutil.copyfile(src, paper / src.name)
        tex.append(r"\par\noindent\hbox{\includegraphics[width=\linewidth]{opening.pdf}"
                   r"\write16{PWO-OPENING-PAGE:\thepage}}\par")

    def display(item):
        kind, key = item["type"], item["id"]
        tex.append(r"\begin{" + kind + r"}[!htbp]\centering")
        content = (inline(item["caption"], key + " caption") if "pdf_sha256" in item
                   else escape(item["caption"]))
        caption = (r"\caption{" + content + r"}\label{" + key + "}")
        if kind == "table":
            tex.extend([caption, r"\smallskip", r"\sbox{\displaybox}{\displaytype%",
                        tabular(metrics, item) + r"}\fitdisplay"])
        elif "pdf_sha256" in item:
            tex.extend([r"\includegraphics[width=\linewidth]{" + key + ".pdf}", caption])
        else:
            write(paper / "plot.tex", plot(metrics, item["keys"]) + "%\n")
            tex.extend([r"\sbox{\displaybox}{\displaytype\sffamily\input{plot.tex}}\fitdisplay",
                        caption])
        tex.append(r"\end{" + kind + "}")

    def section(block, location, level="section"):
        title = inline(block["heading"], f"{location} heading")
        tex.append("\\" + level + "{" + title + "}")
        for j, para in enumerate(block["paragraphs"], 1):
            tex.append(inline(para, f"{location} paragraph {j}") + r"\par")
        for eq in block.get("equations", []):
            tex.extend([formula(eq["formula"]), inline(eq["explanation"], location) + r"\par"])
        for item in block.get("proofs", []):
            key, kind = slug(item["id"]), item["kind"]
            check(key not in proofs and kind in ("theorem", "lemma"), "Bad proof id or kind")
            proofs.append(key)
            tex.extend([r"\begin{" + kind + r"}\label{proof:" + key + "}",
                        inline(item["statement"], key), formula(item["formula"]),
                        r"\end{" + kind + "}", r"\textit{Proof.} " + inline(item["proof"], key)])
        for i, child in enumerate(block.get("subsections", []), 1):
            section(child, f"{location}.{i}", "subsection")
            if location == "main 3":
                for item in plan:
                    if item["finding"] == i:
                        display(item)

    for i, block in enumerate(draft["sections"], 1):
        section(block, f"main {i}")
    check(used, "The paper does not discuss any evidence")
    check(mentioned == set(display_refs), "Interpret all displays in the main text using their markers")
    tex += [r"\clearpage", r"\typeout{PWO-MAIN-PAGES:\number\numexpr\value{page}-1\relax}",
            r"\bibliographystyle{plain}", r"\bibliography{refs}", r"\appendix"]
    for i, block in enumerate(draft["appendix"], 1):
        section(block, f"appendix {i}")
    extra = [item for item in all_items if not item["finding"]]
    if extra:
        tex.append(r"\clearpage\section{Complete benchmark comparisons}")
        for item in extra:
            display(item)
    check(cited == set(refs), "Every registered reference must be cited")
    tex.append(r"\end{document}")
    bib = []
    for key, row in refs.items():
        authors = " and ".join(escape(a) for a in row["authors"])
        bib.append("@misc{" + key + ",\n  title={{" + escape(row["title"]) + "}},\n"
                   "  author={" + authors + "},\n  year={" + str(row["year"]) + "},\n"
                   "  howpublished={" + escape(row["venue"]) + "},\n"
                   "  note={" + escape(row["id"]) + "}\n}\n")
    write(paper / "main.tex", "\n".join(tex) + "\n")
    write(paper / "refs.bib", "\n".join(bib))
    write(paper / "bindings.json", bindings)
    write(paper / "obligations.json", proofs)
    return proofs


def main_pages(log):
    found = re.findall(r"^PWO-MAIN-PAGES:(\d+)\s*$", log, re.MULTILINE)
    check(len(found) == 1 and int(found[0]) > 0, "Cannot measure main text")
    pages = int(found[0])
    check(pages <= 9, f"Main text occupies {pages} pages. Move secondary material to the appendix.")
    return pages


def compile_pdf(paper):
    env = clean_env()
    env.update({"openin_any": "p", "openout_any": "p", "MIKTEX_ENABLEINSTALLER": "0"})
    latex = ["pdflatex", "-no-shell-escape", "-halt-on-error",
             "-interaction=nonstopmode", "main.tex"]
    for command in (latex, ["bibtex", "main"], latex, latex):
        proc = subprocess.run(command, cwd=paper, capture_output=True, timeout=90,
                              env=env, stdin=subprocess.DEVNULL)
        output = (proc.stdout + proc.stderr).decode(errors="replace")
        check(proc.returncode == 0, f"{command[0]} failed\n{output[-1200:]}")
    log = (paper / "main.log").read_text(errors="replace")
    check(not re.search(r"undefined|multiply defined|Rerun to get|^! |Missing character:",
                        log, re.MULTILINE | re.I), "Unresolved TeX reference, glyph or error")
    if r"\includegraphics[width=\linewidth]{opening.pdf}" in (paper / "main.tex").read_text(encoding="utf-8"):
        check(re.findall(r"^PWO-OPENING-PAGE:(\d+)", log, re.M) == ["1"],
              "Graphical abstract must fit on page one")
    write(paper / "layout.json", {"main_pages": main_pages(log), "main_limit": 9})
    pdf = paper / "main.pdf"
    check(pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-"), "No PDF produced")
    for ext in ["aux", "log", "blg", "bbl"]:
        (paper / f"main.{ext}").unlink(missing_ok=True)
    return [s for s in log.splitlines() if s.startswith("Overfull")]


def verify_inputs(snapshot, config):
    evidence = snapshot / "evidence"
    metrics = extract(evidence / "raw", config["metrics"])
    check(metrics == read(evidence / "metrics.json"), "Result drift since capture")
    tex = (snapshot / "paper/main.tex").read_text(encoding="utf-8")
    plan = display_plan(metrics, config.get("chart"), config.get("tables"), supplement(snapshot))
    tables = re.findall(r"\\begin\{tabular\}.*?\\end\{tabular\}", tex, re.DOTALL)
    expected = [tabular(metrics, d) for d in plan if d["type"] == "table"]
    check(tables == expected, "Table does not match the ledger")
    if (snapshot / "visuals/index.json").exists():
        for row in read(snapshot / "visuals/index.json")["records"]:
            name = row["job"]["id"] + ".pdf"
            check(digest(snapshot / "paper" / name) == row["pdf_sha256"] and tex.count("{"+name+"}") == 1,
                  "Figure does not match the reviewed artifact")
    if config.get("chart"):
        check((snapshot / "paper/plot.tex").read_text(encoding="utf-8").strip()
              == plot(metrics, config["chart"]["keys"]) + "%", "Plot drift")
