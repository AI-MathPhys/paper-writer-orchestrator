"""One ML article contract for imported papers, drafting, display planning and review."""
from pathlib import Path
import re

from . import policy
from .common import check, nonempty, slug, strings

TYPES = {
    "method": "Methods", "objective": "Learning objective", "benchmark": "Benchmark design",
    "evaluation": "Evaluation protocol", "theory": "Theory", "application": "Scientific framework",
}
DESIGN = {"benchmark", "evaluation"}
RULES = Path(__file__).resolve().parents[1] / "writing/ML.md"
DEFAULT_PAGES = [policy.MIN_PAGES, policy.MAX_PAGES]


def pages(values):
    check(isinstance(values, list) and len(values)==2 and all(type(v) is int for v in values)
          and 1 <= values[0] <= values[1], "ml_article.main_pages needs [minimum, maximum] positive integers")
    return list(values)


def infer(heading):
    """Use explicit labels only. A method evaluated on many benchmarks is still a method."""
    if re.search(r"\b(?:benchmark(?:s|ing)?|data\s?sets?|curation)\b", heading, re.I):
        return "benchmark"
    if re.search(r"\b(?:evaluation|assessment|validation) (?:design|framework|protocol|methodology)\b",heading,re.I):
        return "evaluation"
    return next((k for k,v in TYPES.items() if heading.casefold()==v.casefold()),"method")


def framework(heading):
    return (nonempty(heading) and len(heading)<=180 and "\n" not in heading and
            not policy.reserved_heading(heading) and not re.fullmatch(
                r"introduction|results?|experiments?|discussion|outlook|abstract|conclusions?|"
                r"references|related work|appendix|limitations|checklist", heading.strip(), re.I))


def profile(config=None, *, imported="", proposal=None):
    """Project choices outrank suggestions. Existing projects keep their default method article."""
    options = (config or {}).get("ml_article", {})
    check(isinstance(options,dict) and set(options) <= {"type","heading","main_pages","comparisons","design_metrics"},
          "Use ml_article.type, heading, main_pages, design_metrics or comparisons")
    heading = options.get("heading", imported)
    check(isinstance(heading,str) and (not heading or framework(heading)),
          "Choose a descriptive second-section heading")
    kind = options.get("type", infer(heading))
    if kind=="auto":
        kind = proposal or infer(heading)
    check(isinstance(kind,str) and kind in TYPES, "Unknown ML article type")
    design = options.get("design_metrics", [])
    check(strings(design) and len(design)==len(set(design)), "Supply distinct design_metrics keys")
    check(not design or kind in DESIGN, "Design metrics require a benchmark or evaluation article")
    return dict(type=kind, heading=heading.strip() or TYPES[kind], design_metrics=[slug(k) for k in design],
                main_pages=pages(options.get("main_pages",DEFAULT_PAGES)))


def instructions(article, choose=False):
    text = RULES.read_text(encoding="utf-8")
    if choose:
        return "Select the article type before proposing the second section.\n" + text
    blocks = re.split(r"^## (\w+)\s*$", text, flags=re.M)
    focus = dict(zip(blocks[1::2],blocks[2::2]))[article["type"]]
    return (f"Article type {article['type']}. Preserve the chosen section two title. "
            + blocks[0].strip() + "\n" + focus.strip())


# Keep measured numbers bound to the evidence ledger. Limit unbound digits to
# conventional dimensional and model identifiers, excluding units such as 5ms.
IDENTIFIER = re.compile(
    r"(?<![\w.])(?:[1234]D|L[012]|F1|[A-Z][A-Za-z]*[A-Z][A-Za-z]*[-_]?\d+[A-Za-z]?)(?!\w|[.]\d|%)"
)


def plain(text):
    return not re.search(r"\d", IDENTIFIER.sub("", text))


def comparisons(config, protocol=None):
    """Never substitute editing metadata for the comparison design of a frozen study."""
    from . import benchmarks
    supplied = config.get("ml_article",{}).get("comparisons")
    locked = (protocol or {}).get("comparisons")
    if "comparisons" in config.get("ml_article",{}):
        benchmarks.comparison_records(supplied,protocol)
        check(protocol is None or supplied==locked, "Comparison records differ from the frozen protocol")
    return locked or supplied or {}
