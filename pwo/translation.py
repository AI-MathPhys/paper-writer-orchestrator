"""A prospective mechanism test in its own ledger, independent of the primary experiment."""
from concurrent.futures import ThreadPoolExecutor
import math
import re

from . import agents, automatic, branch_pool as branches, exploration, python_research as py
from . import research, team, verification
from .common import Stop, check, digest, nonempty, read, write


def _design(row, packet):
    if row.get("decision") == "INFEASIBLE":
        check(nonempty(row.get("reason")), "Explain the missing observable")
        return
    check(row.get("decision") == "TEST", "Expected TEST or INFEASIBLE")
    py._validate_design(row, packet)
    check(all(nonempty(row.get(k)) for k in ("mechanism","assumptions","diagnostic","negative_control")),
          "Require observable mechanism, assumptions, diagnostic and negative control")
    check({"gain","control_gain","budget_gap","guard_excess"} <= row["metrics"].keys(),
          "Missing paired control or safeguard")
    for key in ("minimum_gain", "budget_tolerance"):
        check(type(row.get(key)) in (int,float) and math.isfinite(row[key]) and row[key] >= 0,
              "Invalid prespecified threshold")
    check(row["minimum_gain"] > 0, "Require a meaningful improvement")


def _flags(state, groups):
    flags = state.get("predictions") if isinstance(state,dict) else None
    check(isinstance(flags,dict) and flags.keys() == {str(g) for g in groups}
          and all(type(v) is int and v in (0,1) for v in flags.values()),
          "fit must freeze one 0/1 prediction per development group in predictions")
    return flags


def _score(flags, rows, plan):
    check(len(rows)==len(flags) and {str(x["group"]) for x in rows}==flags.keys(),
          "Prediction and outcome groups differ")
    def eligible(x):
        return abs(x["budget_gap"]) <= plan["budget_tolerance"] and x["guard_excess"] <= 0
    def describe(group):
        batch = [x for x in rows if flags[str(x["group"])] == group]
        return dict(count=len(batch), mean_gain=(math.fsum(x["gain"] for x in batch)/len(batch) if batch else None),
                    safeguards_failed=sum(not eligible(x) for x in batch),
                    meaningful_gains=sum(eligible(x) and x["gain"] >= plan["minimum_gain"] for x in batch))
    return dict(predicted_gain=describe(1), predicted_null=describe(0),
                scope="Descriptive only. Include failed safeguards. Empty strata cannot test enrichment.")


def _public(root, base, question, bet, stage):
    cfg = read(root/branches.CONFIG)
    lead = dict(id=base.name, domain="external_validation", proposal=bet["test"],
                scope=bet["why"]+" Test the mechanism on a new archive with real disjoint groups or time blocks. "
                      "Freeze a development-only predicted gain or null. Compare against "+bet["rival"])
    stage("SEARCHING")
    used = base/"used.json"
    if not used.exists():
        existing = {p.parent.name for p in (root/"research/branches").glob("*/*/source.json")}
        write(used, sorted(existing))
    exclude = read(used)
    query = question+" Independent transfer test. Exclude previously acquired sources "+", ".join(exclude)
    choice, options = branches.shortlist(base, query, lead)
    registry = root/"application-branches.json"
    registered = read(registry).get("branches",{}) if registry.exists() else {}
    known = {doi.lower() for item in registered.values()
             for doi in re.findall(r"10\.24432/[a-zA-Z0-9]+",item["source"])}
    for source in options:
        key = source["id"]
        if key in exclude or any(doi in source["citation"].lower() for doi in known):
            continue
        target = branches._local(base, key)
        skip = target/"unsupported.json"
        if skip.exists():
            continue
        try:
            # Never call the normal pilot screen here. It reads the evaluation split.
            branches.prepare(base,cfg,lead,choice,source,stage)
        except Stop as exc:
            if (target/"freeze.json").exists() or not str(exc).startswith(
                    ("Infeasible archive:", "No supported delimited tables", "No valid adapter",
                     "Invalid public table archive", "Missing, linked or oversized archive")):
                raise
            write(skip,dict(reason=str(exc)))
            continue
        return target, source["citation"], "Public transfer, new archive in this campaign. Check source overlap."
    raise Stop("No eligible new public table. Evaluation remains sealed.")


def _evidence(studies):
    """Normal studies and signed confirmation decisions have different schemas."""
    for key, item in studies.items():
        if key.startswith("confirmation_"):
            issues = item["summary"]["issues"]
            yield dict(study=key, outcome=item["outcome"], finding=item["review"][:650],
                       limitation=(" ".join(issues) or item["thesis"])[:350],
                       follow_up=item["tasks"][:3])
        else:
            yield dict(study=item["name"], finding=item["finding"][:650],
                       limitation=item["limitation"][:350])


def _study(root, base, result, bet, public, stage):
    from .strategy import _ask
    question = result["charter"]["question"]
    if public:
        target, citation, scope = _public(root,base,question,bet,stage)
    else:
        target = branches._local(base,"primary")
        spec, _ = py._inputs(root)
        automatic._frozen(target/"study-data.json", read(root/"study-data.json"))
        automatic._frozen(target/py.CONFIG, dict(spec,data_sha256=digest(target/"study-data.json")))
        citation, scope = "Registered primary table", "Reused archive. Exploratory diagnostic development only."
    spec, splits = py._inputs(target)
    experiment = target/"experiment"
    stage("DESIGNING",scope,target.name)
    context = base/"context.json"
    if not context.exists():
        from . import review_context
        science = review_context.build(root, result["charter"]["cycle"])
        evidence = list(_evidence(science["studies"]))
        theory = {k:x["proposal"]["impact"][:480] for k,x in science["provisional_mathematics"].items()}
        write(context,dict(charter=result["charter"], hypothesis=bet, related_theory=theory,
                           schema=spec["schema"], objectives=spec["brief"], runtime=py.CONTRACT,
                           source=citation, scope=scope, objections={"mechanism":bet["falsifier"]},
                           preceding_studies=evidence))
    packet = read(context)
    plan = _ask(experiment,"design","theory-to-experiment","astra",packet,lambda row:_design(row,packet))
    if plan["decision"] == "INFEASIBLE":
        return stage("INFEASIBLE",plan["reason"],target.name)
    stage("IMPLEMENTING",plan["question"],target.name)
    groups = {row[0] for row in splits[0]}
    prepared = py._prepare(experiment,plan,packet,splits,False,validate_fit=lambda state:_flags(state,groups))
    fit = prepared[-1]
    flags = _flags(fit["state"],groups)
    frozen = dict(predictions=flags, fit=exploration._hash(fit), plan=exploration._hash(plan),
                  table=spec["data_sha256"], scope=scope)
    automatic._frozen(experiment/"predictions.json",frozen)
    stage("SCORING",plan["falsifier"],target.name)
    measured = py._evaluate(experiment,plan,splits,*prepared)
    contrast = _score(flags, read(experiment/"rows.json"), plan)
    automatic._frozen(experiment/"contrast.json",contrast)
    study = dict(application=dict(domain=bet["domain"], decision=plan["question"], source=citation),
                 schema=packet["schema"],protocol=plan["protocol"],prediction=plan["prediction"],
                 falsifier=plan["falsifier"],labels=plan["metrics"],result=measured,contrast=contrast,scope=scope)
    stage("REVIEWING",scope,target.name)
    def judge(model):
        message = dict(lens="empirical",question=question,experiments=[study],plan=plan,
                       anchors="Assess the predicted gain and null separately. Check guard and budget failures. "
                               "Use exact measured metric keys. No unconditional claims from reused observations.")
        return _ask(target/"panel",model,"research-panel",model,message,
                    lambda row:research._review(row,measured["metrics"],True))
    with ThreadPoolExecutor(max_workers=len(team.TRIO)) as pool:
        panel = dict(zip(team.TRIO,pool.map(judge,team.TRIO)))
    item = dict(study=study,panel=panel,source=citation,table_hash=spec["data_sha256"],
                result_hash=digest(experiment/"result.json"), prediction_hash=digest(experiment/"predictions.json"),
                contrast_hash=digest(experiment/"contrast.json"))
    automatic._frozen(base/"completed.json",item)
    return stage("COMPLETE",scope,target.name)


def verify(table,item):
    exp = table/"experiment"
    study = item["study"]
    freeze = read(exp/"freeze.json")
    result = read(exp/"result.json")
    predictions = read(exp/"predictions.json")
    rows = read(exp/"rows.json")
    check(digest(exp/"predictions.json")==item["prediction_hash"] and
          digest(exp/"contrast.json")==item["contrast_hash"] and
          digest(exp/"freeze.json")==result["freeze_sha256"] and
          digest(exp/"rows.json")==result["raw_sha256"] and
          digest(exp/"experiment.py")==freeze["source_hash"] and
          predictions["fit"]==freeze["fit_hash"] and predictions["table"]==item["table_hash"] and
          predictions["plan"]==exploration._hash(freeze["design"]) and
          study["contrast"]==read(exp/"contrast.json")==_score(predictions["predictions"],rows,freeze["design"]),
          "Changed diagnostic or validation evidence")
    return dict(scope=predictions["scope"],contrast=study["contrast"],diagnostic=freeze["design"]["diagnostic"])


def run(root, result, bet, public=False, *, bridge=False):
    name = "validate_"+exploration._hash([bet["test"], result["charter"], public])[:16]
    # A bridge diagnostic belongs to the synthesis that commissioned it. Avoid
    # recursively inserting it into the strategy inventory being consolidated.
    if bridge:
        check(not public, "Bridge diagnostics use registered data only")
        name = "b"+exploration._hash([bet, result["charter"]])[:16]
    base = branches._local(root/("research/bridge-tests" if bridge else "research/branches"),name)
    base.mkdir(parents=True,exist_ok=True)
    if (base/".running").exists():
        return dict(phase="ACTIVE",theory=bet["direction"])
    state = base/"state.json"
    def stage(phase,reason="",source=None,**details):
        row = dict(phase=phase, reason=reason, source=source, theory=bet["direction"], **details)
        if bridge:
            row["study"] = name
        write(state,row)
        print(f"[validation] {name} {phase} · {reason[:140]}",flush=True)
        if verification._paused(root) and phase not in ("COMPLETE","INTERRUPTED","PAUSED"):
            raise Stop("Paused before next validation step")
        return row
    with research.exclusive(base):
        if state.exists() and read(state)["phase"] in ("COMPLETE","INFEASIBLE"):
            return read(state)
        try:
            if verification._paused(root):
                return stage("PAUSED")
            return _study(root,base,result,bet,public,stage)
        except Exception as exc:
            stage("INTERRUPTED",str(exc)[:320],read(state).get("source") if state.exists() else None)
            raise
