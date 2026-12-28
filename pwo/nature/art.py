"""Journal-scale vector plates from local observations. Agents supply design, never coordinates."""
import csv
import math
from string import ascii_lowercase
from ..common import Stop, check, nonempty, slug, write, digest
from ..tiles import LOCK
from ..mathphys.writing import reviewed

PALETTE = ("#0072B2", "#C14900", "#007C65", "#8C4E94", "#705B19")
STYLES = ("-", "--", "-.", ":", (0, (5, 2, 1, 2)))
MARKERS = ("o", "s", "^", "D", "v")
WIDTH_MM = 183


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def validate(data):
    check(isinstance(data, dict), "Expected keyed source data")
    for key, d in data.items():
        slug(key)
        check(all(nonempty(d[f]) for f in ("source", "description", "xlabel", "ylabel")),
              "Name source, question and axis units for " + key)
        x = d["x"]
        check(isinstance(x, list) and len(x) >= 2 and all(map(finite,x))
              and all(a<b for a,b in zip(x,x[1:])), "Use increasing finite x coordinates")
        check(("grid" in d) != ("series" in d), "Choose a grid or named series")
        if "grid" in d:
            rows = d["grid"]
            check(len(rows) >= 2 and nonempty(d["scale"]) and len(d["y"]) == len(rows)
                  and all(map(finite,d["y"])) and all(a<b for a,b in zip(d["y"],d["y"][1:])),
                  "Give each heatmap its scale and increasing row coordinates")
        else:
            series = d["series"]
            check(isinstance(series,dict) and 1 <= len(series) <= 5 and all(nonempty(s) for s in series),
                  "Expected one to five named series")
            rows = list(series.values())
        check(all(len(r)==len(x) and all(map(finite,r)) for r in rows), "Ragged or nonfinite plot data")
        if "bounds" in d:
            check("series" in d and d["bounds"].keys()==d["series"].keys() and nonempty(d["uncertainty"]),
                  "Describe and bind uncertainty for every series")
            for name,(lo,hi) in d["bounds"].items():
                check(len(lo)==len(hi)==len(x) and all(finite(l) and finite(h) and l<=v<=h
                      for l,v,h in zip(lo,d["series"][name],hi)), "Invalid uncertainty bounds")
    return data


def layout(plan, data):
    jobs = plan["figures"]
    check(4 <= len(jobs) <= 6, "Plan four to six main figures")
    assigned = set()
    for job in jobs:
        check(all(nonempty(job[k]) for k in ("question","takeaway","heading")), "Give each figure a finding")
        rows = job["rows"]
        check(isinstance(rows,list) and 2 <= len(rows) <= 3 and
              all(isinstance(row,list) and 1<=len(row)<=3 for row in rows), "Use two or three panel rows")
        keys = [key for row in rows for key in row]
        check(len(keys)>=3 and len(keys)==len(set(keys)) and set(keys)<=data.keys() and not assigned.intersection(keys),
              "Use distinct registered data panels in each figure")
        assigned.update(keys)
    check(len({job["question"].strip().casefold() for job in jobs}) == len(jobs), "Repeated figure question")
    return jobs


def scene_check(job, scene, data):
    keys = [k for row in job["rows"] for k in row]
    check(nonempty(scene["title"]) and scene["panels"].keys()==set(keys), "Wrong panels or missing caption title")
    for key in keys:
        p = scene["panels"][key]
        check(nonempty(p["title"]) and nonempty(p["legend"]) and
              p["kind"] in (("heatmap",) if "grid" in data[key] else ("line","scatter","bar")),
              "Chart incompatible with source data")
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
            if "grid" in d:
                for y,values in zip(d["y"],d["grid"]):
                    for x,v in zip(d["x"],values):
                        out.writerow([letter,key,safe(d["scale"]),x,y,v,"","",safe(d["source"])])
            else:
                for label,values in d["series"].items():
                    for j,(x,v) in enumerate(zip(d["x"],values)):
                        lo,hi = (r[j] for r in d["bounds"][label]) if "bounds" in d else ("","")
                        out.writerow([letter,key,safe(label),x,"",v,lo,hi,safe(d["source"])])


def draw(folder, job, scene, data):
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.ticker import MaxNLocator
    scene_check(job,scene,data)
    folder.mkdir(parents=True,exist_ok=True)
    rows = job["rows"]
    with LOCK, mpl.rc_context({"font.size":6.8, "font.family":"DejaVu Sans", "text.parse_math":False,
                              "pdf.fonttype":42, "svg.fonttype":"none", "axes.linewidth":.55,
                              "xtick.labelsize":6.2, "ytick.labelsize":6.2, "axes.labelpad":2,
                              "xtick.major.size":2.5, "ytick.major.size":2.5, "legend.fontsize":6}):
        fig = Figure(figsize=(WIDTH_MM/25.4, len(rows)*47/25.4),dpi=200)
        canvas = FigureCanvasAgg(fig)
        artists = []
        panel = 0
        for i,row in enumerate(rows):
            for j,key in enumerate(row):
                d, spec = data[key],scene["panels"][key]
                kind = spec["kind"]
                tile = WIDTH_MM/len(row)
                left = j*tile
                bottom = (len(rows)-1-i)*47
                height = 47*len(rows)
                w = tile - (28 if kind=="heatmap" else 20)
                ax = fig.add_axes([(left+14)/WIDTH_MM,(bottom+10)/height,w/WIDTH_MM,29/height])
                fig.text((left+1)/WIDTH_MM,(bottom+46)/height,ascii_lowercase[panel],fontsize=8,
                         weight="bold",va="top")
                fig.text((left+7)/WIDTH_MM,(bottom+45.6)/height,spec["title"],fontsize=7,va="top")
                panel += 1
                ax.spines[["top","right"]].set_visible(False)
                ax.set_xlabel(d["xlabel"]); ax.set_ylabel(d["ylabel"])
                ax.yaxis.set_major_locator(MaxNLocator(4))
                ax.xaxis.set_major_locator(MaxNLocator(5))
                if kind=="heatmap":
                    im = ax.pcolormesh(d["x"],d["y"],d["grid"],cmap="viridis",shading="nearest",rasterized=True)
                    bar = fig.add_axes([(left+15.5+w)/WIDTH_MM,(bottom+10)/height,1.7/WIDTH_MM,29/height])
                    fig.colorbar(im,cax=bar,ticks=MaxNLocator(4))
                else:
                    x = d["x"]
                    ax.grid(axis="y",linewidth=.4,color="#DDE2E6",zorder=0)
                    ax.set_axisbelow(True)
                    for k,(name,y) in enumerate(d["series"].items()):
                        color = PALETTE[k]
                        if kind == "bar":
                            n = len(d["series"])
                            gap = .78*min(b-a for a,b in zip(x,x[1:]))/n
                            ax.bar([v+(k-(n-1)/2)*gap for v in x], y, width=gap, color=color,label=name,
                                   hatch=("", "//", "..", "xx", "\\")[k],edgecolor="white",linewidth=.25)
                        elif kind == "scatter":
                            ax.scatter(x,y,label=name,s=9,marker=MARKERS[k],color=color)
                        else:
                            ax.plot(x,y,color=color,lw=1.15,ls=STYLES[k],marker=MARKERS[k],markersize=2.6,
                                    markevery=max(1,len(x)//8),label=name)
                            if "bounds" in d:
                                ax.fill_between(x,*d["bounds"][name],color=color,alpha=.16)
                    if len(d["series"]) > 1:
                        n = len(d["series"])
                        columns = min(n, 3 if tile > 80 else 2)
                        space = 4 * math.ceil(n / columns)
                        ax.set_position([(left+14)/WIDTH_MM,(bottom+10)/height,w/WIDTH_MM,(29-space)/height])
                        legend = ax.legend(loc="lower center", bbox_to_anchor=(.5,1.03), frameon=False,
                                           ncol=columns, borderaxespad=0, columnspacing=1, handlelength=2)
                        artists.append((legend,left,bottom,tile,fig.texts[-1]))
                artists.append((ax,left,bottom,tile,fig.texts[-1]))
        canvas.draw()
        renderer = canvas.get_renderer()
        scale = fig.dpi/25.4
        for ax,left,bottom,tile,title in artists:
            box = ax.get_tightbbox(renderer)
            check(box.x0 >= left*scale and box.x1 <= (left+tile)*scale and box.y0 >= bottom*scale
                  and box.y1 <= (bottom+42)*scale and title.get_window_extent(renderer).x1 <= (left+tile-1)*scale,
                  "Panel text exceeds available space. Shorten labels or reduce columns.")
        for ext in ("pdf","svg","png"):
            fig.savefig(folder/("figure."+ext),dpi=300,facecolor="white")
        fig.clear()
    source_csv(folder/"source-data.csv",rows,data)
    write(folder/"scene.json",scene)


def make(session, folder, job, data, target, review_notes=()):
    selected = {k:data[k] for row in job["rows"] for k in row}
    packet = dict(target=target,job=job, data=selected,feedback=list(review_notes))
    for attempt in range(3):
        scene = session.ask("figure",packet,model="astra-max")
        try:
            draw(folder,job,scene,selected)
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
