"""Derive a story before writing, then measure what an independent first reader understood."""
from pathlib import Path
import re
import subprocess
import shutil
import tempfile

from . import agents, editorial
from .common import Stop, check, clean_env, nonempty, read, strings, write

AXES = ("question", "gap", "contribution", "insight", "evidence", "scope", "visual")


def validate(role, row, *, anchors=(), figure=False):
    check(isinstance(row, dict), f"Expected {role} report")
    if role in ("storyline", "reader"):
        check(all(nonempty(row.get(k)) for k in AXES), f"Incomplete {role}")
        if role == "storyline":
            keys = row.get("anchors")
            check(strings(keys) and 1 <= len(keys) <= 5 and set(keys) <= set(anchors),
                  "Use registered evidence identifiers for the storyline")
        else:
            check(row.get("figure_seen") is figure, "Reader did not confirm actual figure availability")
            check(strings(row.get("uncertainties")) and len(row["uncertainties"]) <= 3,
                  "Invalid reader questions")
        return row
    check(role == "alignment" and set(row.get("axes", {})) == set(AXES), "Incomplete alignment")
    for value in row["axes"].values():
        check(value["status"] in ("MATCH", "PARTIAL", "CONFLICT") and nonempty(value["reason"]),
              "Invalid alignment judgment")
    revise = any(v["status"] != "MATCH" for v in row["axes"].values())
    report = {"target": "alignment", "verdict": "REVISE" if revise else "PASS",
              "takeaway": row["takeaway"], "edits": row["edits"]}
    check(bool(report["edits"]) == revise, "An alignment mismatch requires an edit")
    report = editorial.validate_report("alignment", report)
    return {**row, **report}


def render_image(pdf, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-scale-to", "1600",
                    str(pdf), str(output.with_suffix(""))], check=True, timeout=90,
                   capture_output=True, env=clean_env())
    check(output.is_file() and output.read_bytes().startswith(b"\x89PNG"), "Figure rendering failed")


def save_opening(snapshot, chart):
    """Only use the host's own generated TeX here. Never compile imported article source."""
    paper = snapshot / "paper"
    source = (paper / "main.tex").read_text(encoding="utf-8")
    opening = {"abstract": source.split(r"\begin{abstract}", 1)[1].split(r"\end{abstract}", 1)[0],
               "introduction": re.split(r"\\section\*?\{",
                   source.split(r"\section{Introduction}", 1)[1], maxsplit=1)[0].strip(),
               "figure_caption": chart["caption"] if chart else ""}
    out = snapshot / "narrative"
    write(out / "opening.json", opening)
    if (snapshot / "visuals/opening.png").is_file():
        shutil.copyfile(snapshot / "visuals/opening.png", out / "opening.png")
    if chart:
        # Standalone rendering prevents the rest of the findings from entering the reader's image.
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            plot = source.split(r"\displaytype\sffamily%" + "\n", 1)[1].split("\n" + r"}\fitdisplay", 1)[0]
            write(work / "chart.tex", r"""\documentclass[11pt]{article}
\pagestyle{empty}
\begin{document}
\setbox0=\hbox{\fontsize{10}{12}\selectfont\sffamily
""" + plot + r"""}
\pdfpagewidth=\dimexpr\wd0+16pt\relax
\pdfpageheight=\dimexpr\ht0+\dp0+16pt\relax
\pdfhorigin=8pt\pdfvorigin=8pt\shipout\box0
\end{document}
""")
            subprocess.run(["pdflatex", "-no-shell-escape", "-halt-on-error",
                            "-interaction=nonstopmode", "chart.tex"], cwd=work,
                           env=clean_env(), timeout=90, check=True, capture_output=True)
            render_image(work / "chart.pdf", out / "figure.png")


def describe(story, reader, comparison):
    lines = ["# What came through on first reading", "", "## " + comparison["verdict"], "",
             comparison["takeaway"], "", "## Suggested changes", ""]
    for edit in comparison["edits"]:
        lines += [f"- **{edit['location']}** — {edit['problem']} {edit['action']}"]
    if not comparison["edits"]:
        lines.append("No material mismatch identified.")
    lines.extend(["", "## Storyline and first impression", ""])
    for key in AXES:
        axis = comparison["axes"][key]
        lines.extend([f"### {key.capitalize()} · {axis['status']}", "",
                      "**Intended**  " + story[key], "", "**Reader**  " + reader[key], "",
                      axis["reason"], ""])
    lines.extend(["## Reader questions", "", *("- " + q for q in reader["uncertainties"]),
                  "", "Evidence anchors · " + ", ".join(story["anchors"]), "",
                  "This comparison measures communication. Scientific validity requires a separate review."])
    return "\n".join(lines) + "\n"


def compare(folder, mode, routes, retry=False, resume=False):
    snap = folder / "snapshot"
    out = folder / "narrative"
    story = read(snap / "narrative/storyline.json")
    opening = read(snap / "narrative/opening.json")
    graphical = snap / "narrative/opening.png"
    images = ((graphical,) if graphical.exists() else
              (snap / "narrative/figure.png",) if opening["figure_caption"] else ())

    reader_replaced = False

    def call(role, context, pictures=()):
        nonlocal reader_replaced
        path = out / f"{role}.json"
        if resume and path.exists() and not reader_replaced:
            try:
                return validate(role, read(path), figure=bool(pictures))
            except (KeyError, TypeError, ValueError, Stop):
                pass
        if role == "reader":
            reader_replaced = True
        print(f"[{folder.name}] {role}", flush=True)
        if mode == "fixture":
            # Scripted placeholders exercise isolation and validation without simulating a model.
            if role == "reader":
                data = {**{k: "Scripted example only." for k in AXES},
                        "figure_seen": bool(pictures), "uncertainties": []}
            else:
                data = {"axes": {k: {"status": "MATCH", "reason": "Fixture."} for k in AXES},
                        "takeaway": "Scripted example only.", "edits": []}
        else:
            data = agents.ask(role, snap, context, routes[role], retry, images=pictures)
        result = validate(role, data, figure=bool(pictures))
        write(path, result)
        return result

    reader = call("reader", opening, images)
    result = call("alignment", {"storyline": story, "reader": reader})
    write(out / "index.md", describe(story, reader, result))
    return result
