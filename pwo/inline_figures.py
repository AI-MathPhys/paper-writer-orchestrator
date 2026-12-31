"""Extract single-column inline artwork from an already rendered article, without TeX execution."""
import math
import re
import subprocess
import xml.etree.ElementTree as ET

from .common import Stop, check, clean_env


def boundaries(xml, needed):
    try:
        tree = ET.fromstring(re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", xml))
    except ET.ParseError as exc:
        raise Stop("Cannot read PDF regions. Supply individual figure PDFs.") from exc
    regions = {}
    for page_id, page in enumerate(tree.findall(".//{*}page"), 1):
        width, height = (float(page.get(k)) for k in ("width","height"))
        def blocks(kind):
            return sorted((float(el.get("yMin")),float(el.get("yMax")),
                           float(el.get("xMax"))-float(el.get("xMin")),
                           " ".join(w.text or "" for w in el.findall(".//{*}word")))
                          for el in page.findall(".//{*}"+kind))
        prose = [(start,end) for start,end,w,_ in blocks("block") if w >= width*.40]
        abstract = None
        for top,bottom,_,line in blocks("line"):
            if page_id == 1 and line.strip().lower()=="abstract":
                abstract = bottom
            label = re.match(r"Figure\s+(\d+)\s*[:.]", line.strip())
            if label:
                key = "figure-"+label[1]
                lower = 0
            elif abstract and re.fullmatch(r"(?:1\.?\s*)?Introduction",line.strip(),re.I):
                key = "opening"
                lower = abstract
            else:
                continue
            if key not in needed:
                continue
            check(key not in regions, "Ambiguous inline figure caption. Supply individual PDFs.")
            preceding = [end for start,end in prose if start >= lower and end < top]
            if key == "opening":
                check(preceding, "Cannot isolate graphical abstract from the title page")
            start = max(preceding,default=0)+2
            stop = top-2
            check(0 <= start < stop <= height and stop-start>=36 and max(height,width)<=2400,
                  "Ambiguous inline figure bounds. Supply individual PDFs.")
            regions[key] = dict(page=page_id, width=width, top=start, bottom=stop)
    check(set(regions)==needed, "Cannot locate all inline figures. Supply individual figure PDFs.")
    return regions


def render(pdf, count, targets):
    """Use PDF points and double resolution. The caption is supplied separately."""
    proc = subprocess.run(["pdftotext","-bbox-layout","-l",str(count),str(pdf),"-"],
                          capture_output=True, check=True, timeout=90, env=clean_env())
    regions = boundaries(proc.stdout,set(targets))
    for key, out in targets.items():
        r = regions[key]
        out.parent.mkdir(exist_ok=True,parents=True)
        subprocess.run(["pdftoppm","-singlefile","-png","-r","144","-f",str(r["page"]),
                        "-l",str(r["page"]),"-x","0","-y",str(math.ceil(2*r["top"])),
                        "-W",str(math.ceil(2*r["width"])),"-H",str(int(2*(r["bottom"]-r["top"]))),
                        str(pdf),str(out.with_suffix(""))],check=True,timeout=90,
                       capture_output=True,env=clean_env())
        check(out.is_file() and out.read_bytes().startswith(b"\x89PNG"),"Missing inline figure")
    return regions
