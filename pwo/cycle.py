"""One bounded iteration per workspace. No pushes and no submission endpoint."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess

from . import agents, consolidation, demo, discovery, editorial, evidence, exploration, figures, formal, narrative, paper, policy, team
from .common import Stop, check, clean_env, git, manifest, nonempty, read, strings, write
from .decision import audit, decide
from . import displays as display_review, layout as page_review, lengths, ml_article, opportunity, provenance

SAMPLE = Path(__file__).resolve().parents[1] / "examples/commuting"


def initialize(root):
    check(not root.exists(), "Choose a new workspace directory")
    shutil.copytree(SAMPLE, root)
    from .common import SCHEMA
    write(root/"project.json", dict(read(root/"project.json"), pwo_schema=SCHEMA))
    initialize_git(root)


def initialize_git(root, *additional):
    write(root / ".gitattributes", "* -text\n")
    write(root / ".gitignore", ".running\n*.tmp\n.pwo-notes/\n")
    write(root / "ledger.jsonl", "")
    git(root, "init", "--initial-branch=main")
    git(root, "add", ".gitattributes", ".gitignore", "inputs", "lean", "ledger.jsonl",
        "project.json", "references.lock.json", *additional)
    git(root, "commit", "-m", "Initialize dedicated paper workspace")


@contextmanager
def lock(root, *, archive=False):
    check((root / ".git").is_dir() and (root / "project.json").is_file(),
          "Expected a dedicated, initialized workspace")
    with exclusive(root):
        yield
        if archive:
            from .research_archive import checkpoint
            checkpoint(root)


@contextmanager
def exclusive(root):
    path = root / ".running"
    try:
        path.touch(exist_ok=False)
    except FileExistsError as exc:
        raise Stop("Workspace already running") from exc
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def commit(root, message, *paths):
    check(not git(root, "diff", "--cached", "--name-only"), "Existing staged files")
    git(root, "add", "--", *paths)
    git(root, "commit", "-m", message)
    return git(root, "rev-parse", "HEAD")


def experiment(root, config):
    # These are local, operator-owned commands. No parsing of agent text as shell code.
    for cmd in config.get("experiment_commands", []):
        check(strings(cmd) and cmd, "Expected an argument vector")
        result = subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL,
                                env=clean_env(), timeout=config.get("experiment_timeout", 1800))
        check(result.returncode == 0, "Experiment did not complete")


def report(decision):
    from .supervision import lines as assessment
    lines = ["# " + decision["verdict"], "", decision["reason"], "",
             f"Cycle {decision['cycle']} · {decision['mode']} · panel {decision['score']}/30",
             "", *("- " + r for r in decision["guards"]), "", "## Next work", ""]
    lines.extend(f"{i}. {s}" for i, s in enumerate(decision["tasks"], 1))
    lines += ["", "## Open findings", ""]
    lines.extend(f"- {k} · {v}" for k, v in decision["open"].items())
    lines.extend(assessment(decision.get("supervision")))
    if decision.get("votes"):
        def roster(role):
            votes = decision["votes"][role]
            skipped = decision.get("skipped",{}).get(role,{})
            models = team.recorded_panel(set(votes)|set(skipped))
            check(team.matches(models,votes,skipped),"Invalid reviewer absences")
            return models
        panel = roster(next(iter(decision["votes"])))
        lines += ["", "## Independent recommendations", "",
                  "| Review | " + " | ".join(m.title() for m in panel) + " |",
                  "|---" * (1 + len(panel)) + "|"]
        for role, votes in decision["votes"].items():
            actual = roster(role)
            check(actual == panel or (decision.get("selective_gemini") and role == "chair"
                                      and panel == team.FULL_PANEL and actual == team.DUAL_PANEL),
                  "Inconsistent review panels")
            skipped = decision.get("skipped",{}).get(role,{})
            lines.append("| " + role + " | " + " | ".join(
                votes.get(m, "Skipped (quota)" if m in skipped else "—") for m in panel) + " |")
    if decision["editorial"]:
        lines += ["", "## Manuscript edits", ""]
        lines.extend(f"- {key}" for key in decision["editorial"])
    lines.extend(opportunity.report(decision.get("opportunity")))
    return "\n".join(lines) + "\n"


def run(root, *, live=False, codex_only=False, allow_agy=False, retry=False,
        refresh=False, discover=False, experiments=False, review_only=False, resume=False,
        explore_only=False, full=False, rounds=3, applications_only=False,
        consolidate_only=False, batch_size=None, pilot=False):
    root = root.resolve()
    with lock(root, archive=True):
        config = read(root / "project.json")
        ml_article.profile(config)
        pub = config.get("publication", {})
        auto = provenance.enabled(pub)
        if auto and review_only:
            config["publication"] = dict(pub, preserve_byline=True)
        state = read(root / "state.json") if (root / "state.json").exists() else {}
        previous = policy.previous_work(state.get("last", {}))
        best = state.get("best", {})
        mode = ("codex-only" if codex_only else "live") if live else "fixture"
        check(not pilot or live, "Autonomous research requires a live run")
        check(mode != "fixture" or not (experiments or refresh or discover or codex_only),
              "Use --live for external actions")
        if not live:
            check({k:v for k,v in config.items() if k not in ("publication","pwo_schema")} == read(SAMPLE / "project.json") and
                  manifest(root / "inputs") == manifest(SAMPLE / "inputs"),
                  "Fixture mode only supports the unmodified example")
        routes = team.schedule(codex_only)
        check(not git(root, "diff", "--cached", "--name-only"), "Commit your staged work first")
        check(not (experiments and (codex_only or not (agents.GEMINI_PAUSED or allow_agy))),
              "Experiment execution requires the mixed team")
        if live and (root/"intake/sources.json").is_file():
            index = read(root/"intake/sources.json")
            if index.get("notes") or index.get("author_instructions"):
                from . import intake, prior as background
                current_inputs = manifest(root/"inputs")
                check(all(current_inputs.get(k)==v for k,v in index["inputs"].items()),
                      "Imported inputs changed before prior-work review")
                packet = intake._packet(root,index,"auto")
                config.update(background.context(root,index,True,
                              {k:v.get("excerpt","") for k,v in packet["artifacts"].items()}))
        screened = None
        from . import retrospective
        retrospect = None

        def review_history():
            return retrospective.gate(root, dict(track="machine-learning", brief=config["brief"],
                scope=(screened or {}).get("synthesis", {})),
                {"fixture":"example", "live":"mixed", "codex-only":"codex-only"}[mode], allow_agy)

        confirmation = None
        reopened = None
        if live and previous and not resume:
            from . import research
            reopened = research.handoff(root, previous, mode)
        if consolidate_only:
            check(not (full or resume or explore_only or review_only or applications_only or codex_only),
                  "Use the mixed team for consolidation, or the offline demo")
        if applications_only:
            check(not (experiments or full or resume or review_only), "Application review only")
        if applications_only or explore_only or not (full or resume or review_only):
            light = dict(explorer=routes["explorer"], probe=routes["math"], novelty="astra",
                         questioner="astra" if codex_only else agents.IDEATOR, investigator=routes["triage"],
                         mechanism=routes["math"], rival=routes["triage"], synthesis=routes["storyline"],
                         transfer="astra" if codex_only else agents.IMPLEMENTER,
                         impact="astra" if codex_only else agents.IMPLEMENTER, triage=routes["triage"])
            light.update({"applications": light["questioner"], "application-review": light["impact"]})
            light[opportunity.ROLE] = routes[opportunity.ROLE]
            if applications_only:
                light = {k: light[k] for k in ("applications", "application-review")}
            if live:
                check(codex_only or agents.GEMINI_PAUSED or allow_agy, "Use --allow-agy for the mixed exploration panel or --codex-only")
                for provider in set(map(agents.family, light.values())):
                    agents.auth(provider)
            pivot = previous.get("verdict") == "PIVOT_TO_RESEARCH" and previous.get("open")
            prior_open = {}
            if pivot:
                before = {k.removeprefix("evidence/raw/"): v for k, v in previous["hashes"].items()
                          if k.startswith("evidence/raw/") and k != "evidence/raw/confirmation.json"}
                current = manifest(root / "inputs")
                prior_open = dict(tasks=previous["tasks"][:3],
                                  unchanged=bool(before) and all(current.get(k) == v for k, v in before.items()))
                if opportunity.active(previous.get("opportunity")):
                    prior_open.update(opportunity=previous["opportunity"], cycle=previous["cycle"])
            if reopened:
                prior_open["research"] = {k: reopened[k] for k in ("measurements", "question", "tasks")}
                prior_open["unchanged"] = previous.get("hashes", {}).get("evidence/raw/review-tests.json") == (
                    next(iter(reopened["measurements"].values()))["sha256"])
            if experiments and (explore_only or (not consolidate_only and "consolidation" not in config)):
                agents.preflight(routes, allow_agy)
                target = exploration.next_test(root, config, mode)
                experiment(root, team.plan_execution(root, config, retry, target=target))
            active = consolidation.current(root, config, mode)
            if active and active["verdict"] in consolidation.COMPLETE:
                if consolidate_only:
                    consolidation.feedback(root, config, active)
                    return active
                if mode != "fixture":
                    context, confirmation = consolidation.feedback(root, config, active)
                    prior_open["consolidation"] = context
                    if pivot and previous["hashes"].get("evidence/raw/confirmation.json") != active["result_hash"]:
                        prior_open["unchanged"] = False
                    if active["verdict"] == "RETURN_TO_EXPLORATION":
                        prior_open["unchanged"] = True
            if consolidate_only:
                screened = exploration.saved(root, config, mode, prior_open)
                if not screened and not prior_open and (root / "intake/sources.json").is_file():
                    from .intake import seed
                    screened = seed(root, config, mode)
                check(screened, "Run exploration with current evidence and the same providers first")
            else:
                screened = exploration.screen(root, config, mode, light, prior_open, rounds, retry, applications_only,
                                              pilot=pilot, public_lookup=discover or refresh)
            if applications_only or explore_only:
                return screened
            if opportunity.active(screened.get("opportunity")):
                return screened
            if not consolidate_only and screened["verdict"] != "ADVANCE" and not (
                    screened["verdict"] == "NEEDS_EVIDENCE" and "consolidation" in config and not confirmation):
                return screened
            if mode == "codex-only":
                return screened
            if not confirmation or active["question"] != screened["synthesis"]["question"]:
                screened = dict(screened, retrospective=review_history())
                return consolidation.study(root, config, mode, screened, execute=experiments,
                                           limit=batch_size, retry=retry)
            check(active["verdict"] == "REASSESS", "Failed confirmation requires renewed exploration")
        scope = None
        if live and not (resume or review_only) and (root/"research/strategy/control.json").exists():
            from . import synthesis
            scope = synthesis.writing_plan(root)
        if live and not codex_only:
            agents.preflight(routes, allow_agy)
        elif live and not screened:
            agents.auth("codex")
        cycles = root / "cycles"
        cycles.mkdir(exist_ok=True)
        n = 1 + max([int(p.name) for p in cycles.iterdir() if p.name.isdecimal()] or [0])
        cycle = f"{n - 1 if resume else n:04d}"
        folder = cycles / cycle
        snapshot = folder / "snapshot"
        tag = f"cycle-{cycle}-rc1"
        if auto:
            (folder/"work/model-calls").mkdir(parents=True, exist_ok=True)
        if resume:
            original = read(folder / "run.json")
            if mode == "codex-only" and original["routes"].get("revision") == "astra":
                # Older advisory manifests listed the unused revision slot.
                original["routes"].pop("revision")
                original["routes"].setdefault("experiment-plan", "astra")
            check(original["mode"] == mode and original["routes"] == (routes if live else {}),
                  "Resume with the original providers and mode")
            check(not (discover or experiments or refresh or review_only),
                  "Resume only continues the panel, omit pre-review options")
            refresh = original["refresh"]
            head = git(root, "rev-parse", tag)
            check(git(root, "rev-parse", "HEAD") == head and
                  not git(root, "diff", "--name-only", tag), "Expected unchanged release candidate")
            hashes = read(folder / "gates.json")["sha256"]
            check(hashes == manifest(snapshot), "Release candidate drift")
            refs = read(snapshot / "evidence/references.json")
            proofs = read(snapshot / "paper/obligations.json")
        else:
            if not review_only:
                retrospect = review_history()
            snapshot.mkdir(parents=True)
            from . import policies
            policies.freeze(snapshot, config, mode, routes if live else {})
            if retrospect:
                write(snapshot/"retrospective.json", retrospect)
            write(folder / "run.json", {"mode": mode, "routes": routes if live else {},
                                         "confirmation": active["study"] if confirmation else None,
                                         "models": agents.MODELS if live else {},
                                         "consultations": team.MILESTONE_PANEL if mode == "live" else [],
                                         "refresh": refresh, "experiments": experiments, "review_only": review_only})
        try:
            def ask(role, context=None):
                from .research_exchange import attach
                context = attach(config, mode, role, context)
                print(f"[{root.name}/{cycle}] {role}", flush=True)
                if retrospect and context is not None and role in ("storyline","math","outline","writer",*agents.PANEL):
                    context["retrospective"] = retrospect
                if scope and role in ("storyline","math","outline","writer") and context is not None:
                    context["research_synthesis"] = (scope if role in ("math","writer") else
                                                      {k:v for k,v in scope.items() if k!="retained"})
                if role in ("engineer","storyline","math","outline","literature","writer") and context is not None:
                    if "prior_work" in config and "prior_work" in context:
                        context["previous_tasks"] = context["prior_work"]
                    context.update({k:config[k] for k in ("author_instructions","prior_work","notes_coverage")
                                    if k in config})
                if mode == "live" and role in team.CONSULTATIONS:
                    data = team.consult(role, snapshot, context, folder, retry, refs=(
                        config["references"] if role == "literature" else refs if role == "novelty" else None),
                        proofs=proofs if role == "theory" else None, resume=resume)
                elif mode == "live" and role == "writer":
                    first, *revisers = routes["writer"]
                    data = agents.ask(role, snapshot, context, first, retry)
                    write(folder / "work" / f"{first}-draft.json", data)
                    for model in revisers:
                        data = agents.ask(role, snapshot, dict(context, draft_to_revise=data), model, retry)
                elif live:
                    data = agents.ask(role, snapshot, context, routes[role], retry)
                else:
                    data = demo.reply(role)
                target = folder / "work"
                write(target / f"{role}.json", data)
                return data

            def prepare():
                brief = {"brief": config["brief"], "limitations": config["limitations"],
                         "prior_work": previous.get("tasks", []),
                         "blockers": previous.get("open", {})}
                measures = {**config["metrics"], **(confirmation or {}).get("specs", {}),
                            **(reopened or {}).get("specs", {})}
                if reopened:
                    brief["review_experiments"] = dict(question=reopened["question"],
                        scope="Exploratory evidence only. Preserve failed predictions and adverse comparisons.")
                if screened:
                    write(snapshot / "exploration.json", screened)
                    brief["exploration"] = exploration.handoff(screened, measures)
                    brief["confirmation_protocol"] = confirmation["protocol"]
                imported = read(root / "draft.json") if review_only else None
                article = ml_article.profile(config,imported=imported["sections"][1]["heading"] if imported else "")
                choose = not review_only and config.get("ml_article",{}).get("type")=="auto"
                comparisons = ml_article.comparisons(config, brief.get("confirmation_protocol"))
                if comparisons:
                    brief["comparisons"] = comparisons
                brief["ml_article"] = dict(article,type="auto") if choose else article
                prior = best.get("cycle")
                if prior:
                    brief["prior_draft"] = read(cycles / prior / "work/writer.json")
                edits = previous.get("editorial", {})
                if previous.get("regression") and prior:
                    edits = policy.previous_work(read(cycles / prior / "decision.json")).get("editorial", {})
                engineering = ask("engineer", {**brief, "measurements": measures})
                check(nonempty(engineering["plan"]) and strings(engineering["gaps"]), "Invalid plan")
                write(folder / "plan.md", "# Research plan\n\n" + engineering["plan"] + "\n")
                if experiments and not screened:
                    experiment(root, team.plan_execution(root, config, retry))
                if screened:
                    check(screened["fingerprint"] == exploration.fingerprint(root, config, mode, prior_open),
                          "Evidence changed since exploration")
                    check(active == consolidation.current(root, config, mode), "Confirmation inputs changed")
                    consolidation.feedback(root, config, active)
                metrics, refs = evidence.capture(root, snapshot, config, cycle, refresh, confirmation, reopened)
                if comparisons:
                    write(snapshot/"evidence/comparisons.json", comparisons)
                anchors = list(metrics) + list(refs)
                intent = ask("storyline", {"brief": config["brief"], "limitations": config["limitations"],
                                          "exploration": brief.get("exploration"),
                                          "available_anchors": anchors,
                                          "previous_mismatch": edits.get("alignment", [])})
                brief["storyline"] = narrative.validate("storyline", intent, anchors=anchors)
                write(snapshot / "narrative/storyline.json", intent)
                from . import policies
                rules = editorial.guide(article, choose=choose)
                if not review_only:
                    from . import milestones
                    guidance = milestones.brief(root,snapshot,config,"machine-learning",mode,
                        question=config["brief"],contribution_type=brief["ml_article"]["type"],
                        venue=config.get("venue",""), audience="Machine learning researchers")
                    if guidance:
                        brief["structural_guidance"] = guidance
                writing_rules = dict(rules, STYLE=rules["STYLE"]+policies.preferences(config, "writer",shared=True))
                if live and not review_only and config.get("theory", True):
                    math = ask("math", dict(brief=config["brief"], story=intent,
                                            definitions=config.get("definitions", "")))
                    check(strings(math["results"]) and strings(math["open"]), "Invalid math report")
                    brief["theory"] = math
                outline = ask("outline", {**brief, "engineer": engineering, "guide": writing_rules,
                                          "chart": config.get("chart")})
                check(strings(outline["sections"]) and outline["sections"] and
                      all(nonempty(outline.get(k)) for k in ("question", "contribution", "query",
                                                             "visual")), "Invalid outline")

                if choose:
                    check(nonempty(outline.get("article_type")), "Select a supported ML article type")
                    article = ml_article.profile(config,proposal=outline["article_type"])
                    brief["ml_article"] = article
                    rules = editorial.guide(article)
                    writing_rules = dict(rules, STYLE=rules["STYLE"]+policies.preferences(config, "writer",shared=True))
                check(set(article["design_metrics"])<=metrics.keys(), "Unknown benchmark design metric")
                write(snapshot/"editorial/article.json",article)

                search = discovery.for_project(root, config, live=live, required=discover, outline=outline["query"],
                                               verified=refs.values() if refresh else ())
                if live and config.get("public_query") is not False and previous:
                    from .mathphys import literature as _mp_lit
                    open_notes = [
                        (item if isinstance(item, str) else str(item.get("summary") or item.get("blocker") or item))
                        for item in (previous.get("open", {}).values() if isinstance(previous.get("open"), dict)
                                     else previous.get("open") or ())
                    ]
                    prior_notes = list(previous.get("tasks", ())) + open_notes + [
                        e.get("problem", "") + " " + e.get("action", "")
                        for items in edits.values() if isinstance(items, list)
                        for e in items if isinstance(e, dict)
                    ]
                    for q in _mp_lit.extract_search_queries(prior_notes, existing_search=search):
                        try:
                            search = _mp_lit.merge_literature_search(search, discovery.cached_search(root, q))
                        except (OSError, Stop, KeyError, TypeError, ValueError):
                            pass
                if search:
                    # The blind novelty panel sees the same public hits, never the writer's assessment.
                    write(snapshot/"evidence/literature-search.json", search)
                write(folder/"work/leads.json", search["leads"] if search else [])

                chart = config.get("chart")
                displays = paper.display_plan(metrics, chart, config.get("tables"), paper.supplement(snapshot))
                directed = config.get("visuals", True) and not chart
                brief["director_selects_tables"] = bool(directed)
                lit = ask("literature", {"outline": outline})
                check(set(lit["sources"]) == set(refs) and strings(lit["gaps"]),
                      "Literature agent omitted a registered source")
                if review_only:
                    draft = imported
                    write(folder / "work/writer.json", draft)
                else:
                    draft = ask("writer", {**brief, "outline": outline, "literature": lit,
                                           "engineer": engineering, "displays": [d for d in displays if d["finding"]],
                                           "guide": writing_rules, "section_feedback": edits})
                editorial.validate(draft,article=article)
                visuals = None
                if directed:
                    visuals = figures.produce(snapshot / "visuals", draft, metrics, intent, live, retry,
                                              {k: v for k, v in edits.items()
                                               if k == "opening" or k.startswith(("figure", "table", "supplement-flow"))
                                               or k in ("length", "layout", "tone")}, tables=displays, article=article)
                    draft = figures.attach(draft, visuals)
                assets = figures.RenderSet(snapshot, displays, visuals, metrics, retry)
                pdf_dir = snapshot / "paper"
                warnings = []

                def preview(state):
                    candidate, items = state
                    records, settings = assets.sync(items)
                    paper.render(pdf_dir, candidate, metrics, refs, chart, config.get("tables"), records,
                                 publication=config.get("publication"),settings=settings)
                    paper.verify_inputs(snapshot, dict(config, metrics=measures))
                    warnings.clear()
                    try:
                        if article["main_pages"] == ml_article.DEFAULT_PAGES:
                            warnings.extend(paper.compile_pdf(pdf_dir))
                        else:
                            warnings.extend(paper.compile_pdf(pdf_dir, article["main_pages"]))
                    except paper.LayoutLimit:
                        if not live or review_only:
                            raise
                    if not (pdf_dir/"main.pdf").is_file():
                        return None
                    positions = read(pdf_dir/"layout.json")
                    budget = lengths.ml_report(candidate, positions)
                    write(pdf_dir/"section-budget.json", budget)
                    return dict(starts=positions["starts"], main_end=positions["main_pages"],
                                displays=display_review.catalog(positions["displays"],items),
                                oversized=positions["oversized"],
                                supplement=[k for k in positions["starts"] if k.startswith("appendix-")],
                                end=positions["supp_end"], errors=positions["errors"], budget=budget,
                                warnings=list(warnings))

                def judge(task, images):
                    return agents.ask("layout", snapshot, task, "astra", retry, images=images)

                import threading
                ml_revise_lock = threading.Lock()

                def revise(candidate, key, feedback, images):
                    def request(payload):
                        lead = routes["writer"][0] if mode == "live" else routes["writer"]
                        return agents.ask("layout-writer", snapshot, payload, lead, retry, images=images)
                    return page_review.ml_edit(candidate[0], key, feedback, request, article, lock=ml_revise_lock)

                defer_ml_polish = bool(config.get("defer_layout_on_research")
                                       and previous and previous.get("verdict") == PIVOT)
                (draft, items), _ = page_review.refine(pdf_dir, (draft, assets.items), preview,
                                                        judge if (live and not defer_ml_polish) else None,
                                                        None if review_only else revise, assets.repair,
                                                        parallel_sections=True)
                visuals, settings = assets.sync(items,final=True)
                displays = paper.styled(paper.arrange(displays,visuals),settings)
                if chart:
                    chart = dict(chart,caption=items["figure"]["caption"])
                editorial.save_inputs(snapshot, draft, intent, displays, rules,
                                      brief.get("exploration", {}).get("application_studies"), comparisons)
                proofs = read(pdf_dir/"obligations.json")
                if live and not review_only:
                    write(folder/"work/writer.json", draft)
                lean = config.get("lean", {})
                formal.run(snapshot / "paper/main.tex", snapshot / "formal", lean, root,
                           live=bool(live and lean and not review_only and not codex_only),
                           build=bool(live and lean.get("check")), sync=bool(live and lean.get("sync")),
                           limit=lean.get("limit", 0))
                narrative.save_opening(snapshot, chart)
                from . import manuscript_review
                manuscript_review.gate(root, snapshot, retrospect, "machine-learning", mode, scope,
                                       references=refs, literature_search=search)
                from . import hygiene
                count = lengths.abstract_words(draft["abstract"])
                abs_check = hygiene.check_abstract_length(draft["abstract"])
                if abs_check["blocker"]:
                    warnings.append(abs_check["blocker"])
                elif abs_check["advisory"]:
                    warnings.append(abs_check["advisory"])
                hashes = manifest(snapshot)
                write(folder / "gates.json", {"status": "pass", "warnings": warnings,
                                              "abstract_words": count, "deferred_polish": defer_ml_polish,
                                              "sha256": hashes})
                head = commit(root, f"Freeze {tag}", f"cycles/{cycle}/snapshot",
                              f"cycles/{cycle}/gates.json", f"cycles/{cycle}/run.json",
                              "ledger.jsonl", "project.json",
                              "references.lock.json")
                git(root, "tag", tag, head)
                return head, hashes, refs, proofs

            if not resume:
                head, hashes, refs, proofs = prepare()

            alignment = narrative.compare(folder, mode, routes, retry, resume)
            sections = editorial.review_all(folder, mode, routes["section"], retry, resume)

            if (snapshot / "visuals/index.json").exists():
                for record in read(snapshot / "visuals/index.json")["records"]:
                    key = record["job"]["id"]
                    sections[key] = editorial.validate_report(key, record["review"])
                    write(folder / "editorial" / (key + ".json"), sections[key])

            def review(role):
                cached = folder / "work" / f"{role}.json"
                if not cached.exists():
                    cached = folder / "reviews" / f"{role}.json"
                if resume and mode != "live" and cached.exists():
                    try:
                        result = audit(role, read(cached), refs, proofs)
                    except (Stop, KeyError, TypeError, ValueError):
                        result = audit(role, ask(role), refs, proofs)
                else:
                    result = audit(role, ask(role), refs, proofs)
                write(folder / "reviews" / f"{role}.json", result)
                return result

            reviews = team.review_panel(mode, review)
            write(folder / "proof-ledger.json", reviews["theory"]["proofs"])
            write(folder / "citation-audit.json", reviews["novelty"]["citations"])
            risk = team.risk(snapshot, folder, retry, resume) if mode == "live" else None
            prospect = opportunity.manuscript(folder, snapshot, mode, retry)
            proposal = ask("chair", {"risk": risk, "opportunity": prospect, "reports": reviews,
                                     "editorial": sections, "alignment": alignment,
                                     "review_warning": editorial.review_warning(sections),
                                     "previous": previous, "sha256": hashes})
            changes = editorial.summarize(folder, sections, proposal["coherence"], mode)
            layout = snapshot / "paper/layout.json"
            if layout.exists():
                policy.apply_layout_edits(changes, read(layout))
            visual = snapshot/"layout-review.json"
            if visual.is_file() and read(visual)["outstanding"]:
                changes["layout"] = read(visual)["outstanding"]
            gates_info = read(folder / "gates.json") if (folder / "gates.json").is_file() else {}
            if gates_info.get("deferred_polish"):
                changes["layout"] = [*changes.get("layout", []),
                                     "Complete visual layout refinement after research revision."]
            if risk and risk["blockers"]:
                changes["risk"] = risk["blockers"]
            if alignment["edits"]:
                changes["alignment"] = alignment["edits"]
            if (snapshot/"coverage.json").is_file():
                coverage = read(snapshot/"coverage.json")
                wording = coverage.get("tone", [])
                revisions = [task for task in coverage["tasks"] if task not in wording]
                if revisions:
                    changes["coverage"] = revisions
            else:
                # Review-only imports skip the retrospective panel.
                from . import tone
                wording = tone.revisions(snapshot, (snapshot/"paper/main.tex").read_text(encoding="utf8"))
            if wording:
                changes["tone"] = wording
            check(hashes == manifest(snapshot), "Candidate changed during review")
            decision = decide(reviews, proposal, previous, hashes, cycle, mode, best, refresh, changes,
                              prospect=prospect)
            if (snapshot / "formal/coverage.json").exists():
                ledger = read(snapshot / "formal/coverage.json")
                if ledger["source_sha256"]:
                    check(ledger["source_sha256"] == formal.sources(formal.project(root, config["lean"])),
                          "Lean sources changed during review. Recheck the candidate.")
                formal.guard(decision, ledger)
            decision.update(tag=tag, commit=head)
            if auto:
                provenance.finish_ml(folder, pub, mode, decision, reviews, read(folder/"run.json").get("review_only"))
            write(folder / "decision.json", decision)
            write(folder / "decision.md", report(decision) + "\n[Section feedback](editorial/index.md)"
                  + " · [First reading](narrative/index.md)\n")
            if not decision["regression"]:
                best = {"cycle": cycle, "score": decision["score"], "tag": tag}
            write(root / "state.json", {"last": decision, "best": best})
            write(root / "state.md", report(decision)
                  + f"\n[Section feedback](cycles/{cycle}/editorial/index.md)"
                  + f" · [First reading](cycles/{cycle}/narrative/index.md)\n\nWorking draft at "
                  + f"[{best['tag']}](cycles/{best['cycle']}/snapshot/paper/main.pdf)\n")
            if (folder / "blocked.json").exists():
                (folder / "blocked.json").replace(folder / "prior-block.json")
            commit(root, f"Record panel for {tag}", f"cycles/{cycle}", "state.json", "state.md")
            return decision
        except Exception as exc:
            write(folder / "blocked.json", {"cycle": cycle, "status": "BLOCKED", "reason": str(exc)})
            raise
