"""Opt-in, operator-installed Mathlib profile. Never run Lake from paper input."""
from functools import lru_cache
import os
from pathlib import Path
import re
import sys

from . import exploration, lean_index
from .common import check, digest, git, read, write

PIN = "leanprover/lean4:v4.36.0"
REVISION = "fc4f59e577feb1a4956671bc04ac18aaaf8cd842"
MODULES = (
    "Mathlib.Basic.Real.Basic",
    "Mathlib.Algebra.BigOperators.Field",
    "Mathlib.Probability.ProbabilityMassFunction.Constructions",
    "Mathlib.Tactic.Linarith",
    "Mathlib.Tactic.Ring",
    "Mathlib.Tactic.Positivity",
    "Mathlib.Tactic.FieldSimp",
    "Mathlib.Tactic.NormNum",
    "Mathlib.Tactic.GCongr",
)
HEADER = "".join("import "+m+"\n" for m in MODULES)
CONFIG = "lean-mathlib.json"
REGISTRY = Path(sys.prefix)/"pwo-mathlib"
KINDS = """«term_&&_» BigOperators.bigOpBinders token.«⊢» Mathlib.Tactic.linarithArgsRest
Mathlib.Tactic.linarith Mathlib.Tactic.nlinarith Mathlib.Tactic.ring Mathlib.Tactic.ring_nf
Mathlib.Tactic.positivity Mathlib.Tactic.normNum Mathlib.Tactic.fieldSimp Mathlib.Tactic.gcongr
Lean.Parser.Tactic.locationType Lean.Parser.Command.noncomputable Lean.Parser.Term.namedArgument Lean.Parser.Command.structureTk
BigOperators.bigsum BigOperators.bigprod termℝ termℕ termℝ≥0∞ BigOperators.bigOpBinder patternIgnore
Lean.Parser.Term.matchDiscr Lean.Parser.Term.prop «term_%_» Mathlib.Linter.Style.show
«term_×_» «term_::_» «term_++_» «term_∩_» «term_∪_» «term_⊆_» «term∑_,_» Lean.Parser.Term.prod
Lean.Parser.Term.typeMax Lean.Parser.Tactic.simpa Lean.Parser.Tactic.simpaArgsRest Lean.Parser.Term.funBinder
Lean.Parser.Command.section Lean.Parser.Command.noncomputableSection Lean.Parser.Term.calc
Lean.Parser.Tactic.tacticCalc_ Lean.Parser.Term.calcSteps Lean.Parser.Term.calcStep
Lean.Parser.Tactic.pushCast Mathlib.Tactic.ring1 Mathlib.Tactic.normNum1""".split()


def checker(original):
    check(original.startswith("import Lean\n") and "ofList allowedKinds" in original, "Unknown checker layout")
    names = " ".join(KINDS)
    return ("import Lean\n"+HEADER+original[len("import Lean\n"):]).replace(
        "ofList allowedKinds", 'ofList (allowedKinds ++ ("'+names+'".splitOn " "))')


def _paths(lib):
    return [p for p in [lib/".lake/build/lib/lean", *sorted((lib/".lake/packages").glob("*/.lake/build/lib/lean"))]
            if p.is_dir()]


def _files(lib):
    files = [lib/"lean-toolchain", lib/"lake-manifest.json"]
    files.extend((lib/".lake/build/lib/lean").joinpath(*m.split(".")).with_suffix(".olean") for m in MODULES)
    check(all(p.is_file() and p.resolve() == p for p in files), "Missing or linked Mathlib artifact")
    return {p.relative_to(lib).as_posix(): digest(p) for p in files}


@lru_cache(maxsize=8)
def environment(key):
    check(re.fullmatch("[0-9a-f]{64}", key) is not None, "Invalid library profile")
    entry = read(REGISTRY/(key+".json"))
    check(exploration._hash(entry) == key, "Modified Mathlib registration")
    lib = Path(entry["library"])
    check(_files(lib) == entry["files"] and [str(p) for p in _paths(lib)] == entry["paths"],
          "Changed Mathlib toolchain, manifest, paths or modules. Register the trusted build again.")
    return os.pathsep.join(entry["paths"])


def configure(args):
    from . import lean_loop, verification
    root, lib = args.project.resolve(), args.library.resolve()
    check(root.is_dir() and verification._toolchain(root) == PIN, "This profile requires Lean 4.36.0")
    check((lib/"lean-toolchain").read_text().strip() == PIN and git(lib,"rev-parse","HEAD") == REVISION,
          "Expected the pinned Mathlib v4.36.0 checkout")
    check(not git(lib,"status","--porcelain","--untracked-files=no"), "Use a clean Mathlib checkout")
    for dep in read(lib/"lake-manifest.json")["packages"]:
        check(lean_index.NAME.fullmatch(dep["name"]) and dep["name"] not in (".","..")
              and git(lib/".lake/packages"/dep["name"],"rev-parse","HEAD") == dep["rev"],
              "Expected manifest-pinned Mathlib dependencies")
    paths = [str(p) for p in _paths(lib)]
    check(all(os.pathsep not in p for p in paths), "Invalid Lean library path")
    registration = dict(library=str(lib), paths=paths, files=_files(lib), revision=REVISION)
    key = exploration._hash(registration)
    write(REGISTRY/(key+".json"), registration)
    config = dict(library=key)
    source = HEADER+"theorem pwo_mathlib_smoke (x : ℝ) (h : 0 ≤ x) : 0 ≤ x + 1 := by linarith\n"
    names = ["pwo_mathlib_smoke"]
    if args.foundation:
        source = args.foundation.read_text(encoding="utf-8-sig")
        check(source.startswith(HEADER) and args.theorem, "Use the fixed Mathlib imports and name foundation theorems")
        names = args.theorem
        config.update(foundation=str(args.foundation.resolve()), sha256=digest(args.foundation), names=names)
    draft = dict(source=source, declarations=names, kind="partial", remaining="project goals", correspondence="library check")
    result = lean_loop.compile_proof(draft, PIN, library=key)
    check(result["passed"] and set(result["theorems"]) == set(names), str(result.get("diagnostics", "Expected theorems"))[:1500])
    write(root/CONFIG, config)
    print("Mathlib", REVISION, "checked", len(names), "theorems")
    return 0


def context(root, pin):
    cfg = root/CONFIG
    if not cfg.exists():
        return {}
    check(cfg.resolve() == cfg and pin == PIN, "Mathlib configuration or Lean release mismatch")
    data = read(cfg)
    environment(data["library"])
    body = ""
    if "foundation" in data:
        src = Path(data["foundation"])
        check(src.is_absolute() and src.resolve() == src and digest(src) == data["sha256"], "Changed proof foundation")
        text = src.read_text(encoding="utf-8-sig")
        check(text.startswith(HEADER), "Changed foundation imports")
        body = text[len(HEADER):]
    return dict(library=data["library"], imports=MODULES, foundation=body, names=data.get("names", []),
                checker=exploration._hash([HEADER, KINDS]))


def extend(draft, profile):
    if not profile.get("library"):
        return draft
    source = draft["source"].strip()
    if source.startswith("import Std"):
        source = source[len("import Std"):].lstrip()
    return dict(draft, source=HEADER+"\n"+profile["foundation"]+"\n"+source,
                declarations=list(dict.fromkeys(profile["names"]+draft["declarations"])), kind="partial")
