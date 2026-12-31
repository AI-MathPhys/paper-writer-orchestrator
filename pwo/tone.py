"""Conservative editorial checks on the final manuscript and generated figure text."""
import re

from .common import read
from .embedded import ASSET


# Keep offsets for the writer. A question mark in data or a cited work is not an edit.
_PROTECTED = re.compile(
    r"(?<!\\)%[^\n]*|\\iffalse\b.*?\\fi\b|\\hypersetup\{.*?\}(?=\s*(?:\\|$))"
    r"|\\begin\{(thebibliography|verbatim\*?|quote|quotation|lstlisting|minted|"
    r"equation\*?|align\*?|gather\*?|displaymath|math)\}.*?\\end\{\1\}"
    r"|\\(?:url|path|doi|label|href|enquote|texttt)\{[^{}]*\}|https?://[^\s}]+"
    r"|\\verb\*?([^\s\w])[^\n]*?\2"
    r"|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\\)\$\$.*?\$\$|(?<!\\)\$(?:\\\$|[^$])*(?<!\\)\$"
    r"|“[^”]*”|\x60\x60.*?''|\"[^\"\n]*\"|‘[^’]*’", re.S)

# The reviewer handles ambiguous fragments, rhetorical devices without punctuation
# and lettering present only in an image. Detect conventional direct questions here.
_DIRECT = re.compile(
    r"(?:^|(?<=[.!?:;{}&])|\\\\|\\(?:noindent|item|par)\b|\n[ \t]*\n)\s*(?:\([a-z]\)\s*)?"
    r"((?:(?:and|but|so|then)\s+)?(?:how|why|where|what|when|which|who|whose|can|could|do|does|"
    r"did|is|are|was|were|will|would|should|must|might|has|have|had|may)\b[^?!.;&]{0,450}\?)", re.I)


def questions(text):
    if "?" not in text:
        return
    masked = _PROTECTED.sub(lambda m: " " * len(m[0]), text)
    for match in _DIRECT.finditer(masked):
        start, end = match.span(1)
        yield text.count("\n", 0, start) + 1, " ".join(text[start:end].split())


def labels(value):
    """Only printed fields of final scenes. Planning questions stay internal."""
    if isinstance(value, list):
        for item in value:
            yield from labels(item)
    elif isinstance(value, dict):
        for name, item in value.items():
            if name in {"title", "label", "note", "unit", "left", "right", "legend"}:
                if isinstance(item, str):
                    yield item
                elif isinstance(item, list):
                    yield from (v for v in item if isinstance(v, str))
            if isinstance(item, (dict, list)):
                yield from labels(item)


def revisions(output, tex):
    def task(where, passage):
        return (f"Editorial revision in {where}. Read “{passage}” in context. "
                "Preserve its role in the argument. Keep a gap or open problem distinct from "
                "an aim or finding. Use declarative prose or a descriptive label, or remove "
                "a redundant lead-in. Preserve uncertainty and scope.")

    # Keep the title before \begin{document} and the supplement after the bibliography.
    source = ASSET.sub(lambda m: "#" + "\n#" * m[0].count("\n"), tex).split(r"\end{document}", 1)[0]
    edits = [task(f"main.tex line {line}", text) for line, text in questions(source)]
    # ML and Nature draw panel text outside TeX. Math-physics uses inline TikZ.
    paths = [output/"visuals/opening.json", *sorted((output/"visuals").glob("figure-[0-9].json")),
             *sorted((output/"paper").glob("figure-*/scene.json"))]
    for path in paths:
        if path.is_file():
            for label in labels(read(path)):
                for _, text in questions(label):
                    edits.append(task(path.relative_to(output).as_posix(), text))
    return list(dict.fromkeys(edits))
