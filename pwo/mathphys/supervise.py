"""Run one auditable checkpoint at a time until a reviewed paper or evidence of a stall."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from ..common import Stop, check, nonempty, read, strings, write
from ..formal import fingerprint
from . import run, selected, telemetry


def validate_answer(role,task,reply):
    from . import research, render, writing
    from .engine import WRITERS
    fields = {"intake":("question",),"branch":("direction","statement","work","obstacle","test","impact"),
              "investigate":("work","risk","implication"),"challenge":("reason","opportunity","test","evidence"),
              "synthesis":("thesis","selection","deferred","next","reason"),
              "reader":("question","claim","scope","consequence","uncertainty"),
              "audit":("findings",),"progress":("reason",)}
    for name in fields.get(role,()):
        check(nonempty(reply.get(name)),f"Missing nonempty text in {name}")
    if role=="intake":
        check(reply["route"] in ("explore","consolidate","write"),"Invalid route")
    elif role=="investigate":
        check(all(type(reply[k]) is int and 1<=reply[k]<=5 for k in ("impact","fit")),"Use integer scores 1 to 5")
    elif role in ("progress","challenge"):
        check(type(reply["progress"]) is bool,"Use a boolean for progress")
        if role=="challenge":
            check(reply["decision"] in ("EXPLORE","CONSOLIDATE"),"Use EXPLORE or CONSOLIDATE")
    elif role=="outline":
        writing.validate_plan(reply,task["claims"])
        for s in [reply["title"],*(r["heading"] for r in reply["sections"]+reply["appendices"])]:
            render.text(s,task["claims"],task["references"],[])
    elif role in ("review","figure-review","alignment"):
        writing.reviewed(reply)
    elif role=="synthesis":
        check(type(reply["ready"]) is bool,"Use a boolean for ready")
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
    elif role=="figure":
        render.diagram(reply,1,lambda s: render.text(s,{}, {},[]))
    elif role=="audit":
        check(reply["verdict"] in ("PASS","RESEARCH","REVISE") and strings(reply["tasks"]),"Invalid audit")
        check(isinstance(reply["claims"],dict) and all(nonempty(v) for v in reply["claims"].values())
              and set(reply["claims"])==set(task["claims"]),"Provide a text verdict for every supplied claim ID")
        check(bool(reply["tasks"])==(reply["verdict"]!="PASS"),"Return tasks for REVISE and RESEARCH only")


def challenge(session,packet,last,feedback,history,folder):
    branches = read(folder/"branches.json")
    rivals = {k:dict(direction=b["proposal"]["direction"],assessment=b["assessment"])
              for k,b in branches["branches"].items()}
    verdict = session.ask("challenge",dict(packet,previous=history[-4:],objections=feedback,
                          synthesis=last,rivals=rivals),model="astra-math")
    write(folder/"challenge.json",verdict)
    if verdict["decision"]=="EXPLORE":
        last.update(ready=False,next=verdict["opportunity"]+" "+verdict["test"])
    last["challenge"] = verdict
    write(folder/"synthesis.json",last)
    session.tracker.event("challenge",verdict=verdict["decision"],reason=verdict["reason"],
                          evidence=verdict["evidence"],opportunity=verdict["opportunity"],test=verdict["test"])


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
    return len(history)>=limit and all(not item["progress"] for item in history[-limit:])


def supervise(root,*,codex_only,allow_agy,stagnation=3,refresh=False):
    root = root.resolve()
    check(selected(root) and not read(root/"project.json").get("example"),"Select a real mathematical physics project")
    check(stagnation>=2,"Confirm stagnation across at least two attempts")
    check(bool(codex_only)!=bool(allow_agy),"Choose --codex-only or --allow-agy")
    check(read(root/"project.json").get("references"),"Register literature before unattended drafting")
    settings = dict(live=True,codex_only=codex_only,allow_agy=allow_agy)
    timeline = root/"work/monitor/history.json"
    history = read(timeline) if timeline.exists() else []
    tracker = telemetry.Tracker(root,"supervisor")
    tracker.event("launch")
    attempts = 0
    while True:
        try:
            result = run(root,"run",rounds=1,supervised=True,autonomous=True,refresh=refresh or allow_agy,**settings)
            verdict = result["verdict"]
            print(result["cycle"],verdict,result["output"],flush=True)
            if verdict in ("READY_FOR_AUTHOR_REVIEW","AUTOMATED_REVIEW_COMPLETE","ADVISORY_ONLY"):
                tracker.event("end",verdict=verdict,reason=result["output"])
                telemetry.report(root)
                return verdict
            row = assess(root,result,history,settings)
            history.append(row)
            write(timeline,history)
            tracker.event("progress",verdict=verdict,reason=row["reason"],progress=row["progress"])
            if stalled(history,stagnation):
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
        for key in ("publication_mode", "manuscript_id", "manuscript_version"):
            opts.pop(key)
        print(supervise(**opts))


if __name__=="__main__":
    main()
