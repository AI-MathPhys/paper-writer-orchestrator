"""Share reviewed vector paths between standalone previews and a two-file pdfLaTeX build."""
import re

from .common import check

# No fonts, files, arbitrary PDF objects, TeX commands or text operators in an asset.
DRAW = re.compile(r"(?:-?\d+(?:\.\d+)?|/DeviceRGB|CS|cs|RG|rg|re|[GgJjwmlchfBWSnqQd]|\[|\])")
ASSET = re.compile(r"(?ms)^\\pwoAsset\{(opening|figure-[1-4])\}\{(\d+)\}\{(\d+)\}\{\n(.*?)^}$")
PREAMBLE = r"""\newcommand{\pwoAsset}[4]{%
  \expandafter\def\csname pwodraw#1\endcsname{%
    \resizebox{\linewidth}{!}{\hbox to #2bp{\vrule width0pt height#3bp%
      \pdfliteral{q #4 Q}\hss}}}}
\newcommand{\pwoGraphic}[1]{\csname pwodraw#1\endcsname}"""


def checked(body):
    tokens = body.split()
    check(tokens and all(DRAW.fullmatch(t) for t in tokens) and tokens.count("q") == tokens.count("Q"),
          "Unsupported vector operations")
    return " ".join(tokens)


def save(fig, path):
    """Outline glyphs and markers so the graphic needs no external font or image resources."""
    from matplotlib import rc_context
    from matplotlib.backend_bases import RendererBase
    from matplotlib.backends.backend_pdf import PdfFile, RendererPdf

    class Paths(RendererPdf):
        draw_text = RendererBase.draw_text
        draw_markers = RendererBase.draw_markers

    fig.dpi = 72
    w, h = fig.get_size_inches()
    with rc_context({"pdf.compression": 0}):
        pdf = PdfFile(path, metadata={"CreationDate": None})
        try:
            pdf.newPage(w, h)
            renderer = Paths(pdf, 72, h, w)
            fig.draw(renderer)
            renderer.finalize()
            pdf.finalize()
        finally:
            pdf.close()


def definition(name, path):
    data = path.read_bytes()
    box = re.search(rb"/MediaBox \[ 0 0 (\d+) (\d+) \]", data)
    check(box and data.count(b"\nstream\n") == 1, "Expected one vector page")
    ops = checked(data.split(b"\nstream\n")[1].split(b"\nendstream")[0].decode("ascii"))
    lines = re.sub(r"(.{1,1000}) ", r"\1\n", ops)
    return (rf"\pwoAsset{{{name}}}{{{int(box[1])}}}{{{int(box[2])}}}{{" + "\n" + lines + "\n}")


def prose(tex):
    """Keep drawing coordinates out of model packets, manuscript excerpts and proof scans."""
    return ASSET.sub("", tex)


def restore(tex, name, output):
    """Recreate just the named graphic for a blind reader. Never compile imported TeX."""
    from matplotlib import rc_context
    from matplotlib.backends.backend_pdf import PdfFile

    matches = [m for m in ASSET.finditer(tex) if m[1] == name]
    check(len(matches) == 1, "Missing or duplicate embedded figure")
    _, width, height, body = matches[0].groups()
    check(0 < int(width) <= 1000 and 0 < int(height) <= 1000, "Invalid graphic dimensions")
    ops = checked(body)
    output.parent.mkdir(parents=True, exist_ok=True)
    with rc_context({"pdf.compression": 0}):
        pdf = PdfFile(output, metadata={"CreationDate": None})
        try:
            pdf.newPage(int(width) / 72, int(height) / 72)
            pdf.write(ops.encode("ascii") + b"\n")
            pdf.finalize()
        finally:
            pdf.close()
