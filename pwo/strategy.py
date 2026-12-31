"""Strategic scientific review for live, mixed-provider ML research campaigns."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import json
import secrets
import time

from . import agents, automatic, branch_pool, continuation, domains, exploration, python_research as py
from . import companions, research, review_context, strategic_policy as policy, supervision, team, verification
from .common import Stop, check, digest, nonempty, read, slug, write
from .review_packet import ReviewSizeError

BASE = "research/strategy"


class StaleReview(Stop):
    """An immutable review finished after its source had moved on."""


def _receipt(file):
    item = read(file)
    check(item["sha256"] == exploration._hash(item["output"]), f"Changed {file.name}")
    return item["output"]


def _claim(root, parent, ctx):
    brief = read(root/"project.json")["brief"]
    story = {}
    if research._imported(root):
        story = read(root.parent/"snapshot/narrative/storyline.json")
    fixed = dict(question=story.get("question") or ctx["question"],
                 innovation=story.get("contribution") or brief, audience="ICLR, ICML and NeurIPS",
                 boundaries=story.get("scope") or brief)
    file = root/"research-charter.json"
    if file.exists():
        custom = read(file)
        check(custom.keys() == fixed.keys() and all(nonempty(v) for v in custom.values()),
              "Charter requires question, innovation, audience and boundaries")
        fixed = custom
    return dict(**fixed, author_goal=brief, cycle=parent["cycle"])


def _item(study):
    plan = study["plan"]
    review = study["review"]
    return dict(study=plan["study"], test=plan.get("question",study["protocol"])[:500],
                outcome=review["outcome"], finding=review["finding"][:950],
                limitation=review["limitation"][:460], metrics=study["result"]["metrics"])


def _panel(folder, panel):
    findings = {}
    recorded = panel if panel is not None else [
        m for m in (*team.FULL_PANEL, "fable") if (folder/(m+".json")).is_file()]
    for model in team.recorded_panel(recorded):
        row = _receipt(folder/(model+".json"))
        if panel is not None:
            check(row == panel[model], "Changed branch review")
        findings[model] = row["finding"][:500]+" "+row["limitation"][:240]
    return findings


def _branch(base, key):
    file = base/key/"completed.json"
    item = read(file)
    source = slug(read(file.parent/"state.json")["source"])
    target = base/key/source
    study = item["study"]
    result = target/"experiment/result.json"
    check(digest(result)==item["result_hash"] and digest(target/"study-data.json")==item["table_hash"]
          and read(result)["result"]==study["result"], "Changed branch outcome")
    design = read(target/"experiment/freeze.json")["design"]
    check(design["protocol"]==study["protocol"] and design["metrics"]==study["labels"]
          and digest(target/"experiment/freeze.json")==read(result)["freeze_sha256"]
          and digest(target/"experiment/rows.json")==read(result)["raw_sha256"], "Changed branch design")
    return dict(study=key, test=design["question"][:500], source=item["source"], outcome="EXPLORATORY",
                metrics=study["result"]["metrics"], assessments=_panel(target/"panel",item["panel"]))


def _branches(root, records, history):
    base = root/"research/branches"
    leads = {}
    queue = read(base/"queue.json") if (base/"queue.json").exists() else []
    for item in queue:
        key = slug(item["id"])
        folder = branch_pool._local(base,key)
        state = read(folder/"state.json") if (folder/"state.json").is_file() else dict(phase="QUEUED")
        if state["phase"] == "COMPLETE":
            records.append(((folder/"completed.json").stat().st_mtime_ns, "branch_"+key, _branch(base,key)))
            history.append(dict(direction=key, test=item["proposal"]))
        else:
            leads[key] = dict(domain=item["domain"], proposal=item["proposal"][:550], phase=state["phase"])
            if state.get("metrics"):
                leads[key]["provisional_only"] = state["metrics"]
    return leads


def _prior(root, path, records):
    latest = root/"research/applications/latest.json"
    if not latest.exists():
        return
    item = read(latest)
    folder = latest.parent / item["search"]
    check(folder.resolve().parent==latest.parent and len(item["search"])==64, "Invalid application index")
    if not (folder/"results.json").exists():
        return
    cfg, tables = domains._inputs(root)
    check(exploration._hash([path.name,cfg,tables])==item["search"], "Stale application campaign")
    rows = domains._conduct(root,folder,{},cfg,tables,None,False)
    pooled = dict(study="common_application_test", test=next(iter(rows.values()))["protocol"][:550],
                  outcome="EXPLORATORY", assessments=_panel(folder/"panel",None),
                  metrics={k:v["result"]["metrics"] for k,v in rows.items()})
    records.append(((folder/"results.json").stat().st_mtime_ns, "common", pooled))


def _history(root):
    latest = root/BASE/"control.json"
    if not latest.exists():
        return None
    link = read(latest)
    folder = root/BASE/slug(link["id"])
    result = read(folder/"allocation.json")
    check(digest(folder/"allocation.json")==link["sha256"] and result["id"]==link["id"],
          "Changed strategic decision")
    return result


def snapshot(root):
    parent = research._parent(root)
    check(parent["mode"]=="live", "Use a live mixed scientific review")
    path, ctx, _ = py._settings(root, parent, "live")
    previous = automatic._resume(path,parent,"live")
    check(previous, "Complete at least one generated Python study before strategic review")
    charter = _claim(root,parent,ctx)
    records, history = [], []
    registered = root/"research/latest.json"
    if registered.exists():
        # _settings verified the registered receipts through registered_handoff.
        status = research._catalogue_status(registered)
        if status["cycle"]==parent["cycle"] and status["mode"]=="live":
            for i, study in enumerate(status["rounds"],1):
                records.append((0, f"registered{i}", _item(study)))
    for i,study in enumerate(previous["rounds"],1):
        records.append(((path/f"checkpoint-{i}.json").stat().st_mtime_ns, f"py{i}", _item(study)))
    history.extend(continuation._history(previous["rounds"]))
    _prior(root,path,records)
    leads = _branches(root,records,history)
    pending = [k for k,v in leads.items() if v["phase"] not in branch_pool.TERMINAL|{"QUEUED"}]
    number = len(previous["rounds"])+1
    bound = path/f"{number:03d}/continuation.json"
    if bound.exists():
        current = read(bound)["record"].get("selected")
        if current:
            pending.append(current["direction"])
            history.append(dict(direction=current["direction"], test=current["test"], status="PENDING"))
    for file in (root/BASE/"theory").glob("*/result.json"):
        theory = read(file)
        check(theory["sha256"]==exploration._hash(theory["output"]), "Changed theory receipt")
        records.append((file.stat().st_mtime_ns, "math_"+file.parent.name, theory["output"]))
        if file.parent.name.startswith("probe_"):
            history.append(dict(direction=read(file.parent/"request.json")["bet"]["direction"],
                                test=theory["output"]["test"]))
        if (file.parent/"focus.json").exists():
            history.append(dict(direction=file.parent.name,test=theory["output"]["test"]))
    for file in (root/BASE/"confirmations").glob("*.json"):
        records.append((file.stat().st_mtime_ns,"confirmation_"+file.stem,_receipt(file)))
    for file in (root/"research/branches").glob("validate_*/completed.json"):
        records.append((file.stat().st_mtime_ns,file.parent.name,_branch(file.parent.parent,file.parent.name)))
    evidence = {k:v for _,k,v in sorted(records)}
    check(len(evidence)==len(records), "Repeated scientific evidence identifier")
    last = _history(root)
    if last:
        check(last["campaign"]==path.name and last["charter"]==charter, "Charter or campaign changed")
        check(all(k in evidence and exploration._hash(evidence[k])==h for k,h in last["evidence_hashes"].items()),
              "A previously assessed measurement changed")
        history.extend(last["committed"])
    new = [k for k in evidence if not last or k not in last["evidence_hashes"]]
    update = continuation.update(root) or {}
    summary = update.get("summary","").split("\n[Automatic application evidence]\n")[0]
    routes = {"primary":ctx["schema"][:1500], "theory":"Self-contained proof or explicit counterexample"}
    _, tables = domains._inputs(root)
    routes.update({k:t["schema"][:1300] for k,t in tables.items()})
    if (root/branch_pool.CONFIG).exists() and (root/"research/branches/queue.json").exists():
        routes["public"] = "New public domain in the configured branch catalogue. "+read(root/branch_pool.CONFIG)["question"]
    challenge = last["challenge"] if last else dict(started=False, spent=0, available=policy.LIMIT)
    science = review_context.build(root,parent["cycle"])
    return dict(campaign=path.name, charter=charter, live_question=ctx["question"],
                previous_diminishing=bool(last and last.get("diminishing")),
                current_science=science, review_check=review_context.review_check(science),
                historical_review_only=parent.get("reason",""), planning_only=summary,
                evidence=evidence, chronology=list(evidence), new_evidence=new, leads=leads, pending=pending,
                routes=routes, history=history, challenge=challenge,
                guidance="The charter fixes scope only. Use current_science to assess achieved results. "
                         "Retire superseded objections. Separate pending work, published claims and unaudited hypotheses.")


def _ask(folder, name, role, provider, packet, validate):
    """Persist individual responses and retry a malformed protocol response once."""
    folder.mkdir(parents=True,exist_ok=True)
    request = [role, provider, digest(agents.SKILLS/f"paper-{role}/SKILL.md"), packet]
    def verify(row):
        validate(row)
        if "review_check" in packet:
            review_context.validate_basis(row,packet["current_science"])
    def produce():
        print(f"[strategy] requesting {name} · {provider}",flush=True)
        message = dict(packet)
        for i in range(2):
            try:
                row = agents.ask(role, folder, message, provider, False)
                verify(row)
                return row
            except ReviewSizeError:
                raise
            except (Stop, ValueError, KeyError, TypeError, AttributeError) as exc:
                if i or ("stopped" in str(exc) or "timeout" in str(exc).lower()):
                    raise
                print(f"[strategy] {name} retrying format: {str(exc)[:160]}", flush=True)
                message["correction"] = "Correct this structural error and return the full object: "+str(exc)[:250]
    receipt = folder/(name+".json")
    # A provider switch changes the hearing ID. Reuse only identical, verified
    # assignments from the last completed hearing, never an aggregate verdict.
    latest = folder.parent/"latest.json"
    if (agents.GEMINI_SELECTIVE and role in ("strategy-specialist","strategy-vote")
            and not receipt.exists() and latest.is_file()):
        prior = folder.parent/slug(read(latest)["id"])/receipt.name
        if prior.is_file() and prior.resolve() == prior.absolute():
            entry = read(prior)
            if entry["input"] == exploration._hash(request):
                verify(_receipt(prior))
                write(receipt,entry)
    cached = receipt.is_file()
    row = research._cached(receipt, request, produce, verify)
    if cached:
        print(f"[strategy] verified and reused {name} · {provider}",flush=True)
    return row


def _report(result):
    lines = ["# Strategic research review", "", "## "+result["action"].replace("_"," ").title(),
             "", result["reason"], "", "## Research charter", "", result["charter"]["question"], "",
             result["charter"]["innovation"], "", result["charter"]["boundaries"], "",
             "## Independent judgments", ""]
    if result.get("basis"):
        info = result["basis"]
        lines[6:6] = ["## Evidence reviewed","",f"Manuscript SHA256 `{info['manuscript_sha256']}`",
                      "", " · ".join(f"{n} {k.replace('_',' ')}" for k,n in info["counts"].items()),
                      "", "The charter records original scope. The votes concern the current paper and later results.", ""]
    for model,reason in result.get("skipped",{}).items():
        lines.append(f"{model} skipped ({reason})")
    for model, vote in result["votes"].items():
        lines.extend([f"### {model.title()} · {vote['tier']} · {vote['vote']}", "",
                      vote["claim"], "", vote["risk"], "", vote["reason"], "", vote["stop_when"], ""])
        if vote.get("basis"):
            lines.extend(["**Already established**", "", vote["basis"]["established"], "",
                          "**Remaining question**", "", vote["basis"]["gap"], ""])
    lines.extend(supervision.lines(result.get("supervision")))
    lines.extend(["## Scientific return", "",
                  "Diminishing returns reported by a majority: "+str(result["diminishing"])+".",
                  f"{result['saturation']['distinct']} distinct directions across "
                  f"{len(result['evidence_hashes'])} completed records. "
                  f"Low-return family threshold {'met' if result['saturation']['trigger'] else 'not met'}.",
                  "", "## Next investments", ""])
    for key in result["funded"]:
        bet = result["candidates"][key]
        lines.extend(["### "+bet["direction"], "", bet["why"], "", bet["test"], "", bet["rival"],
                      "", bet["falsifier"], "", bet["positive"], "", bet["negative"], ""])
    if not result["funded"]:
        lines.extend(["No new exploratory studies funded.", ""])
    lines.extend(["## Competing perspectives", ""])
    for role,brief in result["briefs"].items():
        lines.extend(["### "+role.title(), "", brief["brief"], ""])
    if result["backlog"]:
        lines.extend(["## Provisional companion questions","",
                      "Reconsider these leads during synthesis before deciding whether to split.",""])
        for key, entry in result["backlog"].items():
            lines.extend([f"- {key} — "+(entry.get("proposal") or entry.get("test") or entry.get("reason",""))])
    return "\n".join(lines)+"\n"


def assess(root, packet):
    lock = root/BASE/"hearings"
    lock.mkdir(exist_ok=True,parents=True)
    with research.exclusive(lock):
        return _assess(root,packet)


def _milestone(packet, outcome):
    if packet["pending"]:
        return None
    if outcome["action"] == "CONSOLIDATE":
        return "CONSOLIDATE"
    if outcome["phase"] == "FINAL_CHALLENGE" and not packet["challenge"]["started"]:
        return "FINAL_CHALLENGE"
    return None


def _assess(root, packet):
    last = _history(root)
    roles = dict(policy.ROLES)
    if agents.GEMINI_SELECTIVE and (not last or last["action"] == "REFRAME"):
        roles["ambition"] = agents.IDEATOR
    voters = team.MILESTONE_PANEL
    config = [agents.MODELS, roles, team.TRIO, voters, "independent-strategy-v2", digest(Path(policy.__file__)),
              digest(Path(supervision.__file__)),
              *(digest(agents.SKILLS/f"paper-{r}/SKILL.md") for r in ("strategy-specialist","strategy-vote"))]
    prior_leads = last.get("backlog",{}) if last else {}
    scope = dict(policy=companions.GUIDE, parked=prior_leads)
    key = "s"+exploration._hash([packet,config,scope])[:20]
    folder = root/BASE/key
    automatic._frozen(folder/"input.json",packet)
    def brief(role):
        request = dict(packet,role=role,scope_review=scope)
        if role == "ambition" and roles[role] == "neon":
            request["fresh_directions"] = True
        if role=="coherence":
            request["required_placements"] = dict.fromkeys(packet["leads"],"Replace with a scope and reason object")
            request["output_constraint"] = ("Return placements with EXACTLY the keys of required_placements, "
                "including NEEDS_DATA and INTERRUPTED. Do not include primary directions from pending, "
                "new bets, history or completed evidence in placements. No other keys in placements.")
        if roles[role]=="neon" and (folder/(role+"-astra.json")).exists():
            return _ask(folder,role+"-astra","strategy-specialist","astra",request,
                        lambda r: policy.specialist(r,role,packet))
        try:
            return _ask(folder,role,"strategy-specialist",roles[role],request,
                        lambda r: policy.specialist(r,role,packet))
        except Stop as exc:
            if roles[role]!="neon" or not team.quota_failure("neon",exc):
                raise
            print("[strategy] Neon quota exhausted, using Astra for "+role,flush=True)
            return _ask(folder,role+"-astra","strategy-specialist","astra",request,
                        lambda r: policy.specialist(r,role,packet))
    with ThreadPoolExecutor(max_workers=4) as workers:
        briefs = dict(zip(policy.ROLES,workers.map(brief,policy.ROLES)))
    saturation = policy.returns(packet["evidence"],briefs["investment"]["returns"])
    candidates, backlog = policy.shortlist(packet,briefs)
    hearing = dict(packet,briefs=briefs,candidates=candidates,saturation=saturation,scope_review=scope)
    def vote(model):
        request = (dict(hearing, independent_strategy=True)
                   if model=="neon" and agents.GEMINI_SELECTIVE else hearing)
        return _ask(folder,model,"strategy-vote",model,request,lambda r: policy.ballot(r,hearing))
    votes, skipped = team.independent(voters,vote)
    outcome = policy.decide(hearing,votes,milestone=True,skipped=skipped)
    if skipped:
        outcome["skipped"]=skipped
    fallback = [role for role in roles if (folder/(role+"-astra.json")).exists()]
    if fallback:
        outcome["fallback_roles"]=fallback
    milestone = _milestone(packet, outcome)
    if milestone:
        outcome["milestone"] = milestone
    basis = review_context.identity(packet["current_science"]) if "current_science" in packet else None
    result = dict(outcome, id=key, campaign=packet["campaign"], charter=packet["charter"], basis=basis,
                  briefs=briefs, votes=votes, candidates=candidates,
                  evidence_hashes={k:exploration._hash(v) for k,v in packet["evidence"].items()},
                  backlog={**(last["backlog"] if last else {}),**backlog},
                  committed=last["committed"] if last else [])
    automatic._frozen(folder/"decision.json",result)
    companions.strategy_record(folder,packet,backlog)
    write(folder/"report.md",_report(result))
    if basis:
        automatic._frozen(folder/"sources.json",basis)
        if review_context.build(root,packet["charter"]["cycle"])["id"]!=basis["id"]:
            raise StaleReview("The manuscript or results changed during review")
    write(root/BASE/"latest.json",result)
    write(root/BASE/"report.md",_report(result))
    print(f"[strategy] {outcome['action']} · {outcome['tier']} · {outcome['phase']}",flush=True)
    return result


def _theory(root, result, bet):
    folder = root/BASE/"theory"/slug(bet["direction"])
    packet = dict(charter=result["charter"], test=bet, role="author",
                  objections=[r["risk"] for r in result["votes"].values()])
    # A concurrent experiment may finish between dispatch and proof or audit.
    # All workers for this proof share the evidence verified at allocation.
    if result.get("input_sha256"):
        file = root/BASE/result["id"]/"input.json"
        check(digest(file)==result["input_sha256"],"Changed strategic inputs")
        science = read(file)["current_science"]
    else:
        science = review_context.build(root,result["charter"]["cycle"])
    check((result.get("basis") or {}).get("id")==science["id"], "Refresh strategy before mathematical work")
    packet["current_science"]=science
    return _investigate(folder,packet,bet)


def _investigate(folder,packet,bet):
    def validate(r):
        check(r.get("status") in ("DERIVED","REFUTED","OPEN") and
              all(nonempty(r.get(k)) for k in ("argument","limitation","impact")), "Incomplete mathematical analysis")
    argument = _ask(folder,"author","strategy-theory","astra-math",packet,validate)
    def audit(model):
        return _ask(folder,model,"strategy-theory",model,dict(packet,role="auditor",submission=argument),validate)
    with ThreadPoolExecutor(max_workers=3) as workers:
        audits = dict(zip(team.TRIO,workers.map(audit,team.TRIO)))
    record = dict(study=bet["direction"],test=bet["test"],outcome="PROVISIONAL MATH, NOT FORMALIZED",
                  impact=argument["impact"],limitation=argument["limitation"],
                  assessments={k:{f:r[f] for f in ("status","impact","limitation")} for k,r in audits.items()})
    automatic._frozen(folder/"result.json",dict(output=record,sha256=exploration._hash(record)))
    return record


def _direction(bet):
    return dict(action="CONTINUE", direction=bet["direction"], application=bet["application"],
                test=bet["test"], rival=bet["rival"], falsifier=bet["falsifier"], reason=bet["why"],
                value=bet["value"], positive=bet["positive"], negative=bet["negative"])


def _start_primary(root, result, bet):
    direction = _direction(bet)
    path = root/"research/python"/result["campaign"]
    if (path/"status.json").exists():
        previous = read(path/"status.json")
        folder = path/f"{len(previous['rounds'])+1:03d}"
        if (folder/"continuation.json").exists():
            # A completed theory or diagnostic can change the live update while
            # the panel is running. Resume the original authorized study only.
            record = read(folder/"continuation.json")["record"]
            check(record.get("strategy")==result.get("authorization",result["id"])
                  and record.get("selected")==direction, "Different study occupies the pending round")
            return py.iterate(root,live=True,allow_agy=True,rounds=1,strategic=record)
    _, tables = domains._inputs(root)
    check(direction["application"] in {"primary", *tables}, "Unknown strategic table")
    update = continuation.update(root) or dict(summary="", sources=[], suggestions=[])
    update["tables"] = tables
    context = dict(selected=direction, update=update, strategy=result.get("authorization",result["id"]))
    return py.iterate(root,live=True,allow_agy=True,rounds=1,strategic=context)


def _public_leads(base, bets):
    queue = base/"queue.json"
    existing = read(queue)
    out = []
    for b in bets:
        match = next((l for l in existing if l["id"]==b["direction"]),None)
        if match:
            check(not (base/match["id"]/"state.json").exists(), "Previously dispatched public study")
        else:
            match = dict(id=b["direction"], domain=b["domain"], proposal=b["test"],
                         scope=" ".join([b["why"],b["rival"],b["falsifier"]]), value=b["value"])
            check(branch_pool._new([match],existing), "Duplicate public research direction")
            existing.append(match)
        out.append(match)
    return existing, out


def _progress(root, phase, **details):
    write(root/BASE/"progress.json",dict(phase=phase, updated=time.time(), **details))


def _busy(root):
    return any(p.exists() for p in (root/".running",root/"research/branches/.running"))


def _paused(root):
    return any((root/p).exists() for p in ("research/PAUSE","research/branches/PAUSE"))


def _theory_keys(result):
    if result["action"]!="EXPLORE":
        return []
    return [k for k in result["funded"] if result["candidates"][k]["application"]=="theory"]


def _independent_work(result):
    return bool(result["funded"]) and _theory_keys(result)==result["funded"]


def _allocate(root, result, *, concurrent=False):
    """Commit the chosen directions once. Failed launches also consume a final-challenge slot."""
    base = root/BASE
    folder = base/result["id"]
    independent = concurrent and bool(_theory_keys(result))
    check(result==read(folder/"decision.json") and (independent or not _busy(root)),
          "Finish active studies before applying a review")
    check(independent or (not result["pending"] and result["action"]!="WAIT"),
          "Outstanding results prevent allocation")
    if result.get("basis"):
        file = folder/"input.json"
        science = review_context.build(root,result["charter"]["cycle"])
        check(science["id"]==result["basis"]["id"] and science==read(file)["current_science"],
              "The paper or research record changed before allocation. Refresh strategy.")
        result = dict(result,input_sha256=digest(file))
    if independent:
        # The decision stays intact. Deferred empirical bets are reconsidered
        # when new evidence arrives and do not consume challenge slots.
        ready = _theory_keys(result)
        result = dict(result,funded=ready,deferred=[k for k in result["funded"] if k not in ready])
        if "investments" in result:
            items = {k: dict(v, disposition="HOLD") if k in result["deferred"] else v
                     for k,v in result["investments"].items()}
            result.update(investments=items, supervision=dict(result["supervision"], next_round=items[ready[0]]))
    bets = [result["candidates"][k] for k in result["funded"]]
    committed = result["committed"]+[_direction(b) for b in bets]
    challenge = dict(result["challenge"])
    if challenge["started"]:
        check(len(bets)<=challenge["available"], "Final challenge exhausted")
        challenge["spent"] += len(bets)
        challenge["available"] -= len(bets)
    allocation = dict(result,committed=committed,challenge=challenge)
    automatic._frozen(folder/"allocation.json",allocation)
    write(base/"control.json",dict(id=result["id"],sha256=digest(folder/"allocation.json"),enabled=True))
    write(base/"spinoffs.json",result["backlog"])
    _progress(root,result["action"],decision=result["id"],directions=[b["direction"] for b in bets])
    return allocation


def _execute(root, allocation, *, concurrent=False):
    folder = root/BASE/allocation["id"]
    bets = [allocation["candidates"][k] for k in allocation["funded"]]
    check(allocation["action"]=="EXPLORE" and bets and
          (not _busy(root) or (concurrent and _independent_work(allocation))), "No executable strategic wave")
    public = [b for b in bets if b["application"]=="public"]
    base = root/"research/branches"
    _progress(root,"RUNNING",decision=allocation["id"],directions=[b["direction"] for b in bets],
              pending=allocation.get("pending",[]))
    def job(b):
        key = b["direction"]
        receipt = folder/("job-"+key+".json")
        if receipt.exists():
            return read(receipt)
        if b["application"]=="theory":
            print(f"[strategy] {key} · starting independent theory with Astra",flush=True)
            _theory(root,allocation,b)
            phase = "REVIEWED"
        elif b["application"]=="public":
            row = branch_pool._dispatch(root,cfg,by_id[key])
            phase = row["phase"]
        else:
            result = _start_primary(root,allocation,b)
            check(result["rounds"][-1].get("direction")==_direction(b), "Different Python direction ran")
            phase = "REVIEWED"
        record = dict(direction=key,phase=phase)
        write(receipt,record)
        return record
    def launch():
        from . import translation
        challenges = [b for b in bets if b["application"]=="theory" and (root/py.CONFIG).is_file()]
        with ThreadPoolExecutor(max_workers=len(bets)+len(challenges)) as workers:
            tests = [workers.submit(translation.run, root, allocation, b) for b in challenges]
            rows = list(workers.map(job,bets))
            for future in tests:
                try:
                    item = future.result()
                    rows.append(dict(direction=item["theory"],validation=item["phase"]))
                except Exception as exc:
                    print(f"[validation] interrupted · {str(exc)[:240]}",flush=True)
                    rows.append(dict(validation="INTERRUPTED",reason=str(exc)[:240]))
            return rows
    if public:
        cfg = read(root/branch_pool.CONFIG)
        with research.exclusive(base):
            batch = folder/"public.json"
            if not batch.exists():
                queue, leads = _public_leads(base,public)
                write(batch,dict(queue=queue, leads=leads))
            spec = read(batch)
            current = read(base/"queue.json")
            check(spec["queue"][:len(current)]==current, "Concurrent branch enrollment")
            by_id = {b["id"]:b for b in spec["leads"]}
            write(base/"queue.json",spec["queue"])
            rows = launch()
            states = {b["id"]: read(base/b["id"]/"state.json") for b in spec["queue"]
                      if (base/b["id"]/"state.json").exists()}
            branch_pool._feedback(root,spec["queue"],states)
    else:
        rows = launch()
    write(folder/"executed.json",rows)
    _progress(root,"COMPLETED",decision=allocation["id"],directions=[b["direction"] for b in bets])
    return rows


def _measured_pending(root, allocation):
    """Find an interrupted, already scored Python round without scheduling new data work."""
    if not allocation.get("pending") or _busy(root) or _paused(root):
        return None
    path = root/"research/python"/allocation["campaign"]
    if not (path/"status.json").is_file():
        return None
    folder = path/f"{len(read(path/'status.json')['rounds'])+1:03d}"
    if not all((folder/name).is_file() for name in ("result.json","rows.json","continuation.json")):
        return None
    selected = read(folder/"continuation.json")["record"].get("selected") or {}
    name = selected.get("direction")
    return name if name in allocation["pending"] else None


def _finish_panel(root, allocation, name):
    print(f"[strategy] resuming the interrupted review of {name}",flush=True)
    return py.iterate(root,live=True,allow_agy=True,rounds=1,
                      strategic=dict(strategy=allocation["id"],resume_pending=name))


def _launch(root, allocation):
    independent = _independent_work(allocation)
    interrupted = _measured_pending(root,allocation) if independent else None
    if interrupted:
        with ThreadPoolExecutor(max_workers=2) as pool:
            review = pool.submit(_finish_panel,root,allocation,interrupted)
            _execute(root,allocation,concurrent=True)
            review.result()
    else:
        _execute(root,allocation,concurrent=independent)


def _review(root, apply, follow, *, final=False, experiments=False, close=False):
    from . import lifecycle
    while True:
        previous = _history(root)
        if (apply or follow) and _paused(root):
            _progress(root,"WAIT",reason="A pause marker is present.")
            return
        if close or ((apply or follow) and previous and (root/BASE/("close-"+previous["id"])/"binding.json").exists()):
            check(previous and read(root/BASE/"control.json")["enabled"], "Need an active strategy decision")
            lifecycle.close(root,previous,experiments)
            return
        if final:
            check(follow and previous and previous["action"]=="REFRAME",
                  "Final investigation needs a committed split decision and --follow")
        if follow and previous and previous["action"] in ("REFRAME", "CONSOLIDATE"):
            check(read(root/BASE/"control.json")["enabled"], "Strategy has been released")
            if _busy(root):
                _progress(root,"WAIT",reason="An empirical worker holds the workspace.")
                return
            if lifecycle.advance(root,previous,final=final,experiments=experiments):
                return
            final = False
        if (apply or follow) and previous and previous["action"]=="EXPLORE" and not (
                root/BASE/previous["id"]/"executed.json").exists():
            check(read(root/BASE/"control.json")["enabled"],"Resolve the released unfinished wave first")
            if _busy(root) and not _independent_work(previous):
                _progress(root,"WAIT",reason="An empirical worker holds the workspace.")
                return
            _launch(root,previous)
            if not follow:
                return
            continue
        if follow and previous and _independent_work(previous) and read(root/BASE/"control.json")["enabled"]:
            interrupted = _measured_pending(root,previous)
            if interrupted:
                _finish_panel(root,previous,interrupted)
        if (apply or follow) and _busy(root) and not (root/BASE/"latest.json").exists() and not (
                root/"research/python/latest.json").exists():
            _progress(root,"WAIT",reason="No completed Python study is available for review.")
            return
        packet = snapshot(root)
        unchanged = previous and (previous.get("basis") or {}).get("id")==packet.get("current_science",{}).get("id")
        if unchanged and not packet["new_evidence"] and (apply or follow):
            _progress(root,"REASSESSMENT_REQUIRED" if previous["action"]=="EXPLORE" else previous["action"],
                      reason="No new completed evidence. Preserve the previous allocation.")
            return
        _progress(root,"ASSESSING",evidence=list(packet["evidence"]),pending=packet["pending"])
        try:
            result = assess(root,packet)
        except StaleReview as exc:
            _progress(root,"STALE",reason=str(exc))
            continue
        if not apply and not follow:
            _progress(root,"REVIEWED",decision=result["id"],action=result["action"])
            return
        if _paused(root):
            _progress(root,"WAIT",reason="Paused before commitment.")
            return
        if snapshot(root)!=packet:
            _progress(root,"STALE",reason="New results arrived during review.")
            if follow:
                continue
            return
        overlap = bool(result["pending"]) or _busy(root)
        if (overlap and not _theory_keys(result)) or result["action"]=="WAIT":
            _progress(root,"WAIT",pending=result["pending"],
                      reason=result.get("reason","Review the pending studies."))
            return
        allocation = _allocate(root,result,concurrent=overlap)
        if result["action"]!="EXPLORE":
            if follow:
                continue
            if result["action"]=="CONSOLIDATE":
                lifecycle.advance(root,allocation,final=False,experiments=experiments)
            return
        _launch(root,allocation)
        if not follow:
            return
        if overlap:
            while _busy(root) and not _paused(root):
                _progress(root,"DRAINING",reason="Theory complete. Awaiting concurrent results for reassessment.")
                time.sleep(10)


def _adopt(root):
    """Own a drain marker, leaving all previous checkpoints and jobs intact."""
    base = root/BASE
    marker = root/"research/PAUSE"
    lease = base/"drain.json"
    if lease.exists():
        token = read(lease)["token"]
        check(nonempty(token) and marker.is_file() and marker.read_text()==token, "Pause changed during handover")
    else:
        check(not marker.exists(), "Another pause is already in effect")
        token = secrets.token_hex(24)
        with marker.open("x") as stream:
            stream.write(token)
        write(lease,dict(token=token))
    seen = None
    while _busy(root):
        check(marker.read_text()==token, "Pause ownership changed")
        # Advisory hearings can arrive after handover began, including after
        # a previous strategic wave. Only an unspent, current grant is eligible.
        if (base/"latest.json").exists() and not (root/"research/branches/PAUSE").exists():
            review = read(base/"latest.json")
            folder = base/slug(review["id"])
            previous = _history(root)
            finished = not previous or (base/previous["id"]/"executed.json").exists()
            if (finished and seen!=review["id"] and _theory_keys(review)
                    and not (folder/"allocation.json").exists()):
                seen = review["id"]
                current, pinned = snapshot(root), read(folder/"input.json")
                # Ignore a change from coding to audit, never a new result.
                for packet in (current, pinned):
                    for key,lead in packet["leads"].items():
                        if key in packet["pending"]:
                            lead.pop("phase",None)
                if (current==pinned and marker.read_text()==token
                        and not (root/"research/branches/PAUSE").exists()):
                    allocation = _allocate(root,review,concurrent=True)
                    _execute(root,allocation,concurrent=True)
                    continue
        _progress(root,"DRAINING",reason="Waiting for earlier experiments before reassessment.")
        time.sleep(10)
    check(marker.read_text()==token, "Pause ownership changed")
    marker.unlink()
    lease.unlink()


def _print_outcome(base):
    # The last panel report can still recommend exploration after a final study.
    progress = read(base/"progress.json") if (base/"progress.json").is_file() else {}
    if progress.get("synthesis"):
        print(progress["coverage"],progress["synthesis"],flush=True)
    if progress.get("phase") == "CONSOLIDATED":
        print(f"[strategy] CONSOLIDATED · scientific review {progress['review']}",flush=True)
        print(progress["handoff"],flush=True)
    else:
        print(base/"report.md",flush=True)


def command(args):
    root = args.project.resolve()
    base = root/BASE
    check(base.resolve()==base, "Use a local strategy folder")
    if args.status:
        print(json.dumps(read(base/"progress.json"),indent=2))
        return 0
    check(args.release or (args.live and (agents.GEMINI_PAUSED or args.allow_agy)), "Strategy requires --live --allow-agy")
    check(not args.adopt or (args.follow and not args.release), "Use --adopt with --follow")
    close = getattr(args,"close_exploration",False)
    check(not close or (args.follow and not args.release and not args.adopt and not getattr(args,"final_investigation",False)),
          "Use --close-exploration with --follow and no competing handoff")
    check(not getattr(args,"final_investigation",False) or args.follow, "Use --final-investigation with --follow")
    check(not getattr(args,"experiments",False) or args.follow or args.apply, "Use --experiments with --follow or --apply")
    base.mkdir(parents=True,exist_ok=True)
    advisory = not (args.apply or args.follow or args.release)
    # A read-only hearing may run while the previous controller drains workers.
    # It never takes the controller lock or writes its progress or allocation.
    detached = advisory and (base/".running").exists()
    lock = base/"advisory" if detached else base
    lock.mkdir(exist_ok=True)
    # Release the strategy lease and publish any failure before proof workers
    # drain. A recovering controller may attach to their separate queue.
    with ExitStack() as background, research.exclusive(lock):
        if args.paper_root:
            check(not detached, "Bind the source before the controller starts")
            review_context.bind(root,args.paper_root,args.report)
        else:
            check(not args.report, "Use --report with --paper-root")
        if args.release:
            check(not _busy(root) and not (args.follow or args.apply), "Cannot release active work")
            link = read(base/"control.json")
            write(base/"control.json",dict(link,enabled=False))
            _progress(root,"RELEASED")
            return 0
        for model in team.MILESTONE_PANEL:
            agents.auth(model)
        if detached:
            while True:
                try:
                    result = assess(root,snapshot(root))
                except StaleReview:
                    print("Refreshing the changed evidence.",flush=True)
                    continue
                print(base/result["id"]/"report.md",flush=True)
                return 0
        try:
            background.enter_context(verification.running(root, enabled=args.apply or args.follow, attach=True,
                                      retry=getattr(args,"retry_stalled",False)))
            if args.adopt:
                _adopt(root)
            _review(root,args.apply,args.follow,final=getattr(args,"final_investigation",False),
                    experiments=getattr(args,"experiments",False),**({"close":True} if close else {}))
        except Exception as exc:
            _progress(root,"INTERRUPTED",reason=str(exc)[:350])
            print(f"[strategy] interrupted · {str(exc)[:350]}",flush=True)
            raise
        _print_outcome(base)
    return 0
