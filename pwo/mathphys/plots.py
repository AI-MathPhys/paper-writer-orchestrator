"""Deterministic, declarative Matplotlib vector figures for mathematical physics articles."""
import math
import re
from pathlib import Path
from string import ascii_lowercase

from .. import tone
from ..common import check, nonempty, strings
from ..tiles import LOCK

PALETTE = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9")
STYLES = ("-", "--", "-.", ":")
MARKERS = ("o", "s", "^", "D", "v", "P")
KINDS = ("line", "scatter", "bar", "heatmap", "phase")
WIDTH_IN = 6.46  # 11pt article with 1.02in margins (~465 pt textwidth)

_MATH_SPAN = re.compile(r"\$([^$]+)\$")
_PANEL_TAG = re.compile(r"^\([a-zA-Z]\)\s+")
_MATH_ALIASES = (
    (re.compile(r"\\ge(?![A-Za-z])"), r"\\geq"),
    (re.compile(r"\\le(?![A-Za-z])"), r"\\leq"),
    (re.compile(r"\\ne(?![A-Za-z])"), r"\\neq"),
    (re.compile(r"\\to(?![A-Za-z])"), r"\\rightarrow"),
    (re.compile(r"\\gets(?![A-Za-z])"), r"\\leftarrow"),
    (re.compile(r"\\implies(?![A-Za-z])"), r"\\Rightarrow"),
    (re.compile(r"\\iff(?![A-Za-z])"), r"\\Leftrightarrow"),
    (re.compile(r"\\land(?![A-Za-z])"), r"\\wedge"),
    (re.compile(r"\\lor(?![A-Za-z])"), r"\\vee"),
    (re.compile(r"\\dots(?![A-Za-z])"), r"\\ldots"),
    (re.compile(r"\\setminus(?![A-Za-z])"), r"\\backslash"),
    (re.compile(r"\\coloneqq(?![A-Za-z])"), ":="),
    (re.compile(r"\\lvert(?![A-Za-z])"), "|"),
    (re.compile(r"\\rvert(?![A-Za-z])"), "|"),
    (re.compile(r"\\lVert(?![A-Za-z])"), r"\\Vert"),
    (re.compile(r"\\rVert(?![A-Za-z])"), r"\\Vert"),
    (re.compile(r"\\(?:text|operatorname|textrm|mbox)\{"), r"\\mathrm{"),
    (re.compile(r"\\(?:big|Big|bigg|Bigg)[lrm]?(?![A-Za-z])"), ""),
    (re.compile(r"\\[,;:!]"), " "),
)


def _normalize_mathtext(text):
    """Translate standard LaTeX aliases unsupported by Matplotlib's mathtext parser."""
    if not isinstance(text, str) or "$" not in text:
        return text
    def repl(match):
        expr = match.group(1)
        for pattern, target in _MATH_ALIASES:
            expr = pattern.sub(target, expr)
        return "$" + expr + "$"
    return _MATH_SPAN.sub(repl, text)


def _safe_label(text):
    """Normalize LaTeX math aliases and guard against unparseable mathtext at draw time."""
    out = _normalize_mathtext(text)
    if not isinstance(out, str) or "$" not in out:
        return out
    try:
        from matplotlib.mathtext import MathTextParser
        MathTextParser("agg").parse(out, dpi=72)
        return out
    except Exception:
        return out.replace("$", "")


def _iter_labels(panel):
    for key in ("title", "xlabel", "ylabel", "colorbar_label"):
        if nonempty(panel.get(key)):
            yield key, panel[key]
    for item in panel.get("series", []) if isinstance(panel.get("series"), list) else ():
        if isinstance(item, dict) and nonempty(item.get("label")):
            yield "series.label", item["label"]
    for phase in panel.get("phases", []) if isinstance(panel.get("phases"), list) else ():
        if nonempty(phase):
            yield "phases", phase
    for line_key in ("vlines", "hlines"):
        for line in panel.get(line_key, []) if isinstance(panel.get(line_key), list) else ():
            if isinstance(line, dict) and nonempty(line.get("label")):
                yield f"{line_key}.label", line["label"]
    for note in panel.get("annotations", []) if isinstance(panel.get("annotations"), list) else ():
        if isinstance(note, dict) and nonempty(note.get("text")):
            yield "annotations.text", note["text"]


def _finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def _finite_list(values, low=2, high=2000):
    return isinstance(values, list) and low <= len(values) <= high and all(_finite(v) for v in values)


def validate(scene):
    """Validate a declarative quantitative plot specification without executing arbitrary code."""
    check(isinstance(scene, dict) and scene.get("kind") == "plot", "Expected a plot figure with kind='plot'")
    check(nonempty(scene.get("lead")) and nonempty(scene.get("caption")),
          "Plot figure requires nonempty lead and caption")
    check(not tone.has_em_dash(scene["lead"]) and not tone.has_em_dash(scene["caption"]),
          "Do not use em dashes (— or ---) in figure lead or caption")
    panels = scene.get("panels")
    check(isinstance(panels, list) and 1 <= len(panels) <= 3,
          f"Plot figure requires 1 to 3 panels (got {len(panels) if isinstance(panels, list) else None})")
    for idx, panel in enumerate(panels):
        check(isinstance(panel, dict), f"Invalid panel[{idx}]")
        kind = panel.get("kind")
        check(kind in KINDS, f"Invalid panel[{idx}] kind={kind!r}; allowed {KINDS}")
        check(all(nonempty(panel.get(k)) for k in ("title", "xlabel", "ylabel")),
              f"Panel[{idx}] requires nonempty title, xlabel, and ylabel")
        for field, text in _iter_labels(panel):
            check(not tone.has_em_dash(text), f"Do not use em dashes in panel[{idx}] {field}")
        for axis in ("xscale", "yscale"):
            if axis in panel:
                check(panel[axis] in ("linear", "log"), f"Panel[{idx}] {axis} must be linear or log")
        for lim in ("xlim", "ylim"):
            if lim in panel:
                pair = panel[lim]
                check(isinstance(pair, list) and len(pair) == 2 and all(_finite(v) for v in pair) and pair[0] < pair[1],
                      f"Panel[{idx}] {lim} must be [lo, hi] with lo < hi")
        if kind in ("heatmap", "phase"):
            x, y, grid = panel.get("x"), panel.get("y"), panel.get("grid")
            check(_finite_list(x, 2, 200) and all(a < b for a, b in zip(x, x[1:])),
                  f"Panel[{idx}] requires strictly increasing x coordinates")
            check(_finite_list(y, 2, 200) and all(a < b for a, b in zip(y, y[1:])),
                  f"Panel[{idx}] requires strictly increasing y coordinates")
            check(isinstance(grid, list) and len(grid) == len(y)
                  and all(isinstance(row, list) and len(row) == len(x) and all(_finite(v) for v in row) for row in grid),
                  f"Panel[{idx}] grid shape must match len(y) x len(x) finite numbers")
            if kind == "phase":
                phases = panel.get("phases")
                check(strings(phases) and 2 <= len(phases) <= 6 and len(set(phases)) == len(phases),
                      f"Panel[{idx}] phase plot requires 2 to 6 distinct phase labels")
                check(all(type(v) is int and 0 <= v < len(phases) for row in grid for v in row),
                      f"Panel[{idx}] phase grid entries must be valid zero-based phase indices")
        else:
            series = panel.get("series")
            check(isinstance(series, list) and 1 <= len(series) <= 6,
                  f"Panel[{idx}] requires 1 to 6 series")
            for s_idx, item in enumerate(series):
                check(isinstance(item, dict) and nonempty(item.get("label")),
                      f"Panel[{idx}] series[{s_idx}] requires a nonempty label")
                x, y = item.get("x"), item.get("y")
                check(_finite_list(x, 1 if kind == "bar" else 2, 2000)
                      and _finite_list(y, 1 if kind == "bar" else 2, 2000)
                      and len(x) == len(y),
                      f"Panel[{idx}] series[{s_idx}] requires matching finite x and y arrays")
                if panel.get("xscale") == "log":
                    check(all(v > 0 for v in x), f"Panel[{idx}] series[{s_idx}] x must be positive for log scale")
                if panel.get("yscale") == "log":
                    check(all(v > 0 for v in y), f"Panel[{idx}] series[{s_idx}] y must be positive for log scale")
                if "style" in item:
                    check(item["style"] in STYLES, f"Panel[{idx}] series[{s_idx}] unsupported line style")
                if "yerr" in item:
                    yerr = item["yerr"]
                    check(_finite_list(yerr, len(y), len(y)) and all(v >= 0 for v in yerr),
                          f"Panel[{idx}] series[{s_idx}] yerr must be nonnegative and match len(y)")
                if "band" in item:
                    band = item["band"]
                    check(isinstance(band, list) and len(band) == 2
                          and _finite_list(band[0], len(y), len(y)) and _finite_list(band[1], len(y), len(y))
                          and all(lo <= hi for lo, hi in zip(band[0], band[1])),
                          f"Panel[{idx}] series[{s_idx}] band must be [lo, hi] matching len(y)")
        for line_key in ("vlines", "hlines"):
            for line in panel.get(line_key, []):
                check(isinstance(line, dict) and _finite(line.get("value")),
                      f"Panel[{idx}] {line_key} entries require finite value")
        for note in panel.get("annotations", []):
            check(isinstance(note, dict) and _finite(note.get("x")) and _finite(note.get("y"))
                  and nonempty(note.get("text")) and len(note["text"]) <= 80,
                  f"Panel[{idx}] annotations require finite x, y and short text")
        try:
            from matplotlib.mathtext import MathTextParser
            parser = MathTextParser("agg")
        except Exception:
            parser = None
        if parser is not None:
            for field, text in _iter_labels(panel):
                norm = _normalize_mathtext(text)
                if "$" in norm:
                    try:
                        parser.parse(norm, dpi=72)
                    except Exception as exc:
                        check(False, f"Panel[{idx}] {field} has unsupported Matplotlib mathtext {text!r}: {str(exc).splitlines()[-1]}")
    return scene


def draw(scene, output_path):
    """Render a validated plot specification to a publication-ready vector PDF."""
    validate(scene)
    import matplotlib as mpl
    from matplotlib.backends.backend_pdf import FigureCanvasPdf
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    panels = scene["panels"]
    ncols = len(panels)
    width = WIDTH_IN
    height = 3.1 if ncols == 1 else (2.75 if ncols == 2 else 2.55)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rc = {
        "font.family": "DejaVu Sans",
        "font.size": 8.8,
        "axes.titlesize": 9.2,
        "axes.labelsize": 9.0,
        "xtick.labelsize": 8.2,
        "ytick.labelsize": 8.2,
        "legend.fontsize": 8.0,
        "axes.linewidth": 0.7,
        "lines.linewidth": 1.5,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "mathtext.fontset": "stixsans",
    }
    with LOCK, mpl.rc_context(rc):
        fig = Figure(figsize=(width, height), dpi=300, constrained_layout=True)
        FigureCanvasPdf(fig)
        axes = fig.subplots(1, ncols, squeeze=False)[0]
        for idx, (ax, panel) in enumerate(zip(axes, panels)):
            kind = panel["kind"]
            title_txt = _safe_label(panel["title"])
            prefix = "" if (ncols <= 1 or _PANEL_TAG.match(title_txt)) else f"({ascii_lowercase[idx]}) "
            ax.set_title(prefix + title_txt, loc="left", fontweight="bold" if ncols > 1 else "normal", pad=6)
            ax.set_xlabel(_safe_label(panel["xlabel"]))
            ax.set_ylabel(_safe_label(panel["ylabel"]))
            if panel.get("xscale"):
                ax.set_xscale(panel["xscale"])
            if panel.get("yscale"):
                ax.set_yscale(panel["yscale"])
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            if kind in ("heatmap", "phase"):
                x, y, grid = panel["x"], panel["y"], panel["grid"]
                if kind == "phase":
                    n_phases = len(panel["phases"])
                    cmap = mpl.colors.ListedColormap(PALETTE[:n_phases])
                    im = ax.pcolormesh(x, y, grid, shading="nearest", cmap=cmap, vmin=-0.5, vmax=n_phases - 0.5)
                    cbar = fig.colorbar(im, ax=ax, ticks=range(n_phases), pad=0.03)
                    cbar.ax.set_yticklabels([_safe_label(p) for p in panel["phases"]])
                else:
                    im = ax.pcolormesh(x, y, grid, shading="nearest", cmap="viridis")
                    cbar = fig.colorbar(im, ax=ax, pad=0.03)
                    if nonempty(panel.get("colorbar_label")):
                        cbar.set_label(_safe_label(panel["colorbar_label"]))
            else:
                ax.grid(True, linestyle=":", linewidth=0.5, color="#CBD5E1", alpha=0.85, zorder=0)
                ax.set_axisbelow(True)
                series = panel["series"]
                for s_idx, item in enumerate(series):
                    color = PALETTE[s_idx % len(PALETTE)]
                    style = item.get("style", STYLES[s_idx % len(STYLES)])
                    marker = MARKERS[s_idx % len(MARKERS)]
                    x, y = item["x"], item["y"]
                    lbl = _safe_label(item["label"])
                    if kind == "bar":
                        n = len(series)
                        step = min((abs(b - a) for a, b in zip(x, x[1:]) if b != a), default=1.0)
                        bar_w = 0.78 * step / n
                        offs = [v + (s_idx - (n - 1) / 2) * bar_w for v in x]
                        ax.bar(offs, y, width=bar_w, color=color, label=lbl,
                               yerr=item.get("yerr"), capsize=2.5, edgecolor="white", linewidth=0.4, zorder=3)
                    elif kind == "scatter":
                        ax.scatter(x, y, color=color, marker=marker, s=22, label=lbl, zorder=3)
                        if "yerr" in item:
                            ax.errorbar(x, y, yerr=item["yerr"], fmt="none", ecolor=color, elinewidth=0.9, capsize=2, zorder=2)
                    else:
                        markevery = max(1, len(x) // 10) if len(x) > 12 else 1
                        ax.plot(x, y, color=color, linestyle=style, marker=marker if len(x) <= 40 else None,
                                markersize=3.5, markevery=markevery, label=lbl, zorder=3)
                        if "yerr" in item:
                            ax.errorbar(x, y, yerr=item["yerr"], fmt="none", ecolor=color, elinewidth=0.9, capsize=2, zorder=2)
                        if "band" in item:
                            ax.fill_between(x, item["band"][0], item["band"][1], color=color, alpha=0.16, zorder=2)
                if len(series) > 1 or any(nonempty(l.get("label")) for l in panel.get("vlines", []) + panel.get("hlines", [])):
                    ax.legend(frameon=False, loc="best")
            for vline in panel.get("vlines", []):
                ax.axvline(vline["value"], color="#475569", linestyle=vline.get("style", "--"),
                           linewidth=1.0, label=_safe_label(vline.get("label")) if vline.get("label") else None)
            for hline in panel.get("hlines", []):
                ax.axhline(hline["value"], color="#475569", linestyle=hline.get("style", "--"),
                           linewidth=1.0, label=_safe_label(hline.get("label")) if hline.get("label") else None)
            if kind not in ("heatmap", "phase") and any(nonempty(l.get("label")) for l in panel.get("vlines", []) + panel.get("hlines", [])):
                ax.legend(frameon=False, loc="best")
            for note in panel.get("annotations", []):
                ax.annotate(_safe_label(note["text"]), xy=(note["x"], note["y"]), xytext=(4, 4),
                            textcoords="offset points", fontsize=8.0, color="#1E293B")
            if panel.get("xlim"):
                ax.set_xlim(*panel["xlim"])
            if panel.get("ylim"):
                ax.set_ylim(*panel["ylim"])
            if panel.get("xscale", "linear") == "linear" and kind not in ("heatmap", "phase"):
                ax.xaxis.set_major_locator(MaxNLocator(5))
            if panel.get("yscale", "linear") == "linear" and kind not in ("heatmap", "phase"):
                ax.yaxis.set_major_locator(MaxNLocator(5))
        fig.savefig(output_path, format="pdf", facecolor="white")
        fig.clear()
    return output_path
