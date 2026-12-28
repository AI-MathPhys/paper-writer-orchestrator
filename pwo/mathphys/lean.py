"""Per-paper Lean repository. Only restricted terms enter the trusted host template."""
from pathlib import Path
import re
import subprocess
import tempfile

from .. import formal
from ..common import Stop, check, clean_env, git, nonempty, read, write
from .research import RIGOROUS

TOOLCHAIN = "leanprover/lean4:v4.37.1"
# One line, no command delimiters, custom syntax, tactics, macros or nested declarations.
FORBIDDEN = re.compile(r"\b(?:by|sorry|admit|axiom|opaque|unsafe|partial|native_decide|"
                       r"implemented_by|syntax|macro|elab|command|instance|import|def|theorem|"
                       r"example|set_option|run_tac|where|do|let|section|namespace|termination_by)\b")


def expression(value):
    check(nonempty(value) and len(value) < 8000 and
          re.fullmatch(r"[a-zA-Z0-9_ '.,:(){}<>+*/=∈∧∨∀∃→↔≤≥≠¬λℕℤα-ω⟨⟩⇒×∑^-]+", value)
          and not FORBIDDEN.search(value) and not any(t in value for t in ("--", "/-", "-/", "..")),
          "Use a single pure Lean expression with no commands, tactics or placeholders")
    return value


def compile_terms(source, names):
    with tempfile.TemporaryDirectory(prefix="pwo-kernel-") as temp:
        file = Path(temp) / "Check.lean"
        write(file, source + "\n" + "\n".join("#print axioms " + name for name in names) + "\n")
        env = clean_env()
        for key in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT", "LEAN_OPTS"):
            env.pop(key, None)
        proc = subprocess.run(["lean", "+" + TOOLCHAIN, "-j1", "-T400000", "-M2048", "Check.lean"],
                              cwd=temp, capture_output=True, stdin=subprocess.DEVNULL, timeout=100,
                              env=env, encoding="utf8", errors="replace")
        check(proc.returncode == 0, (proc.stdout + proc.stderr)[-1800:] or "Lean failed")
        return formal.parse_axioms(names, proc.stdout)


def repository(root):
    repo = root / "formalization"
    check(repo.resolve() == repo, "Invalid formalization directory")
    if not repo.exists():
        repo.mkdir()
        git(repo, "init", "--initial-branch=main")
        write(repo / "lean-toolchain", TOOLCHAIN + "\n")
        write(repo / "lakefile.toml", 'name = "Paper"\nversion = "0.1.0"\ndefaultTargets = ["Paper"]\n'
              '[[lean_lib]]\nname = "Paper"\n')
        write(repo / ".gitignore", ".lake/\nlake-manifest.json\n")
        git(repo, "add", "lean-toolchain", "lakefile.toml", ".gitignore")
        git(repo, "commit", "-m", "Initialize proof project")
    check((repo / ".git").is_dir() and Path(git(repo, "rev-parse", "--show-toplevel")).resolve() == repo
          and not git(repo, "status", "--porcelain"), "Keep the dedicated Lean repository clean")
    check((repo / "lean-toolchain").read_text().strip() == TOOLCHAIN, "Unexpected Lean toolchain")
    for name in ("Paper.lean", "coverage.json"):
        check((repo / name).resolve().parent == repo and not (repo / name).is_symlink(), "Unsafe Lean output")
    return repo


def verify(session, claims, folder):
    # External reviewed modules can be checked separately using the existing formalize command.
    repo = repository(session.root)
    ledger = repo / "coverage.json"
    before = read(ledger)["claims"] if ledger.exists() else {}
    source, records, names = "import Std\n\n", {}, []
    for key, c in claims.items():
        row = records[key] = dict(revision=c["revision"], kind=c["kind"],
                                  changed=before.get(key, {}).get("revision") != c["revision"])
        if c["kind"] not in RIGOROUS:
            row.update(status="context")
            continue
        deps = {d: records[d] for d in c["depends"]}
        if any(v["status"] not in ("verified", "context") for v in deps.values()):
            row.update(status="blocked", reason="Unverified prerequisite")
            continue
        name = "mp_" + key
        packet = dict(claim=c, name=name, environment=source,
                      dependencies={d: claims[d] for d in c["depends"]}, toolchain=TOOLCHAIN)
        arch = session.ask("architect", packet)
        check(type(arch["blocked"]) is bool and nonempty(arch["reason"]), "Invalid Lean architecture")
        if arch["blocked"]:
            row.update(status="blocked", reason=arch["reason"])
            continue
        try:
            proposition = expression(arch["type"])
        except Stop as e:
            row.update(status="blocked", reason=str(e))
            continue
        packet.update(type=proposition)
        row.update(type=proposition, status="failed", attempts=[])
        for attempt in range(3):
            proof = session.ask("debugger" if attempt else "formalizer", packet)
            try:
                term = expression(proof["term"])
                declaration = f"theorem {name} : {proposition} := {term}\n"
                candidate = source + declaration
                axioms = compile_terms(candidate, [name])
            except (Stop, subprocess.TimeoutExpired) as error:
                row["attempts"].append(dict(term=proof.get("term"), diagnostic=str(error)))
                packet = dict(packet, failed=row["attempts"])
                continue
            check_result = session.ask("equivalence", dict(claim=c, dependencies=packet["dependencies"],
                                         declaration=declaration, environment=source, axioms=axioms))
            check(type(check_result["exact"]) is bool and nonempty(check_result["reason"]), "Missing semantic check")
            row.update(declaration=declaration, axioms=axioms[name], review=check_result)
            if check_result["exact"]:
                source, row["status"] = candidate, "verified"
                names.append(name)
            else:
                row["status"] = "mismatch"
            break
    if names:
        compile_terms(source, names)
    current = dict(claims=records, retired=sorted(before.keys() - records.keys()),
                   pending=[k for k, r in records.items() if r["status"] not in ("verified", "context")],
                   toolchain=TOOLCHAIN, source_sha256=formal.fingerprint(source))
    write(repo / "Paper.lean", source)
    write(ledger, current)
    git(repo, "add", "Paper.lean", "coverage.json")
    if git(repo, "diff", "--cached", "--name-only"):
        git(repo, "commit", "-m", "Recheck the claim graph and record unresolved dependencies")
    write(folder / "Paper.lean", source)
    write(folder / "coverage.json", dict(current, commit=git(repo, "rev-parse", "HEAD")))
    return current
