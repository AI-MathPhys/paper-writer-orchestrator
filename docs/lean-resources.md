# Reuse existing Lean work and enable Mathlib

Run commands from the orchestrator checkout, using the same Python environment throughout. PROJECT is the research workspace used with `strategy`. For standalone manuscript formalization, place the index in the parent of the paper's Lean directory.

## Find prior statements

```sh
python -m pwo lean-index PROJECT --github --repo dag-cert --repo bayesian-calibration
python -m pwo lean-index PROJECT --checkout PATH_TO_LOCAL_DAG_CERT
python -m pwo lean-index PROJECT --github
```

These are alternative ways to build a local index. The last command uses the signed-in GitHub CLI to enumerate accessible AI-MathPhys repositories, skipping archives and forks. Use several `--repo` or `--checkout` arguments to control scope. Local checkouts must have an AI-MathPhys origin. The reader inspects committed objects at HEAD. The GitHub reader pins the commit before retrieving its tree and Lean blobs. Neither reader runs the repositories' code.

The index records candidate statements, source lines, toolchain pins where available, and links to the exact revisions. Review the repository counts and any failures. A failed refresh leaves a previous index in place and saves partial results separately if any statements were recovered. Rerun to refresh. Keep the index private when it contains unpublished material. The scoped agent calls can receive up to six relevant signatures with source links. Blind reconstruction receives none of these suggestions.

Before asking Opus to draft or refine a result the orchestrator ranks lexical matches, favors matching toolchains and limits repeated statements. A lexical match can omit section assumptions, notation or dependencies. Check the full file at its pinned link. When adapting a result, record its origin and reprove it with the intended assumptions in the destination environment. No index entry grants proof credit. Repository search works without Mathlib.

## Register a trusted local Mathlib build

The supported profile uses Mathlib v4.36.0 at `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` with the matching installed Lean release. From a trusted checkout of that revision with Lake dependencies installed, populate the cache once.

```sh
lake exe cache get Mathlib.Basic.Real.Basic Mathlib.Algebra.BigOperators.Field Mathlib.Probability.ProbabilityMassFunction.Constructions Mathlib.Tactic.Linarith Mathlib.Tactic.Ring Mathlib.Tactic.Positivity Mathlib.Tactic.FieldSimp Mathlib.Tactic.NormNum Mathlib.Tactic.GCongr
```

Return to the orchestrator and register the local build. The first command checks a small real-arithmetic theorem. The second shows how to include a shared paper-specific file instead.

```sh
python -m pwo mathlib PROJECT --library MATHLIB_CHECKOUT
python -m pwo mathlib PROJECT --library MATHLIB_CHECKOUT --foundation PAPER/lean/Model.lean --theorem Model.mass --theorem Model.bound
python -m pwo verify-theory PROJECT --live --allow-agy --follow
```

For the shared file use the exact header below, then a namespace and the definitions and proofs common to multiple results. Name every public foundation theorem with a separate `--theorem`. Register again after editing the file.

```lean
import Mathlib.Basic.Real.Basic
import Mathlib.Algebra.BigOperators.Field
import Mathlib.Probability.ProbabilityMassFunction.Constructions
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.GCongr
```

Registration is a local trust decision. Use an operator-controlled build. The host checks the Git revision, dependency revisions, selected module digests and compiler pin. The local registry under the Python environment records trusted library paths. These checks do not authenticate every transitive compiled dependency. Never point registration at a build supplied by a proof agent. The worker passes only the registered paths to Lean. It verifies the shared proof before enabling the profile. A different machine needs its own registration.

The Mathlib loop initializes a new history from the prior checked draft, or a saved extension that failed the Std syntax filter. It rechecks the combined module. Opus can extend the paper-specific proof but cannot edit the registered header and foundation. Full coverage requires named theorem evidence beyond the shared lemmas and an independent statement review. Inspect `verify-theory PROJECT --status` and the per-round kernel and review records. Unsupported syntax, a mathematical contradiction or a stalled proof can still leave a result open.

To test a registered profile set the environment variable `PWO_MATHLIB_TEST` to the absolute project directory and run `python -m unittest discover -s tests -p test_mathlib_reuse.py`.

## Large proof recovery

When a checked draft reaches 100 kB, the host saves it as a read-only source block in that round's `part.lean`. The formalizer works on an editable extension. At 40 kB of new checked text the host saves another block. The files are consecutive source fragments of one Lean module. The restricted checker recompiles the complete source and audits the axioms of the reported declarations on each new draft. It never imports a generated library. A correction to a frozen definition needs a new declaration and a fresh proof of correspondence.

Lean's parser identifies the exact byte ranges of theorem bodies in checked source. The host can omit those bodies from review and repair prompts while preserving theorem statements, definitions and assumptions. Earlier checked drafts receive an extra `index.json` receipt when upgraded. Original proof identifiers and receipts stay unchanged. Independent review and complete kernel verification are still required. A large collection of definitions and statements can still exceed the model packet limit.

A malformed answer permits three more attempts at the current step, with a request for a smaller patch or concise review. After a CLI timeout and its built-in recovery, the worker allows one fresh request if the timeout occurred on the first attempt. It records persistent failures as interrupted without losing the last checked proof. Resume the verification command to continue.
