"""Append-only local run events. No prompts, credentials or raw provider output in the log."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
import csv
import io
import json
import time
import uuid

from ..common import write
from ..agents import recovery_effort, timeout_observer

LOCK = Lock()


class Tracker:
    def __init__(self, root, cycle):
        self.directory = root / "work" / "monitor"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.cycle, self.round = cycle, 0
        self.session = uuid.uuid4().hex

    def event(self, event, **fields):
        record = dict(event=event, time=time.time(), cycle=self.cycle, round=self.round,
                      session=self.session, **fields)
        with LOCK:
            with (self.directory/"events.jsonl").open("a",encoding="utf8") as f:
                f.write(json.dumps(record,ensure_ascii=False)+"\n")

    def call(self, role, model, task, invoke, key, path):
        detail = dict(role=role,model=model,agent=task.get("lens") or task.get("target") or task.get("display") or role,
                      call=uuid.uuid4().hex, key=key, receipt=str(path.relative_to(self.directory.parent)))
        start = time.monotonic()
        self.event("start",**detail)
        def on_timeout(mode, limit):
            detail["recovery"] = mode
            self.event("timeout",limit=limit,effort=recovery_effort(model),**detail)
        token = timeout_observer.set(on_timeout)
        try:
            reply = invoke()
        except Exception as exc:
            self.event("failure",seconds=round(time.monotonic()-start,3),
                       error=type(exc).__name__+" "+str(exc)[:160],**detail)
            raise
        finally:
            timeout_observer.reset(token)
        outcome = reply.get("verdict") or reply.get("decision") or reply.get("route") or ""
        summary = next((reply[k] for k in ("direction","implication","thesis","findings","assessment",
                       "opportunity","question","reason","title","caption") if isinstance(reply.get(k),str)), "")
        self.event("finish",seconds=round(time.monotonic()-start,3),outcome=str(outcome)[:64],
                   summary=summary[:480],impact=reply.get("impact") if role=="investigate" else None,
                   fit=reply.get("fit") if role=="investigate" else None,**detail)
        return reply


def report(root):
    directory = Path(root)/"work/monitor"
    rows = []
    with (directory/"events.jsonl").open(encoding="utf8") as f:
        for line in f:
            if line.endswith("\n"):
                rows.append(json.loads(line))
    pending, totals, decisions, problems = {}, defaultdict(Counter), [], []
    cycles = {}
    calls = io.StringIO()
    table = csv.writer(calls,lineterminator="\n")
    table.writerow(["cycle","round","started_utc","role","assignment","model","status","seconds","outcome",
                    "impact","fit","receipt","medium_recovery"])
    def safe(value):
        return "'"+value if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")) else value
    for r in rows:
        event = r["event"]
        if r["cycle"]!="supervisor":
            cycle = cycles.setdefault(r["cycle"],dict(start=r["time"],calls=0,failed=0,seconds=0))
            cycle["seconds"] = round(r["time"]-cycle["start"],2)
            if event=="decision":
                cycle["verdict"] = r["verdict"]
            if event=="explored":
                cycle["exploration"] = True
            if event=="challenge" and "action" in r:
                cycle.update(action=r["action"], extension_result=r["result"], follow_ups=r["follow_ups"])
            if event=="draft":
                cycle["draft"] = True
            if event in ("failure","finish"):
                cycle["failed" if event=="failure" else "calls"] += 1
        if event=="start":
            pending[r["call"]] = r
        if event=="timeout" and r["call"] in pending:
            pending[r["call"]]["recovery"] = r["recovery"]
        if event in ("finish","failure","cache"):
            start = pending.pop(r.get("call"),None) or r
            fields = [r["cycle"],r["round"],datetime.fromtimestamp(start["time"],timezone.utc).isoformat(),
                      r["role"],r.get("agent",""),r["model"],event,r.get("seconds",0),
                      r.get("outcome",""),r.get("impact"),r.get("fit"),r.get("receipt",""),r.get("recovery","")]
            table.writerow([safe(v) for v in fields])
            group = totals[r["role"]+" / "+r["model"]]
            group[event] += 1
            if r.get("recovery"):
                group["recovery_"+event] += 1
            group["seconds"] += r.get("seconds",0)
            if r.get("outcome"):
                group[r["outcome"]] += 1
        if event in ("challenge","decision","progress","editor","end"):
            decisions.append(r)
        if event in ("failure","blocked","diagnostic-failure","invalid"):
            problems.append(r)
    counts = Counter(r["event"] for r in rows)
    counts["explored"] = len({(r["cycle"],r["round"]) for r in rows if r["event"]=="explored"})
    counts["drafts"] = len({(r["cycle"],r["round"]) for r in rows if r["event"]=="draft"})
    last = rows[-1]
    now = last["time"] if last["event"] in ("end","blocked") else time.time()
    active = [dict(role=r["role"],agent=r["agent"],model=r["model"],recovery=r.get("recovery"),elapsed=round(now-r["time"],1))
              for r in pending.values() if r["session"]==last["session"]]
    result = dict(started=datetime.fromtimestamp(rows[0]["time"],timezone.utc).isoformat(),
                  elapsed=round(now-rows[0]["time"],1), counts=dict(counts), active=active,
                  agents=dict(totals),cycles=cycles,decisions=decisions,problems=problems,last=last)
    lines = ["# Mathematical physics run", "", f"Started {result['started']}. Elapsed {result['elapsed']} seconds.",
             f"Completed {counts['explored']} exploration rounds, {counts['finish']} live calls, "
             f"{counts['cache']} cached replies and {counts['failure']} failed calls.",
             f"Timeout follow-ups started: {counts['timeout']}. "
             f"Returned responses: {sum(v['recovery_finish'] for v in totals.values())}.",
             "", "Agent | Completed | Failed | Cached | Seconds", "---|---:|---:|---:|---:"]
    for key,g in sorted(totals.items()):
        lines.append(f"{key} | {g['finish']} | {g['failure']} | {g['cache']} | {g['seconds']:.1f}")
    lines += ["","Times overlap when agents work concurrently.", "", "## Checkpoints","",
              "Cycle | Exploration | Draft | Calls | Failed | Seconds | Decision",
              "---|---|---|---:|---:|---:|---"]
    for code,c in cycles.items():
        lines.append(f"{code} | {bool(c.get('exploration'))} | {bool(c.get('draft'))} | {c['calls']} | "
                     f"{c['failed']} | {c['seconds']} | {c.get('verdict','pending')}")
    lines += ["","## Decisions",""]
    for r in decisions:
        if r["event"]=="editor":
            lines.append(f"* {r['cycle']} · {r['journal']} · {len(r['selected'])} selected items")
        if r["event"]=="challenge" and "action" in r:
            lines.append(f"* {r['cycle']}.{r['round']} · {r['action']} · assigned test {r['result']} · "
                         f"{r['follow_ups']} follow-ups")
            if r.get("criterion") and r["action"]=="focus":
                lines.append(f"  * Success requires {r['criterion']}")
    lines.extend(f"* {r['cycle']}.{r['round']} {r.get('verdict','')} {r.get('reason','')}" for r in decisions)
    lines += ["","## Agent contributions",""]
    for r in rows:
        if r["event"]=="finish":
            score = f"impact {r['impact']}/5, fit {r['fit']}/5" if r.get("impact") else ""
            if r.get("recovery"):
                score += " medium "+r["recovery"]
            lines.append(f"* {r['cycle']} {r['role']} · {r['agent']} ({r['seconds']}s) "
                         f"{r['outcome']} {score} {r.get('summary','')}")
    lines += ["","## Failed work",""] + [f"* {r.get('agent',r.get('role','host'))} {r.get('error','')}" for r in problems]
    lines += ["","## In flight",""] + [f"* {r['agent']} {r['elapsed']}s" for r in active]
    with LOCK:
        write(directory/"status.json",result)
        write(directory/"calls.csv",calls.getvalue())
        write(directory/"status.md","\n".join(lines)+"\n")
    return result
