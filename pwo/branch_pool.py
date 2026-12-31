"""Continuous, independent acquisition and testing of application leads."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path
import argparse
import json
import os
from threading import Lock
import time

from . import agents, automatic, datasets, exploration, python_guest, python_research as py, research, team
from .common import Stop, check, digest, nonempty, read, slug, strings, write

CONFIG = "branch-pool.json"
_state_lock = Lock()


def _local(base, name):
    path = base / slug(name)
    reserved = os.path.isreserved(name) if hasattr(os.path, "isreserved") else path.is_reserved()
    check(path.resolve() == path and not reserved,
          "Require an ordinary local branch directory")
    return path


def _query(row):
    check(strings(row.get("terms")) and 1 <= len(row["terms"]) <= 8
          and all(nonempty(w) and len(w)<=100 for w in row["terms"])
          and isinstance(row.get("ids"),list) and len(row["ids"])<=5
          and all(type(i) is int and 0<i<100000 for i in row["ids"])
          and nonempty(row.get("requirements")) and nonempty(row.get("risk")), "Invalid catalogue query")


def search(folder, question, lead):
    return automatic._ask(folder,"query","source-search","astra",
                          dict(question=question,lead=lead),_query,False)


def shortlist(folder, question, lead, catalogue=None):
    from . import public_index
    query = (dict(registered=exploration._hash(catalogue)) if catalogue else search(folder,question,lead))
    def get():
        if catalogue:
            return catalogue
        matches = public_index.search(query["terms"],query["ids"],datasets.CACHE/"metadata")
        check(matches,"No verified matches in the public UCI catalogue")
        return matches
    candidates = research._cached(folder/"sources.json",query,get,
        lambda items: datasets.catalog({"datasets":{r["id"]:r for r in items}}))
    options = {c["id"]:c for c in candidates}
    def validate(r):
        check(strings(r.get("ranked")) and len(set(r["ranked"]))==len(r["ranked"])
              and set(r["ranked"])<=options.keys() and type(r.get("value")) is int
              and 1<=r["value"]<=5 and nonempty(r.get("reason")) and nonempty(r.get("protocol")),
              "Rank the verified records only")
    packet = dict(question=question,lead=lead,search=query,
                  candidates=[{k:v for k,v in c.items() if k not in ("url","repository_url")} for c in candidates])
    choice = automatic._ask(folder,"ranking","source-rank","opus",packet,validate,False)
    return choice,[options[k] for k in choice["ranked"]]


def registered(cfg):
    """Allow an operator-supplied, verified public catalogue instead of UCI discovery."""
    if "datasets" not in cfg:
        return []
    entries = cfg["datasets"]
    check(isinstance(entries,dict) and 1 <= len(entries) <= 100, "Supply 1 to 100 registered archives")
    safe = datasets.catalog(cfg)
    return [dict(fields,id=k,url=entries[k]["url"],
                 **({"sha256":entries[k]["sha256"]} if "sha256" in entries[k] else {}))
            for k,fields in safe.items()]


BIT = """Return [original_row_id, block, y, m, raw_action, bit1, bit2, ...] for each eligible observation.
All plain nonnegative ints. block must identify a coherent resampling unit such as an actual week number
since epoch, person, or unique operating-condition cell. Block IDs MUST be globally disjoint across
development and evaluation. For time splits which straddle weeks discard incomplete boundary weeks,
or use calendar blocks that do not straddle the cutoff. For groups use the actual grouping columns.
y and raw_action use 0..K-1 (2<=K<=6), all classes required in both halves. m is free state 0..31.
raw_action is a fixed prediction determined solely by m (e.g. fit majority per m on development).
Supply 2 to 8 genuinely distinct optional binary questions about measured channels. Buying one bit
costs one unit. No label or simultaneous target proxy as a feature. Do not assume observed financial
costs. Name the bit channels and chosen thresholds clearly. No downstream access to block or row index
to predict. Target empirical decision value, guard mean error within raw +.01. Use a chronological
holdout or held-out groups, never random individual rows. Fit development thresholds once."""
GENERAL = """Return [original_row_id, block, numeric field 1, ...] for each eligible observation.
The first two values are nonnegative integers. Block is a unique person, week number or cluster,
never reused across halves. Do not use IDs or blocks as predictors. Include at most 32 finite fields,
and give the exact field order, decision timing, observed and withheld information in schema.
Handle eligibility and pre-decision availability. Use a time or grouped split."""


def _adapter(row):
    if nonempty(row.get("unusable")):
        return
    check(all(nonempty(row.get(k)) for k in ("source","schema","brief","qc"))
          and len(row["source"].encode())<=16000 and isinstance(row.get("split"),dict)
          and isinstance(row.get("members"),list) and 1<=len(row["members"])<=32
          and type(row.get("budget")) in (int,float) and 0<row["budget"]<1,
          "Require bounded Python source, data description, split, QC and budget")


def acquire(folder, source):
    from . import tabular
    item = datasets.collect({"datasets":{source["id"]:source}},source["id"])
    path = Path(item["path"])
    receipt = {k:item[k] for k in ("id","url","sha256","bytes","citation","terms")}
    automatic._frozen(folder/"source.json",receipt)
    inventory = tabular.inventory(path)
    check(len(json.dumps(inventory).encode())<=100000,"Archive inventory too large")
    automatic._frozen(folder/"inventory.json",inventory)
    return path,inventory


def build(folder, cfg, lead, choice, source, inventory, attempt, revision):
    packet = dict(question=cfg["question"],lead=lead,assessment=choice,
                  metadata={k:v for k,v in source.items() if k not in ("url","repository_url")},
                  contract=BIT if cfg.get("protocol")=="one_bit" else GENERAL,
                  inventory=inventory, revision=revision)
    return automatic._ask(folder,f"adapter-{attempt}","table-builder",agents.IMPLEMENTER,packet,_adapter,False)


def _partition(rows, split):
    """Split raw observations before any agent-authored transform sees them."""
    from .tabular import MISSING
    check(rows and len(rows)>=40, "Insufficient observations")
    kind = split.get("kind")
    cols = split.get("columns",[])
    check(isinstance(cols,list) and all(type(i) is int and 0<=i<len(rows[0]) for i in cols),
          "Bad raw split columns")
    if kind=="time":
        a,b = split.get("dev_until"),split.get("test_from")
        check(len(cols)==1 and all(type(x) in (int,float) and abs(x)<1e15 for x in (a,b))
              and a<=b, "Invalid time cut")
    elif kind=="ordered":
        frac,gap = split.get("fraction"),split.get("gap")
        check(type(frac) in (float,int) and 0.1<=frac<=0.9 and type(gap) is int and gap>=0,
              "Invalid ordered cut")
        a=int(frac*len(rows))
        b=a+gap
    else:
        check(kind=="groups" and cols,"Specify an explicit time, group or ordered split")
    halves=[[],[]]
    for i,row in enumerate(rows):
        unit = tuple(row[j] for j in cols)
        if MISSING in unit:
            continue
        if kind=="groups":
            side=int(int(exploration._hash(unit),16)%3==0)
        else:
            value=i if kind=="ordered" else unit[0]
            if a<=value<b:
                continue
            side=int(value>=b)
        halves[side].append([i,*row])
    check(min(map(len,halves))>=20,"Too few observations in a split")
    return halves


def _rows(output,raw,bit):
    import math
    check(isinstance(output,list) and 20<=len(output)<=len(raw) and isinstance(output[0],list),
          "Invalid prepared record count")
    width=len(output[0])
    check(7<=width<=13 if bit else 3<=width<=34,"Incorrect prepared row width")
    ids=set(r[0] for r in raw)
    actions={}
    for r in output:
        check(isinstance(r,list) and len(r)==width and
              all(type(x) in (int,float) and abs(x)<1e25 and math.isfinite(x) for x in r)
              and all(type(x) is int and 0<=x<=2**53 for x in r[:2]) and r[0] in ids,
              "Duplicate, fabricated, non-finite or malformed record")
        ids.remove(r[0])
        if bit:
            _,block,y,m,prediction,*bits=r
            check(all(type(x) is int and x>=0 for x in r) and max(y,prediction)<6 and m<32
                  and all(x in (0,1) for x in bits) and actions.setdefault(m,prediction)==prediction,
                  "Expected categorical targets, a fixed cheap prediction per state and binary queries")
    if bit:
        classes={r[2] for r in output}
        check(len(classes)>=2 and classes==set(range(len(classes))) and set(actions.values())<=classes,
              "Invalid target support")
        check(len({tuple(col) for col in list(zip(*output))[5:] if len(set(col))>1})>=2,
              "Need two distinct informative channels")
    check(len({r[1] for r in output})>=2,"Need multiple resampling blocks on each side")
    return output


def _transform(folder, cfg, lead, choice, source, path, inventory, stage):
    from . import tabular
    bit=cfg.get("protocol")=="one_bit"
    revision=None
    for attempt in range(1,4):
        stage("PREPARING",f"{agents.IMPLEMENTER.title()} adapter {attempt}",source["id"])
        spec=build(folder,cfg,lead,choice,source,inventory,attempt,revision)
        check(not spec.get("unusable"),"Infeasible archive: "+str(spec.get("unusable","")))
        failure=folder/f"repair-{attempt}.json"
        if failure.exists():
            revision=read(failure)
            check(revision.get("adapter")==spec and nonempty(revision.get("development_error"))
                  and not (folder/f"fit-{attempt}.json").exists(), "Conflicting preprocessing receipts")
            continue
        try:
            columns,raw=tabular.read_table(path,dict(members=spec["members"]))
            parts=_partition(raw,spec["split"])
            key=[spec,columns,digest(path),python_guest.engine(),exploration._hash(parts[0])]
            def develop():
                def run():
                    return python_guest.execute(spec["source"],"fit",parts[0],seed=71293,seconds=150)
                state=run()
                check(state==run(),"Adapter fit is not reproducible")
                dev=python_guest.execute(spec["source"],"score",parts[0],state=state,seconds=150)
                _rows(dev,parts[0],bit)
                return dict(state=state,count=len(dev),width=len(dev[0]),hash=exploration._hash(dev))
            train=research._cached(folder/f"fit-{attempt}.json",key,develop,
                                    lambda r: check(r["count"]>=20,"Too few development rows"))
        except (Stop,ValueError,KeyError,TypeError,IndexError) as exc:
            if (folder/f"fit-{attempt}.json").exists() or (folder/"freeze.json").exists():
                raise
            revision=dict(adapter=spec,development_error=str(exc)[:1200])
            automatic._frozen(failure,revision)
            continue
        stage("AUDITING","Opus checking split and availability",source["id"])
        audit=automatic._ask(folder,f"audit-{attempt}","table-audit","opus",
            dict(lead=lead,decision=choice,adapter=spec,columns=columns,development_count=train["count"],
                 contract=BIT if bit else GENERAL,raw_sizes=list(map(len,parts))),automatic._audit,False)
        if audit["pass"]:
            break
        revision=dict(adapter=spec,audit=audit)
    else:
        raise Stop("No valid adapter after three development attempts")
    freeze=dict(adapter=spec,attempt=attempt,source=source["id"],archive=digest(path),
                fit=exploration._hash(train),audit=exploration._hash(audit),runtime=python_guest.engine(),
                split_hashes=[exploration._hash(p) for p in parts])
    automatic._frozen(folder/"freeze.json",freeze)
    stage("VALIDATING","Checking frozen split outputs",source["id"])
    def transform(part):
        rows=python_guest.execute(spec["source"],"score",part,state=train["state"],seconds=150)
        return _rows(rows,part,bit)
    dev=transform(parts[0])
    check(exploration._hash(dev)==train["hash"],"Changed development preprocessing")
    test=transform(parts[1])
    check(test==transform(parts[1]),"Evaluation transform failed replay")
    check(len(dev[0])==len(test[0]) and not {r[1] for r in dev} & {r[1] for r in test},
          "Split overlap or column drift")
    if bit:
        check({r[2] for r in dev}=={r[2] for r in test} and
              len({(r[3],r[4]) for r in dev+test})==len({r[3] for r in dev+test}),
              "Class support or raw-action mapping changed")
    records=[[flag,0,*r[1:]] for flag,rows in enumerate([dev,test]) for r in rows]
    return dict(rows=records,schema="After removing split, first column is group=0 replacing row ID. "
                "Second column is block for uncertainty only. "+spec["schema"],
                brief=spec["brief"],budget=spec["budget"],qc=spec["qc"],counts=[len(dev),len(test)],
                raw_sizes=list(map(len,parts)),identity=exploration._hash(freeze))


def prepare(folder,cfg,lead,choice,source,stage):
    target=_local(folder,source["id"])
    stage("ACQUIRING","Checking download ledger and inventory",source["id"])
    raw,inventory=acquire(target,source)
    table=target/"prepared.json"
    key=[lead,choice,digest(raw),inventory,cfg.get("protocol"),python_guest.engine()]
    def produce():
        return _transform(target,cfg,lead,choice,source,raw,inventory,stage)
    def verify(r):
        freeze=read(target/"freeze.json")
        i=freeze["attempt"]
        check(r["identity"]==exploration._hash(freeze) and freeze["archive"]==digest(raw)
              and freeze["adapter"]==read(target/f"adapter-{i}.json")["output"]
              and freeze["audit"]==exploration._hash(read(target/f"audit-{i}.json")["output"])
              and freeze["fit"]==exploration._hash(read(target/f"fit-{i}.json")["output"]),
              "Changed preprocessing specification")
    result=research._cached(table,key,produce,verify)
    data=target/"study-data.json"
    automatic._frozen(data,result["rows"])
    spec=dict(data_sha256=digest(data),schema=result["schema"],brief=result["brief"])
    automatic._frozen(target/py.CONFIG,spec)
    _,splits=py._inputs(target)
    return target,{k:v for k,v in result.items() if k!="rows"},splits


def evaluate(folder,cfg,lead,choice,source,table,splits,stage):
    from . import domains
    branch=folder/"experiment"
    brief=dict(question=cfg["question"],objectives=table["brief"],schema=table["schema"],
               runtime=py.CONTRACT,objections={"application":lead["proposal"]},
               tasks=[choice["protocol"],lead["scope"]],preceding_studies=[],
               constraints=table["qc"],source=source["citation"],split_counts=table["counts"])
    if cfg.get("protocol")=="one_bit":
        from . import bit_screen
        stage("SCREENING","Testing a single bit against refit and constant-rate baselines",source["id"])
        receipt=folder/"screen.json"
        key=[digest(folder/"study-data.json"),table["budget"],digest(Path(bit_screen.__file__))]
        screen=research._cached(receipt,key,lambda:bit_screen.screen(splits,table["budget"]),
            lambda r:research._check_result(r,dict.fromkeys(("gain_ar","gain_j","mean_delta","worst_a"))))
        brief["preceding_studies"]=[dict(study="single_bit_screen",metrics=screen["metrics"],
            protocol="One global question A versus adaptive full-access refit AR and constant-rate J. "
                     "Gain is rival worst class error minus A. Guard on overall error. Purchase fraction "
                     +str(table["budget"])+". Exploratory, same evaluation data.")]
        brief["tasks"].append("Use a stronger rival or pursue a different mechanism. The initial screen already "
                              "used this holdout. Label all further outcomes exploratory. Use block uncertainty.")
        brief["schema"]="Rows [group=0, block, y, m, raw_action, optional binary query answers...]. "+brief["schema"]
        stage("PLANNING","Provisional comparison measured. Planning independent follow-up",source["id"],
              metrics=screen["metrics"])
    else:
        stage("PLANNING","Planning an independent empirical comparison",source["id"])
    plan=py._plan(branch,brief,False)
    stage("IMPLEMENTING",plan["question"],source["id"])
    result=py._measure(branch,plan,brief,splits,False)
    check(splits==py._inputs(folder)[1],"Prepared split changed during research")
    stage("REVIEWING","Three independent assessments of transfer",source["id"],metrics=result["metrics"])
    study=dict(application=dict(domain=lead["domain"],decision=lead["proposal"],source=source["citation"]),
               schema=brief["schema"],protocol=plan["protocol"],prediction=plan["prediction"],
               falsifier=plan["falsifier"],labels=plan["metrics"],result=result)
    panel=domains._assess(folder/"panel",cfg["question"],{lead["id"]:study},False)
    return dict(study=study,panel=panel,source=source["citation"],
                result_hash=digest(branch/"result.json"),table_hash=digest(folder/"study-data.json"))


def _lead(item):
    check(isinstance(item,dict) and all(nonempty(item.get(k)) for k in ("proposal","scope"))
          and all(len(slug(item.get(k)))<=32 for k in ("id","domain")) and item["id"] not in
          ("index","queue","feedback","plans","status","latest"),"Invalid application lead")


def _new(leads, existing):
    from .applications import _key
    proposal=[]
    for item in leads:
        _lead(item)
        if any(any(_key(item[k])==_key(row[k]) for k in ("id","domain","proposal"))
               for row in [*existing,*proposal]):
            continue
        proposal.append(item)
    return proposal


def _run_lead(root,cfg,lead,stage):
    folder=_local(root/"research/branches",lead["id"])
    stage("SEARCHING","Astra searching for public records")
    catalogue=registered(cfg)
    if not catalogue:
        search(folder,cfg["question"],lead)
    stage("RANKING","Checking primary metadata and feasibility with Opus")
    choice,options=shortlist(folder,cfg["question"],lead,catalogue)
    if not options or ("value" in lead and choice["value"]<3):
        return dict(phase="PARKED",reason=choice["reason"])
    errors=[]
    for source in options:
        target=_local(folder,source["id"])
        skipped=target/"unsupported.json"
        if not skipped.exists():
            try:
                target,table,splits=prepare(folder,cfg,lead,choice,source,stage)
            except Stop as exc:
                # Only reject an archive for input or development incompatibility.
                # Never switch sources in response to its holdout or a provider outage.
                if (target/"freeze.json").exists() or not str(exc).startswith(
                        ("Infeasible archive:", "No supported delimited tables","No valid adapter",
                         "Invalid public table archive","Missing, linked or oversized archive")):
                    raise
                write(skipped,dict(reason=str(exc)))
            else:
                result=evaluate(target,cfg,lead,choice,source,table,splits,stage)
                automatic._frozen(folder/"completed.json",result)
                return dict(phase="COMPLETE",reason="Measurements and independent reviews saved.",
                            source=source["id"],metrics=result["study"]["result"]["metrics"],
                            suggestions=[v["next_test"] for v in result["panel"].values()])
        errors.append(read(skipped)["reason"])
    return dict(phase="NEEDS_DATA",reason=" ".join(errors)[:1000])


def _refill(root,cfg,leads,states,limit):
    folder=_local(root/"research/branches","plans")
    suggestions=[]
    for path in (root/"research-update.json",root/"research/applications/latest.json"):
        if path.is_file():
            suggestions.extend(read(path).get("suggestions",[])[:8])
    previous=[dict(id=item["id"],domain=item["domain"],question=item["proposal"][:350])
              for item in leads]
    recently=[dict(id=k,phase=v["phase"],reason=v.get("reason","")[:350],metrics=v.get("metrics"),
                   next_tests=v.get("suggestions",[])[:1]) for k,v in states.items()
              if v["phase"] in TERMINAL or v.get("metrics")]
    packet=dict(question=cfg["question"],protocol=cfg.get("protocol","general"),covered=previous[-30:],
                earlier_domains=[v["domain"] for v in previous[:-30]],reviewer_leads=suggestions,
                evidence=recently[-8:],limit=limit)
    packet["catalogue"] = (datasets.catalog(cfg) if registered(cfg) else
                           "UCI public catalogue. The installed adapter accepts flat numeric tables.")
    def validate(row):
        check(nonempty(row.get("reason")) and isinstance(row.get("leads"),list)
              and len(row["leads"])<=limit,"Invalid branch shortlist")
        for idea in row["leads"]:
            _lead(idea)
            check(type(idea.get("value")) is int and idea["value"] in (4,5),"Weak replacement")
    key = exploration._hash([agents.IDEATOR,packet] if agents.GEMINI_SELECTIVE else packet)[:16]
    return automatic._ask(folder,key,"branch-refill",agents.IDEATOR,packet,validate,False)


TERMINAL={"COMPLETE","PARKED","NEEDS_DATA","INTERRUPTED"}


def _dispatch(root,cfg,lead):
    folder=_local(root/"research/branches",lead["id"])
    file=folder/"state.json"
    def stage(phase,reason,source=None,**more):
        # Windows can deny both the open and the replace of the same file.
        with _state_lock:
            row=read(file) if file.is_file() else {}
            if source:
                row["source"]=source
            row.update(phase=phase,reason=reason,updated=time.time(),**more)
            write(file,row)
        print(f"[branch {lead['id']}] {phase} {reason[:140]}",flush=True)
    try:
        row=_run_lead(root,cfg,lead,stage)
    except Exception as exc:
        # One failed program or external call cannot cancel a sibling.
        row=dict(phase="INTERRUPTED",reason=f"{type(exc).__name__}: {str(exc)[:550]}")
    stage(**row)
    return read(file)


def _feedback(root,leads,states):
    """Append a compact measured digest to the next primary decision, never its frozen inputs."""
    measured=[]
    for lead in leads:
        key=lead["id"]
        row=states.get(key,{})
        if not row.get("metrics"):
            continue
        metrics={k:round(v,6) for k,v in row["metrics"].items()}
        info={}
        if set(metrics)=={"gain_ar","gain_j","mean_delta","worst_a"}:
            info=dict(comparison="One-bit screen. Gains are reductions in worst-class error vs adaptive "
                      "refit (ar) and constant rate (j). Mean delta is error minus raw.",
                      guard_pass=row["metrics"]["mean_delta"]<=.0100001)
        measured.append(dict(lead=key,domain=lead["domain"],source=row.get("source"),
                             status=row["phase"],metrics=metrics,**info,
                             next_test=(row.get("suggestions") or [""])[0][:500]))
    if not measured:
        return
    write(root/"research/branches/evidence.json",measured)
    file=root/"research-update.json"
    marker="\n[Automatic application evidence]\n"
    note="Application pool · research/branches/evidence.json"
    last=digest(file) if file.exists() else None
    before=read(file) if last else dict(summary="",sources=[],suggestions=[])
    if set(before)!={"summary","sources","suggestions"}:
        return
    summary=before["summary"].split(marker)[0]
    out=dict(before,sources=list(dict.fromkeys([*before["sources"],note])))
    for n in range(min(5,len(measured)),0,-1):
        rows=json.dumps(measured[-n:],ensure_ascii=False,separators=(",",":"))
        out["summary"]=summary+marker+"Exploratory only. Information costs are proxies. "+rows
        if len(json.dumps(out,ensure_ascii=False,indent=2).encode())<23990:
            if (digest(file) if file.exists() else None)==last and before!=out:
                write(file,out)
            break


def _schedule(root,cfg,once=False,retry=False,*,inflight=None):
    """Account for continuing jobs when transferring a live queue to a fresh scheduler."""
    base=root/"research/branches"
    target=cfg["target"]
    queue=base/"queue.json"
    leads=list(read(queue)) if queue.exists() else list(cfg["leads"])
    check(leads[:len(cfg["leads"])]==cfg["leads"] and len(_new(leads,[]))==len(leads),
          "Changed or duplicate pool seeds")
    write(queue,leads)
    states={}
    pending=[]
    running=dict(inflight or {})
    check(len(set(running.values()))==len(running)<=target and
          set(running.values())<={lead["id"] for lead in leads}, "Invalid in-flight studies")
    for lead in leads:
        key=lead["id"]
        if key in running.values():
            continue
        state=_local(base,key)/"state.json"
        row=read(state) if state.exists() else {}
        if row.get("phase") in TERMINAL and not (retry and row["phase"]=="INTERRUPTED"):
            states[key]=row
        else:
            pending.append(lead)
    refill=None
    exhausted=None
    failed_refill=False
    last_digest=None
    def publish(phase):
        nonlocal last_digest
        snapshot=dict(states)
        active=[]
        for job,key in running.items():
            file=base/key/"state.json"
            with _state_lock:
                snapshot[key]=read(file) if file.exists() else dict(phase="STARTING")
            if not job.done() and snapshot[key]["phase"] not in TERMINAL:
                active.append(key)
        record=dict(pid=os.getpid(),updated=time.time(),phase=phase,target=target,active=active,
                    queued=[v["id"] for v in pending],refilling=bool(refill),
                    states=snapshot,reason=exhausted)
        write(base/"status.json",record)
        change=exploration._hash(snapshot)
        if last_digest!=change:
            _feedback(root,leads,snapshot)
            last_digest=change
    with ThreadPoolExecutor(max_workers=target+1) as pool:
        while True:
            paused=any(p.exists() for p in (base/"PAUSE",root/"research/PAUSE"))
            if not paused:
                while pending and len(running)<target:
                    lead=pending.pop(0)
                    running[pool.submit(_dispatch,root,cfg,lead)]=lead["id"]
                if not once and len(pending)<target and not refill and not exhausted:
                    snapshot=dict(states)
                    refill=pool.submit(_refill,root,cfg,list(leads),snapshot,target)
            if not running and not refill:
                failed=failed_refill or any(v["phase"]=="INTERRUPTED" for v in states.values())
                status="PAUSED" if paused else "INTERRUPTED" if failed else "BATCH_COMPLETE" if once else "EXHAUSTED"
                publish(status)
                return read(base/"status.json")
            publish("DRAINING" if paused else "RUNNING")
            done,_=wait([*running,*([refill] if refill else [])],timeout=5,return_when=FIRST_COMPLETED)
            for job in sorted(done,key=lambda item:item!=refill):
                if job==refill:
                    refill=None
                    try:
                        reply=job.result()
                        failed_refill=False
                        fresh=_new(reply["leads"],leads)
                        if not fresh:
                            exhausted=reply["reason"]
                        else:
                            pending.extend(fresh)
                            leads.extend(fresh)
                            write(queue,leads)
                    except Exception as exc:
                        failed_refill=True
                        exhausted="Refill interrupted: "+str(exc)[:300]
                else:
                    result=job.result()
                    states[running.pop(job)]=result
                    # A newly measured study can support a new proposal even after exhaustion.
                    if result.get("suggestions"):
                        exhausted=None


def run(root,*,live=False,allow_agy=False,once=False,retry=False):
    root=Path(root).resolve()
    check(live and (agents.GEMINI_PAUSED or allow_agy), "Use --live --allow-agy for a mixed-provider branch pool")
    check(not (root/"research/strategy/control.json").exists() or
          not read(root/"research/strategy/control.json")["enabled"],
          "Strategic review controls recruitment. Resume with pwo strategy --follow or explicitly release it.")
    cfg=read(root/CONFIG)
    check(type(cfg.get("target")) is int and 3<=cfg["target"]<=5 and nonempty(cfg.get("question"))
          and cfg.get("protocol","general") in ("general","one_bit")
          and isinstance(cfg.get("leads"),list) and (cfg["leads"] or not once),
          "Specify a scientific question, three to five active slots and a lead list")
    base=root/"research/branches"
    check(base.resolve()==base,"Use a local branch workspace")
    base.mkdir(exist_ok=True,parents=True)
    with research.exclusive(base):
        pool_config = dict(question=cfg["question"],protocol=cfg.get("protocol","general"))
        if registered(cfg):
            pool_config["catalogue"] = exploration._hash(registered(cfg))
        automatic._frozen(base/"project.json",pool_config)
        for model in team.TRIO:
            agents.auth(model)
        return _schedule(root,cfg,once,retry)


def status(root):
    base=Path(root)/"research/branches"
    record=read(base/"status.json")
    # During an upgrade the outgoing scheduler only sees its own draining jobs.
    if record["phase"]=="DRAINING" and (base/"live.json").is_file():
        combined=read(base/"live.json")
        if combined.get("handover") and time.time()-combined["updated"]<15:
            record=combined
    if record["phase"] in ("RUNNING","DRAINING") and time.time()-record["updated"]>60:
        record.update(phase="STALE", reason="No scheduler heartbeat for one minute. Check the process.",
                      last_active=record["active"], active=[])
    return record


def arguments(parser):
    parser.add_argument("project",type=Path)
    parser.add_argument("--status",action="store_true",help="Read the latest heartbeat without starting work")
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--allow-agy",action="store_true")
    parser.add_argument("--once",action="store_true",help="Drain the current queue without finding replacements")
    parser.add_argument("--retry",action="store_true",help="Reopen interrupted work from verified receipts")


def command(args):
    if args.status:
        print(json.dumps(status(args.project),indent=2,ensure_ascii=False))
        return 0
    result=run(args.project,live=args.live,allow_agy=args.allow_agy,once=args.once,retry=args.retry)
    print(result["phase"],result.get("reason") or "",flush=True)
    return int(result["phase"]=="INTERRUPTED")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    return command(parser.parse_args())


if __name__=="__main__":
    raise SystemExit(main())
