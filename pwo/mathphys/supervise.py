"""Run one auditable checkpoint at a time until a reviewed paper or evidence of a stall."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from .. import agents, supervision
from ..common import Stop, check, nonempty, read, strings, write
from ..formal import fingerprint
from . import run, selected, telemetry


def validate_answer(role,task,reply):
    if role=="companion-scout":
        from .. import companions
        return companions.validate(reply,task)
    if role == "source-scout":
        from .literature import scout_id
        rows = reply["papers"]
        check(isinstance(rows,list) and len(rows)<=4, "Return up to four public paper candidates")
        for row in rows:
            scout_id(row, task.get("literature_search"))
        return
    if role == "source-reader":
        from .literature import validate
        return validate(task, reply)
    from . import research, render, writing
    from .engine import WRITERS
    if role in ("challenge", "opportunity"):
        from .agenda import validate
        return validate(role, task, reply)
    fields = {"intake":("question",),"branch":("direction","statement","work","obstacle","test","impact"),
              "investigate":("work","risk","implication"),
              "synthesis":("thesis","selection","deferred","next","reason"),
              "reader":("question","claim","scope","consequence","uncertainty"),
              "audit":("findings",),"progress":("reason",)}
    for name in fields.get(role,()):
        check(nonempty(reply.get(name)),f"Missing nonempty text in {name}")
    if role=="intake":
        check(reply["route"] in ("explore","consolidate","write"),"Invalid route")
    elif role=="investigate":
        check(all(type(reply[k]) is int and 1<=reply[k]<=5 for k in ("impact","fit")),"Use integer scores 1 to 5")
    elif role=="progress":
        check(type(reply["progress"]) is bool,"Use a boolean for progress")
    elif role=="outline":
        writing.validate_plan(reply,task["claims"])
        for s in [reply["title"],*(r["heading"] for r in reply["sections"]+reply["appendices"])]:
            render.text(s,task["claims"],task["references"],[])
    elif role in ("review","figure-review","alignment"):
        writing.reviewed(reply)
    elif role=="synthesis":
        check(type(reply["ready"]) is bool,"Use a boolean for ready")
        if task.get("editor_test"):
            outcome=reply.get("editor_outcome")
            check(isinstance(outcome,dict) and outcome.get("result") in ("met","refuted","partial","unchanged")
                  and nonempty(outcome.get("evidence")), "Give the outcome and evidence for the assigned editor test")
        else:
            check("editor_outcome" not in reply,"Only report an editor_outcome for an assigned editor_test")
        claims = research.graph(reply["claims"])
        for claim in claims.values():
            for key in ("proof","statement"):
                if claim[key]:
                    render.text(claim[key],claims,task["references"],[])
    elif role in WRITERS:
        unit = dict(task["assigned"],paragraphs=reply["paragraphs"])
        writing.validate_unit(unit)
        for p in unit["paragraphs"]:
            if not p.startswith("{{"):
                render.text(p,task["claims"],task["references"],[])
    elif role=="layout":
        from .. import layout
        return layout.validate(reply, task)
    elif role=="director":
        jobs = reply.get("figures")
        check(nonempty(reply.get("reason")) and isinstance(jobs, list) and len(jobs) <= 3, "Select up to three figures")
        units = (task.get("article") or {}).get("units", [])
        for job in jobs:
            i = job.get("section") if isinstance(job, dict) else None
            valid_unit = (type(i) is int and 1 <= i < len(units) and units[i].get("kind") == "mathematics")
            check(valid_unit and job.get("claim") in units[i].get("claims", []) and nonempty(job.get("purpose")),
                  f"Ground each figure in a claim belonging to that body section (got section={i}, claim={job.get('claim') if isinstance(job, dict) else None!r}; valid section claims: "
                  + ", ".join(f"{idx}:{u.get('claims', [])}" for idx, u in enumerate(units) if u.get("kind") == "mathematics" and u.get("claims")) + ")")
    elif role=="transitions":
        edits = reply.get("edits")
        check(isinstance(edits, list), "Return edits as a list")
        valid_idx = {j["index"] for j in task.get("joins", []) if isinstance(j, dict) and "index" in j}
        for item in edits:
            check(isinstance(item, dict) and type(item.get("index")) is int
                  and (not valid_idx or item["index"] in valid_idx)
                  and nonempty(item.get("closing")) and nonempty(item.get("opening")),
                  "Each transition edit needs a supplied join index and nonempty closing and opening paragraphs")
    elif role=="figure":
        import re
        blob = json.dumps(task, ensure_ascii=False)
        known = {k: {"kind": "result"} for k in set(re.findall(r"(?:\[\[|\{\{)([a-z][a-z0-9_]*)(?:\]\]|\}\})", blob))
                 | ({task["job"]["claim"]} if isinstance(task.get("job"), dict) and task["job"].get("claim") else set())
                 | set((task.get("claim") or {}).get("depends", []))}
        known_refs = set(re.findall(r"\[@([a-z][a-z0-9_-]*)\]", blob))
        prose = lambda s: render.text(s, task.get("claims") or known, task.get("references") or known_refs, [])
        prose(reply["lead"])
        if render.is_plot(reply):
            render.plot_figure(reply, 1, prose)
        else:
            render.diagram(reply, 1, prose)
    elif role=="audit":
        check(reply["verdict"] in ("PASS","RESEARCH","REVISE") and strings(reply["tasks"]),"Invalid audit")
        check(isinstance(reply["claims"],dict) and all(nonempty(v) for v in reply["claims"].values())
              and set(reply["claims"])==set(task["claims"]),"Provide a text verdict for every supplied claim ID")
        check(bool(reply["tasks"])==(reply["verdict"]!="PASS"),"Return tasks for REVISE and RESEARCH only")


def science_signature(result):
    s = result["synthesis"]
    manuscript = Path(result["output"])/"manuscript/article.json"
    return fingerprint([s["claims"],s.get("diagnostics"),result["tasks"],
                        read(manuscript) if manuscript.exists() else None])


def assess(root,result,history,settings):
    from .engine import Session
    last = result["synthesis"]
    row = dict(cycle=result["cycle"],verdict=result["verdict"],tasks=result["tasks"],thesis=last["thesis"],
               selection=last["selection"],challenge=last.get("challenge"),signature=science_signature(result))
    progress,reason = True,"Initial evidence"
    if history:
        if any(row["signature"]==p["signature"] and row["verdict"]==p["verdict"] for p in history[-6:]):
            progress,reason = False,"Revisited the same proof, manuscript and unresolved tasks"
        elif (Path(result["output"])/"challenge.json").exists() and row["challenge"]:
            progress,reason = row["challenge"]["progress"],row["challenge"]["evidence"]
        else:
            cfg = read(root/"project.json")
            session = Session(root,cfg,root/"work"/result["cycle"]/"progress",**settings)
            session.tracker = telemetry.Tracker(root,result["cycle"])
            response = session.ask("progress",dict(previous=history[-3:],current=row),model="astra")
            check(type(response["progress"]) is bool and nonempty(response["reason"]),"Invalid progress review")
            progress,reason = response["progress"],response["reason"]
    return dict(row,progress=progress,reason=reason)


def stalled(history,limit):
    return supervision.no_progress(history,limit)


def supervise(root,*,codex_only,allow_agy,stagnation=3,refresh=False):
    from . import compact
    root = root.resolve()
    check(selected(root) and not read(root/"project.json").get("example"),"Select a real mathematical physics project")
    check(stagnation>=2,"Confirm stagnation across at least two attempts")
    check((codex_only and not allow_agy) or (not codex_only and (agents.GEMINI_PAUSED or allow_agy)),"Choose --codex-only or --allow-agy")
    check(read(root/"project.json").get("references"),"Register literature before unattended drafting")
    settings = dict(live=True,codex_only=codex_only,allow_agy=allow_agy)
    timeline = root/"work/monitor/history.json"
    history = read(timeline) if timeline.exists() else []
    tracker = telemetry.Tracker(root,"supervisor")
    tracker.event("launch")
    attempts = 0
    # A transport retry or restart must resume the same editorial checkpoint.
    pending = root/"work/monitor/pending-editor.json"
    while True:
        try:
            if pending.is_file():
                job=read(pending)
                check(read(root/"state.json")["last"]["cycle"]==job["cycle"],"Stale editorial checkpoint")
                review=compact.run(root,settings,fit_only=job["fit_only"])
                pending.unlink()
                if review["verdict"]!="EXPLORE":
                    print("Journal assessment",review["editor"]["recommended"],review["path"],flush=True)
                    tracker.event("end",verdict=review["verdict"],reason=review["path"])
                    telemetry.report(root)
                    return review["verdict"]
                if job.get("stalled"):
                    tracker.event("end",verdict="STALLED",reason=history[-1]["reason"])
                    telemetry.report(root)
                    return "STALLED"
                attempts=0
            result = run(root,"run",rounds=1,supervised=True,autonomous=True,refresh=refresh or not codex_only,**settings)
            verdict = result["verdict"]
            print(result["cycle"],verdict,result["output"],flush=True)
            if verdict in ("READY_FOR_AUTHOR_REVIEW","AUTOMATED_REVIEW_COMPLETE","ADVISORY_ONLY"):
                write(pending,dict(cycle=result["cycle"],fit_only=True))
                continue
            row = assess(root,result,history,settings)
            history.append(row)
            write(timeline,history)
            tracker.event("progress",verdict=verdict,reason=row["reason"],progress=row["progress"])
            if verdict=="REVISE" and len(history)>compact.REPAIRS and all(
                    item["verdict"]=="REVISE" and int(item["cycle"])==int(result["cycle"])-offset
                    for offset,item in enumerate(reversed(history[-(compact.REPAIRS+1):]))):
                tracker.event("end",verdict="PAUSED",reason="Two manuscript revisions still require edits. "+result["output"])
                telemetry.report(root)
                return "PAUSED"
            if verdict=="EXPLORE":
                # A narrower supported draft or an assigned test takes precedence
                # over a whole-graph stall. The editor cannot reset the stall by
                # merely asking for a different experiment.
                active=result.get("agenda",{}).get("active")
                write(pending,dict(cycle=result["cycle"],fit_only=False,
                                   stalled=not active and stalled(history,stagnation)))
            elif stalled(history,stagnation):
                tracker.event("end",verdict="STALLED",reason=row["reason"])
                telemetry.report(root)
                return "STALLED"
            telemetry.report(root)
            attempts = 0
        except (Stop,OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
            attempts += 1
            tracker.event("blocked",error=str(exc)[:320],attempt=attempts)
            telemetry.report(root)
            print("Operational error",str(exc)[:320],flush=True)
            if attempts>=3 or "already running" in str(exc):
                raise
            time.sleep(10*attempts)


def main():
    from .. import provenance
    parser = argparse.ArgumentParser(description=__doc__)
    provenance.options(parser)
    parser.add_argument("root",type=Path)
    parser.add_argument("--status",action="store_true")
    parser.add_argument("--codex-only",action="store_true")
    parser.add_argument("--allow-agy",action="store_true")
    parser.add_argument("--refresh",action="store_true")
    parser.add_argument("--stagnation",type=int,default=3)
    args = parser.parse_args()
    opts = vars(args).copy()
    if opts.pop("status"):
        if not (opts["root"]/"work/monitor/events.jsonl").exists():
            print("No monitored calls recorded")
            return
        state = telemetry.report(opts["root"])
        print(json.dumps({k:state[k] for k in ("elapsed","counts","active","last")},indent=2))
    else:
        args.live = True
        provenance.configure(opts["root"], args)
        for key in provenance.PUBLICATION_ARGS:
            opts.pop(key)
        print(supervise(**opts))


if __name__=="__main__":
    main()
