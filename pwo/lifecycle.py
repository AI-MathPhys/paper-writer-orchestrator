"""Resumable transitions from a strategic decision to one test and matched confirmation."""
from . import automatic, consolidation, exploration, research, review_context, strategic_policy as policy
from . import strategy as s
from .common import check, digest, nonempty, read, slug, strings, write


def _proposals(decision):
    keys = dict.fromkeys(k for vote in decision["votes"].values() for k in vote["fund"])
    return {k:decision["candidates"][k] for k in keys}


def _reconcile(folder, decision, snapshot, final):
    candidates = _proposals(decision)
    ready = decision["coherent"] and policy.TIERS.index(decision["tier"]) >= 2
    check(not final or (ready and candidates), "Expected a coherent, strong split decision")
    routes = snapshot["routes"]
    if candidates and all(b["application"] == "theory" for b in candidates.values()):
        routes = {"theory":routes["theory"]}
    challenge = decision.get("challenge", {})
    exhausted = challenge.get("started") and not challenge.get("available")
    check(not (exhausted and (final or not ready)), "Final challenge budget exhausted")
    task = dict(charter=decision["charter"], proposals=candidates, votes=decision["votes"],
                can_confirm=ready, require_investigation=final or not ready,
                must_confirm=bool(exhausted),
                current_science=snapshot["current_science"], review_check=snapshot["review_check"],
                routes=routes, history=snapshot["history"], new_evidence=snapshot["new_evidence"])
    def validate(row):
        check(strings(row.get("sources")) and sorted(row["sources"]) == sorted(candidates)
              and all(nonempty(row.get(k)) for k in ("reason","thesis","stop_when")),
              "Reconcile every proposed test and give a stopping rule")
        if row.get("action")=="CONSOLIDATE":
            check(ready and not final and row.get("bet") is None, "A final test is required")
            return
        bet = row.get("bet")
        check(not exhausted and row.get("action")=="INVESTIGATE" and isinstance(bet,dict), "Provide one executable test within the remaining budget")
        policy.specialist(dict(brief=row["reason"], bets=[bet], anchors=[next(iter(snapshot["evidence"]))]),
                          "ambition",dict(snapshot,routes=routes))
        check(bet["scope"] in ("CORE","EXTENSION") and bet["value"] >= 4
              and bet["direction"] not in snapshot["leads"]
              and bet["direction"] not in snapshot["current_science"]["provisional_mathematics"]
              and all(bet["direction"] != old["direction"] and bet["test"] != old["test"]
                      for old in snapshot["history"]), "Require a fresh, material, coherent direction")
    return s._ask(folder, "reconciliation", "strategy-reconcile", "astra-math", task, validate)


def _investigate(root, folder, decision, original, resolution):
    bet = resolution["bet"]
    direction = slug(bet["direction"])
    science = original["current_science"]
    check(direction not in science["provisional_mathematics"], "Cannot overwrite an existing mathematical result")
    # Pin the exact evidence used for the question. Proof work can progress independently.
    wave = dict(decision, id=folder.name, action="EXPLORE", funded=["focus"],
                candidates={"focus":bet}, basis=review_context.identity(science),
                input_sha256=digest(folder/"input.json"))
    s._progress(root, "INVESTIGATING", decision=decision["id"], direction=direction)
    if bet["application"]=="theory":
        target = root/s.BASE/"theory"/direction
        automatic._frozen(target/"focus.json",dict(parent=decision["id"], bet=bet, basis=science["id"]))
        if not (target/"result.json").exists():
            s._theory(root, wave, dict(bet, stop_when=resolution["stop_when"]))
        record = review_context.theory_record(target/"result.json")
        check(record["test"]==bet["test"], "Different theory result")
        automatic._frozen(folder/"executed.json",dict(direction=direction, result=exploration._hash(record)))
    elif not (folder/"executed.json").exists():
        # Primary studies require the original committed strategy id for authorization.
        wave["authorization"] = decision["id"]
        s._execute(root, wave)


def _screen(decision, original, resolution, current):
    story = dict(question=decision["charter"]["question"],
                 thesis=resolution["thesis"] if resolution else decision["charter"]["innovation"],
                 scope=decision["charter"]["boundaries"], decision=decision["id"],
                 limitations=[row["risk"] for row in decision["votes"].values()])
    findings = {k:{field:v[field] for field in ("study","outcome","finding","limitation","metrics","impact","review","tasks")
                   if field in v} for k,v in current["evidence"].items()}
    if resolution:
        story.update(synthesis=resolution["reason"], stopping_rule=resolution["stop_when"])
        bet = resolution.get("bet")
        if bet and bet["application"]=="theory":
            key = bet["direction"]
            item = current["current_science"]["provisional_mathematics"][key]
            story["final_theory"] = dict(status=item["status"], test=item["test"],
                author=item["proposal"], audits=item["audits"],
                caution="Provisional only. Do not count this as a verified theorem or an empirical result.")
    return dict(strategy=decision["id"], synthesis=story, results=findings, rounds=len(original["evidence"]),
                basis=review_context.identity(current["current_science"]))



def close(root, decision, execute):
    """Finish an existing campaign with one pinned evaluation and no new allocation."""
    check(decision["action"]!="EXPLORE" or (root/s.BASE/decision["id"]/"executed.json").is_file(),
          "Finish the funded wave before closing discovery")
    check(not s._busy(root), "Wait for active studies before closing discovery")
    folder = root/s.BASE/("close-"+slug(decision["id"]))
    check(folder.resolve()==folder,"Linked final comparison")
    pin = folder/"input.json"
    if not pin.exists():
        current = s.snapshot(root)
        check(current["campaign"]==decision["campaign"] and current["charter"]==decision["charter"]
              and not current["pending"], "Changed campaign or unfinished studies")
        automatic._frozen(pin,current)
    original = read(pin)
    check(original["campaign"]==decision["campaign"] and original["charter"]==decision["charter"]
          and not original["pending"], "Invalid closing snapshot")
    cfg = consolidation.strategy_config(root)
    check(cfg.get("consolidation",{}).get("protocol"),"Register a final comparison before closing discovery")
    automatic._frozen(folder/"binding.json",dict(input=digest(pin),decision=exploration._hash(decision),
                      evaluation=consolidation.identity(root,cfg,"live")[0]))
    _confirm(root,folder,dict(decision,close_exploration=True),original,None,execute)


def _synthesize(root, decision):
    from . import synthesis
    s._progress(root, "SYNTHESIZING", decision=decision["id"])
    directory = synthesis.run(root, live=True)
    return dict(synthesis=str(directory/"report.md"), coverage=read(directory/"review.json")["status"])


def _confirm(root, folder, decision, original, resolution, execute):
    closing = decision.get("close_exploration",False)
    path = folder/"screened.json"
    if not path.exists():
        current = s.snapshot(root)
        check(not current["pending"] and current["campaign"]==decision["campaign"],
              "Outstanding research or changed campaign before confirmation")
        automatic._frozen(path,_screen(decision,original,resolution,current))
        write(folder/"screened.sha256",digest(path))
    check(digest(path)==(folder/"screened.sha256").read_text(), "Changed confirmation handoff")
    screened = read(path)
    cfg = consolidation.strategy_config(root)
    if closing:
        automatic._frozen(folder/"evaluation.json",dict(base=consolidation.identity(root,cfg,"live")[0]))
    s._progress(root,"CONSOLIDATING",decision=decision["id"],source=str(folder))
    with research.lock(root):
        prior = consolidation.current(root,cfg,"live")
        if (prior and prior["verdict"] == "RETURN_TO_EXPLORATION"
                and cfg.get("consolidation",{}).get("protocol")
                and "confirmation_"+prior["study"] in original["evidence"]):
            if not closing:
                consolidation.feedback(root,cfg,prior)
                s._progress(root,"REPAIR",decision=decision["id"],study=prior["study"],
                            reason="The same frozen comparison already failed. Preserve it and revise the claim or design.")
                return True
            state = prior
        else:
            state = consolidation.study(root,cfg,"live",screened,execute=execute,strategic=True)
        verdict = state["verdict"]
        if verdict in consolidation.COMPLETE:
            consolidation.feedback(root,cfg,state)
            record = dict(decision=decision["id"], study=state["study"], outcome=verdict,
                          question=state["question"], thesis=state["thesis"], summary=state["summary"],
                          review=state["reason"], tasks=state["tasks"], results_sha256=state["result_hash"])
            receipt = root/s.BASE/"confirmations"/(state["study"]+".json")
            if closing and receipt.exists():
                saved = s._receipt(receipt)
                check(dict(saved,decision=decision["id"])==record,"Different confirmation record")
                record = saved
            else:
                automatic._frozen(receipt,dict(output=record,sha256=exploration._hash(record)))
    if closing and verdict in consolidation.COMPLETE:
        coverage = _synthesize(root, decision)
        limitations = ["Recheck all provisional proofs and preserve negative results."]
        if verdict=="RETURN_TO_EXPLORATION":
            limitations.append("Primary claim unsupported or reopened by reviewers. Narrow it before drafting.")
        automatic._frozen(folder/"manuscript-handoff.json",
            dict(screened=screened,confirmation=record,outstanding=limitations,
                 sources=read(root/"import.json")["config"] if research._imported(root) else None))
        phase = "CONSOLIDATED" if coverage["coverage"]=="READY_FOR_DRAFT" else coverage["coverage"]
        s._progress(root,phase,**coverage,decision=decision["id"],study=state["study"],
                    review=verdict,completed=state["completed"],total=state["total"],
                    handoff=str(folder/"manuscript-handoff.json"),limitations=limitations)
        return True
    s._progress(root,verdict,decision=decision["id"],study=state["study"],
                reason=state["reason"],completed=state["completed"],total=state["total"])
    if verdict == "RETURN_TO_EXPLORATION":
        return False  # The new hearing sees all adverse comparisons and reviewer tasks.
    if verdict == "REASSESS":
        coverage = _synthesize(root, decision)
        if coverage["coverage"] != "READY_FOR_DRAFT":
            s._progress(root,coverage["coverage"],decision=decision["id"],**coverage)
            return True
        if research._imported(root):
            write(folder/"manuscript-handoff.json",dict(screened=screened,confirmation=record,
                  sources=read(root/"import.json")["config"], outstanding="Recheck all provisional proofs before use."))
            s._progress(root,"READY_FOR_MANUSCRIPT",**coverage,decision=decision["id"],study=state["study"])
        else:
            from . import cycle
            outcome = cycle.run(root,live=True,allow_agy=True)
            s._progress(root,outcome["verdict"],decision=decision["id"],study=state["study"])
    return True


def advance(root, decision, *, final, experiments):
    """True means a resumable checkpoint. False returns new evidence to strategy."""
    folder = root/s.BASE/("h"+slug(decision["id"]))
    check(folder.resolve()==folder, "Linked handoff directory")
    folder.mkdir(exist_ok=True)
    pin = folder/"input.json"
    if not pin.exists():
        current = s.snapshot(root)
        check(current["campaign"]==decision["campaign"] and current["charter"]==decision["charter"],
              "Decision belongs to another campaign")
        if current["pending"]:
            s._progress(root,"WAIT",pending=current["pending"])
            return True
        if decision["action"]=="CONSOLIDATE" and current["new_evidence"] and not decision.get("close_exploration"):
            return False
        automatic._frozen(pin,current)
        write(folder/"binding.json",dict(sha256=digest(pin),decision=exploration._hash(decision),final=final))
    link = read(folder/"binding.json")
    check(link["sha256"]==digest(pin) and link["decision"]==exploration._hash(decision),
          "Changed strategic handoff")
    original = read(pin)
    resolution = None
    if decision["action"]=="REFRAME":
        s._progress(root,"RECONCILING",decision=decision["id"],proposals=list(_proposals(decision)))
        resolution = _reconcile(folder,decision,original,link["final"])
        if s._paused(root):
            s._progress(root,"PAUSED",decision=decision["id"])
            return True
        if resolution["action"]=="INVESTIGATE":
            _investigate(root,folder,decision,original,resolution)
            if not decision["coherent"] or policy.TIERS.index(decision["tier"])<2:
                return False
    if s._paused(root) or s._busy(root):
        s._progress(root,"WAIT",reason="Waiting before confirmation")
        return True
    return _confirm(root,folder,decision,original,resolution,experiments)
