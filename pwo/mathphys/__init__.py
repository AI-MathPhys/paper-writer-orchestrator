"""Journal profile dispatch. Unmarked workspaces always retain the ML lifecycle."""
import json
from pathlib import Path
import tempfile
import uuid

from .. import cycle, discovery, evidence, ingest, prior as background, provenance
from ..common import check, git, manifest, nonempty, read, write
from ..formal import fingerprint
from .engine import PROFILE, VENUES, Session


def selected(root):
    path = root / "project.json"
    return path.is_file() and read(path).get("profile") == PROFILE


def initialize(args):
    root = args.root.resolve()
    if not selected(root):
        check(not root.exists() and args.venue in VENUES, "Choose a new workspace and --venue CMP or ATMP")
        check(not args.example or not (args.idea or args.source or args.live), "Example requires no other sources")
        idea = "How does a conserved observable behave under a sequence of updates?" if args.example else args.idea
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root.parent) as temp:
            stage = Path(temp) / "project"
            index = ingest.collect(stage, args.source, idea)
            background.attach(stage,index,getattr(args,"background",None),idea)
            write(stage / "intake/sources.json", index)
            write(stage / "references.lock.json", index["references"])
            from ..common import SCHEMA
            write(stage / "project.json", dict(pwo_schema=SCHEMA, profile=PROFILE, venue=args.venue, example=args.example,
                  formalization=args.formalization or "off", references=index["references"]))
            write(stage / ".gitignore", ".running\n*.tmp\nformalization/\nwork/\n.pwo-notes/\n")
            write(stage / ".gitattributes", "* -text\n")
            git(stage, "init", "--initial-branch=main")
            git(stage, "add", ".")
            git(stage, "commit", "-m", "Initialize mathematical physics project")
            stage.rename(root)
    else:
        check(args.command == "intake" and not (args.profile == "machine-learning" or args.venue
              or args.source or args.idea or args.formalization or args.example), "Reuse with intake and no new sources")
    pub = provenance.configure(root, args)
    print("Initialized", root)
    if not args.live and args.goal in ("polish", "finalize"):
        provenance.polish(root/"intake", pub, "local")
    if args.live:
        from .. import goals
        if goals.dispatch(root, args) is not None:
            return
        result = run(root, "intake", live=True, codex_only=args.codex_only, allow_agy=args.allow_agy,
                     share_notes=getattr(args,"share_notes",False),
                     assess_only=args.assess_only, goal=args.goal)
        print(result["verdict"], result["output"])


def sources(root, config, opts):
    refs = config["references"]
    if refs:
        locked = ({k: evidence.resolve(v["id"]) for k,v in refs.items()} if opts.get("refresh")
                  else read(root / "references.lock.json"))
        evidence.references(refs, locked)
    packet = dict(references=refs, documents={})
    index = read(root / "intake/sources.json")
    records = index["artifacts"]
    budget = 56000 // len(records)
    for key, item in records.items():
        file = (root / "inputs" / item["file"]).resolve()
        check(file.parent == root / "inputs", "Source outside inputs")
        content = file.read_text(encoding="utf-8-sig")
        if len(content) > budget:
            content = content[:budget//2] + "\n[Excerpt, middle omitted]\n" + content[-budget//2:]
        packet["documents"][key] = content
    packet.update(background.context(root,index,opts.get("live"),packet["documents"],
                                     share=opts.get("share_notes",False)))
    links = root/"work/literature/links.json"
    scout = opts.get("supervised") and links.is_file() and read(links).get("_discover") is True
    search = discovery.for_project(root, config, live=opts.get("live"), required=opts.get("discover"),
                                   verified=locked.values() if refs and opts.get("refresh") else (),
                                   lookup=scout)
    if search:
        packet["literature_search"] = search
    return packet


def run(root, command="run", **opts):
    from . import research, writing, lean
    root = root.resolve()
    config = read(root / "project.json")
    pub = config.get("publication", {})
    auto = provenance.enabled(pub)
    check(config["profile"] == PROFILE and config["venue"] in VENUES
          and config["formalization"] in ("full", "off"), "Invalid mathematical physics profile")
    check(command in ("intake", "explore", "consolidate", "run", "iterate"), "Use explore for mathematical investigations")
    check(not (opts.get("full") or opts.get("local_runners") or opts.get("batch_size")),
          "ML triage bypass, local research runners and benchmark batching do not apply here")
    rounds = opts.get("rounds", 3)
    check(1 <= rounds <= 24, "Choose 1 to 24 rounds")
    if opts.get("no_lean"):
        config["formalization"] = "off"
    with cycle.lock(root, archive=True):
        check(not git(root, "diff", "--cached", "--name-only"), "Existing staged files")
        state = root / "state.json"
        previous = read(state)["last"] if state.exists() else {}
        mode = dict(live=bool(opts.get("live")), codex_only=bool(opts.get("codex_only")))
        def signature():
            return fingerprint([config, mode, manifest(root / "inputs"), read(root / "intake/sources.json"),
                                read(root / "references.lock.json"), read(root / "project.json")])
        stamp = signature()
        prior = previous if previous.get("signature") == stamp else {}
        number = int(previous.get("cycle", 0)) + 1
        code = f"{number:04d}"
        settings = {k:v for k,v in opts.items() if k not in ("resume", "retry")}
        workspace = root / "work" / code / fingerprint([stamp, command, settings])[:16]
        session_type = Session
        if opts.get("supervised"):
            from . import compact
            session_type = compact.JournalSession
        session = session_type(root, config, workspace, **mode, allow_agy=opts.get("allow_agy"), retry=opts.get("retry"))
        if opts.get("supervised"):
            from .telemetry import Tracker
            session.tracker = Tracker(root,code)
            session.tracker.event("cycle",mode=session.mode)
        packet = sources(root, config, opts)
        assessment = session.ask("intake", packet)
        check(assessment["route"] in ("explore", "consolidate", "write") and nonempty(assessment["question"]),
              "Invalid mathematical intake")
        packet["question"] = assessment["question"]
        write(root / "intake/assessment.json", assessment)
        if opts.get("assess_only") or opts.get("goal") == "plan":
            return dict(verdict="ASSESSED", output=str(root / "intake/assessment.json"))
        if command == "intake":
            command = {"write":"run"}.get(assessment["route"], assessment["route"])
            if opts.get("goal") in ("explore", "consolidate"):
                command = opts["goal"]
        if opts.get("review_only") or opts.get("goal") in ("polish", "finalize"):
            result = writing.review_existing(session, packet)
            provenance.polish(root/"intake", pub, session.mode, session.contributions)
            return result
        if command == "iterate":
            check(prior and opts.get("autonomous"), "Use iterate --autonomous with a prior journal cycle")
        folder = root / "cycles" / code
        check(not folder.exists(), "A cycle with this ID already exists")
        snap = workspace / "snapshot"
        if snap.exists():
            # Keep partial files for diagnosis. Reuse only input-bound role receipts.
            snap.rename(workspace / ("interrupted-" + uuid.uuid4().hex))
        write(snap / "config.json", config)
        from ..policies import freeze
        freeze(snap, config, session.mode)
        if opts.get("supervised"):
            from . import literature
            literature.attach(session, packet, prior.get("tasks", []), snap)
        write(snap / "sources.json", packet)
        write(snap / "intake.json", assessment)
        feedback = prior.get("tasks", [])
        history = prior.get("history", [])
        memory = prior.get("companion_state", {})
        last = prior.get("synthesis")
        if opts.get("supervised"):
            from . import agenda
            plan = agenda.initial(prior)
        if opts.get("supervised") and prior and prior["verdict"]=="REVISE":
            previous_article = (root/"cycles"/previous["cycle"]/"snapshot"/
                                f"round-{previous['round']}"/"manuscript/article.json")
            if previous_article.is_file():
                packet["prior_draft_for_revision"] = read(previous_article)
        if opts.get("supervised") and prior:
            editorial = root/"work/consolidation/editor-history.json"
            decisions = read(editorial) if editorial.exists() else []
            if decisions and not plan["active"]:
                editor = decisions[-1]
                if (editor["cycle"]==prior["cycle"] and editor["signature"]==stamp
                        and editor["action"]=="EXPLORE"):
                    packet["editor_test"] = {k:editor[k] for k in
                                             ("blocker","next_test","gain","stop_condition")}
                    write(snap/"editor-test.json",packet["editor_test"])
            log = root/"work/monitor/history.json"
            attempts = read(log) if log.exists() else []
            if attempts and not attempts[-1]["progress"] and attempts[-1]["cycle"]==prior["cycle"]:
                feedback = [*feedback,"This approach stalled. Try a materially different proof or falsifier. "
                            + attempts[-1]["reason"]]
        mature = assessment["route"] != "explore" and not feedback
        verdict = "EXPLORE"
        for idx in range(1, rounds + 1):
            rnd = snap / f"round-{idx}"
            session.contributions.clear()
            if opts.get("supervised"):
                session.tracker.round = idx
            repeat = idx == 1 and last and prior["verdict"] in ("CONSOLIDATED", "REVISE", "LEAN_PENDING", "SCREENED")
            if repeat and command in ("run", "consolidate"):
                if auto:
                    session.contributions.extend(provenance.carried(root, prior))
                claims = research.graph(last["claims"])
                write(rnd / "synthesis.json", last)
                write(rnd / "graph.json", claims)
            else:
                context = dict(packet, past_directions=history)
                previous_research = last
                if opts.get("supervised"):
                    previous_research, repair = agenda.research_input(last, plan, feedback)
                    if repair and prior.get("scope"):
                        chosen=prior["scope"]
                        previous_research=dict(previous_research,thesis=chosen["thesis"],
                            claims=[c for c in last["claims"] if c["id"] in chosen["selected"]])
                    context.update(focus=plan["active"], extension_used=bool(plan["completed"]),
                                   repair_only=repair)
                    write(rnd/"incoming-agenda.json", plan)
                execute = opts.get("experiments") or opts.get("autonomous") or opts.get("goal") in ("auto","explore")
                last, claims = research.explore(session, context, rnd, previous_research, feedback,
                    execute, mature and idx == 1 and not opts.get("supervised"),
                    memory=memory)
                if (rnd/"companions.json").exists():
                    memory = read(rnd/"companions.json")["state"]
                if opts.get("supervised"):
                    session.tracker.event("explored",ready=last["ready"])
                    plan = agenda.challenge(session,packet,last,feedback,history,rnd,plan)
                history = (history + [dict(thesis=last["thesis"], selection=last["selection"],
                                           deferred=last["deferred"], next=last["next"])])[-24:]
            scope = None
            if last["ready"] and (opts.get("supervised") or command in ("run","consolidate")):
                from .. import retrospective
                packet["retrospective"] = retrospective.gate(
                    root, dict(track=engine.PROFILE, thesis=last["thesis"], current=list(claims)),
                    session.mode, opts.get("allow_agy"), snapshot=snap, save_to=rnd)
            if opts.get("supervised") and last["ready"]:
                candidate=dict(cycle=code,signature=stamp,synthesis=last,agenda=plan,
                               tasks=feedback,verdict="CONSOLIDATE",retrospective=packet["retrospective"])
                scope=compact.manuscript_scope(session,snap,candidate,prior)
                claims=compact.closure(claims,scope["roots"])
                check(list(claims)==scope["selected"],"Changed manuscript dependencies")
                write(rnd/"selected-graph.json",claims)
            if auto:
                write(rnd/"research-calls.json", session.contributions)
            pending = []
            if config["formalization"] == "full" and claims:
                coverage = lean.verify(session, claims, rnd / "lean")
                pending = coverage["pending"]
            if not last["ready"]:
                verdict, feedback = "EXPLORE", [last["next"]]
                continue
            scientific = dict(packet, challenges=feedback, diagnostics=last.get("diagnostics", {}))
            if scope:
                scientific.update(scope=scope["thesis"],audience=scope["audience"],
                                  recommended_journal=scope["recommended"],editor_objection=scope["blocker"])
            reports = research.audit(session, scientific, claims, rnd)
            issues = [task for r in reports.values() for task in r["tasks"]]
            if any(r["verdict"] == "RESEARCH" for r in reports.values()):
                verdict, feedback = "EXPLORE", issues
                continue
            if pending:
                verdict, feedback = "LEAN_PENDING", ["Resolve formalization of " + k for k in pending]
                break
            if command in ("explore", "consolidate", "iterate"):
                if issues:
                    verdict, feedback = "REVISE", issues
                    break
                verdict = "CONSOLIDATED" if command == "consolidate" else "SCREENED"
                feedback = []
                break
            # Writing-only objections belong with the writer, and remain
            # visible to the fresh scientific audit of the assembled article.
            if issues:
                feedback = list(dict.fromkeys([*feedback, *issues]))
                scientific.update(challenges=feedback)
            output = rnd / "manuscript"
            thesis = scope["thesis"] if scope else last["thesis"]
            article, edits = writing.build(session, scientific, thesis, claims, output, feedback)
            if opts.get("supervised"):
                session.tracker.event("draft",title=article["title"],edits=edits)
            final = research.audit(session, scientific, claims, output, article)
            feedback = edits + [task for r in final.values() for task in r["tasks"]]
            if auto:
                record = provenance.build(pub, article["title"], session.contributions, profile=config["venue"],
                    mode=session.mode, cycle=code, round_id=idx, reports=final, tasks=feedback,
                    coverage=provenance.lean_record(rnd/"lean/coverage.json"), source=output/"article.json",
                    diagnostics=last.get("diagnostics", {}))
                writing.render.compile_paper(output/"paper", dict(article, publication=pub, provenance=record,
                    byline=config.get("byline", {})), claims, packet["references"])
                provenance.save(output, record, final)
            if any(r["verdict"] == "RESEARCH" for r in final.values()):
                verdict = "EXPLORE"
                continue
            from .. import manuscript_review
            feedback.extend(manuscript_review.gate(root, output, packet["retrospective"],
                                                    config["venue"], session.mode, references=packet["references"],
                                                    literature_search=packet.get("literature_search"),
                                                    settings=config, blocked=bool(feedback)))
            if (session.mode == "mixed" or opts.get("supervised")) and not read(output / "paper/citations.json"):
                feedback.append("Register, verify and cite the relevant literature.")
            elif session.mode == "mixed" and not opts.get("refresh"):
                feedback.append("Refresh the reference metadata before finalizing the manuscript.")
            if read(output / "paper/layout.json")["overfull"]:
                feedback.append("Resolve overfull material in the rendered article.")
            verdict = ("REVISE" if feedback else "READY_FOR_AUTHOR_REVIEW" if session.mode == "mixed"
                       else "EXAMPLE" if session.mode == "example" else "ADVISORY_ONLY")
            if auto and verdict == "READY_FOR_AUTHOR_REVIEW":
                verdict = "AUTOMATED_REVIEW_COMPLETE"
            break
        if auto and (rnd/"manuscript/provenance.json").is_file():
            provenance.decision(rnd/"manuscript", verdict, feedback)
        check(signature() == stamp, "Project inputs changed during the cycle")
        last_run = dict(cycle=code, signature=stamp, verdict=verdict, round=idx, history=history,
                        tasks=feedback, synthesis=last, mode=session.mode, formalization=config["formalization"],
                        companion_state=memory)
        if opts.get("supervised"):
            last_run["agenda"] = plan
            if scope:
                last_run["scope"] = scope
            write(snap/"follow-ups.json", plan["follow_ups"])
        from .. import supervision
        item = plan.get("investment") if opts.get("supervised") else None
        problems = last.get("challenge",{}).get("blockers",[])
        if verdict == "EXPLORE" and last["ready"] and feedback:
            # A post-selection scientific objection supersedes the previous
            # opportunity. The next round must repair the selected graph.
            problems = feedback
            item = supervision.investment(feedback[0], "Repair the selected claim.",
                "Recheck the revised statement and proof against the evidence.", blocker=True)
        elif verdict == "EXPLORE" and not item:
            item = supervision.investment(last["next"], last["thesis"],
                "Reassess the central result and proof obligations.", discovery=True)
        elif verdict == "LEAN_PENDING":
            problems = feedback
            item = supervision.investment(feedback[0], "Verify the required mathematical claims.",
                "Resolve every pending formalization and rerun the coverage check.", blocker=True)
        elif verdict == "REVISE":
            item = None
        reviewed = verdict in ("ADVISORY_ONLY", "READY_FOR_AUTHOR_REVIEW", "AUTOMATED_REVIEW_COMPLETE")
        last_run["supervision"] = supervision.assessment(
            supervision.MATH, verdict, mode=session.mode, target=config["venue"],
            recommended=(scope or {}).get("recommended"), blockers=problems,
            reviewed=reviewed, achieved=(reviewed and "venue_guard" not in scope) if scope else None,
            reason=last["reason"], next_round=item)
        write(snap/"supervision.md", "\n".join(supervision.lines(last_run["supervision"])))
        write(snap / "decision.json", last_run)
        folder.mkdir(parents=True)
        snap.rename(folder / "snapshot")
        write(folder / "gates.json", dict(sha256=manifest(folder / "snapshot")))
        write(state, dict(last=last_run))
        commit = cycle.commit(root, "Record journal cycle " + code, "cycles/" + code, "state.json",
                              "project.json", "inputs", "references.lock.json")
        git(root, "tag", "cycle-" + code + "-rc1", commit)
        if opts.get("supervised"):
            session.tracker.event("decision",verdict=verdict,reason=" ".join(feedback)[:1000])
        return dict(last_run, output=str(folder / "snapshot" / f"round-{idx}"))


def feedback(root, args):
    from .writing import reviewed
    check(not args.draft, "Use run --review-only with an imported journal draft")
    code = args.cycle or read(root/"state.json")["last"]["cycle"]
    check(code.isdecimal(), "Invalid cycle")
    folder = root / "cycles" / code
    snap = folder / "snapshot"
    check(read(folder/"gates.json")["sha256"] == manifest(snap), "Changed snapshot")
    output = snap / ("round-" + str(read(snap / "decision.json")["round"])) / "manuscript"
    check((output/"targets.json").is_file(), "This cycle did not reach writing")
    targets = read(output / "targets.json")
    key = args.section
    if not key:
        print(", ".join(targets))
        return
    check(key in targets, "Unknown review target")
    if args.live:
        config = read(snap / "config.json")
        with tempfile.TemporaryDirectory() as temp:
            sess = Session(root, config, Path(temp), live=True, codex_only=args.codex_only, allow_agy=args.allow_agy)
            image = output / "paper" / (key + ".png") if key.startswith("figure-") else None
            role = "figure-review" if image else "alignment" if key == "alignment" else "review"
            row = reviewed(sess.ask(role, targets[key], image=image))
    else:
        row = read(output / "reviews.json")[key]
    print(json.dumps(row, indent=2))
