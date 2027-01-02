"""Bounded, pre-freeze visual review of the typeset manuscript."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .common import Stop, check, clean_env, digest, nonempty, strings, write
from . import lengths

BATCH = 5
MAX_PASSES = 2
MAX_WRITERS = 6
REVISION = (
    "Return revised paragraphs for this section alone. Use layout_feedback and the rendered pages. "
    "Prefer local cuts or paragraph reflow. Preserve meaning, limitations, all numbers, citations, "
    "math, claim IDs and display markers in order. Never add evidence, padding, formatting commands "
    "or references to the editing process. Return the original text if a safe fix is impossible."
)
PROTECTED = re.compile(r"\$\$[^$]*\$\$|\$[^$]*\$|\{\{[^{}]*\}\}|\[\[.*?\]\]|\[@[^]]+\]|\[fig:\d+\]|"
                       r"\\[a-zA-Z]+|[-+−]?\d+(?:[.,]\d+)*%?")


def preserve(before, after):
    check(strings(after) and after, "Missing revised paragraphs")
    check(PROTECTED.findall(" ".join(before)) == PROTECTED.findall(" ".join(after)),
          "Layout edit changed protected scientific content")
    from .revision_science import assert_preserved
    assert_preserved(" ".join(before)," ".join(after))


def journal_judge(session):
    if session.mode != "example":
        return lambda task, pages: session.ask("layout", task, model="astra", image=pages)


def ml_overflow(record, budget):
    """Never strand a compiled ML draft at the hard gate without a targeted repair attempt."""
    issues = record["issues"]
    if any("Graphical abstract" in error for error in record["errors"]):
        opening = record.get("displays",{}).get("opening")
        reason = "The graphical abstract shifted off the title page."
        if opening and not any(i.get("display")=="opening" for i in issues):
            issues.insert(0, dict(page=opening["page"],display="opening",action="figure",reason=reason,
                instruction="Use compact spacing while preserving readable labels and the captionless design."))
        if not any(i.get("section") == "abstract" and i["action"] == "tighten" for i in issues):
            issues.insert(0, dict(page=1, section="abstract", action="tighten",reason=reason,
                instruction="Recover a few lines in the abstract. Preserve the novelty, scope and consequence."))
    count = budget["main_pages"]
    if count <= budget["target_pages"][1] or any(
            i["action"] == "tighten" and i["section"] not in ("abstract","outlook")
            and not i["section"].startswith("appendix-") for i in issues):
        return
    choices = [k for k in budget["sections"] if k in record["spans"] and
               (k in ("introduction","methods") or k.startswith("finding-"))]
    for key in sorted(choices, key=lambda k:budget["sections"][k]["words"], reverse=True)[:2]:
        if budget["sections"][key]["words"] >= 150:
            issues.append(dict(page=record["spans"][key][0], section=key, action="tighten",
                reason=f"The main text occupies {count} pages including displays.",
                instruction="Look for repeated setup or interpretation. Cut up to a fifth only if redundant. "
                            "Keep every essential comparison and qualification."))


def ranges(starts, last, main_end=None, supplement=()):
    """Adjacent sections may share a page. Do not assign the intervening bibliography."""
    ordered = sorted(starts, key=starts.get)
    spans = {}
    for i, key in enumerate(ordered):
        end = starts[ordered[i+1]] if i+1 < len(ordered) else last
        if main_end and key not in supplement:
            end = min(end, main_end)
        spans[key] = [starts[key], min(end, last)]
    return spans


def validate(reply, task):
    check(isinstance(reply, dict) and reply.get("pages") == list(task["pages"]), "Layout reviewer missed pages")
    issues = reply.get("issues")
    check(isinstance(issues, list) and len(issues) <= 6, "Invalid layout review")
    for issue in issues:
        check(isinstance(issue, dict) and type(issue.get("page")) is int and issue["page"] in task["pages"]
              and all(nonempty(issue.get(k)) and len(issue[k]) <= 1500 for k in ("reason", "instruction")),
              f"Layout finding needs a supplied page number and a local correction "
              f"(page={issue.get('page') if isinstance(issue, dict) else None!r}, "
              f"reason_len={len(issue['reason']) if isinstance(issue, dict) and isinstance(issue.get('reason'), str) else None}, "
              f"instruction_len={len(issue['instruction']) if isinstance(issue, dict) and isinstance(issue.get('instruction'), str) else None})")
        if "display" in issue:
            key = issue["display"]
            item = task.get("displays", {}).get(key) if isinstance(key, str) else None
            check(item and item["page"] == issue["page"] and "section" not in issue and
                  (issue.get("action") in (item["kind"], "manual") or
                   (issue.get("action") == "caption" and key != "opening")),
                  "Use the exact display ID, page and kind, or caption for a captioned display")
        else:
            check(issue.get("section") in task["pages"][issue["page"]]
                  and issue.get("action") in ("tighten", "clarify", "reflow", "manual"),
                  "Use a section ID on this page and a prose action")
    return issues


def inspect(folder, view, judge, temp):
    pdf = folder/"main.pdf"
    check(shutil.which("pdftoppm"), "Install Poppler pdftoppm for rendered page review")
    subprocess.run(["pdftoppm", "-png", "-scale-to", "1150", str(pdf.resolve()), str(temp/"page")],
                   check=True, capture_output=True, timeout=300, env=clean_env())
    images = {int(p.stem.split("-")[-1]): p for p in temp.glob("page-*.png")}
    check(images and set(images) == set(range(1, len(images)+1)), "Incomplete PDF rasterization")
    spans = ranges(view["starts"], view.get("end") or len(images), view.get("main_end"),
                   view.get("supplement", ()))
    check(spans and all(1 <= a <= b <= len(images) for a,b in spans.values()), "Invalid PDF section map")
    owners = {i:[key for key,(a,b) in spans.items() if a <= i <= b] for i in sorted(images)}
    displays = view.get("displays", {})
    landings = {d["page"] for d in displays.values()}
    check(landings <= images.keys(), "Display page outside the PDF")
    pages = [i for i in owners if owners[i] or i in landings]
    record = dict(pdf_sha256=digest(pdf), page_count=len(images), spans=spans, displays=displays,
                  page_sha256={i:digest(images[i]) for i in pages}, reviewed_pages=[],
                  issues=[], errors=view.get("errors", []), warnings=view.get("warnings", [])[:8])
    budget = view["budget"]
    record["track"] = budget["track"]
    record.update({k:budget[k] for k in ("main_pages","body_words","counted_words") if k in budget})
    if budget["track"] == "machine-learning":
        low, high = budget["target_pages"]
        record["page_distance"] = max(0, low-budget["main_pages"], budget["main_pages"]-high)
    if judge:
        chunks = [pages[i:i+BATCH] for i in range(0, len(pages), BATCH)]

        def inspect_chunk(chunk):
            task = dict(pages={n:owners[n] for n in chunk}, budget=budget,
                        displays={k:v for k,v in displays.items() if v["page"] in chunk},
                        warnings=record["warnings"], errors=record["errors"])
            batch = tuple(images[n] for n in chunk)
            reply = judge(task, batch)
            try:
                issues = validate(reply, task)
            except Stop as error:
                issues = validate(judge(dict(task, correction=str(error)), batch), task)
            return chunk, issues

        if len(chunks) > 1:
            with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as pool:
                chunk_results = list(pool.map(inspect_chunk, chunks))
        else:
            chunk_results = [inspect_chunk(c) for c in chunks]
        for chunk, issues in chunk_results:
            record["issues"].extend(issues)
            record["reviewed_pages"].extend(chunk)
        for key in view.get("oversized", []):
            item = displays[key]
            if not any(i.get("display")==key and i["action"]==item["kind"] for i in record["issues"]):
                record["issues"].append(dict(display=key,page=item["page"],action=item["kind"],
                    reason="The typeset display exceeds the available width.",
                    instruction="Wrap labels and reduce column spacing without shrinking the type."))
        if record["errors"] and budget["track"] == "machine-learning":
            ml_overflow(record,budget)
    return record, images


def score(record):
    return (len(record["errors"]), record.get("page_distance",0),
            sum(issue["action"] == "manual" for issue in record["issues"]), len(record["issues"]),
            len(record["warnings"]))


def refine(folder, state, preview, judge, revise, repair=None, *, parallel_sections=False):
    """Compare rendered trials. A display veto prevents selection, even on a cleaner page."""
    report = folder.parent/"layout-review.json"
    history, seen = [], set()
    modified = {}
    best = None
    for attempt in range(MAX_PASSES + 1):
        try:
            view = preview(state)
        except Stop as error:
            if best is None:
                raise
            history[-1]["compile_failure"] = str(error)[:400]
            status = "invalid-revision"
            break
        if not view:  # No typeset output in a text-only pipeline.
            return state, []
        with tempfile.TemporaryDirectory() as tmp:
            record, images = inspect(folder, view, judge, Path(tmp))
            approved = not modified or repair.review(state, modified, record, images)
            history.append(record)
            current = len(history)-1
            print(f"[layout] pass {attempt+1}, {len(record['issues'])} issues, "
                  f"{len(record.get('reviewed_pages', []))} pages visually reviewed", flush=True)
            visual = tuple(record["page_sha256"].values())
            if best is None or (approved and visual not in seen and score(record) < score(history[best])):
                best, selected = current, state
            write(report, dict(status="in-progress", passes=history, selected=best))
            if not judge:
                status = "measured-only"
                break
            if visual in seen or (approved and score(record) > score(history[best])):
                status = "stalled"
                break
            if not record["issues"] and not record["errors"]:
                status = "clear"
                break
            if not revise:
                status = "review-only"
                break
            if attempt == MAX_PASSES:
                status = "pass-limit"
                break
            seen.add(visual)
            jobs, visual_jobs = {}, {}
            for issue in record["issues"]:
                if issue["action"] != "manual":
                    if "display" in issue:
                        visual_jobs.setdefault(issue["display"], []).append(issue)
                    else:
                        jobs.setdefault(issue["section"], []).append(issue)
            if not jobs and not (visual_jobs and repair):
                status = "editorial-review"
                break
            changed = []
            record.update(changed=changed, rejected={})
            trial = deepcopy(state)
            if visual_jobs and repair:
                edits = repair.revise(trial, visual_jobs, record, images, attempt+1)
                modified.update(edits)
                changed.extend(edits)
            selected_jobs = list(jobs.items())[:MAX_WRITERS]

            def run_section(item):
                key, issues = item
                relevant = sorted({issue["page"] for issue in issues})[:BATCH]
                feedback = dict(instructions=REVISION, pages=relevant, issues=issues, pass_number=attempt+1)
                print(f"[layout] revising {key} on pages {relevant}", flush=True)
                try:
                    return key, bool(revise(trial, key, feedback, tuple(images[n] for n in relevant))), None
                except (KeyError, ValueError, TypeError) as error:
                    return key, False, type(error).__name__
                except UnsafeEdit as error:
                    return key, False, str(error)

            if parallel_sections and len(selected_jobs) > 1:
                with ThreadPoolExecutor(max_workers=min(4, len(selected_jobs))) as pool:
                    section_results = list(pool.map(run_section, selected_jobs))
            else:
                section_results = [run_section(item) for item in selected_jobs]
            for key, ok, err in section_results:
                if err is not None:
                    record["rejected"][key] = err
                elif ok:
                    changed.append(key)
            if not changed:
                status = "no-safe-change"
                break
            state = trial
    chosen = history[best]
    if state is not selected:
        # Restore all derived files as well as the accepted source. TeX PDF timestamps can differ.
        view = preview(selected)
        with tempfile.TemporaryDirectory() as tmp:
            restored, _ = inspect(folder, view, None, Path(tmp))
        check(restored["page_sha256"] == chosen["page_sha256"], "Restored layout changed")
        chosen["pdf_sha256"] = restored["pdf_sha256"]
    outstanding = [f"Page {v['page']} ({v.get('display') or v.get('section')}) — {v['reason']} {v['instruction']}"
                   for v in chosen["issues"]]
    write(report, dict(status=status, selected=best, passes=history, outstanding=outstanding))
    check(not chosen["errors"], " ".join(chosen["errors"]))
    return selected, outstanding


class UnsafeEdit(Stop):
    """Reject one unsafe revision without swallowing provider or transport failures."""


def validate_edit(checker, *args):
    try:
        return checker(*args)
    except Stop as error:
        raise UnsafeEdit(str(error)) from error


def ml_edit(draft, key, feedback, request, article=None, *, lock=None):
    """Expose only editable prose, never display definitions or a modifiable claim ledger."""
    from .editorial import validate as validate_draft
    guard = lock if lock is not None else nullcontext()
    with guard:
        slots = {"abstract": (draft, "abstract"), "outlook": (draft["sections"][3], "outlook"),
                 "contribution": (draft["sections"][0], "contribution")}
        for group, nodes in (("main", draft["sections"]), ("appendix", draft["appendix"])):
            for i, block in enumerate(nodes, 1):
                location = f"{group} {i}"
                slots[lengths.ml_key(location)] = (block, "paragraphs")
                for j, child in enumerate(block.get("subsections", []), 1):
                    slots[lengths.ml_key(f"{location}.{j}")] = (child, "paragraphs")
        node, field = slots[key]
        original = deepcopy(node[field])
        heading = node.get("heading", key)
    previous = [original] if isinstance(original, str) else original
    reply = request(dict(section=key, previous=previous, layout_feedback=feedback,
                         heading=heading,
                         guidance=lengths.ml_guide(article["main_pages"]) if article else lengths.ML_GUIDE))
    after = reply["paragraphs"]
    validate_edit(preserve, previous, after)
    if after == previous:
        return False
    if isinstance(original, str) and len(after) != 1:
        raise UnsafeEdit("Expected one paragraph")
    with guard:
        node[field] = after[0] if isinstance(original, str) else after
        try:
            validate_edit(validate_draft, draft)
        except Exception:
            node[field] = original
            raise
    return True
