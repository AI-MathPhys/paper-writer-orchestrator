"""Independent scope editor and a bounded manuscript pass over a saved journal cycle."""
import argparse
import copy
import re
from pathlib import Path

from .. import cycle, provenance, severity, supervision
from ..common import Stop, check, git, manifest, nonempty, read, strings, write
from ..formal import fingerprint
from . import engine, literature, render, research, telemetry, writing

REPAIRS = 2
PRECHECK_ROUNDS = 3
POLISH_REQUIRED = "Complete final figure generation, transition smoothing, and visual layout refinement."


def closure(graph, roots):
    """Close explicit proof dependencies and numbered textual cross-references."""
    selected, remaining = set(), list(roots)
    while remaining:
        k = remaining.pop()
        if k in selected:
            continue
        check(k in graph, "Unknown core claim "+str(k))
        selected.add(k)
        c = graph[k]
        remaining.extend(c["depends"])
        remaining.extend(re.findall(r"\[\[([a-z][a-z0-9_]*)\]\]", c["statement"]+" "+c["proof"]))
    return {k:v for k,v in graph.items() if k in selected}


def validate_editor(answer, task):
    check(answer["action"] in ("DRAFT","EXPLORE","PAUSE"), "Choose an editorial action")
    check(all(nonempty(answer[k]) for k in ("thesis","rationale","archived","next_test","gain",
           "stop_condition","journal","audience","fit_reason","higher_bar")), "Missing editorial reasoning")
    check(isinstance(answer["blocker"],str) and all(type(answer[k]) is bool for k in
          ("advanced","same_blocker","boundary_tested")), "Specify progress and evidence")
    ids = answer["roots"]
    check(strings(ids) and len(set(ids))==len(ids)<=3 and set(ids)<=task["index"].keys(),"Choose existing roots")
    if task["draft_now"] or answer["action"]=="DRAFT":
        check(answer["action"]=="DRAFT" and any(task["index"][k]["kind"] in research.RIGOROUS for k in ids),
              "Select a supported working draft with at least one proved result")
    if answer["action"]!="DRAFT":
        check(nonempty(answer["blocker"]), "Explain what prevents a draft")
    if answer["action"]=="EXPLORE" and task.get("previous") and answer["advanced"]:
        check(nonempty(answer.get("advance_evidence")), "Name the result of the previous test and how it advanced the core")
    for name in ("boundary_evidence","advance_evidence"):
        check(isinstance(answer.get(name,""),str), "Use text for "+name)
    check(isinstance(answer.get("boundary_test_id",""),str),"Use a string for boundary_test_id")


def decide(answer, previous, target, *, draft_now=False, focus=False):
    """Any change of journal is advisory and leaves scientific review intact."""
    result = dict(answer)
    result["target"] = target
    result["recommended"] = target
    result["stalled_repairs"] = 0
    result["unproductive_rounds"] = 0
    if draft_now:
        result["action"]="DRAFT"
    elif focus:
        result["action"]="EXPLORE"
        result["guard"]="Complete the recorded high-impact test before selecting a draft."
    elif (previous and previous.get("blocker") and answer["blocker"] and not answer["advanced"]
          and (answer["same_blocker"] or answer["blocker"].strip().casefold()==previous["blocker"].strip().casefold())):
        result["stalled_repairs"] = previous.get("stalled_repairs",0)+1
        if result["stalled_repairs"]>=REPAIRS and result["action"]!="DRAFT":
            result.update(action="PAUSE",guard="Two attempts left the same core objection unresolved.")
    if previous and not focus and result["action"]=="EXPLORE" and not answer["advanced"]:
        result["unproductive_rounds"]=previous.get("unproductive_rounds",0)+1
        if result["unproductive_rounds"]>=REPAIRS:
            result.update(action="PAUSE",guard="Two tests failed to advance the central question despite changing objections.")
    if (result["action"]=="DRAFT" and not focus and answer["boundary_tested"]
            and answer.get("tested_limit") and nonempty(answer.get("boundary_evidence"))):
        result["recommended"]=answer["journal"]
    elif answer["journal"]!=target:
        result["venue_guard"]="Retained the configured venue. A switch requires a supported draft and a recorded limitation."
    return result


class JournalSession(engine.Session):
    outline = None

    def instructions(self,role,task):
        if role in ("scope-editor","core-repair"):
            guide = (engine.GUIDES/"editor.md").read_text(encoding="utf8")
            part = guide.split("## "+role+"\n",1)[1].split("\n## ",1)[0]
            schema = (engine.GUIDES/"schema.md").read_text(encoding="utf8") if role=="core-repair" else ""
            return "Independent journal review\nYour role is "+role+"\n"+part+"\n"+schema
        rules = super().instructions(role,task)
        if role in (*engine.WRITERS,"outline","audit","review","alignment","director"):
            rules += ("\nThis is consolidation. Focus on the selected paper. Test the actual statements, "
                      "proofs and closest antecedents. Require a change for material defects. Keep possible "
                      "extensions out of the manuscript and out of required edits. Distinguish a missing "
                      "source for a claim made here from an unclaimed priority or a broader result. "
                      "Attribute inherited results using the supplied citations. Check individual equations "
                      "and use short displays. Preserve unaffected passages during targeted repair. "
                      "A journal recommendation never lowers the proof or evidence standard.")
        return rules

    def ask(self,role,task,**options):
        if role=="outline" and self.outline is not None:
            return self.outline
        return super().ask(role,task,**options)


def ask_checked(session, role, task, validate, model):
    for attempt in range(3):
        row = session.ask(role,task,model=model)
        try:
            validate(row)
            return row
        except (Stop,ValueError,TypeError,KeyError) as exc:
            if attempt==2:
                raise
            task=dict(task,correction=str(exc),previous_invalid_answer=row)


def checkpoint(root, number):
    check(number.isdecimal(),"Expected a journal checkpoint")
    folder=root/"cycles"/number
    snap=folder/"snapshot"
    check(manifest(snap)==read(folder/"gates.json")["sha256"],"Changed journal snapshot")
    check(not git(root,"diff","--name-only","cycle-"+number+"-rc1","--","cycles/"+number),
          "Changed journal checkpoint")
    last=read(snap/"decision.json")
    check(last["cycle"]==number,"Checkpoint mismatch")
    return snap,last


def tested_limits(last, snap):
    """Only host-recorded challenges and completed editor assignments can justify a switch."""
    tests={}
    completed=last.get("agenda",{}).get("completed") or {}
    if (completed.get("result")=="refuted" and completed.get("evaluated")
            and nonempty(completed.get("assessment"))):
        tests[completed["evaluated"]]=dict(test=completed["test"],outcome=completed["assessment"])
    assignment=snap/"editor-test.json"
    response=last["synthesis"].get("editor_outcome") or {}
    if (assignment.is_file() and response.get("result")=="refuted" and nonempty(response.get("evidence"))):
        tests["editor-"+last["cycle"]]=dict(test=read(assignment)["next_test"],outcome=response["evidence"])
    return tests


def assess(session, snap, last, prior, draft_now=False, context=None):
    synth = last["synthesis"]
    graph = research.graph(synth["claims"])
    index = {k:dict(kind=c["kind"], statement=c["statement"], size=len(closure(graph,[k])))
             for k,c in graph.items()}
    first = session.root/"cycles/0001/snapshot/intake.json"
    same = first.is_file() and read(first.parent/"decision.json")["signature"]==last["signature"]
    task = dict(index=index, retrospective=last.get("retrospective"), original=read(first if same else snap/"intake.json")["question"],
                target=session.cfg["venue"], selection=synth["selection"], objections=last["tasks"],
                challenge=synth.get("challenge"), previous=prior[-3:], draft_now=draft_now,
                inherited=(context or {}).get("attribution",""))
    packet=read(snap/"sources.json")
    task.update(source_status={k:dict(status=v["status"],limits=[r["limits"] for r in v.get("readings",[])])
                               for k,v in packet.get("source_reviews",{}).items()},
                completed_test=last.get("agenda",{}).get("completed"),
                reviewed_claims=last.get("scope",{}).get("selected",[]),
                tested_limits=tested_limits(last,snap),editor_outcome=synth.get("editor_outcome"),
                active_test=last.get("agenda",{}).get("active"),
                last_decision=last["verdict"],current_evidence=synth["reason"])
    reply = ask_checked(session,"scope-editor",task,lambda row:validate_editor(row,task),"astra")
    reply=dict(reply,tested_limit=task["tested_limits"].get(reply.get("boundary_test_id")))
    if prior and reply["action"]=="EXPLORE" and reply["advanced"]:
        outcome=task["editor_outcome"] or {}
        repeat=any(reply["advance_evidence"].strip().casefold()==(p.get("advance_evidence") or "").strip().casefold()
                   for p in prior[-3:])
        if repeat or outcome.get("result")=="unchanged":
            reply.update(advanced=False,progress_check="Repeated evidence or no advance on the assigned test.")
    verdict=decide(reply,prior[-1] if prior else None,task["target"],draft_now=draft_now,
                   focus=bool(last.get("agenda",{}).get("active")))
    keep=closure(graph,verdict["roots"])
    verdict.update(cycle=last["cycle"],signature=last["signature"],selected=list(keep),
                   excluded=[k for k in graph if k not in keep])
    return verdict


def manuscript_scope(session,snap,last,prior):
    """Choose the paper before its evidence review. A prose revision keeps that selection."""
    if prior.get("verdict") in ("REVISE","LEAN_PENDING") and prior.get("scope"):
        scope=dict(prior["scope"],cycle=last["cycle"])
    else:
        index=session.root/"work/consolidation/editor-history.json"
        history=read(index) if index.is_file() else []
        previous=[r for r in history if r["signature"]==last["signature"] and r["cycle"]<last["cycle"]]
        scope=assess(session,snap,last,previous,draft_now=True)
    write(snap/"scope.json",scope)
    session.tracker.event("editor",verdict=scope["action"],reason=scope["rationale"],
                          journal=scope["recommended"],selected=scope["selected"])
    return scope


def corrected(claims, answer, refs):
    check(nonempty(answer["response"]) and strings(answer["unresolved"]) and
          isinstance(answer["changes"],list),"Explain remaining objections")
    rows=copy.deepcopy(claims)
    seen=set()
    for change in answer["changes"]:
        key=change["id"]
        check(key in rows and key not in seen,"Only edit existing claims once")
        seen.add(key)
        rows[key].update(statement=change["statement"],proof=change["proof"])
    graph=research.graph(list(rows.values()))
    for c in graph.values():
        for field in ("statement","proof"):
            if c[field]:
                render.text(c[field],graph,refs,[])
    return rows


def disposition(issues, attempt, advisory):
    if not issues:
        return "ADVISORY_ONLY" if advisory else "READY_FOR_AUTHOR_REVIEW"
    return "PAUSED" if attempt>=REPAIRS else "REPAIR"


def overflow_context(paper):
    """Locate warnings in the previous generated source, including multiline proofs."""
    warnings=read(paper/"layout.json")["overfull"]
    if not warnings or not (paper/"main.tex").is_file():
        return []
    lines=(paper/"main.tex").read_text(encoding="utf8").splitlines()
    excerpts=[]
    for warning in warnings[:6]:
        match=re.search(r"lines? (\d+)(?:--(\d+))?",warning)
        if not match:
            continue
        start=int(match[1])
        stop=int(match[2] or match[1])
        if not 1<=start<=stop<=len(lines):
            continue
        text="\n".join(lines[start-1:stop])
        if len(text)>1800:
            text=text[:900]+" ... [excerpt] ... "+text[-900:]
        excerpts.append(dict(warning=warning,source=text))
    return excerpts


def repair_scope(prev_graph, new_graph, prev_article, outline, thesis, issues, overflow=(), added_refs=()):
    """Identify only the sections and figures affected by claim revisions or referee issues."""
    specs = writing.assignments(outline, thesis)
    keys = list(specs)
    closing_key = "conclusion" if outline.get("conclusion") else f"math-{len(outline['sections'])}"
    changed_claims = {
        k for k in new_graph
        if k not in prev_graph or new_graph[k].get("revision") != prev_graph[k].get("revision")
    }
    affected_sections = set()
    affected_figures = set()
    unmatched = []
    # 1. Sections owning or explicitly citing changed claims.
    unit_map = dict(zip(keys, prev_article.get("units", [])))
    for key, spec in specs.items():
        if set(spec["claims"]) & changed_claims:
            affected_sections.add(key)
        unit = unit_map.get(key)
        if unit and any(f"[[{c}]]" in p for c in changed_claims for p in unit.get("paragraphs", [])):
            affected_sections.add(key)
    if set(outline.get("central_claims", [])) & changed_claims:
        affected_sections.add("abstract")
    # 2. Figures whose anchored claim changed.
    prev_figs = prev_article.get("figures", [])
    for idx, fig in enumerate(prev_figs):
        if fig.get("job", {}).get("claim") in changed_claims:
            affected_figures.add(idx)
    # 3. Overflow excerpts mapped to sections containing matching snippets.
    for item in overflow or ():
        src = (item.get("source") or "").casefold()
        if not src:
            continue
        for key, unit in unit_map.items():
            if any(p[:40].casefold() in src or src[:40] in p.casefold() for p in unit.get("paragraphs", []) if len(p) >= 20):
                affected_sections.add(key)
    # 4. Newly fetched citations should be available to introduction/discussion.
    if added_refs:
        affected_sections.add("introduction")
    # 5. Match every referee issue to concrete targets; fall back conservatively on global objections.
    for raw_issue in issues or ():
        if not isinstance(raw_issue, str) or not raw_issue.strip():
            continue
        if raw_issue.strip() == POLISH_REQUIRED:
            continue
        low = raw_issue.casefold()
        matched = False
        # First honor explicit [target_key] prefixes emitted by writing.build() section/figure reviews.
        tag = re.match(r"^\s*\[([a-z0-9_-]+)\]\s*(.*)$", raw_issue, re.I)
        explicit = tag.group(1).lower() if tag else None
        if explicit == "abstract":
            affected_sections.add("abstract")
            continue
        if explicit and explicit in specs:
            affected_sections.add(explicit)
            continue
        if explicit and re.fullmatch(r"figure-(\d+)", explicit):
            idx = int(explicit.split("-")[1]) - 1
            if 0 <= idx < len(prev_figs):
                affected_figures.add(idx)
                continue
        if re.search(r"\babstract\b", low):
            affected_sections.add("abstract")
            matched = True
        if re.search(r"\b(introduction|opening)\b", low):
            affected_sections.add("introduction")
            matched = True
        if re.search(r"\b(conclusion|discussion|outlook|interpretation|closing)\b", low):
            affected_sections.add(closing_key)
            matched = True
        for key, spec in specs.items():
            heading = spec["heading"].casefold()
            if re.search(r"\b" + re.escape(key) + r"\b", low) or (len(heading) >= 5 and heading in low):
                affected_sections.add(key)
                matched = True
        for sec_num in re.findall(r"\bsection\s+(\d+)\b", low):
            idx = int(sec_num)
            if 1 <= idx <= len(outline["sections"]):
                affected_sections.add(f"math-{idx}")
                matched = True
        for c in new_graph:
            if re.search(r"(?:\[\[|\b)" + re.escape(c) + r"(?:\]\]|\b)", raw_issue):
                for key, spec in specs.items():
                    if c in spec["claims"]:
                        affected_sections.add(key)
                        matched = True
                    elif key in unit_map and any(f"[[{c}]]" in p for p in unit_map[key].get("paragraphs", [])):
                        affected_sections.add(key)
                        matched = True
                for idx, fig in enumerate(prev_figs):
                    if fig.get("job", {}).get("claim") == c:
                        affected_figures.add(idx)
                        matched = True
        for fig_num in re.findall(r"\bfig(?:ure)?[.\-\s]+(\d+)\b", low):
            idx = int(fig_num) - 1
            if 0 <= idx < len(prev_figs):
                affected_figures.add(idx)
                matched = True
        if re.search(r"\b(diagram|illustration|caption|plot)\b", low) and prev_figs and not matched:
            affected_figures.update(range(len(prev_figs)))
            matched = True
        if re.search(r"\b(cit(?:e|ation|ations)|literature|attribute|inherited|bibliography)\b", low) or "[@" in raw_issue:
            affected_sections.add("introduction")
            affected_sections.add(closing_key)
            matched = True
        if re.search(r"\b(overfull|overflow)\b", low):
            matched = True
            if not affected_sections:
                affected_sections.update(k for k in keys if k.startswith(("math-", "appendix-")))
        if not matched:
            # Never let P2 advisories or paywalled/out-of-scope unresolved notes trigger a full-paper rebuild.
            if (severity.parse(raw_issue)["severity"] == severity.P2
                    or severity.parse(raw_issue, source="unresolved")["severity"] == severity.P2):
                continue
            unmatched.append(raw_issue)
    if unmatched:
        # Never silently skip a global or unlocated referee objection.
        affected_sections.update(k for k in keys if k.startswith("math-") or k in ("introduction", closing_key))
        affected_sections.add("abstract")
    all_sections = ["abstract", *keys]
    return dict(
        changed_claims=sorted(changed_claims),
        affected_sections=sorted(affected_sections),
        preserved_sections=[k for k in all_sections if k not in affected_sections],
        affected_figures=sorted(affected_figures),
        preserved_figures=[i for i in range(len(prev_figs)) if i not in affected_figures],
        unmatched_issues=unmatched,
    )


def _restore_fetched(packet, *paths):
    for fetched_path in paths:
        if fetched_path.is_file():
            fetched = read(fetched_path)
            packet["references"].update(fetched.get("added", {}))
            if fetched.get("literature_search"):
                packet["literature_search"] = fetched["literature_search"]
            if fetched.get("reports"):
                packet.setdefault("source_reviews", {}).update(fetched["reports"])
            return fetched
    return None


def _precheck(session, packet, raw, directory, base):
    """Lightweight claim-only math & literature gate before full manuscript drafting/polish."""
    pre_root = directory / "precheck"
    done = pre_root / "decision.json"
    if (directory / "draft-0/decision.json").exists():
        if done.is_file():
            saved = read(done)
            for r in range(saved.get("rounds", 0) + 1):
                _restore_fetched(packet, base / f"precheck-{r}" / "fetched-citations.json",
                                 pre_root / f"round-{r}" / "fetched-citations.json")
        return raw, False, []
    if session.mode in ("example", "fixture"):
        return raw, False, []
    if done.is_file():
        saved = read(done)
        for r in range(saved.get("rounds", 0) + 1):
            _restore_fetched(packet, base / f"precheck-{r}" / "fetched-citations.json",
                             pre_root / f"round-{r}" / "fetched-citations.json")
        return saved.get("claims", raw), bool(saved.get("math_unresolved")), list(saved.get("remaining", []))

    status, remaining, math_unresolved, final_round = "PASS", [], False, 0
    for r in range(PRECHECK_ROUNDS + 1):
        final_round = r
        pre_dir = pre_root / f"round-{r}"
        session.work = base / f"precheck-{r}"
        if getattr(session, "tracker", None):
            session.tracker.round = r
        round_done = pre_dir / "decision.json"
        if round_done.is_file():
            rd = read(round_done)
            raw = rd.get("claims", raw)
            _restore_fetched(packet, session.work / "fetched-citations.json", pre_dir / "fetched-citations.json")
            if rd.get("done"):
                status = rd.get("status", "PASS")
                remaining = list(rd.get("remaining", []))
                math_unresolved = bool(rd.get("math_unresolved"))
                break
            continue

        graph = research.graph(list(raw.values()))
        write(pre_dir / "graph.json", graph)
        review_packet = {k: v for k, v in packet.items()
                         if k not in ("prior_draft_for_revision", "repair_response", "overflow_context")}
        reports = research.audit(session, review_packet, graph, pre_dir)
        math_tagged = [(lens, t) for lens in ("rigor", "physics") for t in reports.get(lens, {}).get("tasks", [])]
        nov_tagged = [("novelty", t) for t in reports.get("novelty", {}).get("tasks", [])]
        math_blockers = list(severity.triage(math_tagged)["blocking"])
        all_blockers = list(severity.triage([*math_tagged, *nov_tagged])["blocking"])
        math_research = any(reports.get(l, {}).get("verdict") == "RESEARCH" for l in ("rigor", "physics"))
        has_math_issue = bool(math_blockers or math_research)

        if not all_blockers:
            status, remaining, math_unresolved = "PASS", [], False
            write(round_done, dict(round=r, done=True, status=status, claims=raw, remaining=[], math_unresolved=False))
            break
        if r == PRECHECK_ROUNDS:
            status, remaining, math_unresolved = "MAX_ROUNDS", all_blockers, has_math_issue
            write(round_done, dict(round=r, done=True, status=status, claims=raw,
                                   remaining=remaining, math_unresolved=math_unresolved))
            break

        added_refs, _ = literature.fetch_requested(session, packet, all_blockers)
        fetched = _restore_fetched(packet, session.work / "fetched-citations.json") or {}
        if (session.work / "fetched-citations.json").is_file():
            write(pre_dir / "fetched-citations.json", fetched)
        new_queries = bool(fetched.get("queries"))
        refs = packet["references"]

        if not has_math_issue:
            if not added_refs and not new_queries:
                status, remaining, math_unresolved = "NOVELTY_ONLY", all_blockers, False
                write(round_done, dict(round=r, done=True, status=status, claims=raw,
                                       remaining=remaining, math_unresolved=False))
                break
            write(round_done, dict(round=r, done=False, status="FETCHED", claims=raw,
                                   remaining=all_blockers, math_unresolved=False))
            continue

        work = dict(review_packet, claims=raw, objections=all_blockers)
        if added_refs:
            work["newly_verified_citations"] = {k: refs[k] for k in added_refs}
        patch = ask_checked(session, "core-repair", work, lambda row: corrected(raw, row, refs), "astra-math")
        raw = corrected(raw, patch, refs)
        write(pre_dir / "response.json", patch)
        if not patch["changes"] and not added_refs and not new_queries:
            status, remaining, math_unresolved = "STALLED", all_blockers, True
            write(round_done, dict(round=r, done=True, status=status, claims=raw,
                                   remaining=remaining, math_unresolved=True))
            break
        write(round_done, dict(round=r, done=False, status="REPAIRED", claims=raw,
                               remaining=all_blockers, math_unresolved=True))

    session.work = base
    write(done, dict(status=status, rounds=final_round, claims=raw,
                     remaining=remaining, math_unresolved=math_unresolved))
    if getattr(session, "tracker", None):
        session.tracker.event("precheck", status=status, rounds=final_round,
                              remaining=len(remaining), math_unresolved=math_unresolved)
    return raw, math_unresolved, remaining


def _claim_has_overflow(raw, overflow):
    for ov in overflow or ():
        src = (ov.get("source") or "").casefold()
        if not src:
            continue
        for c in raw.values():
            for field in ("statement", "proof"):
                txt = (c.get(field) or "").casefold()
                if len(txt) >= 20 and (txt[:40] in src or src[:40] in txt):
                    return True
    return False


def draft(session,snap,last,decision,directory,context):
    packet=read(snap/"sources.json")
    from .. import discovery
    # A registry-only fallback must not replace the public keyword results from exploration.
    if session.cfg.get("public_query") or not packet.get("literature_search"):
        search = discovery.for_project(session.root, session.cfg, live=session.mode not in ("example","fixture"))
        if search:
            packet["literature_search"] = search
    refs=packet["references"]
    extra=context.get("references",{})
    check(not refs.keys() & extra.keys(),"Additional references must have unique keys")
    if extra:
        # Local attribution notes do not establish that a paper exists in a public registry.
        from .. import evidence, publications
        for row in extra.values():
            publications.edition(row)
        if session.mode not in ("example","fixture"):
            evidence.references(extra,{k:evidence.resolve(r["id"]) for k,r in extra.items()})
    refs.update(extra)
    selected=set(decision["selected"])
    raw={c["id"]:c for c in last["synthesis"]["claims"] if c["id"] in selected}
    check(set(raw)==selected and selected, "Empty or unknown core")
    packet.update(attribution=context.get("attribution",""), scope=decision["thesis"],challenges=last["tasks"],
                  citation_policy="Credit inherited arguments explicitly. Supply full proofs when only "
                  "private notes exist. Never cite these notes or claim their results as new.",
                  audience=decision["audience"], recommended_journal=decision["recommended"])
    if last.get("retrospective"):
        packet["retrospective"] = last["retrospective"]
    if decision.get("blocker"):
        packet["editor_objection"]=decision["blocker"]
    pub=session.cfg.get("publication",{})
    auto=provenance.enabled(pub)
    if auto:
        session.contributions.extend(provenance.carried(session.root,last))
    base=session.work
    raw, precheck_math_unresolved, precheck_remaining = _precheck(session, packet, raw, directory, base)
    refs = packet["references"]
    if precheck_remaining:
        packet["challenges"] = list(dict.fromkeys([*packet.get("challenges", []), *precheck_remaining]))
    prev=None
    issues=[]
    for attempt in range(REPAIRS+1):
        folder=directory/f"draft-{attempt}"
        session.tracker.round=attempt
        session.work=base/f"draft-{attempt}"
        done=folder/"decision.json"
        if done.exists():
            saved=read(done)
            check(saved["hashes"]==manifest(folder/"manuscript"),"Changed saved manuscript")
            if saved["verdict"]!="REPAIR":
                return saved
            raw,issues=saved["claims"],saved["issues"]
            if (folder/"response.json").is_file():
                packet["repair_response"]=read(folder/"response.json")["response"]
            _restore_fetched(packet, session.work/"fetched-citations.json", folder/"fetched-citations.json")
            refs = packet["references"]
            if auto:
                session.contributions.extend(read(folder/"contributions.json"))
            prev=folder/"manuscript"
            continue
        out=folder/"manuscript"
        unresolved=[]
        repair_plan=None
        defer_polish = bool(attempt == 0 and precheck_math_unresolved and REPAIRS > 0)
        if attempt:
            article=read(prev/"article.json")
            prev_graph=read(prev.parent/"graph.json") if (prev.parent/"graph.json").is_file() else research.graph(list(raw.values()))
            prev_reports=read(prev/"referees.json") if (prev/"referees.json").is_file() else {}
            prev_sev=read(prev.parent/"severity.json") if (prev.parent/"severity.json").is_file() else {}
            added_refs, failed_refs = literature.fetch_requested(session, packet, issues)
            refs = packet["references"]
            overflow = overflow_context(prev/"paper")
            packet["overflow_context"]=overflow
            rigor_pass = prev_reports.get("rigor", {}).get("verdict") == "PASS"
            physics_pass = prev_reports.get("physics", {}).get("verdict") == "PASS"
            has_unresolved_p0 = any(
                item.get("source") == "unresolved" and item.get("severity") == severity.P0
                for item in prev_sev.get("items", ())
            )
            skip_core = bool(prev_reports and rigor_pass and physics_pass
                             and not has_unresolved_p0 and not _claim_has_overflow(raw, overflow))
            if skip_core:
                patch = dict(
                    response="Rigor and physics audits passed; claims frozen. Remaining items routed to targeted manuscript repair.",
                    changes=[], unresolved=[], skipped=True,
                )
            else:
                work=dict({k:v for k,v in packet.items() if k not in ("prior_draft_for_revision","repair_response")},
                          claims=raw,article=article,objections=issues)
                if added_refs:
                    work["newly_verified_citations"] = {k: refs[k] for k in added_refs}
                patch=ask_checked(session,"core-repair",work,lambda row:corrected(raw,row,refs),"astra-math")
                raw=corrected(raw,patch,refs)
            unresolved=patch["unresolved"]
            write(folder/"response.json",patch)
            prev_outline=read(prev/"outline.json")
            session.outline=prev_outline
            packet.update(prior_draft_for_revision=article,repair_response=patch["response"])
            defer_polish = bool(attempt < REPAIRS and not (rigor_pass and physics_pass))
        graph=research.graph(list(raw.values()))
        write(folder/"graph.json",graph)
        if attempt:
            scope_plan = repair_scope(prev_graph, graph, article, prev_outline, decision["thesis"],
                                      issues, overflow=overflow, added_refs=added_refs)
            write(folder/"repair-scope.json", scope_plan)
            repair_plan = dict(
                article=article,
                reviews=read(prev/"reviews.json") if (prev/"reviews.json").is_file() else {},
                targets=read(prev/"targets.json") if (prev/"targets.json").is_file() else {},
                director=read(prev/"figures.json") if (prev/"figures.json").is_file() else None,
                affected_sections=scope_plan["affected_sections"],
                affected_figures=scope_plan["affected_figures"],
                replan_figures=bool(article.get("deferred_polish")),
            )
        if session.cfg["formalization"]=="full":
            from . import lean
            coverage=lean.verify(session,graph,folder/"lean")
            unresolved += ["Lean pending for "+k for k in coverage["pending"]]
        article,edits=writing.build(session,packet,decision["thesis"],graph,out,issues,
                                    repair=repair_plan,defer_polish=defer_polish)
        session.tracker.event("draft",title=article["title"],edits=edits)
        review_packet={k:v for k,v in packet.items() if k not in ("prior_draft_for_revision","repair_response","overflow_context")}
        reports=research.audit(session,review_packet,graph,out,article)
        tagged = [("unresolved", t) for t in unresolved]
        tagged.extend(("exposition", t) for t in edits)
        for lens, rep in reports.items():
            tagged.extend((lens, t) for t in rep["tasks"])
        if (out/"hygiene.json").is_file():
            tagged.extend(("hygiene-advisory", t) for t in read(out/"hygiene.json").get("advisories", []))
        pre_triage = severity.triage(tagged)
        issues = list(pre_triage["blocking"])
        if auto:
            record=provenance.build(pub,article["title"],session.contributions,profile=session.cfg["venue"],
                target_journal=decision["recommended"],
                mode=session.mode,cycle="C"+last["cycle"],round_id=attempt,reports=reports,tasks=issues,
                coverage=provenance.lean_record(folder/"lean/coverage.json"),source=out/"article.json")
            render.compile_paper(out/"paper",dict(article,publication=pub,provenance=record,
                                  byline=session.cfg.get("byline",{})),graph,refs)
            provenance.save(out,record,reports)
            write(folder/"contributions.json",session.contributions)
        from .. import manuscript_review
        editorial_tasks = manuscript_review.gate(session.root,out,last["retrospective"],
                                                 session.cfg["venue"],session.mode, references=refs,
                                                 literature_search=packet.get("literature_search"),
                                                 settings=session.cfg,blocked=bool(issues))
        tagged.extend(("editorial", t) for t in editorial_tasks)
        cited=read(out/"paper/citations.json")
        if not cited:
            tagged.append(("citations", "Cite the relevant verified literature."))
        for k in context.get("required_citations",[]):
            if k not in cited:
                tagged.append(("citations", "Attribute the inherited result using [@"+k+"]."))
        overfull=read(out/"paper/layout.json")["overfull"]
        if overfull:
            tagged.append(("overflow", "Fix overflowing material. "+" ".join(overfull)[:1100]))
        triaged = severity.triage(tagged)
        write(folder/"severity.json", triaged)
        # In explicit fast preprint tier ('minor'), P1 local polish items after a repair pass
        # are logged as advisories once all P0 blockers are resolved.
        if session.cfg.get("editorial_stage") == "minor" and not triaged["p0"] and attempt >= 1:
            issues = []
            advisory_notes = list(dict.fromkeys([*triaged["p1"], *triaged["p2"]]))
        else:
            issues = list(triaged["blocking"])
            advisory_notes = list(triaged["advisory"])
        # Never finalize a manuscript whose figures and visual polish were deferred.
        if article.get("deferred_polish") and not issues:
            issues = [POLISH_REQUIRED]
        verdict=disposition(issues,attempt,session.mode=="codex-only")
        if auto:
            if verdict=="READY_FOR_AUTHOR_REVIEW":
                verdict="AUTOMATED_REVIEW_COMPLETE"
            provenance.decision(out,verdict,issues)
        saved=dict(verdict=verdict,repairs=attempt,claims=raw,issues=issues,
                   advisories=advisory_notes,
                   severity=dict(p0=len(triaged["p0"]),p1=len(triaged["p1"]),p2=len(triaged["p2"])),
                   path=str(out),hashes=manifest(out),journal=decision["recommended"])
        saved["supervision"] = supervision.assessment(
            supervision.MATH, verdict, mode=session.mode, target=session.cfg["venue"],
            recommended=decision["recommended"], blockers=issues, reviewed=not issues,
            achieved=not issues and "venue_guard" not in decision,
            reason=decision["fit_reason"])
        write(done,saved)
        session.tracker.event("decision",verdict=verdict,reason=" ".join(issues)[:900])
        telemetry.report(session.root)
        if verdict!="REPAIR":
            return saved
        prev=out


def run(root,settings,*,draft_now=False,context=None,fit_only=False):
    root=Path(root).resolve()
    context=context or {}
    with cycle.lock(root, archive=True):
        number=read(root/"state.json")["last"]["cycle"]
        snap,last=checkpoint(root,number)
        cfg=read(snap/"config.json")
        check(cfg.get("profile")==engine.PROFILE and not cfg.get("example"),"Expected a live CMP or ATMP project")
        check(last["mode"]==("codex-only" if settings["codex_only"] else "mixed"),"Preserve the provider profile")
        area=root/"work/consolidation"
        if not fit_only:
            from .. import retrospective
            plan = retrospective.gate(root, dict(track=engine.PROFILE, thesis=last["synthesis"]["thesis"],
                current=[c["id"] for c in last["synthesis"]["claims"]]),
                "codex-only" if settings["codex_only"] else "mixed", settings.get("allow_agy"))
            last = dict(last, retrospective=plan)
            context = dict(context, retrospective=plan)
        directory=area/number
        key=fingerprint(["coverage-v1",last["signature"],settings["codex_only"],context,draft_now,fit_only])
        directory=directory/key[:16]
        session=JournalSession(root,cfg,directory,**settings)
        if not (directory/"effective-policy.json").exists():
            from ..policies import freeze
            freeze(directory,cfg,session.mode)
        session.tracker=telemetry.Tracker(root,"C"+number)
        index=area/"editor-history.json"
        history=read(index) if index.exists() else []
        prior=[r for r in history if r["signature"]==last["signature"] and r["cycle"]<number]
        selection=directory/"selection.json"
        if selection.exists():
            verdict=read(selection)
            check(verdict["signature"]==last["signature"] and verdict["cycle"]==number,
                  "Mismatched editorial selection")
        else:
            if fit_only and last.get("scope"):
                verdict=dict(last["scope"])
            else:
                verdict=assess(session,snap,last,prior,draft_now or fit_only,context)
            if fit_only:
                verdict["assessment_only"]=True
            verdict["signature"]=last["signature"]
            write(selection,verdict)
        write(index,[r for r in history if r["cycle"]!=number]+[verdict])
        write(directory/"editor.md","\n\n".join([
            "# Journal assessment · "+verdict["action"],verdict["thesis"],
            "## Recommended venue · "+verdict["recommended"],verdict["audience"],verdict["fit_reason"],
            verdict.get("venue_guard",""),
            "## What could change the recommendation",verdict["higher_bar"],
            "Recorded test · "+str(verdict.get("boundary_test_id")) if verdict.get("tested_limit") else "",
            (verdict.get("tested_limit") or {}).get("test",""),(verdict.get("tested_limit") or {}).get("outcome",""),
            verdict.get("boundary_evidence",""),"## Scope",verdict["rationale"],verdict.get("advance_evidence",""),
            verdict.get("progress_check",""),
            "## Separate work",verdict["archived"],"## Open issue",
            verdict["blocker"] or "None identified by the editor.",
            "## Next test",verdict["next_test"],verdict["gain"],verdict["stop_condition"],
            verdict.get("guard","")])+"\n")
        write(area/"latest.json",dict(path=str(directory),editor=verdict))
        session.tracker.event("editor",verdict=verdict["action"],reason=verdict["rationale"],
                              journal=verdict["recommended"],selected=verdict["selected"])
        if fit_only:
            result=dict(verdict=last["verdict"],path=str(snap/f"round-{last['round']}"/"manuscript"),
                        journal=verdict["recommended"])
        elif verdict["action"]=="DRAFT":
            result=draft(session,snap,last,verdict,directory,context)
        else:
            result=dict(verdict="PAUSED" if verdict["action"]=="PAUSE" else "EXPLORE",
                        issues=[verdict["blocker"]],path=str(directory))
        if "supervision" not in result:
            item = None
            if verdict["action"] != "DRAFT":
                challenge = last.get("agenda",{}).get("investment")
                if last.get("agenda",{}).get("active") and challenge:
                    item = challenge
                else:
                    item = supervision.investment(verdict["next_test"], verdict["gain"],
                        verdict["stop_condition"], blocker=True, repeated=verdict["action"]=="PAUSE")
            result["supervision"] = supervision.assessment(
                supervision.MATH, result["verdict"], mode=session.mode, target=cfg["venue"],
                recommended=verdict["recommended"], blockers=result.get("issues",[]),
                reviewed=result["verdict"] in ("READY_FOR_AUTHOR_REVIEW","AUTOMATED_REVIEW_COMPLETE","ADVISORY_ONLY"),
                achieved=verdict["action"] == "DRAFT" and "venue_guard" not in verdict and not result.get("issues"),
                next_round=item, reason=verdict["fit_reason"])
        report = directory/"editor.md"
        write(report, report.read_text(encoding="utf8") + "\n".join(supervision.lines(result["supervision"])))
        write(area/"latest.json",dict(path=str(directory),editor=verdict,result=result))
        if result["verdict"]!="EXPLORE":
            session.tracker.event("end",verdict=result["verdict"],reason=result["path"])
        telemetry.report(root)
        return dict(result,editor=verdict)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--context",type=Path,help="Local attribution and additional citation records shared with the drafting team")
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--codex-only",action="store_true")
    mode.add_argument("--allow-agy",action="store_true")
    args=parser.parse_args()
    result=run(args.root,dict(live=True,codex_only=args.codex_only,allow_agy=args.allow_agy),
               draft_now=True,context=read(args.context) if args.context else {})
    print(result["verdict"],result["path"],flush=True)
