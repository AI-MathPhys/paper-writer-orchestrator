"""Single-source mathematical physics article. Only the host supplies TeX commands."""
import math
import re
import subprocess

from .. import displays, lengths, paper, provenance, tone
from ..common import check, clean_env, nonempty, write
from .engine import GUIDES
from .research import RIGOROUS

COMMANDS = paper.MATH | set(("mathfrak mathbf operatorname mathsf mathrm mathit mathscr "
    "asymp sinh cosh tanh coth "
    "equiv sim simeq cong perp circ oplus otimes int iint oint nabla partial "
    "ldots cdots dots mapsto longrightarrow implies iff langle rangle lvert rvert lVert rVert "
    "det dim ker lim sup inf log sin cos tan deg max min limsup liminf Pr lceil rceil lfloor rfloor "
    "bar hat vec tilde widehat widetilde dot ddot overline underline big Big bigl bigr Bigl Bigr "
    "xi zeta kappa chi upsilon iota omicron varepsilon vartheta varphi varrho varpi varsigma "
    "Pi Theta Xi Upsilon Lambda Phi Psi Omega Gamma Delta eta mu nu rho tau beta hbar ell "
    "leqslant geqslant notin emptyset varnothing subseteq supset supseteq cup cap setminus "
    "neg land lor wedge vee bigcup bigcap bigoplus bigotimes pm mp dagger ast star div frac "
    "dfrac tfrac binom times colon qquad cdot textrm textnormal mathnormal "
    "succ prec succeq preceq nleq ngeq oslash bullet star "
    "propto mapsto hookrightarrow Leftrightarrow rightarrow leftarrow longmapsto "
    "downarrow uparrow prime top bot ddagger vert Vert lbrace rbrace lbrack rbrack "
    "parallel limits nolimits dots dotsb dotsc overrightarrow mod pmod bmod "
    "boldsymbol triangleq triangle diamond smallsetminus Re Im ln biggl biggr Biggl Biggr space "
    "Biggm Bigm Cap Cup Downarrow Longleftarrow Longleftrightarrow Longrightarrow Subset Supset "
    "Uparrow Updownarrow Vdash Vvdash acute amalg angle approxeq arccos arcsin arctan arg backsim "
    "backsimeq barwedge because biggm bigm bigtriangledown bigtriangleup blacklozenge blacksquare "
    "bm bowtie boxdot boxminus boxplus boxtimes breve bumpeq cfrac check checkmark circeq circledast "
    "circledcirc circleddash coloneqq complement cot csc curlyeqprec curlyeqsucc curlyvee curlywedge "
    "curvearrowleft curvearrowright dashv dbinom ddots diagdown diagup doteq doublebarwedge eqqcolon "
    "eqslantgtr eqslantless flat gcd gg ggg grave gtrdot gtrsim hom hookleftarrow hslash idotsint "
    "iiiint iiint injlim intercal leftharpoondown leftharpoonup leftrightarrow leftrightsquigarrow "
    "leftthreetimes lessdot lesssim lg ll llcorner lll longleftarrow longleftrightarrow looparrowleft "
    "looparrowright lozenge lrcorner ltimes mathring measuredangle mho middle models nLeftarrow "
    "nLeftrightarrow nRightarrow nVDash nVdash natural ncong nearrow nexists ngtr nleftarrow "
    "nleftrightarrow nless nmid nparallel nprec npreceq nrightarrow nsim nsubseteq nsucc nsucceq "
    "nsupseteq ntriangleleft ntrianglelefteq ntriangleright ntrianglerighteq nvDash nvdash nwarrow "
    "odot ominus overbrace overleftarrow overset pitchfork preccurlyeq projlim rightharpoondown "
    "rightharpoonup rightleftharpoons rightsquigarrow rightthreetimes rtimes searrow sec sharp "
    "shortmid sphericalangle sqcap sqcup sqsubset sqsubseteq sqsupset sqsupseteq square stackrel "
    "subsetneq subsetneqq substack succcurlyeq supsetneq supsetneqq swarrow tbinom therefore "
    "triangledown triangleleft trianglelefteq triangleright trianglerighteq twoheadleftarrow "
    "twoheadrightarrow ulcorner underbrace underset updownarrow uplus urcorner vDash varinjlim "
    "varkappa varliminf varlimsup varprojlim varsubsetneq varsupsetneq vartriangle vartriangleleft "
    "vartriangleright vdash vdots veebar wr xleftarrow xrightarrow "
    "bigsqcup biguplus bigodot bigwedge bigvee coprod").split())
TOKENS = re.compile(r"\$\$([^$\n]+)\$\$|\$([^$\n]+)\$|\[@([a-z][a-z0-9_-]*)\]|\[\[([a-z][a-z0-9_]*)\]\]")
RESULT = re.compile(r"\{\{([a-z][a-z0-9_]*)\}\}")
HEADING = re.compile(r"\{\{(subsection|paragraph):([^{}\\$\[\]\r\n]{1,140})\}\}")


def math_text(s):
    # Discard only a leading alignment placeholder on a continued expression.
    # Never pass hidden material or general-purpose spacing commands to TeX.
    spacing = re.match(r"^\\phantom\{([A-Za-z0-9() +^_=.'\\-]{1,64})\}\{\}(?=[+-])",s)
    if spacing:
        math_text(spacing[1])
        s = r"\quad{}"+s[spacing.end():]
    unknown = sorted(set(re.findall(r"\\([a-zA-Z]+)", s)) - COMMANDS)
    check(not unknown, "Unsupported math command(s): " + ", ".join(unknown)[:160])
    check(re.fullmatch(r"[a-zA-Z0-9.,:+*/;! =<>()[\]{}|\\^_'?-]+", s) and "^^" not in s
          and not re.search(r"\\(?![A-Za-z{},!;:| ])", s), "Unsupported math character")
    depth = 0
    for ch in re.sub(r"\\[{}]", "", s):
        depth += int(ch == "{") - int(ch == "}")
        check(depth >= 0, "Unbalanced math")
    check(depth == 0, "Unbalanced math")
    return s


def escape(s):
    check(not re.search(r"[\x00-\x08\x0b-\x1f\x7f]", s), "Control character in prose")
    return paper.escape(s) if s.strip() else s


def text(s, claims, refs, order, *, journal=False):
    check(nonempty(s), "Empty paragraph")
    parts, last = [], 0
    for token in TOKENS.finditer(s):
        plain = s[last:token.start()]
        check(not any(t in plain for t in ("$", "[@", "[[", "{{")), "Broken manuscript marker")
        parts.append(escape(plain))
        display, inline, cite, ref = token.groups()
        if display or inline:
            expr = math_text(display or inline)
            if display and journal:
                parts.append(r"\begin{equation}" + expr + r"\end{equation}")
            else:
                parts.append(r"\[" + expr + r"\]" if display else "$" + expr + "$")
        elif cite:
            check(cite in refs, "Unknown citation " + cite)
            if cite not in order:
                order.append(cite)
            parts.append(r"\cite{" + cite + "}")
        else:
            check(ref in claims, "Unknown result reference: " + ref)
            parts.append(r"\Cref{cl:" + ref + "}" if journal else
                         claims[ref]["kind"].capitalize() + r"~\ref{cl:" + ref + "}")
        last = token.end()
    check(not any(t in s[last:] for t in ("$", "[@", "[[", "{{")), "Broken manuscript marker")
    return "".join(parts) + escape(s[last:])


def is_plot(scene):
    return isinstance(scene, dict) and scene.get("kind") == "plot"


def plot_figure(scene, index, prose, item=None):
    from . import plots
    plots.validate(scene)
    return "\n".join([
        displays.begin(f"figure-{index}", item or {}, "htbp"),
        r"\includegraphics[width=0.96\linewidth]{figure-" + str(index) + ".pdf}",
        r"\caption{" + prose(scene["caption"]) + r"}\label{mpfig" + str(index) + "}",
        r"\end{figure}",
    ])


def _label_length(label):
    """Estimate visible rendered length of a short diagram label containing LaTeX math."""
    visible = re.sub(r"\\[a-zA-Z]+", "X", label)
    visible = re.sub(r"[{}$^_]", "", visible)
    return len(" ".join(visible.split()))


def diagram(scene, index, prose, item=None):
    nodes = scene["nodes"]
    paths = scene.get("paths", [])
    check(2 <= len(nodes) <= 8 and (scene["edges"] or paths) and len(paths) <= 160,
          f"Expected a small illustration: need 2<=nodes<=8 (got {len(nodes)}), paths<=160 (got {len(paths)}), and nonempty edges or paths")
    out = [displays.begin(f"figure-{index}", item or {}, "htbp"),
           r"\begin{tikzpicture}[x=0.87cm,y=0.72cm,>=stealth]"]
    for p_idx, path in enumerate(paths):
        kind = path["kind"]
        points = path["points"]
        check(kind in ("line", "region", "dashed", "curve") and 2 <= len(points) <= 100
              and (kind != "curve" or len(points) == 4) and (kind != "region" or len(points) >= 3),
              f"Invalid geometric path[{p_idx}]: kind={kind!r} (allowed line/region/dashed/curve), len(points)={len(points)} (curve needs 4, region needs >=3)")
        for x, y in points:
            check(all(type(v) in (float, int) and math.isfinite(v) for v in (x,y))
                  and 0 <= x <= 10 and 0 <= y <= 5,
                  f"Invalid path[{p_idx}] coordinate ({x}, {y}): need 0<=x<=10 and 0<=y<=5")
        pts = [f"({x},{y})" for x,y in points]
        drawing = ("{} .. controls {} and {} .. {}".format(*pts) if kind == "curve" else " -- ".join(pts))
        style = dict(region="fill=blue!9", dashed="dashed", curve="thick", line="thick")[kind]
        out.append(r"\draw[blue!45!black," + style + "] " + drawing + (" -- cycle" if kind == "region" else "") + ";")
    check(not tone.has_em_dash(scene.get("caption", "")) and not tone.has_em_dash(scene.get("lead", "")),
          "Do not use em dashes (— or ---) in figure lead or caption")
    for i, node in enumerate(nodes):
        x, y = node["x"], node["y"]
        label = node["label"]
        check(not tone.has_em_dash(label), f"Do not use em dashes in diagram node[{i}] label")
        visible_len = _label_length(label) if isinstance(label, str) else 999
        check(all(type(z) in (float, int) and math.isfinite(z) for z in (x,y))
              and 0 <= x <= 10 and 0 <= y <= 5 and isinstance(label, str)
              and visible_len <= 48 and len(label) <= 192,
              f"Invalid node[{i}]: x={x} (need [0,10]), y={y} (need [0,5]), visible_len={visible_len} (need <=48), raw_len={len(label) if isinstance(label, str) else None} (need <=192)")
        for j, p in enumerate(nodes[:i]):
            d = math.hypot(x-p["x"], y-p["y"])
            check(d > .25, f"Node collision between node[{j}] ({p['x']},{p['y']}) and node[{i}] ({x},{y}): dist={d:.2f}<=0.25")
        style = ("draw=blue!45!black,rounded corners=2pt,fill=blue!4,inner sep=4pt" if node.get("style","box") == "box"
                 else "inner sep=1pt")
        out.append(r"\node[" + style + r",font=\small] "
                   + f"(v{i}) at ({x},{y}) " + "{" + prose(label) + "};")
    for a,b,kind in scene["edges"]:
        check(type(a) is int and type(b) is int and 0 <= a < len(nodes) and 0 <= b < len(nodes)
              and a != b and kind in ("arrow", "line", "dashed"),
              f"Invalid diagram edge ({a}, {b}, {kind!r}) for {len(nodes)} nodes")
        style = dict(arrow="->", line="-", dashed="dashed,->")[kind]
        out.append(r"\draw[thick,blue!50!black," + style + f"] (v{a}) -- (v{b});")
    out.extend([r"\end{tikzpicture}", r"\caption{" + prose(scene["caption"]) + "}"
                + r"\label{mpfig" + str(index) + "}", r"\end{figure}"])
    return "\n".join(out)


def byline(data):
    check(isinstance(data, dict), "Expected byline fields")
    name, email = data.get("author", ""), data.get("correspondence", "")
    check(isinstance(name, str) and isinstance(email, str) and "\n" not in name, "Invalid byline")
    author = escape(name.strip())
    if not email:
        return author, author
    check(author, "Supply an author with the correspondence address")
    return (author + r"$^{\dagger}$\\" + "\n" + r"{\small $^{\dagger}$Correspondence: "
            + paper.email_url(email) + "}", author)


def article(article, claims, refs):
    order = []
    def prose(s):
        return text(s, claims, refs, order, journal=True)
    publication = article.get("publication", {})
    auto = provenance.enabled(publication)
    record = article.get("provenance")
    if auto:
        check(not article.get("byline", {}).get("author"), "Resolve human authorship before using AI-only mode")
        author, pdfauthor = provenance.byline(record, publication), provenance.pdf_author(record, publication)
    else:
        author, pdfauthor = byline(article.get("byline", {}))
    title = prose(article["title"])
    has_tikz = any(not is_plot(fig["scene"]) for fig in article["figures"])
    has_plot = any(is_plot(fig["scene"]) for fig in article["figures"])
    graphics_pkgs = []
    if has_tikz:
        graphics_pkgs.append(r"\usepackage{tikz}")
    if has_plot:
        graphics_pkgs.append(r"\usepackage{graphicx}")
    fields = dict(GRAPHICS="\n".join(graphics_pkgs),
                  TITLE=title, PDFTITLE=escape(article["title"].replace("$", "")),
                  AUTHOR=author, PDFAUTHOR=pdfauthor, ABSTRACT=prose(article["abstract"]), KEYWORDS="")
    if article.get("keywords"):
        fields["KEYWORDS"] = ("\n" + r"\medskip" + "\n" + r"\noindent\textbf{Keywords.} "
                              + "; ".join(escape(k) for k in article["keywords"]).rstrip(".") + ".")
    out = []
    seen = set()
    appendix = None
    for index, unit in enumerate(article["units"], 1):
        if unit["kind"] == "appendix" and appendix is None:
            out.append(lengths.marker("body-end"))
            appendix = len(out)
            out.extend([r"\clearpage", r"\appendix", r"\crefalias{section}{appendix}",
                        r"\crefname{appendix}{Appendix}{Appendices}", r"\Crefname{appendix}{Appendix}{Appendices}"])
        if unit.get("guide"):
            out.extend([r"\section*{Guide to the appendices}",
                        r"\addcontentsline{toc}{section}{Guide to the appendices}"])
        else:
            out.append(r"\section{" + prose(unit["heading"]) + "}")
        out.append(lengths.marker(f"section-{index}"))
        for p in unit["paragraphs"]:
            heading = HEADING.fullmatch(p)
            if heading:
                out.append("\\" + heading[1] + "{" + escape(heading[2].strip()) + "}")
                continue
            match = RESULT.fullmatch(p)
            if not match:
                out.append(prose(p))
                continue
            key = match[1]
            check(key in claims and key not in seen and set(claims[key]["depends"]) <= seen,
                  "Unknown, duplicated or premature result")
            seen.add(key)
            c = claims[key]
            kind = c["kind"]
            out.append(r"\Needspace{4\baselineskip}" + "\n" + r"\begin{" + kind + r"}\label{cl:" + key + "}\n" +
                       prose(c["statement"]) + "\n" + r"\end{" + kind + "}")
            if c["kind"] in RIGOROUS:
                out.append(r"\begin{proof}" + prose(c["proof"]) + r"\end{proof}")
            for i, fig in enumerate(article["figures"], 1):
                if fig["job"]["claim"] == key:
                    out.append(prose(fig["scene"]["lead"]).rstrip(".") + r" (Figure~\ref{mpfig" + str(i) + "}).")
                    if is_plot(fig["scene"]):
                        out.append(plot_figure(fig["scene"], i, prose, fig))
                    else:
                        out.append(diagram(fig["scene"], i, prose, fig))
        if article.get("tables"):
            tables = displays.tables_after(article,article["section_ids"][index-1],escape)
            if tables:
                out.append(tables)
    check(seen == claims.keys(), "Omitted mathematical claim")
    if appendix is None:
        out.append(lengths.marker("body-end"))
    else:
        out.append(lengths.marker("supp-end"))
    # Delay insertion until the appendix has contributed all its citation keys.
    closing = [paper.ai_use_statement(publication, record)]
    if auto:
        fields["GRAPHICS"] += "\n" + r"\hypersetup{pdfcreator={Paper Writer Orchestrator}}"
        closing.insert(0,r"\clearpage")
    if order:
        closing.extend([r"\clearpage", paper.bibliography(order, {k: refs[k] for k in order})])
    position = appendix if appendix is not None else len(out)
    out[position:position] = closing
    fields["BODY"] = "\n\n".join(out)
    template = (GUIDES / "article.tex").read_text(encoding="utf8")
    return re.sub(r"%PWO_([A-Z]+)%", lambda m: fields[m[1]], template), order


def compile_paper(folder, article_data, claims, refs):
    from . import plots
    folder.mkdir(parents=True, exist_ok=True)
    for i, fig in enumerate(article_data["figures"], 1):
        if is_plot(fig["scene"]):
            plots.draw(fig["scene"], folder / f"figure-{i}.pdf")
    tex, cited = article(article_data, claims, refs)
    write(folder / "main.tex", tex)
    write(folder / "citations.json", cited)
    for run in range(4):
        proc = subprocess.run(["pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "main.tex"],
                              cwd=folder, env=clean_env(), stdin=subprocess.DEVNULL, timeout=120,
                              capture_output=True, encoding="utf8", errors="replace")
        check(proc.returncode == 0, "TeX compilation failed " + proc.stdout[-1600:])
        log = (folder/"main.log").read_text(encoding="utf8", errors="replace")
        if run and "Rerun to get cross-references right" not in log and "Rerun to get outlines right" not in log:
            break
    else:
        check(False, "TeX references did not stabilize")
    check("undefined references" not in log and "undefined citations" not in log, "Unresolved TeX references")
    aux = (folder/"main.aux").read_text(encoding="utf8")
    images = []
    for i in range(1, len(article_data["figures"])+1):
        match = re.search(r"\\newlabel\{mpfig" + str(i) + r"\}\{\{[^}]*\}\{(\d+)\}", aux)
        check(match, "Figure page missing")
        page = match[1]
        stem = f"figure-{i}"
        subprocess.run(["pdftoppm", "-png", "-scale-to", "1500", "-f", page, "-l", page,
                        "-singlefile", "main.pdf", stem], cwd=folder, check=True,
                       capture_output=True, timeout=90, env=clean_env())
        images.append(folder / (stem + ".png"))
    write(folder / "layout.json", dict(overfull=[s for s in log.splitlines() if "Overfull" in s],
                                      markers=lengths.pages(log), displays=displays.pages(log),
                                      oversized=displays.oversized(log)))
    write(folder / "section-budget.json", lengths.math_report(article_data, claims, lengths.pages(log)))
    return images
