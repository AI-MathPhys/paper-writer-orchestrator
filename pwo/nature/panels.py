"""Registered scientific illustrations, observations and paired comparisons for Nature plates."""
import math
import re
import shutil

from ..common import check, digest, nonempty, slug, strings

EXTRA = {"schematic", "network", "embedding", "matched", "distribution", "image"}


def image_file(base, spec):
    """Only read an explicit, hash-pinned local raster adjacent to the panel registry."""
    name = spec.get("image")
    check(base is not None and nonempty(name) and
          re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]*\.(?:png|jpe?g)", name, re.I),
          "Supply a local PNG or JPEG filename and a registry folder")
    file = base.resolve()/name
    check(file.is_file() and file.resolve() == file and file.stat().st_size <= 50_000_000
          and digest(file) == spec.get("sha256"), "Missing, changed, linked or oversized scientific image")
    return file


def load_image(base, spec):
    from PIL import Image
    with Image.open(image_file(base,spec), formats=("PNG","JPEG")) as image:
        check(image.width * image.height <= 40_000_000 and image.mode in ("L","RGB","RGBA")
              and getattr(image,"n_frames",1) == 1 and image.getexif().get(274,1) == 1,
              "Provide a single correctly oriented 8-bit grayscale, RGB or RGBA image")
        return image.convert("RGBA")


def import_images(data, registry, destination):
    for d in data.values():
        if d.get("kind") == "image":
            src = image_file(registry.parent,d)
            load_image(registry.parent,d)
            dest = destination/src.name
            check(not dest.exists() or digest(dest)==d["sha256"], "Conflicting image filename")
            shutil.copyfile(src,dest)
            image_file(destination,d)


def validate(d):
    kind = d["kind"]
    check(not any(k in d for k in ("grid","series","bounds","scale","uncertainty")),
          "A specialised panel needs a single unambiguous data source")
    if kind == "image":
        check(nonempty(d.get("modality")) and nonempty(d.get("image"))
              and nonempty(d.get("sha256")) and re.fullmatch(r"[a-f0-9]{64}", d["sha256"]),
              "State the image modality, file and SHA-256 digest")
    elif kind == "schematic":
        steps, links = d.get("steps"), d.get("links")
        check(strings(steps) and 2 <= len(steps) <= 5 and strings(links) and len(links)==len(steps)-1,
              "Describe each conceptual step and each directed relation")
    elif kind in ("network","embedding"):
        nodes = d.get("nodes")
        check(isinstance(nodes,list) and len(nodes)>=2, "Supply fixed node coordinates")
        ids = set()
        for p in nodes:
            check(isinstance(p,dict) and slug(p.get("id")) not in ids and
                  all(type(p.get(k)) in (int,float) and math.isfinite(p[k]) for k in ("x","y")) and
                  all(nonempty(p[k]) for k in ("group","label") if k in p),
                  "Give unique node IDs, finite coordinates and meaningful groups")
            ids.add(p["id"])
            if "offset" in p:
                check("label" in p and isinstance(p["offset"],list) and len(p["offset"])==2 and
                      all(type(v) in (int,float) and math.isfinite(v) for v in p["offset"]),
                      "Give a label offset in points")
        check(len({p.get("group","Other") for p in nodes})<=5, "Use at most five label groups")
        if kind == "network":
            edges = d.get("edges")
            check(type(d.get("directed")) is bool and isinstance(edges,list) and edges and
                  all(strings(e) and len(e)==2 and e[0]!=e[1] and set(e)<=ids for e in edges),
                  "Declare direction and bind every edge to two distinct nodes")
        else:
            check("edges" not in d and all(nonempty(d.get(k)) for k in ("xlabel","ylabel","reference")),
                  "Declare the embedding reference or fit and coordinate labels")
    else:
        samples = d.get("samples")
        check(nonempty(d.get("ylabel")) and isinstance(samples,dict) and 1<=len(samples)<=5 and
              all(nonempty(k) and isinstance(v,list) and v and
                  all(type(x) in (int,float) and math.isfinite(x) for x in v) for k,v in samples.items()),
              "Supply raw finite samples by named group and a measurement label")
        if kind=="matched":
            units = d.get("units")
            check(len(samples)>=2 and strings(units) and len(set(units))==len(units)
                  and all(len(series)==len(units) for series in samples.values()),
                  "Match every group to the same unique ordered unit IDs")


def observation(d, summary):
    """Keep pictures and conceptual diagrams out of scientific downselection votes."""
    kind = d["kind"]
    if kind in ("schematic","image"):
        return {k:d[k] for k in ("modality","sha256","steps","links") if k in d}, None
    if kind in ("network","embedding"):
        nodes = d["nodes"]
        if kind=="embedding":
            # A new fit or rotation alone is not evidence of a changed scientific limit.
            return dict(reference=d["reference"],points=len(nodes)), None
        edges = d["edges"]
        index = {k:i for i,k in enumerate(sorted(p["id"] for p in nodes))}
        matrix = [[index[a],index[b]] for a,b in edges]
        if not d["directed"]:
            matrix = [sorted(r) for r in matrix]
        return dict(nodes=len(nodes),edges=len(edges),directed=d["directed"]), [len(nodes),d["directed"],sorted(matrix)]
    samples = d["samples"]
    values = [[float(x) for x in v] for v in samples.values()]
    anchor = sorted(sorted(row) for row in zip(*values)) if kind=="matched" else sorted(sorted(v) for v in values)
    return dict(samples={n:summary(v) for n,v in samples.items()}), anchor


def draw(ax, d, palette, markers, inputs):
    """Use original measurements and coordinates. Styling may move labels only."""
    kind = d["kind"]
    if kind=="image":
        ax.imshow(load_image(inputs,d),interpolation="none")
        ax.set_axis_off()
    elif kind=="schematic":
        ax.set_axis_off()
        steps = d["steps"]
        n = len(steps)
        ax.set(xlim=(-.6,n-.4),ylim=(0,1))
        boxes = []
        for i,step in enumerate(steps):
            label = ax.text(i,.48,step,va="center",ha="center",weight="bold",
                            bbox=dict(boxstyle="round,pad=.55",fc="#EDF4FA",ec=palette[0],lw=.7))
            boxes.append(label.get_bbox_patch())
        for i,link in enumerate(d["links"]):
            ax.annotate("",xy=(i+1,.48),xytext=(i,.48),arrowprops=dict(
                arrowstyle="->",color="#324E62",patchA=boxes[i],patchB=boxes[i+1]))
            ax.text(i+.5,.75,link,ha="center",va="center",fontsize=6.3)
    elif kind in ("embedding","network"):
        nodes = {p["id"]:p for p in d["nodes"]}
        groups = list(dict.fromkeys(p.get("group","Other") for p in nodes.values()))
        if kind=="network":
            ax.set_axis_off()
            for a,b in d["edges"]:
                ax.annotate("",xy=(nodes[b]["x"],nodes[b]["y"]),xytext=(nodes[a]["x"],nodes[a]["y"]),
                            arrowprops=dict(arrowstyle="->" if d["directed"] else "-",lw=.65,
                                            color="#546877",shrinkA=2.8,shrinkB=2.8),zorder=1)
        else:
            ax.set(xlabel=d["xlabel"],ylabel=d["ylabel"])
        for i,group in enumerate(groups):
            pts = [p for p in nodes.values() if p.get("group","Other")==group]
            ax.scatter([p["x"] for p in pts],[p["y"] for p in pts],color=palette[i],label=group,
                       marker=markers[i],s=13,zorder=2)
        for p in nodes.values():
            if "label" in p:
                offset = p.get("offset",[-5,4] if p["x"]<sum(ax.get_xlim())/2 else [5,4])
                ax.annotate(p["label"],(p["x"],p["y"]),xytext=offset,textcoords="offset points",
                            ha="right" if offset[0]<0 else "left",fontsize=6.3,
                            bbox=dict(facecolor="white",edgecolor="none",pad=.5),
                            arrowprops=dict(arrowstyle="-",lw=.5,color="#42596E") if "offset" in p else None)
        ax.margins(.25 if any("label" in p for p in nodes.values()) else .1)
        ax.set_aspect("equal",adjustable="box")
        return len(groups)
    else:
        groups = list(d["samples"])
        arrays = list(d["samples"].values())
        def displacement(j,size):
            return .045*((j%7)-(min(size,7)-1)/2)
        if kind=="matched":
            for j,v in enumerate(zip(*arrays)):
                offset = displacement(j,len(d["units"]))
                ax.plot([i+offset for i in range(len(groups))],v,lw=.55,color="#8495A4",alpha=.8,zorder=1)
        else:
            ax.boxplot(arrays,positions=range(len(groups)),widths=.55,showfliers=False,
                       medianprops=dict(color="#242E38"),manage_ticks=False)
        for i,ys in enumerate(arrays):
            # Horizontal displacement separates observations. Never jitter a measurement.
            pos = [i + displacement(j,len(ys)) for j in range(len(ys))]
            ax.scatter(pos,ys,color=palette[i],marker=markers[i],s=8,alpha=.75,zorder=2)
        ax.set_xticks(range(len(groups)),groups)
        ax.set_xlim(-.45,len(groups)-.55)
        ax.set_ylabel(d["ylabel"])
    return 0
