"""Check declared constraints for a specific article. House budgets are separate."""
from datetime import date
import re

from . import lengths
from .common import check, nonempty, strings

PASS, FAIL, UNKNOWN = "PASS", "FAIL", "NOT CHECKED"


def result(status, reason):
    check(status in (PASS, FAIL, UNKNOWN) and nonempty(reason), "Invalid finalization finding")
    return dict(status=status, reason=reason)


def overall(checks):
    return next((s for s in (FAIL, UNKNOWN) if any(v["status"]==s for v in checks.values())), PASS)


def extract_abstract(tex):
    match = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}|"
                      r"\\lettrineabstract\{(.*?)\}\s*\\end\{minipage\}", tex, re.S)
    if not match:
        return None
    return (match[1] or match[2] or "").strip()


def count_abstract(tex):
    prose = extract_abstract(tex)
    if prose is None:
        return None
    prose = re.sub(r"\\(?:textit|textbf|emph|mathrm|text)\{([^{}]*)\}", r"\1", prose)
    prose = re.sub(r"\$\$[^$]+\$\$|\$[^$\n]+\$|\\[A-Za-z]+",
                   lambda m: m.group(0) if m.group(0).startswith("$") else " ", prose)
    return lengths.abstract_words(prose)


def evaluate(rules, tex, build):
    """Only check supplied, dated requirements. Never infer current official rules from a title."""
    if not rules:
        return result(UNKNOWN, "No dated venue rules supplied.")
    identity = {"venue","year","article_type","stage","source","checked_on"}
    limits = {"main_pages","total_max_pages","abstract_max_words","max_main_figures",
              "template","anonymous","required_headings"}
    check(isinstance(rules, dict) and set(rules)<=identity|limits and set(rules)&limits,
          "Specify supported venue constraints")
    check(all(nonempty(rules.get(k)) for k in identity-{"year"}) and
          re.fullmatch(r"[0-9]{4}", str(rules.get("year"))) and
          re.fullmatch(r"https://[^\s]+", rules["source"]),
          "Supply venue, year, article_type, stage, source URL and checked_on")
    date.fromisoformat(rules["checked_on"])
    checks = {}

    def add(key, passed, detail):
        checks[key] = result(UNKNOWN if passed is None else PASS if passed else FAIL, detail)

    tex = re.sub(r"(?m)(?<!\\)%.*$", "", tex)
    body = tex.partition(r"\begin{document}")[2]
    main = re.split(r"\\(?:appendix\b|begin\{thebibliography\}|bibliography\{|printbibliography\b)",body)[0]
    if "main_pages" in rules:
        bounds = rules["main_pages"]
        check(isinstance(bounds, list) and len(bounds)==2 and all(type(n) is int for n in bounds)
              and 0 < bounds[0] <= bounds[1], "Set main_pages to [minimum, maximum]")
        pages = build.get("main_pages")
        add("main_pages", None if pages is None else bounds[0]<=pages<=bounds[1],
            f"Main pages {pages}, permitted range {bounds}." if pages is not None else
            "Main-text boundary unavailable. A PWO page marker is required.")
    counts = dict(total_max_pages=build.get("page_count"),
                  abstract_max_words=count_abstract(body),
                  max_main_figures=len(re.findall(r"\\begin\{figure\*?\}",main)) if body else None)
    for name, observed in counts.items():
        if name in rules:
            maximum = rules[name]
            check(type(maximum) is int and maximum>=0, "Invalid maximum for "+name)
            add(name, None if observed is None else observed<=maximum,
                f"Observed {observed}, limit {maximum}." if observed is not None else "Measurement unavailable.")
    if "template" in rules:
        name = rules["template"]
        check(nonempty(name), "Specify a class or package name")
        preamble = tex.partition(r"\begin{document}")[0]
        names = {s.strip() for group in re.findall(r"\\(?:documentclass|usepackage)\s*"
                 r"(?:\[[^]]*\]\s*)?\{([^}]+)\}",preamble) for s in group.split(",")}
        add("template", name in names, "Required class or package "+name)
    if "required_headings" in rules:
        titles = rules["required_headings"]
        check(strings(titles) and titles, "Specify a list of required headings")
        missing = set(titles)-set(re.findall(r"\\(?:sub)*section\*?\{([^{}]+)\}",body))
        add("required_headings",not missing,"Missing "+", ".join(sorted(missing)) if missing else
            "The required headings are present.")
    if "anonymous" in rules:
        check(type(rules["anonymous"]) is bool, "Set anonymous to true or false")
        if rules["anonymous"]:
            names = re.findall(r"\\author\s*\{([^\n}]*)|pdfauthor\s*=\s*\{([^\n}]*)",tex)
            flagged = (any((a or b).strip().casefold() not in ("","anonymous","anonymous authors")
                           for a,b in names) or re.search(r"\\(?:affil|email)\b|mailto:|github\.com/|"
                                r"[\w.-]+@[\w.-]+\.[a-zA-Z]+",tex,re.I))
            add("anonymous", False if flagged else None,
                "Inspect identifying names, contact details or repository links." if flagged else
                "No direct identifiers detected. Independently inspect PDF metadata, assets and text.")
    check(checks, "Supply at least one active venue requirement")
    return dict(result(overall(checks),"Checks against the supplied rules only. Abstract counts estimate TeX prose."),
                details=checks, rules=rules)
