"""Draw each reviewed figure at the NeurIPS text width."""
import math
import re
from threading import Lock

from . import embedded, tone
from .common import check, nonempty, strings

WIDTH, GAP = 396, 6
INK, MUTED, EDGE, BAND = "#243650", "#475E75", "#A9BFD2", "#EAF0F6"
VIOLET, TEAL = "#6746A4", "#126F73"
LOCK = Lock()  # Matplotlib font caches and rcParams are process-wide.
MARKERS = {"circle": "o", "diamond": "D", "square": "s", "triangle": "^", "down": "v"}


def validate(scene, job, metrics):
    panels = scene["panels"]
    opening = job["id"] == "opening"
    count = 3 if opening else len(job["panels"])
    check(scene["id"] == job["id"] and isinstance(panels, list) and len(panels) == count,
          "Incorrect figure or number of panels")
    used = set()
    for p in panels:
        check(nonempty(p["title"]), "Missing panel title")
        check(not tone.has_em_dash(p["title"]), "Do not use em dashes in figure panel titles")
        if opening:
            for side in ("left", "right"):
                check(strings(p[side]) and 1 <= len(p[side]) <= 2, "Use one or two nodes per side")
                check(not any(tone.has_em_dash(s) for s in p[side]), "Do not use em dashes in figure labels")
            links = p["links"]
            check(isinstance(links, list) and all(isinstance(e, list) and len(e) == 2 and
                  all(type(i) is int for i in e) for e in links) and
                  len(set(map(tuple, links))) == len(links) and
                  all({e[j] for e in links} == set(range(len(p[s]))) for j, s in enumerate(("left", "right"))),
                  "Link each node once or more using valid zero-based indices")
            check(nonempty(p["note"]) and not any(c.isdigit() for c in
                  "".join([p["title"], p["note"], *p["left"], *p["right"]])),
                  "Keep the graphical abstract conceptual and free of numbers")
            check(not tone.has_em_dash(p["note"]), "Do not use em dashes in graphical abstract notes")
            continue
        kind, rows = p["kind"], p["rows"]
        check(kind in ("interval", "bar", "dot") and nonempty(p["unit"]) and
              isinstance(rows, list) and 1 <= len(rows) <= 5, "Invalid chart")
        check(not tone.has_em_dash(p["unit"]), "Do not use em dashes in axis units")
        check(len({row["label"] for row in rows}) == len(rows), "Duplicate series label")
        for row in rows:
            fields = ["low", "value", "high"] if kind == "interval" else ["value"]
            check(nonempty(row["label"]) and set(row) - {"marker", "total"} == {"label", *fields}
                  and ("marker" not in row or (row["marker"] in MARKERS and kind != "bar")),
                  "Invalid series. Use label, value, optional marker, total and interval bounds only")
            check(not tone.has_em_dash(row["label"]), "Do not use em dashes in series labels")
            keys = [row[k] for k in fields]
            check(set(keys) <= set(job["keys"]) <= set(metrics), "Unbound data in figure")
            used.update(keys)
            numbers = [float(metrics[k]["display"]) for k in keys]
            check(all(map(math.isfinite, numbers)) and numbers == sorted(numbers)
                  and (kind != "bar" or numbers[0] >= 0), "Invalid interval or negative bar")
            if "total" in row:
                check(kind == "bar" and row["total"] in job["keys"], "Bind denominators to bar rows")
                total = float(metrics[row["total"]]["display"])
                check(total.is_integer() and total > 0 and numbers[0].is_integer()
                      and numbers[0] <= total, "Invalid count or denominator")
                used.add(row["total"])
    used.update(re.findall(r"\{\{([^}]+)\}\}", job["caption"] + job.get("callout", "")))
    check(not tone.has_em_dash(job["caption"]) and not tone.has_em_dash(job.get("callout", "")),
          "Do not use em dashes in figure captions or callouts")
    check(used == set(job["keys"]), "Use all assigned measurement keys")


def axis_ticks(vals):
    """Make equality visible for signed contrasts, even with a very short tail."""
    lo, hi = min(0, min(vals)), max(0, max(vals))
    if lo < 0 < hi:
        extent = max(-lo, hi)
        step = 10 ** (math.floor(math.log10(extent)) - 1)
        bound = lambda x: math.ceil(max(x, extent / 3) / step) * step
        return [-bound(-lo), 0, bound(hi)]
    if hi == lo:
        hi = 1
    if lo == 0 and hi >= 1000:
        step = 10 ** math.floor(math.log10(hi))
        hi = math.ceil(hi / step) * step
    return [lo, (hi+lo)/2, hi]


def draw(scene, job, metrics, directory):
    validate(scene, job, metrics)
    with LOCK:
        _render(scene, job, metrics, directory)


def _render(scene, job, metrics, directory):
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch
    from matplotlib.font_manager import FontProperties

    opening = job["id"] == "opening"
    panels = scene["panels"]
    cols = 3 if opening else min(len(panels), 2)
    rows = math.ceil(len(panels) / cols)
    tile = (WIDTH - GAP * (cols - 1)) / cols
    compact = opening and scene.get("height") == "compact"
    height = (109 if compact else 126) if opening else 144
    total = rows * (height + GAP) - GAP
    fig = Figure(figsize=(WIDTH / 72, total / 72), dpi=144)
    renderer = FigureCanvasAgg(fig).get_renderer()
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, WIDTH), ylim=(total, 0))
    ax.axis("off")

    def measure(s, size=9, bold=False):
        font = FontProperties(family="DejaVu Sans", size=size, weight="bold" if bold else "normal")
        return renderer.get_text_width_height_descent(s, font, False)[0] / 2

    def label(x, y, s, width, size=9, color=INK, bold=False, align="center"):
        check("\n" not in s and measure(s, size, bold) <= width,
              f"Shorten '{s}' to fit {width:.0f} pt without shrinking type")
        ax.text(x, y, s, fontsize=size, color=color, family="DejaVu Sans", weight="bold" if bold
                else "normal", va="center", ha=align, parse_math=False, usetex=False)

    def box(x, y, w, h, fill, stroke=EDGE, radius=3):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                   linewidth=.65, edgecolor=stroke, facecolor=fill))

    def diagram(p, x, y, w):
        if compact:
            y -= 4
        for i, j in p["links"]:
            start = (x+56, y+53+(i-.5)*28*(len(p["left"])-1))
            end = (x+w-56, y+53+(j-.5)*28*(len(p["right"])-1))
            ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=9,
                                         color=MUTED, shrinkA=0, shrinkB=0, linewidth=1))
        for side, cx, color, bg in (("left", x+31, VIOLET, "#F3EFFA"),
                                    ("right", x+w-31, TEAL, "#EAF6F4")):
            for i, name in enumerate(p[side]):
                cy = y+53+(i-.5)*28*(len(p[side])-1)
                box(cx-24, cy-10, 48, 20, bg, color, 4)
                label(cx, cy, name, 45, color=color)
        lines = [""]
        for word in p["note"].split():
            if measure((lines[-1]+" "+word).strip()) > w-12:
                lines.append("")
            lines[-1] = (lines[-1]+" "+word).strip()
        check(len(lines) <= 2, "Shorten diagram note to two lines")
        ax.plot([x+9, x+w-9], [y+(81 if compact else 85)]*2, color=BAND, lw=1)
        for i, line in enumerate(lines):
            label(x+w/2, y+(96 if compact else 104)+(i-(len(lines)-1)/2)*12, line, w-12)

    def values(row):
        return [float(metrics[row[field]]["display"]) for field in ("low", "value", "high") if field in row]

    def chart(p, x, y, w):
        def value_label(row):
            suffix = "/" + metrics[row["total"]]["display"] if "total" in row else ""
            return metrics[row["value"]]["display"] + suffix

        series = p["rows"]
        peers = [s for other in panels if other["unit"] == p["unit"] for s in other["rows"]]
        vals = [n for row in peers for n in values(row)]
        ticks = axis_ticks(vals)
        lo, _, hi = ticks
        left = x + max(measure(r["label"]) for r in series) + 15
        right = x + w - 17 - max(measure(value_label(r)) for r in series)
        check(right-left > 64, "Shorten row labels or reduce numeric precision in the source")
        def scale(v):
            return left + (v-lo)/(hi-lo)*(right-left)
        labels = [str(int(v)) if 1000 <= abs(v) < 100000 and v == int(v) else format(v, ".3g")
                  for v in ticks]
        check(all((measure(labels[j])+measure(labels[j+1]))/2 + 3 <
                  scale(ticks[j+1])-scale(ticks[j]) for j in (0, 1)), "Shorten labels or rescale units")
        for t, name in zip(ticks, labels):
            color = MUTED if lo < 0 < hi and t == 0 else EDGE if t == 0 else BAND
            ax.plot([scale(t)]*2, [y+29, y+100], color=color, lw=.8)
            label(scale(t), y+110, name, (right-left)/2, color=MUTED)
        label(x+w/2, y+130, p["unit"], w-12, bold=True)
        for i, row in enumerate(series):
            cy = y+29+(i+.5)*71/len(series)
            mark, color = [("o", VIOLET), ("s", TEAL), ("D", MUTED), ("^", MUTED),
                           ("v", MUTED)][i]
            s = metrics[row["value"]]["display"]
            cx = scale(float(s))
            label(left-9, cy, row["label"], left-x-7, align="right")
            label(x+w-7, cy, value_label(row), x+w-right-9, align="right", color=color)
            if p["kind"] == "bar":
                ax.add_patch(Rectangle((scale(0), cy-4), cx-scale(0), 8, color=color, lw=0, zorder=3))
            else:
                size = 6
                if p["kind"] == "interval":
                    a, _, b = map(scale, values(row))
                    size = min(5, max(2.7, (b-a)*.36))
                    ax.plot([a, b], [cy]*2, color=color, lw=1.3, marker="|", markersize=6)
                ax.plot(cx, cy, marker=MARKERS.get(row.get("marker"), mark), ms=size,
                        mec="white", mew=min(.7, size/8), color=color, zorder=4)

    for index, p in enumerate(panels):
        x, y = (index % cols)*(tile+GAP), (index//cols)*(height+GAP)
        w = WIDTH if len(panels) == 3 and index == 2 and not opening else tile
        box(x+.5, y+.5, w-1, height-1, "white")
        ax.add_patch(Rectangle((x+1, y+1), w-2, 20, lw=0, color=BAND))
        label(x+15, y+11, f"({chr(97+index)})", 20, 9.5, VIOLET, True)
        label(x+27, y+11, p["title"], w-31, 9.5, INK, True, "left")
        (diagram if opening else chart)(p, x, y, w)
    directory.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({"text.usetex": False}):
        embedded.save(fig, directory / (job["id"] + ".pdf"))
    fig.clear()
