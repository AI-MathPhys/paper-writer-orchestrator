"""Separate writing sessions, local critical readings and rendered figure checks."""
import re
import threading
from .. import agents, displays, hygiene, layout, lengths, tone
from ..common import Stop, check, nonempty, strings, write, read
from ..policy import reserved_heading
from . import render
from .engine import coauthor, parallel
from .research import RIGOROUS


def validate_plan(plan, claims):
    body, apps = plan["sections"], plan["appendices"]
    check(isinstance(body, list) and body and isinstance(apps, list) and type(plan["conclusion"]) is bool
          and all(nonempty(plan[k]) for k in ("title", "rationale", "notation")), "Incomplete outline")
    keywords = plan.get("keywords")
    check(strings(keywords) and keywords and all(not re.search(r"[\\$;\[\]{}\r\n]", k) for k in keywords),
          "Provide keywords as a nonempty list of plain phrases")
    check(not tone.has_em_dash(plan["title"]) and not any(tone.has_em_dash(k) for k in keywords),
          "Do not use em dashes in the title or keywords")
    seen = set()
    for s in body + apps:
        check(nonempty(s["heading"]) and nonempty(s["purpose"]) and strings(s["claims"]), "Incomplete section")
        check(not tone.has_em_dash(s["heading"]), "Do not use em dashes in section headings")
        check(not reserved_heading(s["heading"]), "Leave publication statements to the renderer")
        for key in s["claims"]:
            check(key in claims and key not in seen and set(claims[key]["depends"]) <= seen,
                  "Order the claims by their dependencies and place each once")
            seen.add(key)
    check(seen == claims.keys(), "Outline did not place all claims")
    central = plan.get("central_claims")
    check(strings(central) and central and len(set(central)) == len(central),
          "Identify the central proved claims by ID in central_claims")
    main = {k for s in body for k in s["claims"] if claims[k]["kind"] in RIGOROUS}
    check(set(central) <= main, "Keep each central claim and its complete proof in the body")


def reviewed(row):
    check(row["verdict"] in ("PASS", "REVISE") and nonempty(row["assessment"]) and nonempty(row["improvement"])
          and strings(row["edits"]) and bool(row["edits"]) == (row["verdict"] == "REVISE"),
          "Expected flow assessment, improvement and consistent required edits")
    return row


def split_existing(content):
    """Identify major journal sections without imposing an experimental-paper outline."""
    content = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", content, flags=re.S)
    content = re.sub(r"\\(?:bibliography\{[^{}]*\}|printbibliography\b)", "", content)
    content = re.sub(r"(?im)^[ \t]*(appendi(?:x|ces)(?: [A-Z](?:[.:] [^\n]+)?)?)[ \t]*$", r"## \1", content)
    content = re.sub(r"(?ims)^[ \t]*(?:#+ +)?references\s*$.*?(?=^\\appendix\b|"
                     r"^(?:#+ +)?appendi(?:x|ces)\b|\Z)", "", content)
    content = re.sub(r"\\begin\{abstract\}", "\n## Abstract\n", content)
    content = content.replace(r"\end{abstract}", "\n").replace(r"\appendix", "\n## Appendix\n")
    content = re.sub(r"\\section\*?\{([^{}]+)\}", r"\n## \1\n", content)
    content = re.sub(r"(?im)^[ \t]*abstract[.:]?[ \t]+(?=\S)", "## Abstract\n", content)
    content = re.split(r"(?im)^[ \t]*(?:\\begin\{thebibliography\}|\\bibliography\{|(?:#+ +)?references\s*$)", content)[0]
    parts = re.split(r"(?im)^[ \t]*(?:#{1,2} +|(?:\d{1,2}|[A-Z])\. +(?=[A-Z]))"
                     r"([^\n]{1,118})[ \t]*$|^[ \t]*(abstract|introduction|conclusions?|outlook|"
                     r"(?:interpretation and )?discussion|ai use statement|data availability|code availability|"
                     r"ai generation and scientific provenance|research and (?:review|verification) record)[. ]*$",
                     content)
    result = []
    appendix = False
    for i in range(1, len(parts), 3):
        heading = (parts[i] or parts[i+1]).strip()
        body = parts[i+2].strip()
        appendix |= heading.lower().startswith(("appendix", "appendices"))
        if reserved_heading(heading):
            continue
        kind = ("appendix" if appendix else "abstract" if heading.lower() == "abstract" else
                "introduction" if heading.lower().startswith("intro") else
                "conclusion" if re.search(r"conclusion|outlook|discussion|^interpretation$", heading, re.I)
                else "mathematics")
        if body:
            result.append((kind, heading, body))
    return result or [("mathematics", "Supplied text", content)]


def review_existing(session, packet):
    index = read(session.root / "intake/sources.json")["artifacts"]
    targets = {}
    for key, item in index.items():
        if item["kind"] != "document" or item.get("brief") or item.get("inventory"):
            continue
        path = (session.root / "inputs" / item["file"]).resolve()
        check(path.parent == session.root / "inputs", "Invalid article path")
        for i, (kind, heading, body) in enumerate(split_existing(path.read_text(encoding="utf8")), 1):
            estimate = lengths.line(lengths.words(body), lengths.MATH.get(kind))
            for j in range(0, len(body), 40000):
                targets[f"{key}-{i}-{kind}-{j//40000+1}"] = dict(kind=kind, heading=heading,
                    whole_section_estimate=estimate,
                    section=body[j:j+40000], question=packet["question"], references=packet["references"])
    check(targets, "Import an article with --source for local reviews")
    reviews = parallel(targets, lambda key: reviewed(session.ask("review", targets[key])))
    destination = session.root / "intake/section-reviews.json"
    write(destination, reviews)
    return dict(verdict="REVIEWED", output=str(destination))


def validate_unit(unit):
    paras = unit["paragraphs"]
    check(strings(paras) and paras, "Empty manuscript section")
    markers = []
    previous = None
    for p in paras:
        check(not tone.has_em_dash(p),
              "Do not use em dashes (— or ---) anywhere in manuscript text; use commas, parentheses, a colon, or separate sentences")
        result, heading = render.RESULT.fullmatch(p), render.HEADING.fullmatch(p)
        if result:
            markers.append(result[1])
        if heading:
            check(nonempty(heading[2]) and unit["kind"] != "abstract", "Use a short, plain heading")
            check(not reserved_heading(heading[2]), "Leave publication statements to the renderer")
        if result or heading:
            check(previous == "prose", "Explain the transition before each heading or result")
            previous = "marker"
        else:
            check(not p.lstrip().startswith("{{"), "Invalid marker or heading")
            prose = any(c.isalpha() for c in render.TOKENS.sub("", p))
            check(prose or previous != "marker", "Explain each heading or result in prose")
            previous = "prose" if prose else "formula"
    check(previous == "prose", "Close the section with an interpretation in prose")
    check(markers == unit["claims"], "Keep every assigned claim in the agreed position")
    if unit["kind"] == "abstract":
        check(len(paras) == 1 and not re.search(r"\[@|\[\[|\{\{", paras[0]), "Use a standalone abstract")
        wc = lengths.abstract_words(paras[0])
        check(wc <= lengths.ABSTRACT_MAX,
              f"Abstract is too long ({wc} words; hard limit {lengths.ABSTRACT_MAX}, target 110–165). "
              "Compress or cut elsewhere rather than appending so the abstract stays within 110–165 words.")


def _abstract_digest(units):
    """Compact body digest for abstract drafting: full intro/conclusion, framing for middle sections."""
    if not isinstance(units, list):
        return units
    digest = []
    for u in units:
        if not isinstance(u, dict) or u.get("kind") in ("introduction", "conclusion"):
            digest.append(u)
        else:
            paras = u.get("paragraphs") or []
            digest.append(dict(
                kind=u.get("kind", ""),
                heading=u.get("heading", ""),
                purpose=u.get("purpose", ""),
                opening=paras[0] if paras else "",
                closing=paras[-1] if paras else "",
            ))
    return digest


def transitions(units):
    """Show the actual joins to the alignment reader without resending whole sections."""
    return [dict(left=a["heading"], closing=a["paragraphs"][-1],
                 right=b["heading"], opening=b["paragraphs"][0])
            for a, b in zip(units, units[1:])]


def assignments(plan, thesis):
    def section(s, kind):
        return dict(kind=kind, heading=s["heading"], purpose=s["purpose"], claims=s["claims"])

    specs = {"introduction": dict(kind="introduction", heading="Introduction", purpose=thesis, claims=[])}
    for i, s in enumerate(plan["sections"], 1):
        specs[f"math-{i}"] = section(s, "mathematics")
    if plan["conclusion"]:
        specs["conclusion"] = dict(kind="conclusion", heading="Interpretation and discussion",
                                   purpose=thesis, claims=[])
    else:
        specs[f"math-{len(plan['sections'])}"]["integrated_discussion"] = True
    if plan["appendices"]:
        specs["appendix-guide"] = dict(kind="appendix", guide=True, heading="Guide to the appendices",
                                      purpose="Connect each appendix to the main argument it supports.", claims=[])
    for i, s in enumerate(plan["appendices"], 1):
        specs[f"appendix-{i}"] = section(s, "appendix")
    return specs


def layout_task(target, claims, feedback):
    previous = target["section"]
    assigned = {k:v for k,v in previous.items() if k != "paragraphs"}
    # A discussion may cite an earlier result without owning its proof. The supervised
    # writer validates these references against its task before returning the edit.
    cited = {match[4] for p in previous["paragraphs"] for match in render.TOKENS.finditer(p) if match[4]}
    linked = {k:dict(kind=claims[k]["kind"]) for k in sorted(cited)}
    return dict(target, assigned=assigned, previous=previous, layout_feedback=feedback,
                claims={**linked, **target["claims"]})


def smooth_transitions(session, body, keys, claims, refs, folder, *, shared=None, affected=None, targets=None):
    """Polish cross-section closing/opening joins while locking all math, citations, and quantifiers."""
    if session.mode == "example" or not session.cfg.get("transition_pass", True) or len(body) < 2:
        return dict(applied=[], rejected=[])
    joins = []
    for idx in range(1, len(body)):
        left_key, right_key = keys[idx - 1], keys[idx]
        if affected is not None and left_key not in affected and right_key not in affected:
            continue
        closing, opening = body[idx - 1]["paragraphs"][-1], body[idx]["paragraphs"][0]
        if closing.lstrip().startswith("{{") or opening.lstrip().startswith("{{"):
            continue
        joins.append(dict(index=idx, left_key=left_key, left_heading=body[idx - 1]["heading"],
                          closing=closing, right_key=right_key, right_heading=body[idx]["heading"],
                          opening=opening))
    if not joins:
        return dict(applied=[], rejected=[])
    task = dict(shared or {}, joins=joins)
    reply = session.ask("transitions", task, model="neon")
    edits = reply.get("edits") if isinstance(reply, dict) else None
    if not isinstance(edits, list):
        return dict(applied=[], rejected=[dict(reason="Invalid transition response")])
    applied, rejected = [], []
    by_idx = {j["index"]: j for j in joins}
    for item in edits:
        if not isinstance(item, dict) or item.get("index") not in by_idx:
            continue
        idx = item["index"]
        left_u, right_u = body[idx - 1], body[idx]
        old_close, old_open = left_u["paragraphs"][-1], right_u["paragraphs"][0]
        new_close = item.get("closing", old_close)
        new_open = item.get("opening", old_open)
        if new_close == old_close and new_open == old_open:
            continue
        try:
            cand_left = dict(left_u, paragraphs=[*left_u["paragraphs"][:-1], new_close])
            cand_right = dict(right_u, paragraphs=[new_open, *right_u["paragraphs"][1:]])
            validate_unit(cand_left)
            validate_unit(cand_right)
            layout.preserve([old_close], [new_close])
            layout.preserve([old_open], [new_open])
            check(not list(tone.questions(new_close)) and not list(tone.questions(new_open)),
                  "Transition edit introduced a rhetorical question")
            check(not tone.has_em_dash(new_close) and not tone.has_em_dash(new_open),
                  "Transition edit introduced an em dash")
            render.text(new_close, claims, refs, [])
            render.text(new_open, claims, refs, [])
        except (Stop, KeyError, TypeError, ValueError) as exc:
            rejected.append(dict(index=idx, left=keys[idx - 1], right=keys[idx], reason=str(exc)))
            continue
        body[idx - 1] = cand_left
        body[idx] = cand_right
        if targets is not None:
            for k, u in ((keys[idx - 1], cand_left), (keys[idx], cand_right)):
                if k in targets:
                    targets[k] = dict(targets[k], section=u, section_budget=lengths.math_counts(u, claims))
        applied.append(dict(index=idx, left=keys[idx - 1], right=keys[idx]))
    record = dict(applied=applied, rejected=rejected)
    write(folder / "transitions.json", record)
    return record


def build(session, packet, thesis, claims, folder, feedback, *, repair=None, defer_polish=False):
    from .. import milestones
    context = dict(packet, thesis=thesis, claims=claims, feedback=feedback)
    guidance = milestones.brief(session.root,folder,session.cfg,"mathematical-physics",session.mode,
        question=thesis, venue=packet.get("recommended_journal",session.cfg.get("venue","")),
        contribution_type="theory", audience=packet.get("audience","Mathematical physics researchers"))
    if guidance:
        context["structural_guidance"] = guidance
    task = context.copy()
    for attempt in range(2):
        plan = session.ask("outline", task)
        try:
            validate_plan(plan, claims)
            break
        except (Stop, TypeError, KeyError) as error:
            if attempt:
                raise
            task.update(previous=plan, repair=str(error))
    write(folder / "outline.json", plan)
    specs = assignments(plan, thesis)
    keys, units = list(specs), list(specs.values())
    reports, targets = {}, {}
    shared = dict(thesis=thesis, title=plan["title"], notation=plan["notation"])
    # Scoped repair: carry forward untouched, previously passed sections and approved figures.
    prior_units, prior_abstract, prior_figures = {}, None, None
    prior_reviews, prior_targets, prior_director = {}, {}, None
    affected_sections, affected_figures = None, None
    if repair and isinstance(repair.get("article"), dict):
        prev_art = repair["article"]
        prev_list = prev_art.get("units") or []
        if (len(prev_list) == len(units) and
                all(a.get("heading") == b["heading"] and a.get("claims") == b["claims"]
                    and a.get("kind") == b["kind"] for a, b in zip(prev_list, units))):
            prior_units = dict(zip(keys, prev_list))
            prior_abstract = prev_art.get("abstract")
            prior_reviews = repair.get("reviews") or {}
            prior_targets = repair.get("targets") or {}
            prior_director = repair.get("director")
            prior_figures = prev_art.get("figures")
            affected_sections = set(repair.get("affected_sections") or ())
            affected_figures = set(repair.get("affected_figures") or ())

    def can_preserve_unit(key, spec):
        if affected_sections is None or key in affected_sections:
            return False
        if prior_reviews.get(key, {}).get("verdict") != "PASS":
            return False
        unit = (dict(spec, paragraphs=[prior_abstract]) if key == "abstract" and isinstance(prior_abstract, str)
                else prior_units.get(key))
        if not unit:
            return False
        try:
            validate_unit(unit)
            for p in unit["paragraphs"]:
                if not p.startswith("{{"):
                    render.text(p, claims, packet["references"], [])
        except (Stop, KeyError, TypeError, ValueError):
            return False
        return True

    def preserve_unit(key, spec):
        unit = dict(spec, paragraphs=[prior_abstract]) if key == "abstract" else dict(prior_units[key])
        target = dict(shared, target=key, kind=spec["kind"], section=unit,
                      claims={k: claims[k] for k in spec["claims"]},
                      section_budget=lengths.math_counts(unit, claims),
                      references=packet["references"])
        if key in prior_targets:
            for extra in ("literature_focus", "literature_search", "opening", "completed", "neighbors"):
                if extra in prior_targets[key]:
                    target[extra] = prior_targets[key][extra]
        targets[key] = target
        reports[key] = dict(prior_reviews[key], preserved=True)
        return unit

    def compose(spec, key, full=None, neighbors=None):
        if can_preserve_unit(key, spec):
            return preserve_unit(key, spec)
        kind = spec["kind"]
        if kind == "abstract":
            # The abstract forbids citations and reads the completed manuscript body directly;
            # drop redundant literature packets, proofs, and any full prior draft (keeping only prior_abstract).
            drop = ("documents", "source_reviews", "literature_search",
                    "prior_draft_for_revision", "challenges", "retrospective", "overflow_context")
            base = {k: v for k, v in context.items() if k not in drop}
            prior_draft = context.get("prior_draft_for_revision")
            if isinstance(prior_draft, dict) and isinstance(prior_draft.get("abstract"), str):
                base["prior_abstract"] = prior_draft["abstract"]
            if isinstance(base.get("claims"), dict):
                base["claims"] = {cid: {k: v for k, v in c.items() if k != "proof"}
                                  for cid, c in base["claims"].items() if isinstance(c, dict)}
        else:
            base = context
        task = dict(base, outline=plan, assigned=spec, target=key)
        focus = None
        if kind in ("introduction","conclusion") or spec.get("integrated_discussion"):
            from ..framing import LENSES
            focus = LENSES["introduction" if kind=="introduction" else "discussion"]
            task["literature_focus"] = focus
        if spec["claims"]:
            task["host_inserted"] = lengths.math_counts(dict(spec, paragraphs=[]), claims)
        if neighbors:
            task["neighbors"] = neighbors
        if full:
            if kind == "abstract":
                lead0 = "neon" if agents.GEMINI_FULL else "astra"
                full_task = dict(task, completed=full)
                if hasattr(session, "has_cached") and session.has_cached(kind, full_task, model=lead0):
                    task["completed"] = full
                else:
                    task["completed"] = _abstract_digest(full)
            else:
                task["completed"] = full
        for attempt in range(2):
            result = coauthor(session, kind, task, lead="neon" if not attempt else "astra")
            unit = dict(spec, paragraphs=result["paragraphs"])
            try:
                validate_unit(unit)
            except Stop as error:
                if attempt:
                    raise
                task.update(previous=unit, correction=str(error))
                continue
            target = dict(shared, target=key, kind=kind, section=unit, claims={k: claims[k] for k in spec["claims"]},
                          section_budget=lengths.math_counts(unit, claims),
                          references=packet["references"])
            if focus:
                target["literature_focus"] = focus
                if "literature_search" in packet:
                    target["literature_search"] = packet["literature_search"]
                if (kind=="conclusion" or spec.get("integrated_discussion")) and full:
                    target["opening"] = full["introduction"]
            if spec.get("guide"):
                target["completed"] = full
            if neighbors:
                target["neighbors"] = neighbors
            review = reviewed(session.ask("review", target))
            write(folder / "reviews" / f"{key}-{attempt}.json", review)
            if review["verdict"] == "PASS":
                break
            task.update(previous=unit, revision=review)
            if kind == "abstract":
                task.pop("completed", None)
        targets[key], reports[key] = target, review
        return unit
    def one(i, completed=None):
        neighbors = {side: {field: units[j][field] for field in ("heading", "purpose")}
                     for side, j in [("before", i-1), ("after", i+1)] if 0 <= j < len(units)}
        return compose(units[i], keys[i], full=completed, neighbors=neighbors)
    # Give the discussion writer actual outcomes of the parallel section drafts.
    last = len(plan["sections"])
    closing_index = last + int(plan["conclusion"])
    drafts = parallel([i for i, u in enumerate(units) if i != closing_index and not u.get("guide")], one)
    completed = dict(introduction=drafts[0]["paragraphs"],
                     outcomes=[dict(heading=drafts[i]["heading"], closing=drafts[i]["paragraphs"][-1])
                               for i in range(1, closing_index)])
    drafts[closing_index] = one(closing_index, completed)
    if "appendix-guide" in specs:
        i = keys.index("appendix-guide")
        joins = [dict(heading=drafts[j]["heading"], opening=drafts[j]["paragraphs"][0],
                      closing=drafts[j]["paragraphs"][-1]) for j in sorted(drafts)]
        drafts[i] = compose(units[i], "appendix-guide", joins)
    body = [drafts[i] for i in range(len(units))]
    prior_deferred = bool(repair and isinstance(repair.get("article"), dict)
                          and repair["article"].get("deferred_polish"))
    if not defer_polish:
        smooth_transitions(session, body, keys, claims, packet["references"], folder,
                           shared=shared, affected=None if prior_deferred else affected_sections,
                           targets=targets)
    abstract = compose(dict(kind="abstract", heading="Abstract", claims=[], purpose=thesis), "abstract", body)
    article = dict(title=plan["title"], keywords=plan["keywords"], abstract=abstract["paragraphs"][0],
                   units=body, figures=[])
    if defer_polish:
        article["deferred_polish"] = True
    if session.cfg.get("manuscript_tables"):
        article.update(tables=displays.register(session.cfg,keys),section_ids=keys)
    paper_dir = folder / "paper"
    measured = paper_dir / "section-budget.json"
    if defer_polish:
        jobs = []
        printable = dict(article, byline=session.cfg.get("byline", {}),
                         publication=session.cfg.get("publication", {}))
        render.compile_paper(paper_dir, printable, claims, packet["references"])
        issues = []
    else:
        reuse_director = (prior_director is not None and isinstance(prior_figures, list)
                          and len(prior_figures) == len(prior_director.get("figures", []))
                          and not (repair and repair.get("replan_figures"))
                          and not (repair and isinstance(repair.get("article"), dict)
                                   and repair["article"].get("deferred_polish")))
        if reuse_director:
            director = prior_director
        else:
            director = session.ask("director", dict(article=article, claims=claims, feedback=feedback))
        jobs = director["figures"]
        check(nonempty(director["reason"]) and isinstance(jobs, list) and len(jobs) <= 3, "Select up to three figures")
        write(folder / "figures.json", director)
        tasks = []
        for job in jobs:
            i = job["section"]
            check(type(i) is int and 1 <= i <= len(plan["sections"]) and job["claim"] in units[i]["claims"]
                  and nonempty(job["purpose"]), "Ground the illustration in a body result")
            tasks.append(dict(job=job, section=body[i], claim=claims[job["claim"]]))
        preserved_figs = set()
        def make(i):
            return dict(job=jobs[i], scene=session.ask("figure", tasks[i]))
        if reuse_director and affected_figures is not None:
            figs = {}
            to_build = []
            for i in range(len(tasks)):
                key = f"figure-{i+1}"
                if i not in affected_figures and prior_reviews.get(key, {}).get("verdict") == "PASS":
                    try:
                        prose_fn = lambda s: render.text(s, claims, packet["references"], [])
                        if render.is_plot(prior_figures[i]["scene"]):
                            render.plot_figure(prior_figures[i]["scene"], i+1, prose_fn, prior_figures[i])
                        else:
                            render.diagram(prior_figures[i]["scene"], i+1, prose_fn, prior_figures[i])
                        figs[i] = dict(prior_figures[i])
                        preserved_figs.add(i)
                        targets[key] = dict(tasks[i], scene=figs[i]["scene"])
                        reports[key] = dict(prior_reviews[key], preserved=True)
                        continue
                    except (Stop, KeyError, TypeError, ValueError):
                        pass
                to_build.append(i)
            if to_build:
                figs.update(parallel(to_build, make))
            article["figures"] = [figs[i] for i in range(len(tasks))]
        else:
            article["figures"] = list(parallel(range(len(tasks)), make).values())
        for attempt in range(2):
            printable = dict(article, byline=session.cfg.get("byline", {}),
                             publication=session.cfg.get("publication", {}))
            images = render.compile_paper(paper_dir, printable, claims, packet["references"])
            rejected = []
            for i, image in enumerate(images):
                if i in preserved_figs:
                    continue
                key = f"figure-{i+1}"
                target = dict(tasks[i], scene=article["figures"][i]["scene"])
                review = reviewed(session.ask("figure-review", target, image=image))
                write(folder / "reviews" / f"{key}-{attempt}.json", review)
                targets[key], reports[key] = target, review
                if review["verdict"] == "REVISE":
                    rejected.append(i)
                    tasks[i].update(previous=target["scene"], revision=review)
            if not rejected or attempt:
                break
            for i, fig in parallel(rejected, make).items():
                article["figures"][i] = fig
        original = article
        first_preview = True

        def preview(state):
            nonlocal images, first_preview
            candidate = state[0]
            if first_preview:
                first_preview = False  # The per-figure review just compiled this version.
            else:
                printable = dict(candidate, byline=session.cfg.get("byline", {}),
                                 publication=session.cfg.get("publication", {}))
                images = render.compile_paper(paper_dir, printable, claims, packet["references"])
            if not measured.is_file():
                return None
            position = read(paper_dir/"layout.json")
            markers = position["markers"]
            starts = {"abstract":1, **{key:markers[f"section-{i}"] for i,key in enumerate(keys,1)}}
            budget = read(measured)
            for i, key in enumerate(keys, 1):
                budget["sections"][key] = budget["sections"].pop(f"section-{i}")
            return dict(starts=starts, main_end=markers["body-end"],
                        end=markers.get("supp-end", markers["body-end"]),
                        supplement=[key for key in keys if key.startswith("appendix")],
                        displays=displays.catalog(position["displays"],displays.journal_items(state)),
                        oversized=position["oversized"],
                        budget=budget, warnings=position["overfull"])

        revise_lock = threading.Lock()

        def revise(state, key, feedback, pages):
            candidate, local, checks = state
            with revise_lock:
                task = layout_task(local[key], claims, feedback)
            previous, assigned = task["previous"], task["assigned"]
            reply = session.ask(assigned["kind"], task, model="neon", image=pages)
            unit = dict(assigned, paragraphs=reply["paragraphs"])
            layout.validate_edit(validate_unit, unit)
            layout.validate_edit(layout.preserve, previous["paragraphs"], unit["paragraphs"])
            if unit == previous:
                return False
            target = dict(local[key], section=unit, section_budget=lengths.math_counts(unit, claims))
            review = reviewed(session.ask("review", dict(target, previous=previous, layout_feedback=feedback)))
            if review["verdict"] != "PASS":
                raise layout.UnsafeEdit(review["assessment"])
            with revise_lock:
                if key == "abstract":
                    candidate["abstract"] = unit["paragraphs"][0]
                else:
                    candidate["units"][keys.index(key)] = unit
                local[key], checks[key] = target, review
            return True

        def prepare(key, item, previous):
            if "scene" in item:
                prose_fn = lambda s: render.text(s, claims, packet["references"], [])
                if render.is_plot(item["scene"]):
                    render.plot_figure(item["scene"], 1, prose_fn, item)
                else:
                    render.diagram(item["scene"], 1, prose_fn, item)

        def evidence(key, item):
            return claims[item["job"]["claim"]] if "job" in item else item["source"]

        repair = displays.journal(session,prepare,evidence)
        (article, targets, reports), issues = layout.refine(paper_dir, (article, targets, reports), preview,
                                                           layout.journal_judge(session), revise, repair,
                                                           parallel_sections=True)
        body = article["units"]
        if article is not original:
            for i, image in enumerate(images):
                key = f"figure-{i+1}"
                fig = article["figures"][i]
                targets[key].update(section=body[jobs[i]["section"]],scene=fig["scene"])
                if "layout_review" in fig:
                    reports[key] = displays.journal_review(fig)
                else:
                    reports[key] = reviewed(session.ask("figure-review", targets[key], image=image))
    opening = dict(title=article["title"], abstract=article["abstract"], introduction=body[0]["paragraphs"])
    first = session.ask("reader", opening)
    check(all(nonempty(first.get(k)) for k in ("question", "claim", "scope", "consequence", "uncertainty")),
          "Incomplete independent reading")
    write(folder / "reading.json", first)
    closing = body[closing_index]["paragraphs"]
    targets["alignment"] = dict(opening=opening, reading=first, claims=claims, thesis=thesis,
                                transitions=transitions(body), discussion=closing if plan["conclusion"] else closing[-2:])
    report = read(measured) if measured.exists() else lengths.math_report(article, claims, {})
    targets["alignment"].update(central_claims=plan["central_claims"], section_budget=report)
    reports["alignment"] = reviewed(session.ask("alignment", targets["alignment"], model="opus"))
    write(folder / "article.json", article)
    sequence = ["abstract", *keys, "alignment"]
    sequence.extend(f"figure-{i}" for i in range(1, len(jobs)+1))
    targets = {k:targets[k] for k in sequence if k in targets}
    write(folder / "targets.json", targets)
    write(folder / "reviews.json", reports)
    hygiene_edits = []
    tex_path = paper_dir / "main.tex"
    if tex_path.is_file():
        plot_pdfs = [paper_dir / f"figure-{i}.pdf" for i, fig in enumerate(article["figures"], 1)
                     if render.is_plot(fig["scene"]) and (paper_dir / f"figure-{i}.pdf").is_file()]
        hygiene_report = hygiene.audit(tex_path.read_text(encoding="utf8"),
                                       abstract=article["abstract"], plan=plan, claims=claims,
                                       figure_pdfs=plot_pdfs)
        write(folder / "hygiene.json", hygiene_report)
        if session.mode != "example":
            hygiene_edits = hygiene_report["blockers"]
    lines = ["# Independent section and figure reviews", ""]
    for k in targets:
        row = reports[k]
        lines += ["## " + k + " · " + row["verdict"], "", row["assessment"], "", row["improvement"], ""]
        lines.extend("- " + edit for edit in row["edits"])
    write(folder / "feedback.md", "\n".join(lines) + "\n")
    tagged_edits = [
        (edit if k == "alignment" or re.search(rf"(?:^\[{re.escape(k)}\]|\b{re.escape(k)}\b)", edit, re.I)
         else f"[{k}] {edit}")
        for k, r in reports.items() for edit in r["edits"]
    ]
    return article, issues + hygiene_edits + tagged_edits
