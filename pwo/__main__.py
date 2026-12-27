"""Run with python -m pwo from the checkout."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

from . import agents, editorial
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
    cycle = args.cycle or read(root / "state.json")["last"]["cycle"]
    verify(root, cycle)
    folder = root / "cycles" / cycle
    snapshot = folder / "snapshot"
    check((snapshot / "editorial/input.json").is_file(), "Select a cycle created with section reviews")
    check(not args.draft or args.live, "Use --live to review workspace draft.json")
    check(not args.codex_only or args.live, "Use --live for model calls")
    items = editorial.targets(snapshot, read(root / "draft.json") if args.draft else None)
    key = args.section
    if key is None:
        print("Available sections - " + ", ".join(items))
        return
    check(key in items, "Unknown section. Choose from " + ", ".join(items))
    if args.live:
        routes = read(root / "project.json")["providers"]
        provider = "codex" if args.codex_only else routes.get("section", routes["empirical"])
        check(provider != "agy" or args.allow_agy, "Confirm your account with --allow-agy")
        auth(provider)
        row = agents.ask("section", snapshot, items[key], provider)
    else:
        print("Saved review - " + read(folder / "run.json")["mode"])
        row = read(folder / "editorial" / f"{key}.json")
    print(json.dumps(editorial.validate_report(key, row), indent=2))


def main():
    parser = argparse.ArgumentParser(description="Run isolated, evidence-grounded writing cycles.")
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("doctor")
    lean = commands.add_parser("formalize", help="Inventory, propose and check Lean results")
    lean.add_argument("tex", type=Path)
    lean.add_argument("output", type=Path)
    lean.add_argument("--config", type=Path, help="Per-paper Lean configuration")
    lean.add_argument("--live", action="store_true", help="Ask signed-in Codex for inert proposals")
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
    imported.add_argument("--live", action="store_true", help="Use signed-in Codex for the audit")
    imported.add_argument("--resume", action="store_true", help="Reuse unchanged review inputs")
    imported.add_argument("--story-only", action="store_true",
                          help="Stop after storyline, blind first reading and comparison")
    init = commands.add_parser("init")
    init.add_argument("root", type=Path)
    verify_cmd = commands.add_parser("verify")
    verify_cmd.add_argument("root", type=Path)
    verify_cmd.add_argument("--cycle")
    review = commands.add_parser("feedback", help="List, read or independently recheck one section")
    review.add_argument("root", type=Path)
    review.add_argument("--cycle")
    review.add_argument("--section", help="Omit to list targets")
    review.add_argument("--live", action="store_true", help="Request fresh feedback without changing state")
    review.add_argument("--draft", action="store_true", help="Review workspace draft.json with frozen evidence")
    review.add_argument("--codex-only", action="store_true")
    review.add_argument("--allow-agy", action="store_true")
    execute = commands.add_parser("run")
    execute.add_argument("--full", action="store_true", help="Explicitly bypass exploratory triage")
    explore = commands.add_parser("explore", help="Screen the research without drafting")
    explore.add_argument("projects", type=Path, nargs="+")
    explore.set_defaults(jobs=1, explore_only=True)
    for cmd in (execute, explore):
        cmd.add_argument("--rounds", type=int, choices=range(1, 9), default=3)
    execute.add_argument("projects", type=Path, nargs="+")
    execute.add_argument("--jobs", type=int, default=1, choices=range(1, 5))
    for flag, description in {
        "live": "Use signed-in CLIs. Without this flag only the canned example runs.",
        "resume": "Continue the latest interrupted panel at its unchanged Git tag.",
        "codex-only": "Use ChatGPT-backed Codex for all roles. Always advisory.",
        "allow-agy": "Confirm you have checked the Google account and billing settings.",
        "refresh": "Recheck registered references via Crossref or arXiv before writing.",
        "discover": "Send the outline's search terms to Crossref.",
        "experiments": "Run trusted argv lists from the local project configuration.",
        "retry": "Retry a quota failure once after 15 to 30 minutes.",
        "review-only": "Use an operator-supplied draft.json instead of calling a writer."
    }.items():
        execute.add_argument("--" + flag, action="store_true", help=description)
        if flag in {"live", "codex-only", "allow-agy", "experiments", "retry"}:
            explore.add_argument("--" + flag, action="store_true", help=description)
    args = parser.parse_args()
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
        review_tex.run(args.config, args.output, live=args.live, resume=args.resume,
                       story_only=args.story_only)
        return 0
    if args.command == "doctor":
        for binary in ["git", "pdflatex", "bibtex", "pdftoppm", "pdftotext"]:
            print(binary, "available" if shutil.which(binary) else "missing")
        for name in ("codex", "claude", "agy"):
            try:
                print(name, auth(name))
            except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as exc:
                print(name, "unavailable", str(exc))
        return 0
    if args.command == "init":
        initialize(args.root)
        print("Initialized", args.root.resolve())
        return 0
    if args.command == "verify":
        verify(args.root, args.cycle)
        return 0
    if args.command == "feedback":
        feedback(args)
        return 0

    options = vars(args).copy()
    for key in ("command", "projects", "jobs"):
        options.pop(key)
    projects = [path.resolve() for path in args.projects]
    check(len(set(projects)) == len(projects), "Repeated workspace")

    def one(path):
        try:
            result = run(path, **options)
            print(f"{path.name} {result['tag']} {result['verdict']} {result['mode']}")
            return True
        except Exception as exc:
            print(f"{path.name} BLOCKED {exc}", file=sys.stderr)
            return False

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        statuses = list(pool.map(one, projects))
    return 0 if all(statuses) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, Stop) as exc:
        sys.exit(str(exc))
