"""Test one scientific explanation against the strongest case for separate papers."""
from concurrent.futures import ThreadPoolExecutor
import re
import time

from . import agents, research, resolution, team
from .common import check, digest, nonempty, read, slug, strings, write
from .exploration import _hash

CONFIG = "unification.json"
BASE = "research/synthesis/bridges"
ROLES = {
    "principle": ("astra", """Find the deepest shared question. Define one measurable invariant or mechanism.
Derive a new falsifiable prediction crossing both contributions. Explain why juxtaposition alone fails."""),
    "theory": ("astra-math", """Construct a common formal model, explicitly embed each setting.
Attempt a new bridge theorem. Give definitions, quantifiers, full derivation, equality cases
and scope. A restatement of the two results in common notation is insufficient."""),
    "boundary": ("astra-math", """Resolve apparent contradictions. Give matched examples or counterexamples
changing one assumption at a time. Identify what cannot be isolated, what changes continuously
and any genuine phase transition. Derive the calculations."""),
    "empirical": ("astra", """Design a distinguishing diagnostic for the shared mechanism using the available
observations. Specify a falsifier, matched control, budget, guardrails, splits and competing explanation.
Separate retrospective comparisons from predictions testable without outcome leakage."""),
    "separation": ("opus", """Build the strongest scientific case for two independent papers. Identify
incompatible estimands, what each paper would lose and exactly what bridge would change your mind.
Length, venue limits, different assumptions or a mere contradiction are insufficient grounds."""),
    "narrative": ("opus", """Assess the combined argument as a skeptical reader. Identify the one question,
the inferential links, where the story breaks and whether an expert learns something unavailable
from either contribution alone. Propose a dependency order for main and supplementary evidence.""")
}
MISSION = """Scientific unification before writing one ambitious ML paper. Aim for oral-level insight.
Seek a new explanation, not a collection of results. Treat every claim as provisional, distinguish
incompatible settings, preserve negative evidence and ignore publication logistics. No invented data.
"""
FORM = """Return JSON with analysis (substantive string), prediction (testable string), limitation
(string), sources (list of supplied F identifiers spanning both groups)."""
DIAGNOSTIC = """ Also give test, rival, falsifier and why as nonempty strings for a prospective
mechanism diagnostic on a registered table. Explicitly state the observables required."""


def settings(root):
    file = root/CONFIG
    if not file.exists():
        return {}
    check(file.resolve()==file, "Linked unification instructions")
    spec = read(file)
    check(isinstance(spec,dict) and set(spec)<={"question","groups","diagnostic","followups"}
          and nonempty(spec.get("question")) and isinstance(spec.get("groups"),dict)
          and len(spec["groups"])>=2 and type(spec.get("diagnostic",False)) is bool,
          "Supply a unification question and at least two named groups of source names")
    followups = spec.get("followups",{})
    check(isinstance(followups,dict) and all(nonempty(k) and isinstance(row,dict)
          and nonempty(row.get("source")) and nonempty(row.get("finding"))
          and nonempty(row.get("scope")) for k,row in followups.items()),
          "Supply source, finding and scope for each unification follow-up")
    names = set()
    for group, rows in spec["groups"].items():
        check(nonempty(group) and strings(rows) and rows and not names.intersection(rows)
              and len(set(rows))==len(rows), "Expected disjoint unification anchors")
        names.update(rows)
    return spec


def needed(spec, decision):
    return bool(spec) or any(where=="COMPANION" for where,_ in decision["placements"].values())


def brief(data, spec, decision=None):
    from .synthesis import card
    index = {v["source"]:k for k,v in data["items"].items()}
    if spec:
        check(all(s in index for group in spec["groups"].values() for s in group),
              "Unification anchor missing from inventory")
        groups = {name:[index[s] for s in sources] for name,sources in spec["groups"].items()}
        question = spec["question"]
    else:
        groups = {dest:[k for k,(where,_) in decision["placements"].items() if where==dest]
                  for dest in ("MAIN","COMPANION")}
        question = decision["thesis"]+" Alternative: "+decision["alternative"]
    check(all(groups.values()), "No lead contribution for unification")
    anchors = {k for group in groups.values() for k in group}
    docs = {}
    for key,item in data["items"].items():
        row = card(item)
        if item["source"].startswith("theory/"):
            # Early scouts use the mathematical statements. The decision gets fresh audit evidence.
            proposal = row["evidence"]["proposal"]
            row["evidence"] = dict(test=row["evidence"]["test"],
                proposal={k:v for k,v in proposal.items() if key in anchors or k!="argument"})
        docs[key] = row
    docs["manuscript"] = data["manuscript"]
    return dict(charter=data["charter"],question=question,groups=groups,evidence=docs)


def _support(keys, packet):
    check(strings(keys) and all(re.fullmatch(r"F\d+",k) for k in keys)
          and set(keys)<=packet["evidence"].keys()
          and all(set(group).intersection(keys) for group in packet["groups"].values()),
          "Invalid reconciliation sources across unification groups")


def _fields(row, *names):
    check(isinstance(row,dict) and all(nonempty(row.get(k)) for k in names),
          "Invalid reconciliation answer for scientific unification")


def prepare(root, data, spec, decision=None):
    packet = brief(data,spec,decision)
    key = _hash([packet,ROLES,MISSION,FORM,DIAGNOSTIC,agents.MODELS])[:16]
    folder = root/BASE/key
    check(folder.resolve()==folder, "Linked scientific unification folder")
    folder.mkdir(parents=True,exist_ok=True)
    def scout(name):
        model, task = ROLES[name]
        def validate(row):
            _fields(row,"analysis","prediction","limitation")
            _support(row.get("sources"),packet)
            if name=="empirical":
                _fields(row,"test","rival","falsifier","why")
        print("[unification]",name,model,flush=True)
        role = MISSION+task+"\n"+FORM+(DIAGNOSTIC if name=="empirical" else "")
        payload = dict(packet,proposals=proposals) if name in ("empirical","narrative") else packet
        return resolution._call(folder/(name+".json"),model,role,payload,validate)
    # A concurrent preparation can start while the older synthesis is still repairing proofs.
    deadline = time.monotonic()+7200
    while (folder/".running").exists() and time.monotonic()<deadline:
        time.sleep(5)
    with research.exclusive(folder):
        roles = [name for name in ROLES if name not in ("empirical","narrative")]
        write(folder/"progress.json",dict(phase="INVESTIGATING",roles=roles))
        with ThreadPoolExecutor(max_workers=4) as pool:
            proposals = dict(zip(roles,pool.map(scout,roles)))
        proposals["empirical"] = scout("empirical")
        proposals["narrative"] = scout("narrative")
        write(folder/"research.json",proposals)
        write(folder/"progress.json",dict(phase="PROPOSALS_READY",groups=packet["groups"]))
    return folder,packet,proposals


def diagnostic(root, data, spec, proposal):
    from . import python_research, translation, verification
    if not spec.get("diagnostic"):
        return dict(phase="DESIGN_ONLY")
    if not (root/python_research.CONFIG).is_file():
        return dict(phase="INFEASIBLE",reason="No registered experiment table")
    bet = dict(direction="unification",domain="bridge",table=digest(root/"study-data.json"),
               **{k:proposal[k] for k in ("test","rival","falsifier","why")})
    deadline = time.monotonic()+14400
    while True:
        state = translation.run(root,data,bet,bridge=True)
        if state["phase"]!="ACTIVE":
            break
        check(not verification._paused(root) and time.monotonic()<deadline,
              "Bridge diagnostic still active or paused. Resume synthesis after completion")
        time.sleep(10)
    check(state["phase"] in ("COMPLETE","INFEASIBLE"), "Unfinished unification experiment")
    if state["phase"]=="INFEASIBLE":
        return state
    return verify_diagnostic(root,state)


def verify_diagnostic(root, state):
    from . import strategy, translation, python_research
    base = root/"research/bridge-tests"
    folder = base/slug(state["study"])
    check(folder.resolve()==folder and read(folder/"state.json")==state,
          "Changed bridge diagnostic status")
    item = read(folder/"completed.json")
    # Registration seals the original bytes. The frozen copy may have been
    # pretty-printed. Compare typed JSON values without reordering any rows.
    original, _ = python_research._inputs(root)
    copy = folder/"primary/study-data.json"
    check(copy.resolve()==copy and digest(copy)==item["table_hash"] and
          (item["table_hash"]==original["data_sha256"] or
           _hash(read(copy))==_hash(read(root/"study-data.json"))),
          "Bridge diagnostic data changed")
    return dict(state,summary=strategy._branch(base,folder.name),
                checks=translation.verify(folder/"primary",item),study_record=item["study"])


DERIVE = """Investigate the strongest remaining link. Do the research now. Prove a concrete
bridge theorem or an explanatory counterexample, or derive a testable mechanism with matched
comparisons using supplied data. Do not assume a shared model. Hold all but one assumption
fixed where possible and separate observation, objective, admissible policies and loss.
Failed controls and differences between theory and practice must remain explicit. Address
earlier objections without silently weakening the question. Return JSON with status
(BRIDGE, OBSTRUCTION or OPEN), claim, argument (complete derivation), scope, prediction
(all nonempty strings), sources (list of F IDs spanning the groups)."""
CHECK = """Independently recompute the proposed derivation and boundaries. Try to break it with
an explicit counterexample. Reject relabeling existing results as a bridge or inferring
causation from simultaneous changes. Verify every empirical claim against the supplied
records. Distinguish analytic support from formalized results. Return JSON with status
(PASS or REPAIR), analysis (specific checks), correction (actionable next question or
explanation of remaining scope), progress (boolean for material scientific progress)."""
VOTE = """Give an independent milestone assessment of the unified paper and strongest separate
alternatives. Is there a new shared scientific principle and insight? Compare oral-level
potential, coherence and empirical credibility. Preserve negative results. Include the
strongest proof, contrary example, discriminating test, and limits in your reasoning.
UNIFY requires a checked bridge, substantive retained results from each group and one
argument. SPLIT needs positive scientific grounds: independent questions, incompatible
estimands that resist a common explanation, or material loss of scientific meaning. Space,
length, logistics or different assumptions alone never justify splitting. INVESTIGATE
requires a concrete test that changes the decision. STOP means only a rhetorical link or
no actionable test remains. Return JSON with decision (UNIFY, SPLIT, INVESTIGATE, STOP),
reason, thesis, new_insight, risk, next_test (all nonempty strings), basis (SHARED,
INDEPENDENT, INCOMPATIBLE, WEAKENS, OPEN), progress (boolean), sections (nonempty array
of strings in dependency order), sources (list of F IDs spanning contributions) and changes
(object mapping only changed finding IDs to ["MAIN" or "SUPPLEMENT", "scientific reason"]).
Use the baseline allocation plus changes. Retain existing adverse results and do not
introduce unsupported claims. Avoid overclaiming formalization, novelty or empirical benefits."""


def _proof(row, packet):
    _fields(row,"claim","argument","scope","prediction")
    _support(row.get("sources"),packet)
    check(row.get("status") in ("BRIDGE","OBSTRUCTION","OPEN"), "Invalid reconciliation proof")


def _audit(row):
    _fields(row,"analysis","correction")
    check(row.get("status") in ("PASS","REPAIR") and type(row.get("progress")) is bool,
          "Invalid reconciliation proof audit")


def _ballot(row, packet, baseline):
    _fields(row,"reason","thesis","new_insight","risk","next_test")
    _support(row.get("sources"),packet)
    labels = dict(UNIFY=("SHARED",),SPLIT=("INDEPENDENT","INCOMPATIBLE","WEAKENS"),
                  INVESTIGATE=("OPEN",),STOP=("OPEN",))
    check(row.get("decision") in labels and row.get("basis") in labels[row["decision"]]
          and type(row.get("progress")) is bool and strings(row.get("sections"))
          and row["sections"] and isinstance(row.get("changes"),dict)
          and row["changes"].keys()<=baseline.keys(),"Invalid reconciliation unification ballot")
    for pair in row["changes"].values():
        check(strings(pair) and len(pair)==2 and pair[0] in ("MAIN","SUPPLEMENT"),
              "Invalid reconciliation unification placement")
    if row["decision"]=="UNIFY":
        retained = dict(baseline,**row["changes"])
        _support([k for k in row["sources"] if retained[k][0] in ("MAIN","SUPPLEMENT")],packet)


def _wave(path, packet, baseline):
    print("[unification] developing and auditing bridge",path.name,flush=True)
    proof = resolution._call(path/"proof.json","astra-math",MISSION+DERIVE,packet,
                             lambda row:_proof(row,packet))
    audit = resolution._call(path/"audit.json","opus",MISSION+CHECK,dict(packet,proof=proof),_audit)
    def vote(model):
        print("[unification] independent assessment",model,flush=True)
        return resolution._call(path/(model+".json"),model,MISSION+VOTE,
            dict(packet,proof=proof,audit=audit),lambda row:_ballot(row,packet,baseline))
    votes, skipped = team.independent(team.MILESTONE_PANEL,vote)
    return dict(proof=proof,audit=audit,votes=votes,skipped=skipped)


def verdict(wave):
    votes = wave["votes"]
    majority = len(votes)//2+1
    for choice in ("UNIFY","SPLIT"):
        supporters = [key for key,row in votes.items() if row["decision"]==choice]
        if len(supporters)<majority:
            continue
        if choice=="UNIFY" and (wave["proof"]["status"]!="BRIDGE" or wave["audit"]["status"]!="PASS"):
            return "INVESTIGATE",None
        if choice=="SPLIT" and (wave["audit"]["status"]=="REPAIR" or
                                wave["proof"]["status"]=="OPEN"):
            return "INVESTIGATE",None
        return choice,supporters[0]
    if sum(row["decision"]=="STOP" for row in votes.values())>=majority:
        return "UNRESOLVED",None
    return "INVESTIGATE",None


def _report(result):
    lines = ["# Scientific unification", "", result["decision"], "",result["question"],"",
             "Diagnostic status · "+result["experiment"]["phase"],""]
    for n,wave in enumerate(result["waves"],1):
        for model,reason in wave.get("skipped",{}).items():
            lines.append(f"{model} skipped ({reason})")
        lines.extend([f"## Investigation {n}","",wave["proof"]["claim"],"",
                      wave["proof"]["argument"],"",wave["proof"]["scope"],"",
                      "### Independent check", "",wave["audit"]["status"],"",wave["audit"]["analysis"],""])
        for model,vote in wave["votes"].items():
            lines.extend([f"### {model} · {vote['decision']}","",vote["reason"],"",
                          vote["new_insight"],"",vote["risk"],"",vote["next_test"],""])
    if "stop" in result:
        lines.append(result["stop"])
    return "\n".join(lines)+"\n"


def warm(root, data, spec, decision=None):
    folder,packet,proposals = prepare(root,data,spec,decision)
    experiment = diagnostic(root,data,spec,proposals["empirical"])
    return folder,packet,proposals,experiment


def review(root, data, original, spec):
    from . import synthesis, verification
    baseline = original["decision"]
    folder,packet,proposals,experiment = warm(root,data,spec,baseline)
    packet["evidence"]["specialists"] = proposals
    packet["evidence"]["diagnostic"] = experiment
    if spec.get("followups"):
        packet["evidence"]["followups"] = spec["followups"]
        packet["followup_rule"] = ("Check each follow-up against earlier proposals. Give precedence to "
            "verified counterexamples, corrections and measured negative results. Distinguish fitted "
            "finite-law optima from held-out performance. Never infer formal proof from a numerical check.")
    for k,item in data["items"].items():
        if item["source"].startswith("theory/"):
            # Review with updated verification and disputes even when reusing early proposals.
            packet["evidence"][k] = synthesis.card(item)
    for i,repairs in enumerate(original.get("repairs",[])):
        for label,repair in repairs.items():
            packet["evidence"][f"repair_{i}_{label}"] = repair
    packet["baseline"] = baseline
    packet["review_rule"] = ("Use latest audited repairs before preliminary proposals. Retain all outstanding "
                             "objections. Never equate an exploratory diagnostic with confirmation.")
    here = folder/_hash([packet,team.MILESTONE_PANEL,DERIVE,CHECK,VOTE])[:16]
    check(here.resolve()==here, "Linked bridge review")
    result = dict(question=packet["question"],groups=packet["groups"],experiment=experiment,
                  proposals=proposals,waves=[],path=here.relative_to(root).as_posix())
    if spec.get("followups"):
        result["followups"]=spec["followups"]
    stalled = 0
    seen = set()
    while True:
        check(not verification._paused(root),"Paused before unification review")
        n = len(result["waves"])+1
        write(folder/"progress.json",dict(phase="UNIFYING",round=n,path=str(here)))
        wave = _wave(here/str(n),packet,baseline["placements"])
        result["waves"].append(wave)
        choice,lead = verdict(wave)
        result["decision"] = choice
        if choice!="INVESTIGATE":
            if choice=="UNRESOLVED":
                result["stop"]="No actionable shared insight or scientifically justified split"
            break
        targets = [wave["audit"]["correction"]]+[row["next_test"] for row in wave["votes"].values()]
        gain = (wave["audit"]["progress"] and
                sum(v["progress"] for v in wave["votes"].values())>len(wave["votes"])//2)
        repeated = wave["proof"]["claim"] in seen and set(targets)<=seen
        stalled = 0 if gain and not repeated else stalled+1
        if stalled>=2:
            result.update(decision="UNRESOLVED",stop="Two successive investigations without substantive progress")
            break
        seen.update([*targets,wave["proof"]["claim"]])
        packet["evidence"]["attempt_"+str(n)] = wave
        packet["next_questions"] = targets
    updated = dict(original,unification=result)
    if result["decision"]=="UNRESOLVED":
        if original["status"]=="READY_FOR_DRAFT":
            updated.update(status="UNIFICATION_UNRESOLVED",stop=result["stop"])
    elif result["decision"]=="UNIFY" and original["status"]=="READY_FOR_DRAFT":
        winner = wave["votes"][lead]
        placements = dict(baseline["placements"],**winner["changes"])
        check(any(p[0]=="MAIN" for p in placements.values()),"Missing unified main result")
        updated["decision"] = dict(baseline,thesis=winner["thesis"],connections=winner["new_insight"],
                                  recommendation=winner["reason"],sections=winner["sections"],
                                  placements=placements)
        result["plan_from"] = lead
    write(here/"review.json",result)
    write(here/"report.md",_report(result))
    write(folder/"progress.json",dict(phase=result["decision"],report=str(here/"report.md")))
    return updated
