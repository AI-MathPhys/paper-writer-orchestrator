"""Run with python -m pwo from the checkout."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

from . import agents, editorial, intake, provenance
from .agents import auth
from .common import Stop, check, git, manifest, read
from .cycle import initialize, run


def verify(root, cycle):
    cycle = cycle or read(root / "state.json")["last"]["cycle"]
    check(cycle.isdecimal(), "Expected numeric cycle ID")
    directory = root / "cycles" / cycle
    tag = f"cycle-{cycle}-rc1"
    check(read(directory / "gates.json")["sha256"] == manifest(directory / "snapshot"),
          "Hash comparison failed")
    check(not git(root, "diff", "--name-only", tag, "--", f"cycles/{cycle}/snapshot",
                  f"cycles/{cycle}/gates.json"), "Snapshot differs from Git tag")
    print(f"{root.name} {tag} verified")


def feedback(args):
    root = args.root.resolve()
    from . import nature
    if nature.selected(root):
        return nature.feedback(root, args)
    from . import mathphys
    if mathphys.selected(root):
        return mathphys.feedback(root, args)
    cycle = args.cycle or read(root / "state.json")["last"]["cycle"]
    verify(root, cycle)
    folder = root / "cycles" / cycle
    snapshot = folder / "snapshot"
    check((snapshot / "editorial/input.json").is_file(), "Select a cycle created with section reviews")
    check(not args.draft or args.live, "Use --live to review workspace draft.json")
    check(not args.codex_only or args.live, "Use --live for model calls")
    items = editorial.targets(snapshot, read(root / "draft.json") if args.draft else None)
    visual = snapshot / "visuals"
    records = ({r["job"]["id"]: r for r in read(visual / "index.json")["records"]}
               if (visual / "index.json").exists() else {})
    key = args.section
    if key is None:
        print("Available sections - " + ", ".join([*items, *records]))
        return
    check(key in items or key in records, "Unknown section. Choose from " + ", ".join([*items, *records]))
    if args.live and key in records:
        from . import figures
        check(not args.draft, "Use the frozen text when rechecking its rendered graphic")
        auth("astra")
        job = records[key]["job"]
        draft = read(snapshot / "editorial/input.json")["draft"]
        local = (draft["abstract"] if key == "opening" else
                 draft["sections"][2]["subsections"][job["finding"] - 1])
        metrics = read(snapshot / "evidence/metrics.json")
        measures = {k: {f: metrics[k][f] for f in ("label", "display")} for k in job["keys"]}
        style = (visual / "style.md").read_text(encoding="utf-8")
        row = figures.assess(job, local, measures, visual / (key + ".png"),
                             lambda role, task, images: agents.ask(
                                 role, snapshot, dict(task, style=style), "astra", images=images))
    elif args.live:
        from . import team
        provider = team.schedule(args.codex_only)["section"]
        check(provider != "agy" or args.allow_agy, "Confirm your account with --allow-agy")
        auth(provider)
        row = agents.ask("section", snapshot, items[key], provider)
    else:
        print("Saved review - " + read(folder / "run.json")["mode"])
        row = read(folder / "editorial" / f"{key}.json")
    prose = args.live and key not in records and editorial.needs_flow(items[key])
    print(json.dumps(editorial.validate_report(key, row, require_flow=prose), indent=2))


def main():
    # Redirected Windows output may otherwise fail after a successful mathematical review.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if sys.argv[1:2] == ["grand-tensor-sync"]:
        from . import grand_tensor
        return grand_tensor.main(sys.argv[2:])
    if sys.argv[1:2] == ["release"]:
        from . import release
        return release.main(sys.argv[2:])
    if sys.argv[1:2] == ["revise"]:
        from . import revision
        return revision.main(sys.argv[2:])
    if sys.argv[1:2] == ["editorial"]:
        from . import personal_library
        return personal_library.main(sys.argv[2:])
    parser = argparse.ArgumentParser(description="Run isolated, evidence-grounded writing cycles.")
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("doctor")
    commands.add_parser("release",help="Build or verify an independent review package. Use release --help.")
    commands.add_parser("grand-tensor-sync",help="Check or update the public Grand Tensor registry from confirmed releases.")
    commands.add_parser("revise",help="Revise an approved TeX manuscript in a new folder. Use revise --help.")
    commands.add_parser("editorial",help="Offline personal library and benchmarking. Use editorial --help.")
    inventory = commands.add_parser("inventory",help="Inspect a manuscript offline for overlap and supplement size")
    inventory.add_argument("tex",type=Path)
    inventory.add_argument("--track",default="machine-learning")
    rules = commands.add_parser("policies",help="Inspect the configured writing guidance and model routes")
    rules.add_argument("root",type=Path)
    rules.add_argument("--role")
    notes_export = commands.add_parser("research-archive", help="Archive saved scientific work without starting a run")
    notes_export.add_argument("root", type=Path)
    notes_export.add_argument("--verify", action="store_true", help="Verify the existing private archive only")
    providers = commands.add_parser("providers", help="Inspect or change providers for this checkout")
    toggles = providers.add_mutually_exclusive_group()
    toggles.add_argument("--pause-gemini", action="store_true")
    toggles.add_argument("--selective-gemini", action="store_true",
                         help="Use Neon for creative directions, strategic votes and major scientific assessments")
    toggles.add_argument("--resume-gemini", action="store_true", help="Restore unrestricted Gemini assignments")
    toggles.add_argument("--lean-external", action="store_true",
                         help="Opt-in routing profile that shifts high-volume work to Gemini while preserving 2-family independent review")
    toggles.add_argument("--full-routing", action="store_true", help="Restore full default multi-provider routing")
    from . import branch_pool
    branch_pool.arguments(commands.add_parser("branches", help="Run or inspect parallel public-data studies"))
    synthesis = commands.add_parser("synthesis", help="Inventory strategic research and review coverage before writing")
    synthesis.add_argument("project", type=Path)
    synthesis.add_argument("--export", type=Path, help="Export all scientific records to an empty folder")
    synthesis.add_argument("--live", action="store_true")
    synthesis.add_argument("--allow-agy", action="store_true")
    synthesis.add_argument("--prepare-unification", action="store_true",
                           help="Start the scientific bridge investigations while proof reconciliation runs")
    strategy = commands.add_parser("strategy", help="Review the scientific case for further exploration")
    parallel = commands.add_parser("parallel", help="Resolve proof disputes and test a selected theory in parallel")
    parallel.add_argument("project", type=Path)
    parallel.add_argument("--hearing", help="Saved strategy hearing containing a proposed question")
    parallel.add_argument("--diagnostic", type=Path, help="Test a user-directed hypothesis from a JSON file on the registered table")
    parallel.add_argument("--candidate", help="Theory key in the selected hearing")
    parallel.add_argument("--public", action="store_true", help="Also test on a new public archive")
    for flag in ("live", "allow-agy", "status", "retry-stalled"):
        parallel.add_argument("--"+flag, action="store_true")
    strategy.add_argument("project",type=Path)
    strategy.add_argument("--close-exploration",action="store_true",
                          help="Seal discovery and consolidate after the registered final comparison, including a null result")
    strategy.add_argument("--retry-stalled", action="store_true",
                          help="Reopen stalled proof and conflict work when starting the verification queue")
    strategy.add_argument("--final-investigation",action="store_true",
                          help="With --follow, reconcile the last split decision into one investigation before confirmation")
    strategy.add_argument("--experiments",action="store_true",
                          help="Authorize the locally registered confirmation runner during a strategy handoff")
    strategy.add_argument("--paper-root",type=Path,help="Track this paper's current paper/main.tex and verification reports")
    strategy.add_argument("--report",action="append",default=[],help="Additional scientific report relative to --paper-root")
    for flag in ("live","allow-agy","apply","follow","status","release","adopt"):
        strategy.add_argument("--"+flag, action="store_true")
    proofs = commands.add_parser("verify-theory", help="Backfill or watch strategic mathematical verification")
    proofs.add_argument("project", type=Path)
    index = commands.add_parser("lean-index", help="Find reusable AI-MathPhys theorem statements")
    lib = commands.add_parser("mathlib", help="Check and register a trusted, compiled Mathlib release")
    lib.add_argument("project", type=Path)
    lib.add_argument("--library", type=Path, required=True)
    lib.add_argument("--foundation", type=Path)
    lib.add_argument("--theorem", action="append", default=[])
    index.add_argument("project", type=Path)
    index.add_argument("--github", action="store_true")
    index.add_argument("--repo", action="append", default=[])
    index.add_argument("--checkout", type=Path, action="append", default=[])
    for flag in ("live", "allow-agy", "follow", "status", "lean-only", "retry-stalled"):
        proofs.add_argument("--"+flag, action="store_true")
    collect = commands.add_parser("collect", help="Cache a catalogued public research dataset")
    collect.add_argument("root", type=Path)
    collect.add_argument("dataset")
    visual = commands.add_parser("figures", help="Direct, render and review a paper's figures")
    visual.add_argument("root", type=Path)
    visual.add_argument("output", type=Path)
    visual.add_argument("--draft", type=Path, help="Structured article JSON for a custom project")
    visual.add_argument("--live", action="store_true", help="Use signed-in Astra high and max")
    visual.add_argument("--recheck", type=Path, help="Re-render and review one saved maker scene")
    visual.add_argument("--note", help="Give this revision request to the selected figure's maker")
    lean = commands.add_parser("formalize", help="Inventory, propose and check Lean results")
    lean.add_argument("tex", type=Path)
    lean.add_argument("output", type=Path)
    lean.add_argument("--config", type=Path, help="Per-paper Lean configuration")
    lean.add_argument("--live", action="store_true", help="Ask Claude Opus 5.6 xhigh for inert proposals")
    lean.add_argument("--limit", type=int, default=0, help="Cap proposals, zero covers every open item")
    lean.add_argument("--check", action="store_true", help="Build the trusted local Lake project")
    lean.add_argument("--sync", action="store_true", help="Update the paper repository's Lean ledger")
    adopt = commands.add_parser("adopt-lean", help="Stage a reviewed proof in a new paper module")
    adopt.add_argument("tex", type=Path)
    adopt.add_argument("config", type=Path)
    adopt.add_argument("proposal", type=Path)
    adopt.add_argument("module", help="New module such as Paper.Reach")
    imported = commands.add_parser("review-tex", help="Review an existing article without editing it")
    imported.add_argument("config", type=Path)
    imported.add_argument("output", type=Path)
    imported.add_argument("--live", action="store_true", help="Use live signed-in reviewers")
    imported.add_argument("--allow-agy", action="store_true", help="Confirm mixed-provider review")
    imported.add_argument("--codex-only", action="store_true", help="Reduced advisory review")
    imported.add_argument("--resume", action="store_true", help="Reuse unchanged review inputs")
    imported.add_argument("--local-runners", action="store_true",
                          help="Trust registered studies in OUTPUT/research-workspace on a scientific pivot")
    imported.add_argument("--stop-after-review", action="store_true", help="Skip pivot experiments")
    imported.add_argument("--story-only", action="store_true",
                          help="Stop after storyline, blind first reading and comparison")
    init = commands.add_parser("init")
    notes = commands.add_parser("notes", help="Search a workspace's private research index locally")
    notes.add_argument("root",type=Path)
    notes.add_argument("query")
    entry = commands.add_parser("intake", help="Assess and route a new project or resume a local import")
    for parser_ in (init, entry):
        provenance.options(parser_)
        parser_.add_argument("root", type=Path)
        parser_.add_argument("--profile", choices=("machine-learning", "mathematical-physics", "nature-portfolio", "nature"))
        parser_.add_argument("--venue", type=str.upper, choices=("ATMP", "CMP"))
        parser_.add_argument("--figure-data", type=Path, help="Nature profile source-data JSON")
        parser_.add_argument("--example", action="store_true", help="Initialize an offline journal example")
        parser_.add_argument("--formalization", choices=("off", "full"),
                             help="Lean checks for new CMP and ATMP projects (default off)")
        parser_.add_argument("--source", action="append", default=[], help="File, folder or GitHub URL. Repeatable.")
        parser_.add_argument("--idea", default="", help="Author's initial idea or short proposal")
        parser_.add_argument("--instructions",default="",help="Author constraints, separate from source text")
        parser_.add_argument("--notes",type=Path,action="append",default=[],help="Background file or directory. Repeatable.")
        parser_.add_argument("--notes-query",action="append",default=[],help="Additional background search terms")
        parser_.add_argument("--renewal-geometry",action="store_true",help="Include the configured Grand Tensor monograph")
        parser_.add_argument("--grand-tensor",type=Path,help="Pin a monograph file or select the highest version in a directory")
        parser_.add_argument("--share-notes",action="store_true",help="Allow retrieved excerpts from an auto-detected monograph for live review")
        parser_.add_argument("--goal", choices=intake.GOALS)
        parser_.add_argument("--study-data", type=Path, help="Local numeric tables for a live manuscript goal")
        parser_.add_argument("--review-only", action="store_true", help="Report once without editing or research")
        parser_.add_argument("--live", action="store_true", help="Ask the intake agent and start the selected workflow")
        parser_.add_argument("--codex-only", action="store_true", help="Single-provider advisory profile")
        parser_.add_argument("--allow-agy", action="store_true", help="Enable mixed-provider work")
        parser_.add_argument("--assess-only", action="store_true", help="Stop before invoking the next workflow")
    verify_cmd = commands.add_parser("verify")
    verify_cmd.add_argument("root", type=Path)
    verify_cmd.add_argument("--cycle")
    verify_cmd.add_argument("--goals", action="store_true", help="Verify the imported manuscript checkpoint chain")
    replay = commands.add_parser("replay-study", help="Check a completed numerical study offline")
    replay.add_argument("root", type=Path)
    replay.add_argument("number", type=int)
    replay.add_argument("--python", action="store_true", help="Check the frozen Python study in the offline guest")
    review = commands.add_parser("feedback", help="List, read or independently recheck one section")
    review.add_argument("root", type=Path)
    review.add_argument("--cycle")
    review.add_argument("--section", help="Omit to list targets")
    review.add_argument("--live", action="store_true", help="Request fresh feedback without changing state")
    review.add_argument("--draft", action="store_true", help="Review workspace draft.json with frozen evidence")
    review.add_argument("--codex-only", action="store_true")
    review.add_argument("--allow-agy", action="store_true")
    execute = commands.add_parser("run")
    execute.add_argument("--goal", choices=intake.MANUSCRIPT_GOALS, help="Choose the scientific and editorial scope")
    execute.add_argument("--study-data", type=Path, help="Local numeric tables for a live manuscript goal")
    execute.add_argument("--stop-after-review", action="store_true", help="Skip pivot experiments")
    execute.add_argument("--until-final",action="store_true",
                         help="Supervise a live CMP or ATMP paper until reviewed completion or sustained stagnation")
    execute.add_argument("--auto-research", action="store_true",
                         help="Test oral opportunities during autonomous exploration and reopen scientific pivots")
    execute.add_argument("--local-runners", action="store_true", help="Authorize registered research runners")
    execute.add_argument("--autonomous", action="store_true", help="Generate and test new numerical studies")
    loop = commands.add_parser("iterate", help="Reopen the latest paper pivot and test reviewer objections")
    loop.add_argument("projects", type=Path, nargs="+")
    loop.set_defaults(jobs=1)
    for cmd in (execute, imported, loop):
        cmd.add_argument("--registered-only", action="store_true",
                         help="With --local-runners, stop when the approved catalogue is exhausted")
        cmd.add_argument("--rounds", type=int, choices=range(1, 25), metavar="1..24",
                         help="Limit new experiments. Mixed ML research continues while promising by default.")
    source = loop.add_mutually_exclusive_group(required=True)
    source.add_argument("--local-runners", action="store_true", help="Trust registered research programs")
    source.add_argument("--autonomous", action="store_true", help="Generate and test new numerical studies")
    execute.add_argument("--full", action="store_true", help="Explicitly bypass exploratory triage")
    explore = commands.add_parser("explore", help="Screen the research without drafting")
    explore.add_argument("projects", type=Path, nargs="+")
    explore.set_defaults(jobs=1, explore_only=True)
    applications = commands.add_parser("applications", help="Find and review applications of the last research thesis")
    applications.add_argument("projects", type=Path, nargs="+")
    applications.set_defaults(jobs=1, applications_only=True)
    confirm = commands.add_parser("consolidate", help="Plan, run and assess a matched benchmark study without drafting")
    confirm.add_argument("projects", type=Path, nargs="+")
    confirm.set_defaults(jobs=1, consolidate_only=True)
    confirm.add_argument("--batch-size", type=int, help="Limit new matched jobs, retaining completed receipts")
    explore.add_argument("--rounds", type=int, choices=range(1, 25), default=3, metavar="1..24")
    execute.add_argument("projects", type=Path, nargs="+")
    provenance.options(execute)
    provenance.options(imported)
    execute.add_argument("--jobs", type=int, default=1, choices=range(1, 5))
    for flag, description in {
        "live": "Use signed-in CLIs. Without this flag only the canned example runs.",
        "resume": "Continue the latest interrupted panel at its unchanged Git tag.",
        "codex-only": "Advisory model profile. Journal Lean checks are configured separately.",
        "allow-agy": "Confirm you have checked the Google account and billing settings.",
        "refresh": "Recheck registered references and search by public title keywords unless public_query is false.",
        "discover": "Search Crossref, arXiv, HAL, Zenodo and alphaXiv using public_query or the ML outline's public terms.",
        "experiments": "Run trusted argv lists from the local project configuration.",
        "retry": "Retry a quota failure once after 15 to 30 minutes.",
        "review-only": "Review an imported manuscript or draft.json once, without editing or research."
    }.items():
        execute.add_argument("--" + flag, action="store_true", help=description)
        if flag in {"live", "allow-agy", "experiments", "retry"}:
            confirm.add_argument("--" + flag, action="store_true", help=description)
        if flag in {"live", "codex-only", "allow-agy", "retry"}:
            applications.add_argument("--" + flag, action="store_true", help=description)
            loop.add_argument("--" + flag, action="store_true", help=description)
        if flag in {"live", "codex-only", "allow-agy", "experiments", "retry"}:
            explore.add_argument("--" + flag, action="store_true", help=description)
    for command in (execute, explore, confirm):
        command.add_argument("--no-lean", action="store_true", help="Disable Lean for this mathematical physics invocation")
    args = parser.parse_args()
    if getattr(args, "study_data", None):
        check(args.live and args.goal in ("auto", "explore", "consolidate")
              and len(getattr(args, "projects", [None])) == 1, "Use one live manuscript research goal per study")
    if args.command in ("init", "intake") and args.review_only:
        check(args.live and not args.assess_only and args.goal in (None, "finalize"),
              "Use --review-only with --live and a manuscript")
    if args.command == "run" and args.goal:
        check(args.live, "Use --live for an explicit run goal")
    if args.command == "inventory":
        from .scientific_inventory import inspect
        print(json.dumps(inspect(args.tex.read_bytes().decode("utf8"),args.track),indent=2,ensure_ascii=False))
        return 0
    if args.command == "policies":
        from . import policies, team
        cfg = read(args.root/"project.json")
        routes = team.schedule(False) if cfg.get("profile","machine-learning")=="machine-learning" else {}
        view = policies.effective(cfg,"live",routes)
        if args.role:
            print(policies.assemble(args.role)+policies.preferences(cfg,args.role,shared=True))
        else:
            view.pop("documents")
            print(json.dumps(view,indent=2,ensure_ascii=False))
        return 0
    if args.command == "research-archive":
        from . import research_archive
        base = args.root.resolve()/"research-archive"
        index = research_archive.verify(base) if args.verify else research_archive.sync(args.root)
        skipped = sum("excluded" in r for r in index["files"].values())
        print(base/"INDEX.md", len(index["files"]), "records,", skipped, "excluded payloads")
        return 0
    if args.command == "providers":
        marker = agents.GEMINI_PAUSE
        selective = agents.GEMINI_SELECT
        lean_ext = agents.EXTERNAL_LEAN
        if args.pause_gemini:
            marker.parent.mkdir(exist_ok=True)
            marker.touch()
            lean_ext.unlink(missing_ok=True)
        elif args.selective_gemini:
            selective.parent.mkdir(exist_ok=True)
            selective.touch()
            marker.unlink(missing_ok=True)
            lean_ext.unlink(missing_ok=True)
        elif args.lean_external:
            lean_ext.parent.mkdir(exist_ok=True)
            lean_ext.touch()
            marker.unlink(missing_ok=True)
            selective.unlink(missing_ok=True)
        elif args.full_routing:
            lean_ext.unlink(missing_ok=True)
        elif args.resume_gemini:
            selective.unlink(missing_ok=True)
            marker.unlink(missing_ok=True)
            lean_ext.unlink(missing_ok=True)
        label = (" (Gemini paused)" if marker.exists() else
                 " + Gemini (selective: creative directions, strategic votes and major scientific assessments)"
                 if selective.exists() else
                 " + Gemini (lean-external: 2-family independent audits, Gemini-heavy drafting/exploration)"
                 if lean_ext.exists() else " + Gemini (full)")
        print("Codex + Claude" + label)
        if any((args.pause_gemini, args.resume_gemini, args.selective_gemini, args.lean_external, args.full_routing)):
            print("Restart running controllers to apply the new assignments.")
        return 0
    if args.command=="notes":
        from . import prior
        prior.search(args.root,args.query)
        return 0
    if args.command in ("branches", "synthesis", "strategy", "parallel"):
        from . import parallel, strategy, synthesis, research_archive
        module = dict(branches=branch_pool, synthesis=synthesis, strategy=strategy, parallel=parallel)[args.command]
        result = module.command(args)
        if args.command != "synthesis" and not getattr(args, "status", False):
            research_archive.checkpoint(args.project)
        return result
    if args.command == "verify-theory":
        from .verification import command
        return command(args)
    if args.command == "lean-index":
        from .lean_index import command
        return command(args)
    if args.command == "mathlib":
        from .mathlib_support import configure
        return configure(args)
    if args.command == "collect":
        from . import datasets
        print(json.dumps(datasets.collect(read(args.root / "project.json"), args.dataset), indent=2))
        return 0
    if args.command == "figures":
        from . import nature
        check(not nature.selected(args.root), "Use run for Nature figure production and feedback --section figure-1 for review.")
        from . import figures
        check(not args.recheck or args.live, "Rechecking requires --live")
        check(not args.note or args.recheck, "Use --note with --recheck")
        rows = (figures.recheck(args.root, args.output, args.recheck, args.draft, args.note) if args.recheck
                else figures.standalone(args.root, args.output, args.live, args.draft))
        for row in rows:
            print(row["job"]["id"], row["review"]["verdict"])
        return 0
    if args.command == "adopt-lean":
        from . import formal
        print("Staged for local checking", formal.adopt(args.tex, args.config, args.proposal, args.module))
        return 0
    if args.command == "formalize":
        from . import formal
        cfg = read(args.config) if args.config else None
        if cfg:
            cfg = cfg.get("lean", cfg)
        ledger = formal.run(args.tex, args.output, cfg, args.config.resolve().parent if cfg else None,
                            live=args.live, build=args.check, sync=args.sync, limit=args.limit)
        print(len(ledger["results"]), "mathematical items,", len(ledger["pending"]), "open")
        return 0
    if args.command == "review-tex":
        from . import review_tex
        check(not args.registered_only or args.local_runners, "--registered-only requires --local-runners")
        check(not args.local_runners or (args.live and not args.story_only and not args.stop_after_review),
              "Local runners require a live scientific review with research enabled")
        pub = provenance.choose(read(args.config).get("publication", {}), args)
        review_tex.run(args.config, args.output, live=args.live, resume=args.resume,publication=pub,
                       story_only=args.story_only, codex_only=args.codex_only, allow_agy=args.allow_agy,
                       local_runners=args.local_runners, rounds=args.rounds, stop_after_review=args.stop_after_review,
                       registered_only=args.registered_only)
        provenance.polish(args.output, pub, "review-tex")
        return 0
    if args.command == "doctor":
        from . import team
        for name, model in agents.MODELS.items():
            if model[0] in agents.PROVIDERS:
                print(name, *model)
        for role, model in team.ROUTES.items():
            print(role, " + ".join(model) if isinstance(model, tuple) else model)
        for binary in ["git", "pdflatex", "pdftoppm", "pdftotext"]:
            print(binary, "available" if shutil.which(binary) else "missing")
        for name in agents.PROVIDERS:
            try:
                print(name, auth(name))
            except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as exc:
                print(name, "unavailable", str(exc))
        return 0
    if args.command in ("init", "intake"):
        from . import nature, prior
        args.background = prior.options(args)
        if args.instructions and not (args.idea or args.source):
            args.idea = args.instructions
        if args.profile in ("nature", "nature-portfolio") or nature.selected(args.root):
            nature.initialize(args)
            return 0
        check(not args.figure_data, "--figure-data requires --profile nature-portfolio")
        from . import mathphys
        if args.profile == "mathematical-physics" or mathphys.selected(args.root):
            mathphys.initialize(args)
            return 0
        check(not (args.venue or args.example or args.formalization),
              "Use --profile mathematical-physics for venue, example or formalization")
        if args.command == "init" and not any((args.idea, args.source, args.goal, args.live, args.codex_only,
                                                args.allow_agy, args.assess_only)):
            initialize(args.root)
            provenance.configure(args.root, args)
            print("Initialized", args.root.resolve())
            return 0
        result = intake.start(args.root, sources=args.source, idea=args.idea, goal=args.goal, live=args.live,
                              background=args.background,share_notes=args.share_notes,
                              codex_only=args.codex_only, allow_agy=args.allow_agy, assess_only=args.assess_only,
                              publication_args=args)
        print(result["stage"], "->", result["route"], result["mode"])
        print("Completed", ", ".join(result["actions"]))
        if "outcome" not in result:
            print(args.root.resolve() / "intake/report.md")
        return 0
    if args.command == "verify":
        if args.goals:
            from . import goals
            check(not args.cycle, "Choose --goals or --cycle")
            rows, _ = goals.history(args.root.resolve())
            check(rows, "No manuscript goal checkpoints")
            print(len(rows), "goal checkpoints verified")
            return 0
        verify(args.root, args.cycle)
        return 0
    if args.command == "replay-study":
        from . import automatic, python_research
        backend = python_research if args.python else automatic
        print("Exact replay matched", backend.replay(args.root, args.number))
        return 0
    if args.command == "feedback":
        feedback(args)
        return 0

    options = vars(args).copy()
    for key in ("command", "projects", "jobs"):
        options.pop(key)
    projects = [path.resolve() for path in args.projects]
    check(len(set(projects)) == len(projects), "Repeated workspace")
    if args.command == "run":
        publication = {key: options.pop(key) for key in provenance.PUBLICATION_ARGS}
        check(len(projects) == 1 or not any(publication[k] for k in
              ("manuscript_id", "project_url", "paper_folder_url", "report_url", "verification_url")),
              "Set each paper ID and its release links in its own project")
        check(not args.resume or not any(publication.values()),
              "Resume the frozen publication settings. Change them in a new cycle.")

    def one(path):
        try:
            from . import research
            opts = options.copy()
            research_rounds = opts.get("rounds")
            if args.command == "run" and research_rounds is None:
                opts["rounds"] = 3  # Original screening and non-ML track defaults.
            stop = opts.pop("stop_after_review", False)
            registered_only = opts.pop("registered_only", False)
            check(not registered_only or opts.get("local_runners"), "--registered-only requires --local-runners")
            if args.command == "run":
                from . import goals
                provenance.configure(path, args)
                requested = opts.pop("goal")
                opts.pop("study_data")
                if goals.dispatch(path, args) is not None:
                    return True
                if requested in ("explore", "consolidate"):
                    check(not any((opts.get("until_final"), opts.get("auto_research"), opts.get("full"),
                                   opts.get("review_only"), stop)), "Conflicting goal and run flags")
                    from . import nature, mathphys
                    if nature.selected(path) or mathphys.selected(path):
                        track = nature if nature.selected(path) else mathphys
                        result = track.run(path, requested, goal=requested, **opts)
                    else:
                        for name in ("no_lean", "until_final", "local_runners", "autonomous", "auto_research"):
                            check(not opts.pop(name, False), "Unsupported flag for a native ML goal")
                        result = run(path, **dict(opts, **{requested+"_only":True}))
                    print(path.name, result.get("verdict", requested))
                    return True
            if opts.pop("until_final",False):
                from .mathphys.supervise import supervise
                check(opts.get("live") and not any(opts.get(k) for k in
                      ("full","local_runners","review_only","no_lean","discover","retry")),
                      "Use --until-final with --live and project-level formalization and references")
                verdict = supervise(path,codex_only=opts["codex_only"],allow_agy=opts["allow_agy"],
                                    refresh=opts["refresh"])
                print(path.name,verdict,path/"work/monitor/status.md")
                return verdict not in ("STALLED","PAUSED")
            from . import nature
            if nature.selected(path):
                if args.command == "run" and requested:
                    opts["goal"] = requested
                result = nature.run(path, args.command, **opts)
                print(path.name, result["verdict"], result["target"], result["output"])
                return True
            from . import mathphys
            if mathphys.selected(path):
                if args.command == "run" and requested:
                    opts["goal"] = requested
                result = mathphys.run(path, args.command, **opts)
                print(path.name, result["verdict"], result["output"])
                return True
            check(not opts.pop("no_lean", False), "--no-lean applies to mathematical physics projects")
            auto = opts.pop("auto_research", False)
            local = opts.pop("local_runners", False)
            autonomous = opts.pop("autonomous", False)
            check(not (auto and stop), "Choose --auto-research or --stop-after-review")
            check(not auto or (local != autonomous and opts.get("live")),
                  "Use --live and exactly one of --local-runners or --autonomous with --auto-research")
            check(not (local or autonomous) or auto or args.command == "iterate", "Choose iterate or --auto-research")
            if auto and autonomous:
                opts["pilot"] = True
            if (args.command == "run" and not auto and not stop and opts.get("live")
                    and not opts.get("codex_only") and not opts.get("review_only")):
                auto = autonomous = True
            result = None if args.command == "iterate" else run(path, **opts)
            if result is None or (auto and result["verdict"] == "PIVOT_TO_RESEARCH"
                                  and result.get("cycle") and result.get("open")):
                settings = {k: opts[k] for k in ("rounds", "live", "retry", "codex_only", "allow_agy")}
                settings["rounds"] = research_rounds
                if autonomous and (path / "python-study.json").exists() and not opts.get("codex_only"):
                    from . import python_research
                    result = python_research.iterate(path, **settings)
                    print(path / "research/python/report.md")
                elif autonomous:
                    from . import automatic
                    result = automatic.iterate(path, **settings)
                    print(path / "research/automatic/report.md")
                else:
                    result = research.iterate(path, local_runners=local, registered_only=registered_only, **settings)
                    print(path / ("research/python/report.md" if result["tag"] == "python" else "research/report.md"))
                print(result["reason"])
            print(f"{path.name} {result['tag']} {result['verdict']} {result['mode']}")
            if result["tag"] == "consolidation":
                print(path / "consolidation/report.md")
                print(result["completed"], "of", result["total"], "matched jobs")
                print(result["reason"])
            if "applications" in result:
                print(path / "exploration/applications.md")
                for role, proposal in result["applications"]["selected"].items():
                    print(role, "-", proposal["setting"])
            if result["tag"] == "exploration":
                print(path / "exploration/brief.md")
                print(path / "exploration/branches.md")
                if "questions" in result:
                    focus = result["questions"]["focus"]
                    print(path / "exploration/questions.md")
                    print(focus["action"], "-", focus["working"]["question"])
                    if focus["challenger"]:
                        print("Rival investigation -", focus["challenger"]["question"])
                print("Proposed story -", result["synthesis"]["thesis"])
                if result["selected"]:
                    print("Next test -", result["selected"]["test"])
                if result["stop"]:
                    print("Exploration paused -", result["stop"])
            return True
        except Exception as exc:
            print(f"{path.name} BLOCKED {exc}", file=sys.stderr)
            return False

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        statuses = list(pool.map(one, projects))
    return 0 if all(statuses) else 1


if __name__ == "__main__":
    # A redirected Windows console may use a legacy encoding. A mathematical
    # symbol in a reviewer proposal must never abort the next experiment.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        sys.exit(main())
    except (OSError, ValueError, Stop, subprocess.TimeoutExpired) as exc:
        sys.exit(str(exc))
