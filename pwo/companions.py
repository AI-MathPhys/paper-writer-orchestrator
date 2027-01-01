"""Reversible exploration decisions. Only the scientific editors can split or stop."""
from .common import check, nonempty, read, write
from .formal import fingerprint

ROLE = "companion-scout"
GUIDE = ("Stay with the strongest evolving main question. Prioritize central repairs and adverse evidence. "
         "Parked leads are historical, never tasks. Revisit only with a new link to the central claim. "
         "No separation decision is final before synthesis and unification.")


def context(memory):
    memory = memory or {}
    parked = memory.get("parked", {})
    return dict(policy=GUIDE, parked=dict(list(parked.items())[-12:]))


def task(track, question, branches, memory=None, protected=(), locked=False):
    memory = memory or {}
    return dict(track=track, question=question, branches=branches, protected=list(protected),
                parked=memory.get("parked", {}), tested=memory.get("tested",{}),
                test_available=not locked)


def fixture(request):
    if "bridge_test" in request:
        return dict(outcome="OPEN",work="Example only.",reason="Still unresolved.")
    return dict(decisions={k:dict(action="KEEP",reason="Retain the example for synthesis.")
                           for k in request["branches"]})


def validate(reply, request):
    check(isinstance(reply,dict), "Return one companion assessment")
    if "bridge_test" in request:
        check(reply.get("outcome") in ("LINK","SEPARATE","OPEN","ADVERSE")
              and all(nonempty(reply.get(k)) for k in ("work","reason")), "Evaluate the bridge test")
        if reply["outcome"]=="SEPARATE":
            check(nonempty(reply.get("independence")), "Explain why removing the direction is safe")
        return
    rows = reply.get("decisions")
    check(isinstance(rows,dict) and rows.keys()==request["branches"].keys(),
          "Classify every branch exactly once")
    for lens,row in rows.items():
        check(isinstance(row,dict) and row.get("action") in ("KEEP","TEST","PARK")
              and nonempty(row.get("reason")), "Missing branch decision for "+lens)
        if "restore" in row:
            check(row["action"]=="KEEP" and nonempty(row["restore"]) and row["restore"] in request["parked"]
                  and nonempty(row.get("evidence")), "Restoring a parked question needs new evidence")
            previous = request["parked"][row["restore"]]
            check(identity(row["evidence"][:280])!=identity(previous["evidence"]),
                  "Describe the new connection instead of repeating the parked evidence")
        if row["action"]=="KEEP":
            continue
        check(lens not in request["protected"], "Keep the assigned challenge or core objection")
        required = ("question","claim","evidence","bridge","test","falsifier","revisit")
        if row["action"]=="PARK":
            required += ("independence",)
        check(all(nonempty(row.get(f)) for f in required), "Incomplete companion record for "+lens)
        if row["action"]=="TEST":
            check(identity(row["question"]) not in request["tested"]
                  and identity(row["test"]) not in {identity(v["test"]) for v in request["tested"].values()},
                  "This connection has already had a test. Keep it or give a reason to park it.")
    check(any(r["action"]=="KEEP" and (request["track"]!="machine-learning" or k!="rival")
              for k,r in rows.items()), "Retain a main direction in addition to the ML rival")
    check(sum(r["action"]=="TEST" for r in rows.values())<=int(request["test_available"]),
          "Only one bounded bridge test is available")


def identity(text):
    return fingerprint(" ".join(text.casefold().split()))[:16]


def record(request, reply, evaluate):
    """Keep archival work separate from the short assignments returned to agents."""
    validate(reply,request)
    parked = dict(request["parked"])
    tested = dict(request["tested"])
    events = {}
    for lens,row in reply["decisions"].items():
        if row.get("restore"):
            parked.pop(row["restore"],None)
        if row["action"]=="KEEP" and not row.get("restore"):
            continue
        entry = dict(review=row,work=request["branches"][lens],action=row["action"])
        if row["action"]=="TEST":
            follow = dict(track=request["track"],question=request["question"],branches=request["branches"],
                          lens=lens,bridge_test=row)
            result = evaluate(follow)
            validate(result,follow)
            entry["assessment"] = result
            entry["action"] = "PARK" if result["outcome"]=="SEPARATE" else "KEEP"
            tested[identity(row["question"])] = dict(question=row["question"][:240],
                         test=row["test"],outcome=result["outcome"])
        if entry["action"]=="PARK":
            key = identity(row["question"])
            entry["id"] = key
            parked[key] = dict(question=row["question"][:280],claim=row["claim"][:280],
                               evidence=row["evidence"][:280],revisit=row["revisit"][:280])
        events[lens] = entry
    state = dict(parked=parked,tested=tested)
    return dict(track=request["track"],question=request["question"],events=events,state=state)


def journal(session, folder, request):
    """One independent review after parallel investigations, before resource allocation."""
    from . import agents
    lean_ext = (getattr(session, "mode", None) == "mixed"
                and agents.routing_profile(getattr(session, "cfg", None)) == "lean-external")
    reply = session.ask(ROLE, request, model="neon" if lean_ext else "opus")
    result = record(request,reply,lambda follow:session.ask(ROLE, follow, model="astra-math"))
    if result["events"]:
        write(folder/"companions.json",result)
    return result


def eligible(branches, result):
    parked = {k for k,e in result["events"].items() if e["action"]=="PARK"}
    return {k:v for k,v in branches.items() if k not in parked}


def findings(result):
    return dict(context(result["state"]),restored={k:e["review"] for k,e in result["events"].items()
                 if e["review"].get("restore")},assessments={
        k:e["assessment"] for k,e in result["events"].items() if "assessment" in e})


def strategy_record(folder, packet, backlog):
    """Preserve the DDG coherence editor's leads without changing its scientific inventory."""
    if backlog:
        path = folder/"companions.json"
        record = dict(track="strategic-ml",question=packet.get("live_question",packet["charter"]),
                      events=backlog, evidence=list(packet["evidence"]), policy=GUIDE)
        if path.exists():
            check(read(path)==record,"Changed strategic companion record")
        else:
            write(path,record)


def index_entries(source, key, data):
    """Link each decision to the archived evidence, including later restorations."""
    if source.endswith("/rounds.json"):
        if isinstance(data,list):
            for number,row in enumerate(data,1):
                if isinstance(row,dict) and row.get("companions"):
                    yield from index_entries(f"{source}#{number}",key,row["companions"])
        return
    if not isinstance(data,dict) or not isinstance(data.get("events"),dict):
        return
    for lens,event in data["events"].items():
        if data.get("track")=="strategic-ml":
            title = event.get("proposal") or event.get("test") or lens
            reason = event.get("reason") or event.get("why")
            action = "SPINOFF"
        else:
            row = event["review"]
            title = row.get("question") or row.get("restore") or lens
            action = "RESTORE" if row.get("restore") else event["action"]
            reason = event.get("assessment",row)["reason"]
            if action=="PARK":
                reason += " Revisit when relevant · "+row["revisit"]
        yield f"- **{action}** · {title} · {reason} ([{source} · {lens}](<{key}>))"
