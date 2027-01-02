"""Explicit P0/P1/P2 severity triage for manuscript review and release governance."""
import re

P0 = "P0"
P1 = "P1"
P2 = "P2"
ORDER = (P0, P1, P2)
LABELS = {P0: "BLOCKING", P1: "LOCAL_EDIT", P2: "ADVISORY"}

_PREFIX = re.compile(r"^\s*(?:\[(P[012]|BLOCKING|LOCAL_EDIT|ADVISORY)\]|(P[012]|BLOCKING|LOCAL_EDIT|ADVISORY)\s*:)\s*", re.I)
_HARD_SOURCES = frozenset({"rigor", "physics", "novelty", "lean", "hygiene", "compile", "overflow", "citations", "unresolved", "coverage"})
_ADVISORY_SOURCES = frozenset({"hygiene-advisory", "advisory"})
_PROMOTE_P0 = re.compile(
    r"\b(false|incorrect|invalid|counterexample|contradict\w*|unsupported|overclaim|missing\s+hypothes\w*|"
    r"broken|undefined|unproved|unproven|citation|overflow\w*|overfull|missing\s+proof|sign\s+error|math\s+error)\b",
    re.I,
)
_DEMOTE_P2 = re.compile(
    r"\b(optional(?:ly)?|stylistic(?:ally)?|minor\s+(?:preference|suggestion|nit)|consider\s+(?:adding|rewording)|"
    r"advisory\s+only|nice\s+to\s+have)\b",
    re.I,
)
_UNRESOLVED_ADVISORY = re.compile(
    r"\b(?:httperror|paywall\w*|published[- ]edition\s+verification|"
    r"out[- ]of[- ]scope|beyond\s+the\s+scope|outside\s+(?:the\s+)?scope|"
    r"future\s+work|companion\s+paper|follow[- ]up\s+(?:paper|study|work))\b"
    r"|(?=\b(?:unavailable|inaccessible|unobtainable)\b).*?\b(?:edition\w*|pdf\w*|journal\w*|paper\w*|"
    r"monograph\w*|book\w*|source\w*|copy|copies|archive\w*|full[- ]text|historical|published|doi|external|article\w*)\b"
    r"|\b(?:edition\w*|pdf\w*|journal\w*|paper\w*|monograph\w*|book\w*|source\w*|copy|copies|archive\w*|"
    r"full[- ]text|historical|published|doi|external|article\w*)\b.*?\b(?:unavailable|inaccessible|unobtainable)\b",
    re.I | re.S,
)
_UNRESOLVED_HARD = re.compile(
    r"\b(false|incorrect|invalid|counterexample|contradict\w*|unsupported|overclaim|missing\s+hypothes\w*|"
    r"broken|undefined|unproved|unproven|overflow\w*|overfull|missing\s+proof|sign\s+error|math\s+error|"
    r"missing\s+citation|unknown\s+citation|broken\s+citation|fabricated\s+citation)\b",
    re.I,
)


def _normalize_level(token):
    up = token.upper()
    if up in (P0, "BLOCKING"):
        return P0
    if up in (P1, "LOCAL_EDIT"):
        return P1
    return P2


def parse(item, *, source="general"):
    """Classify a string or structured review task into P0 (blocking), P1 (local edit), or P2 (advisory)."""
    if isinstance(item, dict):
        text = str(item.get("text", "")).strip()
        src = str(item.get("source") or source)
        explicit = item.get("severity")
        if explicit and str(explicit).upper() in (P0, P1, P2, "BLOCKING", "LOCAL_EDIT", "ADVISORY"):
            level = _normalize_level(str(explicit))
            return dict(severity=level, label=LABELS[level], source=src, text=text)
    else:
        text = str(item).strip()
        src = source
    match = _PREFIX.match(text)
    if match:
        level = _normalize_level(match.group(1) or match.group(2))
        clean = text[match.end():].strip() or text
        return dict(severity=level, label=LABELS[level], source=src, text=clean)
    if src in _ADVISORY_SOURCES:
        level = P2
    elif src == "unresolved" and _UNRESOLVED_ADVISORY.search(text) and not _UNRESOLVED_HARD.search(text):
        level = P2
    elif src in _HARD_SOURCES:
        level = P2 if _DEMOTE_P2.search(text) and not _PROMOTE_P0.search(text) else P0
    else:
        if _PROMOTE_P0.search(text):
            level = P0
        elif _DEMOTE_P2.search(text):
            level = P2
        else:
            level = P1
    return dict(severity=level, label=LABELS[level], source=src, text=text)


def triage(entries):
    """Deduplicate classified issues keeping the strictest severity per unique text."""
    best = {}
    order = []
    for entry in entries:
        if isinstance(entry, tuple) and len(entry) == 2:
            src, raw = entry
            row = parse(raw, source=src)
        else:
            row = parse(entry)
        if not row["text"]:
            continue
        key = " ".join(row["text"].split()).casefold()
        if key not in best:
            best[key] = row
            order.append(key)
        elif ORDER.index(row["severity"]) < ORDER.index(best[key]["severity"]):
            best[key] = row
    items = [best[k] for k in order]
    p0 = [r["text"] for r in items if r["severity"] == P0]
    p1 = [r["text"] for r in items if r["severity"] == P1]
    p2 = [r["text"] for r in items if r["severity"] == P2]
    return dict(p0=p0, p1=p1, p2=p2, items=items, blocking=[*p0, *p1], advisory=p2)
