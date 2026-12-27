"""Small trusted renderer. Agent strings are data, never arbitrary TeX programs."""
from decimal import Decimal
import re
import subprocess

from .common import check, clean_env, nonempty, read, slug, write
from .evidence import extract

ESCAPE = {c: "\\" + c for c in "#$%&_{}"}
ESCAPE.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})
MARK = re.compile(r"\{\{([a-z][a-z0-9_-]*)\}\}|\[@([a-z][a-z0-9_-]*)\]")
MATH = set(("alpha beta gamma delta epsilon varepsilon eta theta lambda mu nu pi rho sigma tau "
            "phi psi omega Delta Sigma Phi Psi Omega sqrt frac sum prod min max inf sup log exp "
            "le leq ge geq ne neq pm cdot times to in subset subseteq forall exists mathbb "
            "mathrm mathcal text left right mid approx infty").split())


def escape(text):
    check(nonempty(text) and "\x00" not in text, "Missing or invalid text")
    return "".join(ESCAPE.get(char, char) for char in text)


def formula(eq):
    check(re.fullmatch(r"[A-Za-z0-9 +/*=<>.,:()|^_{}\[\]\\-]+", eq)
          and all(x in MATH for x in re.findall(r"\\([A-Za-z]+)", eq))
          and not re.search(r"\\(?![A-Za-z])|\^\^", eq), "Unsupported formula")
    depth = 0
    for c in eq:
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


def render(paper, draft, metrics, refs, chart=None):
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
            key, ref = match.groups()
            if key:
                check(key in metrics, f"Unbound metric {key}")
                used.add(key)
                pieces.append(metrics[key]["display"])
            else:
                check(ref in refs, f"Unknown citation {ref}")
                cited.add(ref)
                pieces.append(r"\cite{" + ref + "}")
            bindings.append({"location": location, "metric": key, "citation": ref})
            start = match.end()
        if text[start:]:
            pieces.append(literal(text[start:]))
        return "".join(pieces)

    def literal(s):
        check("{{" not in s and "[@" not in s and "}}" not in s, "Malformed source marker")
        check(not re.search(r"\d", s), "Bind numeric prose to a metric, including integers")
        return escape(s) if s.strip() else " "

    tex = [r"\documentclass[11pt]{article}", r"\usepackage{amsmath,amssymb}",
           r"\setlength{\textwidth}{6.2in}\setlength{\oddsidemargin}{0.15in}",
           r"\setlength{\textheight}{9in}\setlength{\topmargin}{-0.55in}",
           r"\setlength{\parskip}{3pt}\setlength{\parindent}{0pt}",
           r"\newtheorem{theorem}{Theorem}", r"\newtheorem{lemma}{Lemma}",
           r"\setlength{\emergencystretch}{2em}", r"\begin{document}",
           r"\title{\vspace{-2em}\sffamily\bfseries " + inline(draft["title"], "title") + "}",
           r"\author{Research draft}\date{}\maketitle",
           r"\begin{abstract}" + inline(draft["abstract"], "abstract") + r"\end{abstract}"]
    check(isinstance(draft["sections"], list) and draft["sections"], "No sections")
    anchor = None
    for i, section in enumerate(draft["sections"]):
        title = inline(section["heading"], f"heading {i}")
        tex.append(r"\section{" + title + "}")
        check(isinstance(section["paragraphs"], list) and section["paragraphs"], "Empty section")
        for j, para in enumerate(section["paragraphs"]):
            tex.append(inline(para, f"section {i} paragraph {j}") + r"\par")
        if section["heading"].casefold().strip() in {"results", "findings"}:
            anchor = len(tex)
        for item in section.get("proofs", []):
            key, kind = slug(item["id"]), item["kind"]
            check(key not in proofs and kind in ("theorem", "lemma"), "Bad proof id or kind")
            proofs.append(key)
            tex += [r"\begin{" + kind + r"}\label{" + key + "}",
                    inline(item["statement"], key), formula(item["formula"]),
                    r"\end{" + kind + "}", r"\textit{Proof.} " + inline(item["proof"], key)]
    check(used, "The paper does not discuss any evidence")
    check(cited == set(refs), "Every registered reference must be cited")
    rows = [escape(v["label"]) + " & " + v["display"] + r"\\" for v in metrics.values()]
    displays = [r"Table~\ref{tab:metrics} lists the recorded measurements.",
                r"\begin{table}[htbp]\centering\small", r"\begin{tabular}{lr}\hline",
                r"Quantity & Estimate\\\hline", *rows, r"\hline\end{tabular}",
                r"\caption{Recorded measurements.}\label{tab:metrics}\end{table}"]
    if chart:
        write(paper / "plot.tex", plot(metrics, chart["keys"]) + "\n")
        displays.insert(1, r"Figure~\ref{fig:comparison} compares the selected estimates.")
        displays += [r"\begin{figure}[htbp]\centering\small\input{plot.tex}",
                     r"\caption{" + escape(chart["caption"]) + r"}\label{fig:comparison}\end{figure}"]
    anchor = anchor or len(tex)
    tex[anchor:anchor] = displays
    tex += [r"\bibliographystyle{plain}", r"\bibliography{refs}", r"\end{document}"]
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
    pdf = paper / "main.pdf"
    check(pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-"), "No PDF produced")
    for ext in ["aux", "log", "blg", "bbl"]:
        (paper / f"main.{ext}").unlink(missing_ok=True)
    return [s for s in log.splitlines() if s.startswith("Overfull")]


def verify_inputs(snapshot, config):
    evidence = snapshot / "evidence"
    metrics = extract(evidence / "raw", config["metrics"])
    check(metrics == read(evidence / "metrics.json"), "Result drift since capture")
    table = (snapshot / "paper/main.tex").read_text(encoding="utf-8").split(
        r"Quantity & Estimate\\\hline" + "\n")[-1].split(r"\hline\end{tabular}")[0]
    expected = [escape(v["label"]) + " & " + v["display"] + r"\\" for v in metrics.values()]
    check(table.splitlines() == expected, "Table does not match the ledger")
    if config.get("chart"):
        check((snapshot / "paper/plot.tex").read_text(encoding="utf-8").strip()
              == plot(metrics, config["chart"]["keys"]), "Plot drift")
