"""Journal-scale vector plates from local observations. Agents supply design, never coordinates."""
import csv
import math
from string import ascii_lowercase
from .. import tone
from ..common import Stop, check, nonempty, slug, strings, write, digest
from ..tiles import LOCK
from ..mathphys.writing import reviewed
from . import panels, style

PALETTE = ("#0072B2", "#C14900", "#007C65", "#8C4E94", "#705B19")
STYLES = ("-", "--", "-.", ":", (0, (5, 2, 1, 2)))
MARKERS = ("o", "s", "^", "D", "v")
WIDTH_MM = 183


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def encodings(data):
    """Keep each named series recognisable when different panels change its position."""
    groups = {}
    for key,d in data.items():
        if "nodes" in d:
            groups[key] = list(dict.fromkeys(p.get("group","Other") for p in d["nodes"]))
        else:
            groups[key] = list(d.get("series") or d.get("samples") or d.get("phases") or ())
    neighbours = {}
    for row in groups.values():
        for k in row:
            neighbours.setdefault(k,set()).update(row)
    slots = {}
    for k in sorted(neighbours,key=lambda v:-len(neighbours[v])):
        occupied = {slots[n] for n in neighbours[k] if n in slots}
        # Reuse a palette only where the same groups never appear together.
        slots[k] = next((i for i in range(len(PALETTE)) if i not in occupied),None)
        check(slots[k] is not None, "Too many intersecting comparison groups for the Nature palette")
    return {k:[slots[n] for n in row] for k,row in groups.items()}


def validate(data):
    check(isinstance(data, dict), "Expected keyed source data")
    for key, d in data.items():
        slug(key)
        check(isinstance(d,dict) and all(nonempty(d.get(f)) for f in ("source", "description")),
              "Name the source and scientific purpose of " + key)
        if "evidence_kind" in d:
            check(nonempty(d["evidence_kind"]) and d["evidence_kind"] in style.EVIDENCE and d.get("kind")!="schematic",
                  "Use a supported evidence kind on evidence panels only")
        check("kind" not in d or nonempty(d["kind"]), "Use a named panel kind")
        if d.get("kind") in panels.EXTRA:
            panels.validate(d)
            continue
        check(d.get("kind") in (None,"phase","heatmap","line","scatter","bar")
              and all(nonempty(d.get(f)) for f in ("xlabel", "ylabel")),
              "Name source, question and axis units for " + key)
        x = d.get("x")
        check(isinstance(x, list) and len(x) >= 2 and all(map(finite,x))
              and all(a<b for a,b in zip(x,x[1:])), "Use increasing finite x coordinates")
        check(("grid" in d) != ("series" in d), "Choose a grid or named series")
        if "grid" in d:
            check(d.get("kind") in (None,"heatmap","phase"),"Use a heatmap or phase diagram for a grid")
            rows = d["grid"]
            check(isinstance(rows,list) and len(rows) >= 2 and nonempty(d.get("scale"))
                  and isinstance(d.get("y"),list) and len(d["y"]) == len(rows)
                  and all(map(finite,d["y"])) and all(a<b for a,b in zip(d["y"],d["y"][1:])),
                  "Give each heatmap its scale and increasing row coordinates")
        else:
            check(d.get("kind") in (None,"line","scatter","bar"),"Use a series chart for measurements")
            series = d["series"]
            check(isinstance(series,dict) and 1 <= len(series) <= 5 and all(nonempty(s) for s in series),
                  "Expected one to five named series")
            rows = list(series.values())
        check(all(isinstance(r,list) and len(r)==len(x) and all(map(finite,r)) for r in rows),
              "Ragged or nonfinite plot data")
        if d.get("kind")=="phase":
            labels = d.get("phases")
            check(strings(labels) and 2<=len(labels)<=5 and len(set(labels))==len(labels)
                  and all(type(i) is int and 0<=i<len(labels) for row in rows for i in row),
                  "Use zero-based indices into named phase categories")
        if "bounds" in d:
            check("series" in d and d.get("kind","line")=="line" and isinstance(d["bounds"],dict)
                  and d["bounds"].keys()==d["series"].keys() and nonempty(d.get("uncertainty")),
                  "Describe and bind uncertainty for every series")
            for name,bounds in d["bounds"].items():
                check(isinstance(bounds,list) and len(bounds)==2 and all(isinstance(r,list) for r in bounds),
                      "Supply both interval endpoints")
                lo,hi = bounds
                check(len(lo)==len(hi)==len(x) and all(finite(l) and finite(h) and l<=v<=h
                      for l,v,h in zip(lo,d["series"][name],hi)), "Invalid uncertainty bounds")
    return data


def layout(plan, data):
    jobs = plan["figures"]
    check(isinstance(jobs,list) and jobs and (4 <= len(jobs) <= 6 or nonempty(plan.get("exception"))),
          "Aim for four to six main figures or explain the scientific reason for a different count")
    assigned = set()
    for job in jobs:
        check(all(nonempty(job[k]) for k in ("question","takeaway","heading")), "Give each figure a finding")
        rows = job["rows"]
        check(isinstance(rows,list) and 1 <= len(rows) <= 3 and
              all(strings(row) and 1<=len(row)<=3 for row in rows), "Use one to three panel rows")
        keys = [key for row in rows for key in row]
        check(len(rows)>1 or len(keys)<3 or nonempty(job.get("layout_reason")),
              "Explain why a single row of three panels reads better here")
        check(len(keys)==len(set(keys)) and set(keys)<=data.keys() and not assigned.intersection(keys),
              "Use distinct registered data panels in each figure")
        assigned.update(keys)
    check(len({job["question"].strip().casefold() for job in jobs}) == len(jobs), "Repeated figure question")
    return jobs


def scene_check(job, scene, data):
    keys = [k for row in job["rows"] for k in row]
    check(nonempty(scene["title"]) and scene["panels"].keys()==set(keys), "Wrong panels or missing caption title")
    check(not tone.has_em_dash(scene["title"]), "Do not use em dashes in figure titles")
    for key in keys:
        p = scene["panels"][key]
        d = data[key]
        kinds = (d["kind"],) if d.get("kind") else (("heatmap",) if "grid" in d else ("line","scatter","bar"))
        check(nonempty(p["title"]) and nonempty(p["legend"]) and p["kind"] in kinds,
              "Chart incompatible with source data")
        check(not tone.has_em_dash(p["title"]) and not tone.has_em_dash(p["legend"]),
              "Do not use em dashes in figure panel titles or captions")
        if "bounds" in data[key]:
            check(p["kind"]=="line","Use a line with a band for intervals")


def source_csv(file, rows, data):
    def safe(s):
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
    with file.open("w",encoding="utf8",newline="") as f:
        out = csv.writer(f)
        out.writerow(["panel","key","series","x","y","value","lower","upper","source"])
        for letter,key in zip(ascii_lowercase, (k for row in rows for k in row)):
            d = data[key]
            if d.get("kind") in ("matched","distribution"):
                for group,values in d["samples"].items():
                    for j,v in enumerate(values):
                        unit = safe(d["units"][j]) if d["kind"]=="matched" else j
                        out.writerow([letter,key,safe(group),unit,"",v,"","",safe(d["source"])])
            elif d.get("kind") in ("embedding","network"):
                for node in d["nodes"]:
                    out.writerow([letter,key,node["id"],node["x"],node["y"],safe(node.get("group","")),
                                  "","",safe(d["source"])])
            elif d.get("kind") in ("schematic","image"):
                out.writerow([letter,key,d["kind"],"","",d.get("sha256",""),"","",safe(d["source"])])
            elif "grid" in d:
                for y,values in zip(d["y"],d["grid"]):
                    for x,v in zip(d["x"],values):
                        out.writerow([letter,key,safe(d["scale"]),x,y,v,"","",safe(d["source"])])
            else:
                for label,values in d["series"].items():
                    for j,(x,v) in enumerate(zip(d["x"],values)):
                        lo,hi = (r[j] for r in d["bounds"][label]) if "bounds" in d else ("","")
                        out.writerow([letter,key,safe(label),x,"",v,lo,hi,safe(d["source"])])


def draw(folder, job, scene, data, *, inputs=None, colours=None):
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.ticker import MaxNLocator
    scene_check(job,scene,data)
    if colours is None:
        colours = encodings(data)
    folder.mkdir(parents=True,exist_ok=True)
    rows = job["rows"]
    heights = [25 if all(data[k].get("kind")=="schematic" for k in row) else 47 for row in rows]
    height = sum(heights)
    with LOCK, mpl.rc_context({"font.size":6.8, "font.family":"DejaVu Sans", "text.parse_math":False,
                              "pdf.fonttype":42, "svg.fonttype":"none", "axes.linewidth":.55,
                              "xtick.labelsize":6.2, "ytick.labelsize":6.2, "axes.labelpad":2,
                              "xtick.major.size":2.5, "ytick.major.size":2.5, "legend.fontsize":6}):
        fig = Figure(figsize=(WIDTH_MM/25.4, height/25.4),dpi=200)
        canvas = FigureCanvasAgg(fig)
        artists = []
        panel = 0
        for i,row in enumerate(rows):
            for j,key in enumerate(row):
                d, spec = data[key],scene["panels"][key]
                kind = spec["kind"]
                tile = WIDTH_MM/len(row)
                left = j*tile
                bottom = sum(heights[i+1:])
                top = bottom + heights[i]
                w = tile - (28 if kind in ("heatmap","phase") else 20)
                if heights[i]==25:
                    ax = fig.add_axes([(left+6)/WIDTH_MM,bottom/height,(tile-12)/WIDTH_MM,19/height])
                else:
                    ax = fig.add_axes([(left+14)/WIDTH_MM,(bottom+10)/height,w/WIDTH_MM,29/height])
                fig.text((left+1)/WIDTH_MM,(top-1)/height,ascii_lowercase[panel],fontsize=8,
                         weight="bold",va="top")
                fig.text((left+7)/WIDTH_MM,(top-1.4)/height,spec["title"],fontsize=7,va="top")
                panel += 1
                ax.spines[["top","right"]].set_visible(False)
                ax.set_xlabel(d.get("xlabel","")); ax.set_ylabel(d.get("ylabel",""))
                ax.yaxis.set_major_locator(MaxNLocator(4))
                ax.xaxis.set_major_locator(MaxNLocator(5))
                n = 0
                slots = colours[key]
                if kind in panels.EXTRA:
                    n = panels.draw(ax,d,[PALETTE[s] for s in slots] or PALETTE,[MARKERS[s] for s in slots],inputs)
                elif kind in ("heatmap","phase"):
                    options = {"cmap":"viridis"}
                    if kind=="phase":
                        m = len(d["phases"])
                        options = dict(cmap=mpl.colors.ListedColormap([PALETTE[s] for s in slots]),vmin=-.5,vmax=m-.5)
                    if len(d["x"])<=5:
                        ax.set_xticks(d["x"])
                    if len(d["y"])<=4:
                        ax.set_yticks(d["y"])
                    im = ax.pcolormesh(d["x"],d["y"],d["grid"],shading="nearest",**options)
                    bar = fig.add_axes([(left+15.5+w)/WIDTH_MM,(bottom+10)/height,1.7/WIDTH_MM,29/height])
                    fig.colorbar(im,cax=bar,ticks=range(m) if kind=="phase" else MaxNLocator(4))
                    artists.append((bar,left,bottom,top,tile,fig.texts[-1]))
                else:
                    x = d["x"]
                    ax.grid(axis="y",linewidth=.4,color="#DDE2E6",zorder=0)
                    ax.set_axisbelow(True)
                    for k,(name,y) in enumerate(d["series"].items()):
                        slot = slots[k]
                        color = PALETTE[slot]
                        if kind == "bar":
                            n = len(d["series"])
                            gap = .78*min(b-a for a,b in zip(x,x[1:]))/n
                            ax.bar([v+(k-(n-1)/2)*gap for v in x], y, width=gap, color=color,label=name,
                                   hatch=("", "//", "..", "xx", "\\")[slot],edgecolor="white",linewidth=.25)
                        elif kind == "scatter":
                            ax.scatter(x,y,label=name,s=9,marker=MARKERS[slot],color=color)
                        else:
                            ax.plot(x,y,color=color,lw=1.15,ls=STYLES[slot],marker=MARKERS[slot],markersize=2.6,
                                    markevery=max(1,len(x)//8),label=name)
                            if "bounds" in d:
                                ax.fill_between(x,*d["bounds"][name],color=color,alpha=.16)
                    n = len(d["series"])
                if n>1:
                    columns = min(n, 3 if tile > 80 else 2)
                    space = 4 * math.ceil(n / columns)
                    ax.set_position([(left+14)/WIDTH_MM,(bottom+10)/height,w/WIDTH_MM,(29-space)/height])
                    legend = ax.legend(loc="lower center", bbox_to_anchor=(.5,1.03), frameon=False,
                                       ncol=columns, borderaxespad=0, columnspacing=1, handlelength=2)
                    artists.append((legend,left,bottom,top,tile,fig.texts[-1]))
                artists.append((ax,left,bottom,top,tile,fig.texts[-1]))
        canvas.draw()
        renderer = canvas.get_renderer()
        scale = fig.dpi/25.4
        for ax,left,bottom,top,tile,title in artists:
            box = ax.get_tightbbox(renderer)
            check(box.x0 >= left*scale and box.x1 <= (left+tile)*scale and box.y0 >= bottom*scale
                  and box.y1 <= (top-5)*scale and title.get_window_extent(renderer).x1 <= (left+tile-1)*scale,
                  "Panel text exceeds available space. Shorten labels or reduce columns.")
        for ext in ("pdf","svg","png"):
            fig.savefig(folder/("figure."+ext),dpi=300,facecolor="white")
        fig.clear()
    source_csv(folder/"source-data.csv",rows,data)
    write(folder/"panel-sources.json",{k:data[k] for row in rows for k in row})
    write(folder/"scene.json",scene)


def make(session, folder, job, data, target, review_notes=(), *, colours=None):
    selected = {k:data[k] for row in job["rows"] for k in row}
    packet = dict(target=target,job=job, data=selected,feedback=list(review_notes))
    for attempt in range(3):
        scene = session.ask("figure",packet,model="astra-max")
        try:
            draw(folder,job,scene,selected,inputs=session.root/"inputs",colours=colours)
        except (Stop, KeyError, ValueError) as error:
            if attempt==2:
                raise
            packet.update(previous=scene,repair=str(error))
            continue
        task = dict(target=target,job=job,scene=scene,data=selected)
        review = reviewed(session.ask("figure-review",task,image=folder/"figure.png",model="astra"))
        write(folder/f"review-{attempt}.json",review)
        if review["verdict"]=="PASS":
            break
        packet.update(previous=scene, repair=review)
    write(folder/"review.json",review)
    return dict(job=job,scene=scene,review=review,asset=digest(folder/"figure.pdf"))
