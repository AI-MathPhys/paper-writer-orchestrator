"""Run with python -m pwo from the checkout."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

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


def main():
    parser = argparse.ArgumentParser(description="Run isolated, evidence-grounded writing cycles.")
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("doctor")
    init = commands.add_parser("init")
    init.add_argument("root", type=Path)
    verify_cmd = commands.add_parser("verify")
    verify_cmd.add_argument("root", type=Path)
    verify_cmd.add_argument("--cycle")
    execute = commands.add_parser("run")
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
    args = parser.parse_args()
    if args.command == "doctor":
        for binary in ["git", "pdflatex", "bibtex"]:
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
