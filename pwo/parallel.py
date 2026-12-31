"""Launch a user-selected theory and falsification studies beside live strategy and verification."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json

from . import agents, branch_pool, disputes, exploration, python_research as py
from . import research, review_context, strategy, team, translation, verification
from .common import check, nonempty, read, slug, write


def _diagnostic(root, path):
    bet = read(path)
    check(isinstance(bet,dict) and set(bet)=={"direction","domain","test","rival","why","falsifier"}
          and all(nonempty(x) for x in bet.values()) and len(bet["test"])<=6000,
          "Supply a direction, domain, test, rival, why and falsifier")
    slug(bet["direction"])
    slug(bet["domain"])
    check((root/py.CONFIG).is_file(),"Register the study table first")
    current = strategy.snapshot(root)
    return dict(charter=current["charter"]), bet


def _selection(root, hearing, candidate):
    # A user can take a question from a stale hearing. It authorizes no allocation
    # or paper decision. Rebind the question to the latest scientific record.
    folder = root/strategy.BASE/slug(hearing)
    check(folder.resolve()==folder, "Linked hearing")
    old = read(folder/"decision.json")
    check(old["id"]==hearing and slug(candidate) in old["candidates"], "Unknown candidate")
    bet = old["candidates"][candidate]
    check(bet["application"]=="theory", "Select a mathematical question")
    source = read(folder/"input.json")
    check(source["charter"] == old["charter"] and source["campaign"] == old["campaign"],
          "Mismatched research charter")
    check(all(strategy._receipt(folder/(slug(model)+".json")) == vote for model,vote in old["votes"].items()),
          "Changed ballot")
    skipped = old.get("skipped",{})
    models = team.recorded_panel(set(old["votes"])|set(skipped))
    check(team.matches(models,old["votes"],skipped),"Incomplete strategic hearing")
    role, number = candidate.rsplit("_",1)
    fallback = folder/(slug(role)+"-astra.json")
    receipt = fallback if role in old.get("fallback_roles",[]) else folder/(slug(role)+".json")
    check(strategy._receipt(receipt)["bets"][int(number)-1] == bet,
          "Changed theory proposal")
    current = strategy.snapshot(root)
    check(current["charter"] == old["charter"] and current["campaign"] == old["campaign"],
          "Question belongs to another research campaign")
    return dict(charter=current["charter"], votes=old["votes"],
                basis=review_context.identity(current["current_science"])), bet


def _theory(root, result, bet):
    # Separate from strategy's allocation and locks. Keep one fixed input across retries.
    name = "probe_"+exploration._hash([result["charter"],bet["test"]])[:16]
    folder = branch_pool._local(root/verification.THEORY,name)
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/".running").exists():
        return "ACTIVE"
    with research.exclusive(folder):
        if (folder/"result.json").is_file():
            return review_context.theory_record(folder/"result.json")["status"]
        if verification._paused(root):
            return "PAUSED"
        for file in (root/verification.THEORY).glob("*/result.json"):
            if review_context.theory_record(file)["test"] == bet["test"]:
                return "ALREADY REVIEWED"
        pin = folder/"request.json"
        if not pin.exists():
            science = review_context.build(root,result["charter"]["cycle"])
            write(pin,dict(science=science, votes=result["votes"], bet=bet, charter=result["charter"]))
        task = read(pin)
        check(task["bet"] == bet and task["charter"] == result["charter"], "Changed question")
        print(f"[theory] {bet['direction']} · {name}",flush=True)
        strategy._investigate(folder,dict(charter=task["charter"],test=bet,role="author",
                              objections=[v["risk"] for v in task["votes"].values()],
                              current_science=task["science"]),dict(bet,direction=name))
        return "REVIEWED"


def run(root, selection=None, *, public=False, retry=False, diagnostic=None):
    check(not verification._paused(root), "Research paused")
    jobs = {}
    failed = []
    attached = (root/verification.BASE/".running").exists()
    # Existing controllers keep their proof jobs. The backfill handles their
    # already completed comparisons, which their queue will not visit again.
    with verification.running(root,attach=True,retry=retry), ThreadPoolExecutor(max_workers=10) as workers:
        if diagnostic:
            jobs[workers.submit(translation.run,root,*diagnostic)] = "diagnostic"
        if selection:
            result, bet = selection
            jobs[workers.submit(_theory, root, result, bet)] = "theory"
            if (root/py.CONFIG).is_file():
                jobs[workers.submit(translation.run,root,result,bet)] = "validation"
            if public:
                jobs[workers.submit(translation.run,root,result,bet,True)] = "public validation"
        if attached:
            for name,record,lane,issue in disputes.pending(root):
                jobs[workers.submit(disputes.resolve,root,name,record,lane,issue,retry=retry)] = name
        for job in as_completed(jobs):
            name = jobs[job]
            try:
                row = job.result()
                phase = row.get("phase",row.get("status")) if isinstance(row,dict) else row
                if phase in ("STALLED","INTERRUPTED","PAUSED","INFEASIBLE"):
                    failed.append(name)
                print(f"[parallel] {name} · {phase}",flush=True)
            except Exception as exc:
                failed.append(name)
                print(f"[parallel] {name} interrupted · {str(exc)[:350]}",flush=True)
    if attached and not (root/verification.BASE/".running").exists():
        with verification.running(root,attach=True):
            pass
    return failed


def status(root):
    base = root/"research"
    return dict(validation={p.parent.name:read(p) for p in (base/"branches").glob("validate_*/state.json")},
                theory={p.parent.name:("REVIEWED" if (p.parent/"result.json").exists() else
                        "ACTIVE" if (p.parent/".running").exists() else "INTERRUPTED")
                        for p in (root/verification.THEORY).glob("probe_*/request.json")},
                disputes=[read(p) for p in (root/disputes.BASE).glob("*/*/status.json")])


def command(args):
    root = args.project.resolve()
    if args.status:
        print(json.dumps(status(root),indent=2))
        return 0
    check(args.live and (not agents.GEMINI_FULL or args.allow_agy), "Use --live and confirm enabled providers")
    check(bool(args.hearing)==bool(args.candidate) and (not args.public or args.candidate),
          "Select both --hearing and --candidate for experiments")
    check((root/strategy.BASE).is_dir(), "Expected an existing strategy workspace")
    check(not args.public or (root/branch_pool.CONFIG).is_file(), "Configure public branches first")
    selection = _selection(root,args.hearing,args.candidate) if args.candidate else None
    diagnostic = _diagnostic(root,args.diagnostic) if getattr(args,"diagnostic",None) else None
    for model in team.TRIO:
        agents.auth(model)
    return int(bool(run(root,selection,public=args.public,retry=args.retry_stalled,diagnostic=diagnostic)))
