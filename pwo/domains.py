"""Independent application searches during continuous ML research.

Branch tables and programs never replace the reviewed primary table. Only brief
source descriptions and measurements enter the model packets.
"""
from concurrent.futures import ThreadPoolExecutor
import json

from . import agents, applications, automatic, datasets, exploration, research, team
from .common import check, digest, manifest, nonempty, read, slug, write

CONFIG = "application-branches.json"


def _materialize(base, name, source):
    """Fetch an operator-pinned ready-to-use numeric table, never a model URL."""
    from . import python_research as py
    spec = source["table"]
    dataset = source["dataset"]
    check(nonempty(dataset.get("sha256")) and dataset["sha256"] == spec["data_sha256"],
          "Pin the digest of every public application table")
    cfg = {"datasets":{name:dataset}}
    datasets.catalog(cfg)
    target = base / "study-data.json"
    check(target.resolve() == target, "Invalid table destination")
    if not target.exists():
        from pathlib import Path
        import shutil
        raw = Path(datasets.collect(cfg,name)["path"])
        check(raw.stat().st_size <= 32_000_000 and digest(raw)==spec["data_sha256"],
              "Invalid public numeric table")
        base.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as out, raw.open("rb") as src:
            shutil.copyfileobj(src,out)
    automatic._frozen(base/py.CONFIG,spec)


def _inputs(root):
    from . import python_research as py
    file = root / CONFIG
    if not file.exists():
        return {}, {}
    check(file.resolve() == file, "Invalid application registry")
    cfg = read(file)
    check(isinstance(cfg.get("branches"), dict) and cfg["branches"], "Specify application branches")
    domains = {applications._key(slug(cfg["primary_domain"]))}
    hashes = {digest(root/"study-data.json")} if (root/"study-data.json").is_file() else set()
    if (root/py.CONFIG).is_file():
        hashes.add(exploration._hash(py._inputs(root)[1]))
    public = cfg.get("public_tables",{})
    check(isinstance(public,dict) and public.keys() <= cfg["branches"].keys(),
          "Public tables must have a registered application")
    tables = {}
    for name, item in sorted(cfg["branches"].items()):
        check(name != "primary", "Reserved primary table name")
        base = root / "applications" / slug(name)
        check(base.resolve() == base and (base / py.CONFIG).resolve() == base / py.CONFIG,
              "Use local application tables")
        check(set(item) == {"domain","decision","source"} and all(nonempty(x) for x in item.values()),
              "Describe the application, decision and public source")
        key = applications._key(slug(item["domain"]))
        if name in public:
            _materialize(base,name,public[name])
        spec, splits = py._inputs(base)
        fingerprint = exploration._hash(splits)
        check(key not in domains and spec["data_sha256"] not in hashes and fingerprint not in hashes,
              "Repeated application domain or table")
        domains.add(key)
        hashes.update([spec["data_sha256"], fingerprint])
        tables[name] = spec
    return cfg, tables


def _scout(folder, ctx, previous, cfg, tables, project, retry, history):
    last = previous["rounds"][-1]
    catalog = datasets.catalog(project)
    check(not (catalog.keys() & tables.keys()), "Separate download and application IDs")
    for key, spec in tables.items():
        item = cfg["branches"][key]
        catalog[key] = dict(description=item["decision"]+" "+spec["schema"], citation=item["source"],
                            terms="Prepared locally. Offline replay only.")
    task = dict(question=ctx["question"], context=ctx.get("schema",ctx.get("data_schema")),
                results=last["result"]["metrics"], finding=last["review"]["finding"],
                previous=None, studies={}, catalog=catalog, proposed_settings=history,
                sources=project.get("application_sources", []),
                instructions="Look outside the current application domain. A new dataset, model or budget "
                "in the same decision does not count. Seek different decisions and observations. "
                "Use PUBLIC with the exact catalog id for a matched prepared table. Prefer executable "
                "contrasts. Also identify a genuinely new application if earlier ideas were exhausted.",
                primary_domain=cfg.get("primary_domain"), prepared=list(tables))
    ideas = automatic._ask(folder,"ideas-"+agents.IDEATOR if agents.GEMINI_SELECTIVE else "ideas",
                           "applications",agents.IDEATOR,task,
                           lambda r: applications.validate_ideas(r,task),retry)
    review = automatic._ask(folder,"review","application-review","opus",
                            dict(task,proposals=ideas),lambda r: applications.validate_review(r,{}),retry)
    selected = {r["role"]: ideas[k] for k,r in review["choices"].items() if r["role"]!="PARK"}
    requests = {role:idea for role,idea in selected.items() if idea["data"]["id"] not in tables}
    downloads = datasets.requested(project,requests,True)
    access = {k:v["status"] for k,v in downloads.items()}
    result = dict(ideas=ideas,review=review,selected=selected,access=access,
                  needs_preparation=requests)
    write(folder/"proposals.json",result)
    return result


def _table(root, name, expected):
    from . import python_research as py
    cfg, splits = py._inputs(root/"applications"/name)
    check(cfg == expected, "Application input changed during research")
    return splits


def _common_program(root, folder, shared, tables, retry):
    from . import python_research as py
    plan, schema = shared["plan"], shared["schema"]
    py._validate_design(plan, dict(objections={"real_application":True},preceding_studies=[]))
    check(nonempty(schema), "Describe the shared table format and decision")
    first = min(tables)
    splits = _table(root,first,tables[first])
    automatic._frozen(folder/"design.json",shared)
    attempt, code, audit, _ = py._prepare(folder,plan,dict(schema=schema),splits,retry)
    return plan,attempt,code,audit


def _transfer(folder, shared, splits):
    """Same program, independent fits. Freeze every branch before looking at any test scores."""
    from . import python_guest, python_research as py
    plan,attempt,code,audit = shared
    source = code["source"]
    key = [source,plan,exploration._hash(splits[0]),python_guest.engine(),audit]
    def fit():
        import secrets
        seed = secrets.randbits(32)
        state = python_guest.execute(source,"fit",splits[0],seed=seed,seconds=300)
        check(state == python_guest.execute(source,"fit",splits[0],seed=seed,seconds=300),
              "Application fit failed exact replay")
        return dict(ok=True,seed=seed,state=state)
    result = research._cached(folder/"fit.json",key,fit,
                              lambda r: check(r["ok"] is True, "Invalid application fit"))
    return lambda: py._evaluate(folder,plan,splits,attempt,code,audit,result)


def _evidence(root, folder, ctx, cfg, tables, survey, retry):
    from . import python_research as py
    requested = {idea["data"]["id"]:idea for idea in survey["selected"].values()}
    # A prespecified common comparison covers the full registered set, including
    # negative controls. Never select its evaluation subset after inspecting outcomes.
    shared = cfg.get("shared_design")
    names = sorted(tables if shared else tables.keys() & requested.keys())
    if not names:
        return {}
    print("[applications] parallel studies · " + ", ".join(names), flush=True)
    program = _common_program(root,folder/"common",shared,tables,retry) if shared else None
    def prepare(name):
        spec = tables[name]
        splits = _table(root,name,spec)
        branch = folder/"runs"/name
        automatic._frozen(branch/"input.json",dict(table=spec,application=cfg["branches"][name]))
        if program:
            return program[0], _transfer(branch,program,splits)
        idea = requested[name]
        packet = dict(ctx,schema=spec["schema"],objectives=spec["brief"],runtime=py.CONTRACT,
                      application=idea,tasks=[idea["replay"],idea["baseline"],idea["failure"]],
                      preceding_studies=[],objections={"real_application":idea["decision"]})
        plan = py._plan(branch,packet,retry)
        accepted = py._prepare(branch,plan,packet,splits,retry)
        return plan, lambda: py._evaluate(branch,plan,splits,*accepted)
    with ThreadPoolExecutor(max_workers=3) as pool:
        ready = dict(zip(names,pool.map(prepare,names)))
        def score(name):
            plan, evaluate = ready[name]
            output = evaluate()
            _table(root,name,tables[name])
            return dict(application=cfg["branches"][name],schema=tables[name]["schema"],
                        protocol=plan["protocol"],prediction=plan["prediction"],
                        falsifier=plan["falsifier"],labels=plan["metrics"],result=output)
        return dict(zip(names,pool.map(score,names)))


def _assess(folder, question, evidence, retry):
    """Each family sees all branch results independently. Never infer readiness from branch count."""
    from . import review_context
    reading = review_context.for_panel(folder)
    metrics = {}
    studies = []
    for name, record in evidence.items():
        measured = {name+"_"+k:v for k,v in record["result"]["metrics"].items()}
        metrics.update(measured)
        studies.append(dict(study=name, application=record["application"], schema=record["schema"],
                            protocol=record["protocol"], prediction=record["prediction"],
                            falsifier=record["falsifier"], result=dict(metrics=measured),
                            labels={name+"_"+k:v for k,v in record["labels"].items()}))
    def judge(model):
        packet = dict(reading, question=question,lens="empirical",experiments=studies,
                      anchors="Cite exact prefixed keys. Separate evidence for changing the question "
                      "from gains due to routing. Assess transfer failures and propose a new decision "
                      "setting. These are offline exploratory observations, with proxy costs.")
        return automatic._ask(folder,model,"research-panel",model,packet,
                              lambda r: research._review(r,metrics,True),retry)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(zip(team.TRIO,pool.map(judge,team.TRIO)))


def _conduct(root, folder, ctx, cfg, tables, survey, retry):
    receipt = folder/"results.json"
    if receipt.exists():
        state = read(receipt)
        check(state["files"] == manifest(folder/"runs") and
              state["common"] == manifest(folder/"common") and
              state["hash"] == exploration._hash(state["evidence"]), "Changed application results")
        return state["evidence"]
    evidence = _evidence(root,folder,ctx,cfg,tables,survey,retry)
    if evidence:
        write(receipt,dict(evidence=evidence,hash=exploration._hash(evidence),
                           files=manifest(folder/"runs"),common=manifest(folder/"common")))
    return evidence


def _summary(survey, evidence, panel, campaign, step):
    lines = ["## Application search",survey["review"]["story"],survey["review"]["next"]]
    sources, suggestions = [], []
    for key,item in evidence.items():
        sources.append(item["application"]["source"])
        lines.append(key+" · "+item["application"]["decision"]+" "+
                     json.dumps(item["result"]["metrics"],ensure_ascii=False))
    for model,review in panel.items():
        lines.extend([model+" · "+review["finding"],review["limitation"]])
        suggestions.append(review["next_test"])
    for role,idea in survey["selected"].items():
        sources.append(idea["data"]["source"])
        suggestions.append(idea["setting"]+" · "+idea["replay"]+" Fail if "+idea["failure"])
    if survey["needs_preparation"]:
        lines.append("Unprepared leads are hypotheses. No deployment or measurement follows from a download.")
    lines.append("Only pursue another primary-table experiment if it distinguishes an unresolved mechanism. "
                 "Never present another split, model, budget or dataset for the same decision as a new application.")
    return dict(summary="\n".join(lines),sources=sources or ["Application review"],
                suggestions=suggestions,search=campaign,step=step,
                measured_domains=[s["application"]["domain"] for s in evidence.values()])


def expand(root, path, ctx, previous, additions, retry):
    """Consult the creative agent even without a local catalogue. Refresh every three primary studies."""
    cfg,tables = _inputs(root)
    project = read(root/"project.json")
    namespace = exploration._hash([path.name,cfg,tables])
    folder = root/"research/applications"/namespace
    folder.mkdir(parents=True,exist_ok=True)
    check(folder.resolve() == folder, "Invalid application output directory")
    n = len(previous["rounds"])
    index = folder/"latest.json"
    latest = read(index) if index.exists() else None
    if latest:
        check(latest["step"] <= n and latest == read(folder/f"survey-{latest['step']}"/"summary.json"),
              "Application review drift")
        if (folder/"results.json").exists():
            _conduct(root,folder,ctx,cfg,tables,None,retry)
    if not latest or n >= latest["step"]+3:
        print("[applications] seeking decisions outside the primary domain",flush=True)
        with research.exclusive(folder):
            history = [p["setting"] for file in sorted(folder.glob("survey-*/proposals.json"))
                       if file.parent.name != f"survey-{n}" for p in read(file)["ideas"].values()]
            current = folder/f"survey-{n}"
            survey = _scout(current,ctx,previous,cfg,tables,project,retry,history)
            evidence = _conduct(root,folder,ctx,cfg,tables,survey,retry)
            panel = _assess(folder/"panel",ctx["question"],evidence,retry) if evidence else {}
            latest = _summary(survey,evidence,panel,namespace,n)
            automatic._frozen(current/"summary.json",latest)
            write(index,latest)
            write(folder/"report.md",latest["summary"]+"\n\n"+"\n\n".join(latest["suggestions"])+"\n")
            write(folder.parent/"latest.json",latest)
    update = additions or dict(summary="",sources=[],suggestions=[])
    return dict(summary=(update["summary"]+"\n"+latest["summary"]).strip(),tables=tables,
                sources=update["sources"]+latest["sources"],
                suggestions=update["suggestions"]+latest["suggestions"])
