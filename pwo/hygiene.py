"""Deterministic pre-audit hygiene, self-containment and figure typography checks."""
import math
from pathlib import Path
import re
import zlib

from . import lengths, tone
from .embedded import ASSET
from .venue import FAIL, PASS, UNKNOWN, result

_SKIP_TEX = re.compile(
    r"(?<!\\)%[^\n]*"
    r"|\\iffalse\b.*?\\fi\b"
    r"|\\begin\{(thebibliography|verbatim\*?|lstlisting|minted|tikzpicture|"
    r"equation\*?|align\*?|gather\*?|displaymath|math)\}.*?\\end\{\1\}"
    r"|\\section\*?\{(?:Code availability|Data availability|AI use statement|"
    r"AI generation and scientific provenance|References)\}.*?(?=\\section\*?\{|\\appendix\b|\\end\{document\}|\Z)"
    r"|\\(?:url|href|doi|path|label|ref|eqref|Cref|cref|cite[pt]?|includegraphics|hypersetup)\*?(?:\[[^\]]*\])*\{[^{}]*\}"
    r"|\\verb\*?([^\s\w])[^\n]*?\2"
    r"|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\\)\$\$.*?\$\$|(?<!\\)\$(?:\\\$|[^$])*(?<!\\)\$",
    re.S | re.I,
)

_ARTIFACT_PATTERNS = (
    ("internal-file", re.compile(r"(?<![A-Za-z0-9_/\\-])([A-Za-z0-9_-]{2,64}\.(?:csv|py|json|jsonl|npz|npy|parquet|pkl|tsv))\b")),
    ("workflow-label", re.compile(r"\b(Phase\s+\d+|Master\s+\d+|FLAGSHIP\s+RESULT|draft-\d+|round-\d+|prompt\s+template)\b")),
    ("audit-meta", re.compile(r"\b(independent\s+audit\s+(?:report|log|pass)|LLM\s+referee|orchestrator\s+round)\b", re.I)),
    ("raw-url", re.compile(r"(https?://[^\s}\]]+)")),
)

_HEADING_OR_CAPTION = re.compile(
    r"\\(?:(?:sub)*section|paragraph|caption)\*?(?:\[[^\]]*\])?\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}",
    re.S,
)
_NEED_NOT = re.compile(r"\bneed\s+not\b", re.I)


def _prose_body(tex):
    text = ASSET.sub("", tex)
    if r"\begin{document}" in text:
        text = text.split(r"\begin{document}", 1)[1]
    if r"\end{document}" in text:
        text = text.split(r"\end{document}", 1)[0]
    return _SKIP_TEX.sub(" ", text)


def scan_artifacts(tex):
    """Detect leaked internal filenames, workflow phase labels, or raw inline URLs in prose."""
    prose = _prose_body(tex)
    findings = []
    seen = set()
    for kind, pattern in _ARTIFACT_PATTERNS:
        for match in pattern.finditer(prose):
            token = match.group(1)
            key = (kind, token.casefold())
            if key in seen:
                continue
            seen.add(key)
            findings.append(dict(kind=kind, token=token,
                                 message=f"Remove leaked internal artifact or URL ({kind}: {token!r}) from manuscript prose."))
    return findings


def scan_tics(tex):
    """Detect recurring stylistic tics (excessive 'need not' density, rhetorical '?' in headings/captions)."""
    advisories = []
    prose = _prose_body(tex)
    word_count = max(len(re.findall(r"[A-Za-z]+", prose)), 1)
    need_not_count = len(_NEED_NOT.findall(prose))
    density = need_not_count * 1000.0 / word_count
    if need_not_count >= 5 and density > 1.5:
        advisories.append(
            f"High 'need not' phrasing density ({need_not_count} occurrences, {density:.1f}/1000 words); vary negative constructions."
        )
    body = ASSET.sub("", tex)
    if r"\begin{document}" in body:
        body = body.split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
    for match in _HEADING_OR_CAPTION.finditer(body):
        fragment = match.group(1)
        plain = re.sub(r"\$(?:\\\$|[^$])*\$|\\[a-zA-Z]+", " ", fragment)
        if "?" in plain:
            advisories.append(f"Replace question mark in heading or caption with declarative phrasing: {' '.join(fragment.split())[:100]!r}.")
    return dict(need_not_count=need_not_count, need_not_per_1k=round(density, 2), advisories=advisories)


def scan_em_dashes(tex, *, abstract=None):
    """Detect forbidden em dashes (—, ---, or \\textemdash) in manuscript prose or abstract."""
    hits = []
    prose = _prose_body(tex)
    for line_no, snippet in tone.em_dashes(prose):
        hits.append(dict(location=f"body line {line_no}", snippet=snippet,
                         message=f"[P1] Remove em dash in manuscript prose: {snippet!r}. Use commas, parentheses, colons, or separate sentences."))
    if abstract:
        for _, snippet in tone.em_dashes(abstract):
            msg = f"[P1] Remove em dash in abstract: {snippet!r}. Use commas, parentheses, colons, or separate sentences."
            if not any(h["snippet"] == snippet for h in hits):
                hits.append(dict(location="abstract", snippet=snippet, message=msg))
    return hits


def check_abstract_length(abstract, *, band=tuple(lengths.MATH["abstract"]),
                          tighten_above=lengths.ABSTRACT_TIGHTEN, max_words=lengths.ABSTRACT_MAX):
    """Check abstract conciseness: target 110–165, P1 tightening blocker for 176–200, P0 above 200."""
    count = lengths.abstract_words(abstract or "")
    low, high = band
    advisory, blocker, severity = "", "", None
    if count and count < low:
        advisory = f"Abstract is short ({count} words; target {low}–{high} words)."
        severity = "P2"
    elif count > max_words:
        blocker = (f"[P0] Abstract exceeds hard limit of {max_words} words ({count} words; "
                   f"target {low}–{high}). Trim to <= {high} words.")
        severity = "P0"
    elif count > tighten_above:
        blocker = (f"[P1] Abstract exceeds {tighten_above} words ({count} words; target {low}–{high}, "
                   f"hard limit {max_words}). Tighten by compressing or cutting secondary clauses "
                   "while preserving key hypotheses.")
        severity = "P1"
    elif count > high:
        advisory = f"Abstract is slightly long ({count} words; target {low}–{high}, tighten above {tighten_above})."
        severity = "P2"
    return dict(words=count, band=list(band), tighten_above=tighten_above, max_words=max_words,
                ok=not (advisory or blocker), severity=severity, advisory=advisory, blocker=blocker)


def check_appendix_definitions(plan, claims):
    """Flag any main-body claim that depends on or references a definition/assumption placed in an appendix."""
    if not isinstance(plan, dict) or not isinstance(claims, dict):
        return []
    appendix_defs = {
        key for sec in plan.get("appendices", []) for key in sec.get("claims", [])
        if key in claims and claims[key].get("kind") in ("definition", "assumption")
    }
    if not appendix_defs:
        return []
    body_claims = [key for sec in plan.get("sections", []) for key in sec.get("claims", []) if key in claims]
    issues = []
    for key in body_claims:
        c = claims[key]
        refs = set(c.get("depends", [])) | set(re.findall(r"\[\[([a-z][a-z0-9_]*)\]\]",
                                                          (c.get("statement") or "") + " " + (c.get("proof") or "")))
        bad = sorted(refs & appendix_defs)
        if bad:
            issues.append(
                f"Main-body claim [[{key}]] relies on appendix-placed definition/assumption(s) "
                + ", ".join(f"[[{b}]]" for b in bad) + ". Move essential definitions into the main text."
            )
    return issues


def _pdf_stream_font_sizes(data):
    """Best-effort pure-Python extraction of PDF text font sizes (Tf * Tm scale) from uncompressed/Flate streams."""
    sizes = []
    streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, flags=re.S)
    for raw in streams:
        chunk = raw
        try:
            chunk = zlib.decompress(raw)
        except zlib.error:
            pass
        text = chunk.decode("latin1", errors="ignore")
        if "Tf" not in text:
            continue
        scale = 1.0
        cur_tf = None
        for line in text.splitlines():
            tm = re.search(r"([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+[+-]?\d*\.?\d+\s+[+-]?\d*\.?\d+\s+Tm\b", line)
            if tm:
                a, b, c, d = map(float, tm.groups())
                scale = math.hypot(c, d) or math.hypot(a, b) or 1.0
            tf = re.search(r"/[A-Za-z0-9_+-]+\s+([+-]?\d*\.?\d+)\s+Tf\b", line)
            if tf:
                cur_tf = abs(float(tf.group(1)))
            if cur_tf is not None and re.search(r"\b(?:Tj|TJ)\b", line):
                effective = cur_tf * scale
                if 1.0 <= effective <= 72.0:
                    sizes.append(round(effective, 2))
    return sizes


def check_pdf_figure_fonts(pdf_path, *, min_pt=5.8, caption_pt=9.0, min_ratio=0.62):
    """Inspect rendered glyph sizes in a figure PDF using PyMuPDF when available, or PDF text streams."""
    path = Path(pdf_path)
    if not path.is_file():
        return result(UNKNOWN, f"Figure PDF not found: {path.name}")
    sizes = []
    method = "stream"
    try:
        import fitz  # type: ignore
        method = "pymupdf"
        with fitz.open(path) as doc:
            for page in doc:
                for block in page.get_text("dict").get("blocks", []):
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            if str(span.get("text", "")).strip():
                                sz = float(span.get("size", 0))
                                if sz > 0:
                                    sizes.append(round(sz, 2))
    except ImportError:
        sizes = _pdf_stream_font_sizes(path.read_bytes())
    except Exception as exc:
        return result(UNKNOWN, f"Could not inspect fonts in {path.name}: {exc}")
    if not sizes:
        return dict(result(UNKNOWN, f"No inspectable text spans found in {path.name} (PyMuPDF not installed or outlined glyphs)."),
                    method=method)
    sizes.sort()
    smallest = sizes[0]
    median = sizes[len(sizes) // 2]
    floor = max(min_pt, round(caption_pt * min_ratio, 2))
    status = FAIL if smallest < floor else PASS
    msg = (f"{path.name}: smallest rendered glyph is {smallest:.1f} pt (median {median:.1f} pt; floor {floor:.1f} pt)."
           if status == FAIL else
           f"{path.name}: rendered glyphs {smallest:.1f}–{sizes[-1]:.1f} pt (median {median:.1f} pt).")
    return dict(result(status, msg), method=method, min_pt=smallest, median_pt=median, spans=len(sizes))


def audit(tex, *, abstract=None, plan=None, claims=None, figure_pdfs=()):
    """Run all deterministic hygiene, self-containment and figure typography checks."""
    artifacts = scan_artifacts(tex)
    tics = scan_tics(tex)
    em_dash_hits = scan_em_dashes(tex, abstract=abstract)
    blockers = [item["message"] for item in artifacts] + [item["message"] for item in em_dash_hits]
    advisories = list(tics["advisories"])
    if plan and claims:
        blockers.extend(check_appendix_definitions(plan, claims))
    abstract_info = None
    if abstract is not None:
        abstract_info = check_abstract_length(abstract)
        if abstract_info["blocker"]:
            blockers.append(abstract_info["blocker"])
        elif abstract_info["advisory"]:
            advisories.append(abstract_info["advisory"])
    font_checks = {}
    for pdf in figure_pdfs or ():
        path = Path(pdf)
        check_row = check_pdf_figure_fonts(path)
        font_checks[path.name] = check_row
        if check_row["status"] == FAIL:
            blockers.append(check_row["reason"])
    status = FAIL if blockers else ("WARN" if advisories else PASS)
    return dict(
        status=status,
        blockers=blockers,
        advisories=advisories,
        artifacts=artifacts,
        metrics=dict(
            need_not_count=tics["need_not_count"],
            need_not_per_1k=tics["need_not_per_1k"],
            em_dash_count=len(em_dash_hits),
            abstract=abstract_info,
        ),
        figure_fonts=font_checks,
    )
