"""Independent scope editor and a bounded manuscript pass over a saved journal cycle."""
import argparse
import copy
import re
from pathlib import Path

from .. import cycle
from ..common import Stop, check, git, manifest, nonempty, read, strings, write
from ..formal import fingerprint
from . import engine, render, research, telemetry, writing

REPAIRS = 2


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
    if answer["action"]=="PAUSE":
        check(nonempty(answer["blocker"]), "Explain what prevents a draft")


def decide(answer, previous, target, *, draft_now=False, focus=False):
    """Any change of journal is advisory and leaves scientific review intact."""
    result = dict(answer)
    result["target"] = target
    result["recommended"] = (answer["journal"] if answer["boundary_tested"] else target)
    result["stalled_repairs"] = 0
    if draft_now:
        result["action"]="DRAFT"
    elif focus:
        result["action"]="EXPLORE"
        result["guard"]="Complete the recorded high-impact test before selecting a draft."
    elif previous and previous.get("blocker") and answer["same_blocker"] and not answer["advanced"]:
        result["stalled_repairs"] = previous["stalled_repairs"]+1
        if result["stalled_repairs"]>=REPAIRS and result["action"]!="DRAFT":
            result.update(action="PAUSE",guard="Two attempts left the same core objection unresolved.")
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


def assess(session, snap, last, prior, draft_now=False, context=None):
    synth = last["synthesis"]
    graph = research.graph(synth["claims"])
    index = {k:dict(kind=c["kind"], statement=c["statement"], size=len(closure(graph,[k])))
             for k,c in graph.items()}
    first = session.root/"cycles/0001/snapshot/intake.json"
    task = dict(index=index, original=read(first if first.exists() else snap/"intake.json")["question"],
                target=session.cfg["venue"], selection=synth["selection"], objections=last["tasks"],
                challenge=synth.get("challenge"), previous=prior[-3:], draft_now=draft_now,
                inherited=(context or {}).get("attribution",""))
    reply = ask_checked(session,"scope-editor",task,lambda row:validate_editor(row,task),"astra")
    verdict=decide(reply,prior[-1] if prior else None,task["target"],draft_now=draft_now,
                   focus=bool(last.get("agenda",{}).get("active")))
    keep=closure(graph,verdict["roots"])
    verdict.update(cycle=last["cycle"],selected=list(keep),excluded=[k for k in graph if k not in keep])
    return verdict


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


def draft(session,snap,last,decision,directory,context):
    packet=read(snap/"sources.json")
    refs=packet["references"]
    extra=context.get("references",{})
    check(not refs.keys() & extra.keys(),"Additional references must have unique keys")
    refs.update(extra)
    selected=set(decision["selected"])
    raw={c["id"]:c for c in last["synthesis"]["claims"] if c["id"] in selected}
    check(set(raw)==selected and selected, "Empty or unknown core")
    packet.update(attribution=context.get("attribution",""), scope=decision["thesis"],
                  audience=decision["audience"])
    base=session.work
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
            prev=folder/"manuscript"
            continue
        out=folder/"manuscript"
        unresolved=[]
        if attempt:
            article=read(prev/"article.json")
            work=dict(packet,claims=raw,article=article,objections=issues)
            patch=ask_checked(session,"core-repair",work,lambda row:corrected(raw,row,refs),"astra-math")
            raw=corrected(raw,patch,refs)
            unresolved=patch["unresolved"]
            write(folder/"response.json",patch)
            session.outline=read(prev/"outline.json")
            packet.update(prior_draft_for_revision=article,repair_response=patch["response"])
        graph=research.graph(list(raw.values()))
        write(folder/"graph.json",graph)
        if session.cfg["formalization"]=="full":
            from . import lean
            coverage=lean.verify(session,graph,folder/"lean")
            unresolved += ["Lean pending for "+k for k in coverage["pending"]]
        article,edits=writing.build(session,packet,decision["thesis"],graph,out,issues)
        session.tracker.event("draft",title=article["title"],edits=edits)
        review_packet={k:v for k,v in packet.items() if k not in ("prior_draft_for_revision","repair_response")}
        reports=research.audit(session,review_packet,graph,out,article)
        issues=list(dict.fromkeys([*unresolved,*edits,*(t for r in reports.values() for t in r["tasks"])]))
        cited=read(out/"paper/citations.json")
        if not cited:
            issues.append("Cite the relevant verified literature.")
        for k in context.get("required_citations",[]):
            if k not in cited:
                issues.append("Attribute the inherited result using [@"+k+"].")
        overfull=read(out/"paper/layout.json")["overfull"]
        if overfull:
            issues.append("Fix overflowing material. "+" ".join(overfull)[:1100])
        verdict=disposition(issues,attempt,session.mode=="codex-only")
        saved=dict(verdict=verdict,repairs=attempt,claims=raw,issues=issues,
                   path=str(out),hashes=manifest(out),journal=decision["recommended"])
        write(done,saved)
        session.tracker.event("decision",verdict=verdict,reason=" ".join(issues)[:900])
        telemetry.report(session.root)
        if verdict!="REPAIR":
            return saved
        prev=out


def run(root,settings,*,draft_now=False,context=None):
    root=Path(root).resolve()
    context=context or {}
    with cycle.lock(root):
        number=read(root/"state.json")["last"]["cycle"]
        snap,last=checkpoint(root,number)
        cfg=read(snap/"config.json")
        check(cfg.get("profile")==engine.PROFILE and not cfg.get("example"),"Expected a live CMP or ATMP project")
        check(last["mode"]==("codex-only" if settings["codex_only"] else "mixed"),"Preserve the provider profile")
        area=root/"work/consolidation"
        directory=area/number
        key=fingerprint([last["signature"],settings["codex_only"],context,draft_now])
        directory=directory/key[:16]
        session=JournalSession(root,cfg,directory,**settings)
        session.tracker=telemetry.Tracker(root,"C"+number)
        index=area/"editor-history.json"
        history=read(index) if index.exists() else []
        prior=[r for r in history if r["signature"]==last["signature"] and r["cycle"]<number]
        selection=directory/"selection.json"
        if selection.exists():
            verdict=read(selection)
        else:
            verdict=assess(session,snap,last,prior,draft_now,context)
            verdict["signature"]=last["signature"]
            write(selection,verdict)
        write(index,[r for r in history if r["cycle"]!=number]+[verdict])
        write(area/"latest.json",dict(path=str(directory),editor=verdict))
        session.tracker.event("editor",verdict=verdict["action"],reason=verdict["rationale"],
                              journal=verdict["recommended"],selected=verdict["selected"])
        if verdict["action"]=="DRAFT":
            result=draft(session,snap,last,verdict,directory,context)
        else:
            result=dict(verdict="PAUSED" if verdict["action"]=="PAUSE" else "EXPLORE",
                        issues=[verdict["blocker"]],path=str(directory))
        write(area/"latest.json",dict(path=str(directory),editor=verdict,result=result))
        if result["verdict"]!="EXPLORE":
            session.tracker.event("end",verdict=result["verdict"],reason=result["path"])
        telemetry.report(root)
        return result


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
