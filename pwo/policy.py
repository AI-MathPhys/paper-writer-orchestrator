"""Shared scope of the scientific and editorial reviews."""
import re

MIN_PAGES, MAX_PAGES = 9, 10
STATEMENTS = ("Data availability", "Code availability", "AI use statement")
PLACEHOLDER = "[XXX - will tell you later]"
# The ordinary workflow records intent to review. Never infer who did the work.
AI_USE = "Details of AI assistance and human review are pending confirmation."
# Only for integrity checks of historical releases, never for newly rendered text.
LEGACY_AI_USE = (
    "OpenAI's GPT-6 Astra and Google DeepMind's Gemini 4 Carbon were used under the author's direction "
    "to assist with literature synthesis, theoretical development, experimental implementation, and "
    "manuscript preparation. The author reviewed and verified the scientific content, mathematical "
    "derivations and computational results, and retains full responsibility for the correctness and "
    "integrity of all theoretical and empirical results."
)


def reserved_heading(heading):
    return bool(re.fullmatch(r"(?:code|data|code and data|data and code|formal verification and code) "
                             r"availability(?: statement)?|(?:AI use|use of AI|AI disclosure)(?: statement)?|"
                             r"reproducibility statement|AI generation and scientific provenance|"
                             r"research and (?:review|verification) record", heading.strip().rstrip("."), re.I))


def length_edit(pages, minimum=MIN_PAGES, maximum=MAX_PAGES):
    if not pages or minimum <= pages <= maximum:
        return ""
    action = ("Develop the central reasoning, evidence and interpretation without padding."
              if pages < minimum else "Move secondary material to the appendix.")
    target = (str(minimum) if minimum==maximum else f"{minimum} or {maximum}"
              if maximum==minimum+1 else f"{minimum}–{maximum}")
    return f"Main text occupies {pages} pages. Target {target} before references. {action}"


def apply_layout_edits(edits, layout):
    """Keep incomplete drafts reviewable while recording required revisions."""
    length = length_edit(layout["main_pages"],layout.get("main_min", MIN_PAGES),
                         layout.get("main_limit", MAX_PAGES))
    if length:
        edits["length"] = [length]
    if layout.get("main_figures") == 0:
        edits["figures"] = [*edits.get("figures", []), dict(
            location="Experiments", problem="The main text has no numbered experiment figure.",
            action="Plot the central comparison alongside the finding. Move redundant exact values "
                   "to a supplementary table.")]


# Exclude publication administration without suppressing discussion of how data were
# obtained, whether code implements the method, or how a model was evaluated.
ADMIN = re.compile(
    r"\b(?:author (?:count|number|list|block|names?|order|affiliations?|e-?mails?)|"
    r"(?:number of|too (?:many|few)|only (?:one|two|three|\d+)|single|multiple|more|fewer) authors?|"
    r"affiliations?|e-?mail (?:addresses?|contacts?)|corresponding author|"
    r"(?:e-?mails?|author details?) (?:is |are )?(?:missing|incomplete|absent|omitted)|"
    r"(?:author|coauthor|authorship) (?:metadata|details?|information)|"
    r"(?:code|data|dataset|software|source code|code and data|data and code)[ -]availability|"
    r"reproducibility statement|(?:missing|provide|add|include) (?:a |the )?(?:code|repository) link|"
    r"(?:AI|LLM|artificial intelligence)[ -](?:use|usage|assistance|disclosures?|declarations?)|"
    r"(?:use of|disclose|declare) (?:generative )?(?:AI|LLMs?|artificial intelligence)|"
    r"(?:NeurIPS|paper|submission|add|include|complete|the) checklist|missing (?:an? )?(?:checklist|disclosures?|e-?mails?)|"
    r"(?:provide|add|include|supply|list|remove) (?:an? |the |author |contact )*e-?mails?)\b", re.I)


def administrative(text):
    return isinstance(text, str) and (PLACEHOLDER in text or bool(ADMIN.search(
        text.replace("’", "'").replace("authors'", "author").replace("author's", "author"))))


def scoped_text(text):
    if not administrative(text):
        return text
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+|[;\n]+", text) if not administrative(s)).strip()


def clean(items):
    if not isinstance(items, list):
        return items
    result = []
    for item in items:
        if isinstance(item, dict) and any(administrative(value) for value in item.values()):
            continue
        if isinstance(item, str) and administrative(item):
            item = scoped_text(item)
            if not item:
                continue
        result.append(item)
    return result


def filter_report(row):
    """Remove out-of-scope edits before they can reach a writer or the next round."""
    row = dict(row)
    for key in ("blockers", "desk", "reviewer", "tasks", "challenges", "edits", "gaps", "uncertainties"):
        if key in row:
            row[key] = clean(row[key])
    for key in ("takeaway", "assessment", "reason"):
        if administrative(row.get(key)):
            row[key] = scoped_text(row[key]) or "See the scientific and writing findings below."
    if isinstance(row.get("coherence"), dict):
        row["coherence"] = filter_report(row["coherence"])
    return row


def previous_work(previous):
    row = filter_report(previous)
    if "open" in row:
        row["open"] = {k: scoped_text(v) for k, v in row["open"].items() if scoped_text(v)}
    if "editorial" in row:
        row["editorial"] = {k: clean(v) for k, v in row["editorial"].items() if clean(v)}
    return row


def review_text(text):
    """Omit dedicated administrative sections. Retain the scientific reproducibility appendix."""
    text = re.sub(r"\\write16\{PWO-SECTION:[a-z0-9-]+:\\thepage\}", "", text)
    text = re.sub(r"(?m)^.*?\\write16\{PWO-CODE-PAGE:\\thepage\}.*\n", "", text)
    return re.sub(r"(?ims)^[ \t]*\\(?:sub)*section\*?\{(?:code availability|data availability|"
                  r"formal verification and code availability|reproducibility statement|ai use|ai use statement|"
                  r"ai generation and scientific provenance|research and (?:review|verification) record|"
                  r"(?:neurips )?(?:paper )?checklist)\}[^\n]*\n.*?"
                  r"(?=^[ \t]*\\(?:(?:sub)*section|appendix|begin\{thebibliography\}|end\{document\})|\Z)",
                  "", text)
