"""Nature Portfolio lifecycle with a persistent scientific target and a separate art direction."""
import json
from pathlib import Path
import re
import tempfile
import uuid

from .. import agents, companions, cycle, evidence, ingest, mathphys, provenance, supervision
from ..common import check, git, manifest, nonempty, read, strings, write
from ..formal import fingerprint
from ..mathphys import engine
from . import art, selection, style
from .panels import EXTRA, import_images, observation

PROFILE = "nature-portfolio"
GUIDE = Path(__file__).resolve().parents[2] / "profiles" / PROFILE / "roles.md"


class Session(engine.Session):
    prefix = "[nature]"

    def instructions(self, role, task):
        parts = re.split(r"^## (.+)$", GUIDE.read_text(encoding="utf8"), flags=re.M)
        roles = dict(zip(parts[1::2],parts[2::2]))
        focus = style.guidance(task["kind"]) if role in ("write","review") else ""
        if task.get("imported"):
            if role == "balance":
                focus += ("\nAudit the imported manuscript's whole-article conformance to the Nature Portfolio "
                          "4-section architecture (Abstract, unheaded Introduction, Results with 3–5 unnumbered "
                          "subsections and 4–6 main figures, Discussion, Methods, plus numbered Supplementary "
                          "Information sections A, B, ...) and the Atlas/Wenneker template (structure.tex). "
                          "Explicitly triage formal proofs, extended derivations, and secondary figures from "
                          "the main text into Supplementary Information, and flag when restructuring is required "
                          "before in-place polishing.")
            else:
                focus += ("\nReview the submitted prose. Ignore internal figure and measurement token conventions. "
                          "Flag non-canonical placement and identify formal proofs, extended derivations or "
                          "secondary benchmarks that belong in Methods or Supplementary Information under the "
                          "4-section Nature Portfolio layout.")
        return "\n".join([parts[0],selection.VENUES.get(task.get("target"),""),"Role " + role,roles[role],focus])

    def scripted(self, role, task):
        from .example import answer
        return answer(role,task)


def selected(root):
    path = root/"project.json"
    return path.is_file() and read(path).get("profile")==PROFILE


def initialize(args):
    from .. import prior as background
    root = args.root.resolve()
    check(not (args.venue or args.formalization), "Nature journal selection is automatic")
    if selected(root):
        check(args.command=="intake" and not (args.source or args.idea or args.example or args.figure_data)
              and args.profile in (None,"nature",PROFILE), "Reuse with intake and no new sources")
    else:
        check(not root.exists(), "Choose a new workspace")
        idea = args.idea
        if args.example:
            from . import example
            check(not (args.live or args.figure_data or args.source or idea), "Keep the example offline and separate")
            idea, panels = example.STORY, example.panels()
        else:
            panels = read(args.figure_data) if args.figure_data else {}
            if panels and not (args.source or idea):
                idea = "Assess the strongest discovery supported by the supplied figures."
        root.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root.parent) as temp:
            stage = Path(temp)/"project"
            index = ingest.collect(stage,args.source,idea)
            background.attach(stage,index,getattr(args,"background",None),idea)
            write(stage/"inputs/panels.json",art.validate(panels))
            if args.figure_data:
                import_images(panels,Path(args.figure_data),stage/"inputs")
            write(stage/"intake/sources.json",index)
            write(stage/"references.lock.json",index["references"])
            from ..common import SCHEMA
            write(stage/"project.json",dict(pwo_schema=SCHEMA,profile=PROFILE,example=args.example,references=index["references"],
                                             metrics=index["candidates"]))
            write(stage/".gitignore",".running\n*.tmp\nwork/\n.pwo-notes/\n")
            write(stage/".gitattributes","* -text\n")
            git(stage,"init","--initial-branch=main")
            git(stage,"add",".")
            git(stage,"commit","-m","Initialize Nature Portfolio project")
            stage.rename(root)
    pub = provenance.configure(root, args)
    print("Initialized",root)
    if not args.live and args.goal in ("polish","finalize"):
        provenance.polish(root/"intake", pub, "local")
        arch = style.audit_imported_workspace(root)
        if arch["documents"]:
            write(root/"intake/architecture-audit.json", arch)
            if arch["needs_restructure"]:
                print("Nature Portfolio structure warning:", arch["recommended_action"])
    if args.live:
        from .. import goals
        if goals.dispatch(root, args) is not None:
            return
        result = run(root,"intake",live=True,codex_only=args.codex_only,allow_agy=args.allow_agy,
                     share_notes=getattr(args,"share_notes",False),
                     goal=args.goal,assess_only=args.assess_only)
        print(result["verdict"],result["target"],result["output"])


def observations(data, metrics):
    """Exclude editorial metadata from evidence of scientific scope changes."""
    anchors = {k:float(row["raw"]) for k,row in metrics.items()}
    overview = {}
    def summary(a):
        return dict(n=len(a),first=a[0],last=a[-1],low=min(a),high=max(a),
                    evenly_spaced_sample=[a[i*(len(a)-1)//8] for i in range(9)] if len(a)>9 else a)
    for k,d in data.items():
        check(k not in anchors,"Panel and metric identifiers must differ")
        item = overview[k] = {f:d[f] for f in ("description","source","xlabel","ylabel","scale","uncertainty",
                                              "kind","evidence_kind","phases") if f in d}
        if d.get("kind") in EXTRA:
            info, anchor = observation(d,summary)
            item.update(info)
            if anchor is not None:
                anchors[k] = anchor
            continue
        item["x"] = summary(d["x"])
        if "grid" in d:
            item.update(y=summary(d["y"]),grid=summary([x for row in d["grid"] for x in row]))
            values = d["grid"]
        else:
            item["series"] = {name:summary(a) for name,a in d["series"].items()}
            values = sorted(d["series"].values())
        anchors[k] = [list(map(float,r)) for r in [d["x"],d.get("y",[]),*values]]
    return overview, anchors


def research(session, packet, folder, execute, memory=None, *, attempts=(), evidence_id=None, repair=False):
    from ..mathphys.research import numerical
    lenses = {"new framing or transfer":"astra","mechanism and rival explanation":"opus",
              agents.NATURE_DIRECTION:"neon" if not agents.GEMINI_PAUSED else "astra"}
    directions = engine.parallel(lenses,lambda lens: session.ask("direction",dict(packet,lens=lens,
                                 scope_review=companions.context(memory)),model=lenses[lens]))
    check(all(nonempty(d[k]) for d in directions.values() for k in ("insight","work","test","falsifier","impact")),
          "Incomplete exploratory branches")
    question = {k:packet.get(k) for k in ("target","objections","selection","metrics")}
    request = companions.task(PROFILE,question,directions,memory,["mechanism and rival explanation"])
    scope = companions.journal(session,folder,request)
    from .. import goal_data
    task = dict(packet,repair=repair,directions=companions.eligible(directions,scope),
                scope_review=companions.findings(scope))
    public = execute and goal_data.available(getattr(session,"cfg",{}), getattr(session,"mode",None))
    if public:
        task["public_catalogue"] = goal_data.inventory(session.cfg)
    plan = session.ask("reconcile",task)
    check(type(plan["computable"]) is bool and all(nonempty(plan[k]) for k in
          ("story","priority","deferred","protocol","needs_data")), "Incomplete experimental plan")
    purpose = plan.get("purpose", "HEADLINE")
    check(purpose in ("CORE_REPAIR","HEADLINE","DISCOVERY","INCREMENTAL","INDEPENDENT")
          and all(nonempty(plan[k]) for k in ("gain","stop_when") if k in plan),
          "Classify the pilot and state its gain and stopping condition")
    # Venue guard text and a new cycle number cannot make an identical
    # diagnostic on unchanged evidence into a fresh investigation.
    protocol = fingerprint([evidence_id, " ".join(plan["protocol"].split())])
    repeated = any(h.get("protocol_id")==protocol and "diagnostic" in h for h in attempts)
    item = supervision.investment(plan["protocol"], plan.get("gain",plan["priority"]),
        plan.get("stop_when") or "Reassess the comparison against the venue reviewers' falsifiers.",
        blocker=purpose=="CORE_REPAIR" or (repair and purpose in ("HEADLINE","DISCOVERY")),
        headline=purpose=="HEADLINE", discovery=purpose=="DISCOVERY",
        separate=purpose=="INDEPENDENT", feasible=plan["computable"], repeated=repeated)
    write(folder/"research.json",dict(directions=directions,plan=plan,investment=item))
    entry = dict(target=packet["target"],plan=plan,protocol_id=protocol,investment=item)
    if execute and supervision.actionable(item):
        if plan.get("public") is not None:
            if public:
                entry.update(goal_data.journal(session, folder, plan["protocol"], plan["public"]))
        else:
            job = session.ask("experiment",dict(packet,plan=plan),model=agents.IMPLEMENTER)
            entry["diagnostic"] = numerical(job,folder/"pilot")
    return entry


def audit_packets(packet, article):
    """Keep large supplemental parts in full, with one cross-article read of the main argument."""
    task = dict(packet,stage="final" if article else "evidence",article=article)
    def fits(value):
        return len(json.dumps(value,ensure_ascii=False).encode()) <= 240000
    if not article or fits(task):
        return [task]
    parts = article["sections"]
    main = [k for k in parts if not k.startswith("supplementary-")]
    def subset(keys, scope):
        extract = dict(article,sections={k:parts[k] for k in keys},
                       leads={k:article["leads"][k] for k in keys})
        return dict(task,article=extract,scope=scope)
    first = subset(main,"Audit the main text and supplementary overview. Separate audits cover each extended part.")
    if not fits(first):
        main = [k for k in main if not k.startswith("methods-")]
        first = subset(main,"Audit the main argument. Methods and extended parts receive separate full audits.")
    check(fits(first),"Shorten the source packet for the cross-article review")
    tasks = [first]
    for k in parts:
        if k not in main:
            item = subset(["abstract",k],"Audit this part against the abstract and outline. Other parts are reviewed separately.")
            check(fits(item),"Split the long section " + k + " for scientific review")
            tasks.append(item)
    return tasks


def audit(session, packet, folder, article=None):
    phase = "final" if article else "evidence"
    reports = []
    for index, task in enumerate(audit_packets(packet,article)):
        if agents.GEMINI_SELECTIVE and "scope" in task:
            task = dict(task, main_assessment=index == 0)
        review = engine.scientific_audit(session, task)
        reports.append(review)
    if len(reports)>1:
        verdict = max((r["verdict"] for r in reports),key=("PASS","REVISE","RESEARCH").index)
        review = dict(verdict=verdict,why=" ".join(r["why"] for r in reports),reports=reports,
                      tasks=list(dict.fromkeys(t for r in reports for t in r["tasks"])))
    write(folder/(phase+"-audit.json"),review)
    return review


def run(root, command="run", **opts):
    from . import writing
    root = root.resolve()
    check(selected(root) and command in ("intake","explore","applications","consolidate","run","iterate"),
          "Unsupported Nature workflow")
    check(not any(opts.get(k) for k in ("full","batch_size","local_runners","no_lean")),
          "Nature has its own readiness checks. Use --autonomous for numerical pilots.")
    check(not opts.get("auto_research") or opts.get("autonomous"),"Use --auto-research with --autonomous")
    rounds = opts.get("rounds",3)
    check(1<=rounds<=24,"Choose 1 to 24 rounds")
    with cycle.lock(root, archive=True):
        check(not git(root,"diff","--cached","--name-only"),"Existing staged files")
        config = read(root/"project.json")
        pub = config.get("publication", {})
        auto = provenance.enabled(pub)
        state = root/"state.json"
        last = read(state)["last"] if state.exists() else {}
        check(last or not git(root,"tag","--list","cycle-*-rc1"),"Missing prior cycle decision")
        if last:
            code = last["cycle"]
            check(code.isdecimal() and last==read(root/"cycles"/code/"snapshot/decision.json") and
                  not git(root,"diff","--name-only","cycle-"+code+"-rc1","--","state.json",
                          f"cycles/{code}/snapshot/decision.json"),"Prior decision changed")
        check(command!="iterate" or (last and opts.get("autonomous")),"Use iterate --autonomous after a cycle")
        code = f"{int(last.get('cycle',0))+1:04d}"
        dest = root/"cycles"/code
        check(not dest.exists(),"Existing cycle")
        def signature():
            return fingerprint([manifest(root/"inputs"),read(root/"project.json"),
                                read(root/"intake/sources.json"),read(root/"references.lock.json")])
        stamp = signature()
        work = root/"work"/code/fingerprint([command,opts,stamp])[:16]
        session = Session(root,config,work,**{k:opts.get(k,False) for k in ("live","codex_only","allow_agy","retry")})
        data = art.validate(read(root/"inputs/panels.json"))
        metrics = evidence.extract(root/"inputs",config["metrics"]) if config["metrics"] else {}
        panels, anchors = observations(data,metrics)
        evidence_id = fingerprint(anchors)
        packet = dict(mathphys.sources(root,config,opts),metrics=metrics,panels=panels)
        snap = work/"snapshot"
        if snap.exists():
            snap.rename(work/("partial-"+uuid.uuid4().hex))
        write(snap/"config.json",config)
        from ..policies import freeze
        freeze(snap,config,session.mode)
        write(snap/"sources.json",packet)
        decision = last.get("selection",{})
        tasks = last.get("tasks",[])
        history = last.get("history",[])
        memory = last.get("companion_state",{}) if last.get("signature")==stamp else {}
        if opts.get("goal") in ("explore","consolidate"):
            command = opts["goal"]
        for idx in range(1,rounds+1):
            folder = snap/f"round-{idx}"
            item, repair = None, False
            session.contributions[:] = [r for r in session.contributions if r["role"] in
                                        ("experiment","direction","reconcile")]
            context = dict(packet,objections=tasks,research_history=history[-4:],
                           scope_review=companions.context(memory),
                           previous_assessments=decision.get("votes",{}))
            decision = selection.evaluate(session,context,decision,anchors,folder)
            target = decision["target"]
            context.update(target=target,selection=decision)
            if opts.get("assess_only") or opts.get("goal")=="plan":
                verdict = "ASSESSED"
                break
            if opts.get("review_only") or opts.get("goal") in ("polish","finalize"):
                reviews, arch = style.review_existing(session,context)
                provenance.polish(root/"intake", pub, session.mode, session.contributions)
                write(folder/"section-reviews.json",read(root/"intake/section-reviews.json"))
                write(folder/"architecture-audit.json",arch)
                balance = reviews.get("balance",{})
                balance_edits = [f"balance – {e}" for e in balance.get("edits",[])] if balance.get("verdict") != "PASS" else []
                tasks = list(dict.fromkeys([*arch.get("issues",[]), *balance_edits]))
                verdict = "REVISE" if (arch.get("needs_restructure") or tasks) else "REVIEWED"
                break
            tasks = decision["guards"] + ([] if decision["ready"] else decision["next_tests"])
            verdict = "EXPLORE"
            if command=="applications":
                tasks.append("Find an application that can test the central claim in a new setting.")
            if not tasks:
                if command not in ("explore","iterate","applications"):
                    from .. import retrospective
                    context["retrospective"] = retrospective.gate(
                        root, dict(track=PROFILE, target=target, justification=decision["justification"],
                                   scope=config.get("brief","")), session.mode,
                        opts.get("allow_agy"), snapshot=snap, save_to=folder)
                evidence_review = audit(session,context,folder)
                tasks = evidence_review["tasks"]
                if tasks and session.mode not in ("example", "fixture"):
                    fetched_file = session.work / f"fetched-citations-r{idx}-pre.json"
                    added_refs, _ = mathphys.literature.fetch_requested(
                        session, context, tasks, cache_path=fetched_file)
                    has_queries = bool(fetched_file.is_file() and read(fetched_file).get("queries"))
                    if added_refs or has_queries:
                        evidence_review = audit(session, context, folder)
                        tasks = evidence_review["tasks"]
                pre_revise = evidence_review["verdict"] == "REVISE"
                if pre_revise:
                    if command in ("consolidate","explore","iterate"):
                        verdict = "REVISE"
                        break
                    context["objections"] = list(dict.fromkeys([*context["objections"], *tasks]))
                    tasks = []
                repair = evidence_review["verdict"] == "RESEARCH"
            if not tasks and command in ("consolidate","explore","iterate"):
                verdict = "CONSOLIDATED" if command=="consolidate" else "SCREENED"
                break
            if not tasks:
                if context.get("objections") and session.mode not in ("example", "fixture"):
                    mathphys.literature.fetch_requested(
                        session, context, context["objections"],
                        cache_path=session.work / f"fetched-citations-r{idx}-draft.json")
                defer = bool(pre_revise and idx < rounds)
                article, edits = writing.build(session,context,data,folder/"manuscript",defer_polish=defer)
                tasks = edits
                if article is None:
                    # The evidence audit already passed. Route missing graphics and layout
                    # conflicts to the director without commissioning a new investigation.
                    verdict = "REVISE"
                    break
                if article:
                    final = audit(session,context,folder,article)
                    if article.get("deferred_polish") and final["verdict"] != "RESEARCH":
                        article, edits = writing.build(session,context,data,folder/"manuscript",defer_polish=False)
                        final = audit(session,context,folder,article)
                    repair = final["verdict"] == "RESEARCH"
                    tasks = edits + final["tasks"]
                    if auto:
                        out = folder/"manuscript"
                        reports = {"Scientific audit": final}
                        record = provenance.build(pub, article["title"], session.contributions,
                            target_journal=target,
                            profile=PROFILE, mode=session.mode, cycle=code, round_id=idx,
                            reports=reports, tasks=tasks, source=out/"article.json",
                            diagnostics=[f"Pilot {j}" for j,h in enumerate(history,1) if "diagnostic" in h])
                        tasks.extend(writing.render(out/"paper",article,context,config.get("author",""),pub,record))
                        provenance.save(out,record,reports)
                    if final["verdict"]!="RESEARCH":
                        from .. import manuscript_review
                        tasks.extend(manuscript_review.gate(root,folder/"manuscript",
                                     context["retrospective"],PROFILE,session.mode,references=context["references"],
                                     literature_search=context.get("literature_search"),
                                     blocked=bool(tasks)))
                        if session.mode=="mixed" and (not opts.get("refresh") or
                                not read(folder/"manuscript/paper/citations.json")):
                            tasks.append("Register, refresh and cite the relevant literature.")
                        verdict = ("REVISE" if tasks else "EXAMPLE" if session.mode=="example" else
                                   "ADVISORY_ONLY" if session.mode=="codex-only" else "READY_FOR_AUTHOR_REVIEW")
                        break
            context.update(objections=tasks)
            execute = opts.get("autonomous") or opts.get("experiments") or opts.get("goal") in ("auto","explore")
            entry = research(session,context,folder,execute,memory,
                             attempts=history,evidence_id=evidence_id,repair=repair)
            item = entry["investment"]
            repair = repair or item["kind"] == "CORE_REPAIR"
            if (folder/"companions.json").exists():
                memory = read(folder/"companions.json")["state"]
            history.append(entry)
            tasks = list(dict.fromkeys(tasks+[entry["plan"]["priority"]]))
            if item["disposition"]=="CHANGE_TEST":
                tasks.append("This pilot already ran on the same evidence. Change the test or supply new observations.")
                verdict = "PAUSED"
                break
            if item["disposition"] in ("ARCHIVE","DEFER"):
                tasks.append("The proposed pilot leaves the central question open. Reassess the supported claim.")
                verdict = "PAUSED"
                break
            if "diagnostic" not in entry:
                break
            item = dict(item, disposition="REVIEW_DIAGNOSTIC")
        if auto and (folder/"manuscript/provenance.json").is_file():
            if verdict == "READY_FOR_AUTHOR_REVIEW":
                verdict = "AUTOMATED_REVIEW_COMPLETE"
            provenance.decision(folder/"manuscript",verdict,tasks)
        check(signature()==stamp,"Project inputs changed during review")
        result = dict(cycle=code,round=idx,mode=session.mode,verdict=verdict,target=target,signature=stamp,
                      selection=decision,tasks=tasks,history=history,companion_state=memory)
        result["supervision"] = supervision.assessment(
            supervision.NATURE, verdict, mode=session.mode, target=target, achieved=decision["ready"] and not repair,
            blockers=tasks if repair else (), next_round=item, reason=decision["justification"],
            reviewed=verdict in ("READY_FOR_AUTHOR_REVIEW", "AUTOMATED_REVIEW_COMPLETE", "ADVISORY_ONLY"))
        write(snap/"supervision.md", "\n".join(supervision.lines(result["supervision"])))
        write(snap/"decision.json",result)
        dest.mkdir(parents=True)
        snap.rename(dest/"snapshot")
        write(dest/"gates.json",dict(sha256=manifest(dest/"snapshot")))
        write(state,dict(last=result))
        commit = cycle.commit(root,"Record Nature cycle "+code,"cycles/"+code,"state.json",
                              "inputs","project.json","references.lock.json","intake/sources.json")
        git(root,"tag","cycle-"+code+"-rc1",commit)
        return dict(result,output=str(dest/"snapshot"/f"round-{idx}"))


def feedback(root,args):
    check(not args.draft,"Use run --review-only for an imported article")
    code = args.cycle or read(root/"state.json")["last"]["cycle"]
    check(code.isdecimal(),"Invalid cycle")
    folder = root/"cycles"/code
    snap = folder/"snapshot"
    check(read(folder/"gates.json")["sha256"]==manifest(snap),"Changed snapshot")
    output = snap/("round-"+str(read(snap/"decision.json")["round"]))/"manuscript"
    check((output/"targets.json").is_file(),"No manuscript in this round. See selection.md.")
    targets = read(output/"targets.json")
    key = args.section
    if not key:
        print(", ".join(targets))
        return
    check(key in targets,"Unknown review target")
    if args.live:
        with tempfile.TemporaryDirectory() as temp:
            session = Session(root,read(snap/"config.json"),Path(temp),live=True,
                              codex_only=args.codex_only,allow_agy=args.allow_agy)
            image = output/"paper"/key/"figure.png" if key.startswith("figure-") else None
            role = "figure-review" if image else "balance" if key=="balance" else "review"
            row = art.reviewed(session.ask(role,targets[key],image=image))
    else:
        row = read(output/"reviews.json")[key]
    print(json.dumps(row,indent=2))
