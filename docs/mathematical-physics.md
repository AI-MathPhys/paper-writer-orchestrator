# Mathematical physics projects

The existing ML commands and unmarked projects keep their original routing. The journal profile is selected once at initialization. It uses the same Git workspace conventions, source import, model drivers, numerical isolation, bibliography records and axiom inspection, with separate research and editorial policies.

## Start here

Run from the repository root with dependencies from requirements.txt. For PDF production install pdfLaTeX with AMS classes and TikZ, plus Poppler's pdftoppm. Importing a PDF uses pdftotext. A Git identity for the machine is unnecessary. The workspace supplies a local identity for its own commits.

```sh
python -m pwo init local/geometry --profile mathematical-physics --venue ATMP --formalization off --source notes.tex
python -m pwo init local/dynamics --profile mathematical-physics --venue CMP --formalization full --idea "When does an exact invariant persist in the continuum limit?"
```

Use fresh output directories. Sources may be local notes, TeX, PDF, DOCX, supported folders or GitHub URLs. Repeat --source as needed. No measurements are required. Use --example without sources to create an offline teaching paper on either profile. It has a deliberately simple proof and two diagrams. Its role responses are scripted. The real host compiles the manuscript and, when enabled, the Lean declarations.

```sh
python -m pwo init local/example --profile mathematical-physics --venue ATMP --formalization off --example
python -m pwo run local/example
python -m pwo verify local/example
python -m pwo feedback local/example --section math-1
```

## Live research

For an offline test with substantive quantum-channel calculations, see the [causal stopping example](../examples/quantum-stopping/README.md). It includes independent Kraus-word and interval checks, a private-memory witness and a project brief suitable for CMP exploration.

A live run transmits selected material to the signed-in providers. Check account access and usage before starting. The mixed workflow uses Astra for mathematical research, the outline and direction, Neon for first prose and computational proposals, Astra at max for figures and Fable for formalization and independent reviews. The Codex-only route uses Astra calls and ends with an advisory assessment. No workflow submits or pushes a paper.

```sh
python -m pwo intake local/geometry --live --codex-only --assess-only
python -m pwo intake local/geometry --live --codex-only --goal polish
python -m pwo explore local/dynamics --live --allow-agy --rounds 2 --experiments
python -m pwo consolidate local/dynamics --live --allow-agy
python -m pwo run local/dynamics --live --allow-agy --refresh
```

For an existing manuscript, polish, finalize or run --review-only returns section-specific feedback in intake/section-reviews.json without altering the source. This path is an editorial review only. Prose extraction is heuristic. Long sections are chunked and source previews are capped at 56,000 characters divided across imported documents. A long or highly technical project may need focused inputs. Model packets are limited to 240 kB. The manuscript format is a self-contained AMS working document, not an official publisher template.

For live citations, populate project.json references and references.lock.json using the existing bibliographic schema. The --refresh option queries the registered DOI or arXiv identifiers. The --discover option sends only an explicit public_query from project.json to Crossref and supplies leads. Metadata does not establish that a reference supports a claim. The scientific referee must check that separately.

## Supervised exploration

Use this mode for a real project when repeated model calls have been authorised. Imported documents, mathematical results, figure previews and reviews are sent to the selected providers. Keep the workspace private. Configure formalization in project.json and register a checked bibliography and matching references.lock.json first. Mixed review uses the signed-in Codex, Claude and Antigravity accounts and refreshes the literature metadata. Codex-only mode uses separate sessions of a single provider and preserves the advisory label. It also supports an explicit `--refresh`.

```sh
python -m pwo run local/project --live --codex-only --until-final
python -m pwo.mathphys.supervise local/project --status
```

The first command runs in the foreground. The second can be run in another terminal. Replace `--codex-only` with `--allow-agy` for mixed review. Supervision uses a checkpoint per cycle. Regular bounded runs still use `--rounds`. There is no fixed total round count in supervised mode. The computational branch may run its proposed diagnostic in the isolated worker. Failure is reported and does not count as evidence.

Each exploration round runs all nine branches and their separate investigations. A challenger looks for the strongest coherent advance still within reach, including limits where a formal result loses its physical meaning. It can veto consolidation and assign a concrete attack for the next cycle. The synthesis and challenger must both support consolidation. Scientific objections before or after writing reopen exploration. Editorial revisions reuse the consolidated claims and include the preceding draft. A manuscript with no citations cannot finish. Neither outcome submits a manuscript.

The supervisor checks for repeated or alternating proof states and asks whether the latest cycle changed the substance of the argument. A stalled attempt triggers a different approach. Three consecutive unproductive comparisons yield `STALLED`. Genuine progress resets this counter. Use `python -m pwo.mathphys.supervise local/project --codex-only --stagnation 4` to change the threshold. Persistent infrastructure failures are reported separately after retries. A new invocation reuses matching input-bound receipts from the interrupted cycle.

Under `work/monitor/`, the local event log records starts, finishes, cached replies, failures and decisions. The status command rebuilds `status.md`, `status.json` and `calls.csv`. The reports distinguish exploration rounds from editorial cycles, show overlapping call durations and record the actual model route and agent assignments. Elapsed time starts with the first launch and includes interruptions. Per-agent durations can add up to more than elapsed time. Review the hashed cycle snapshots for full derivations and the manuscript. Re-running a model call after a formatting problem counts as another call, while reading a cached answer does not.

## v0.15 · Writing and review

Read the [article sample](mathphys-sample.md). [ATMP](../profiles/mathematical-physics/ATMP.md) and [CMP](../profiles/mathematical-physics/CMP.md) share a [section guide](../profiles/mathematical-physics/writing.md). The planner proposes the structure and explains its length. Four mathematical sections are a starting point. A final theorem, worked example or separate closing discussion can finish the argument. There is no ML page target, checklist, compulsory simulation, graphical abstract or application count.

A different model session writes each passage. The host inserts the consolidated statements and proofs without rewriting them. The abstract comes after the body. Each section receives an isolated reading and a targeted revision when needed. An independent reader sees only the opening, then an alignment reviewer compares that reading with the claim graph.

The director selects up to three useful local illustrations. Each receives a maker and a visual reviewer. The host renders vector drawings from validated coordinates, curves, regions, arrows and labels, checks the actual figure pages and allows one repair pass. A zero-figure article is valid. The trusted renderer supports common inline and display mathematics and keyed citations. It rejects arbitrary TeX programs, unregistered commands and free-form environments.

## v0.16 · Research rounds

Each ordinary exploratory round runs nine [research lenses](../profiles/mathematical-physics/research.md). Separate investigators challenge the proposals and rank them for impact and fit. A mature manuscript can start with the counterexample, alternative proof and literature checks. A synthesis agent preserves unresolved alternatives and proposes a dependency graph. Speculative inputs cannot silently become premises of a proved result. A rigorous main result is required to enter automated drafting. Physics assumptions are explicit.

Numerical diagnostics are optional. With --experiments the computational branch may propose a self-contained JavaScript diagnostic for the bounded numerical worker. A deterministic replay is mandatory. Numerical observations never become proofs. Without the flag, proposals remain unexecuted. For an existing journal cycle, iterate --autonomous also enables diagnostics and stops before writing.

Research objections return to exploration with the prior claim graph, objections and earlier directions. The default is three rounds per invocation, up to 24. An unresolved issue saves EXPLORE. An early stop can yield SCREENED or CONSOLIDATED. The mixed workflow can reach READY_FOR_AUTHOR_REVIEW only after independent scientific and editorial checks. Author review remains necessary. Repeating a failed command with unchanged inputs reuses matching role receipts. A cycle with REVISE reuses the claims and carries the outstanding changes into the next writing pass.

## v0.17 · Optional Lean

Full mode is the journal default. Set formalization to off for persistent opt-out or pass --no-lean to explore, consolidate or run for a single invocation. Off mode invokes no Lean tools and leaves any earlier proof repository untouched. Dependency, counterexample and mathematical reviews remain active.

Full mode needs elan and the pinned leanprover/lean4:v4.37.1 toolchain. It maintains a separate local Git and Lake project in formalization/. The architect proposes a type, the formalizer supplies a proof term, and a debugger can try twice after failure. Lean checks the term and reports axioms. An independent reviewer compares the checked declaration to the mathematical claim. An affected downstream statement gets a new revision fingerprint whenever a dependency changes. The host rebuilds checked declarations, records retired results and excludes blocked or mismatched claims. Unresolved rigorous items produce LEAN_PENDING before drafting.

Automatic checking currently supports single-line pure terms over Lean Std. It excludes arbitrary model-authored imports, tactic scripts and custom metaprograms. Deep library-dependent constructions can require additional manual work. The separate existing formalize command remains available for a trusted custom Lake project. It does not automatically clear this profile's gate. Definitions, physical assumptions, conjectures and heuristics are recorded as context. Formal claims are only as faithful as their translation. The equivalence check is a model assessment, not a kernel proof of correspondence with prose.

## Inspect an outcome

Open cycles/0001/snapshot/decision.json for the verdict and round number. Within round-N inspect branches.json, synthesis.json, graph.json, referees.json and optional lean/coverage.json. The manuscript directory contains outline.json, article.json, reading.json, feedback.md, individual reviews, final referees, and paper/main.tex with paper/main.pdf. Use feedback without a section to list targets. Add --live to request a new isolated review of an existing target.

The regression tests use scripted providers. Set PWO_TEX_TEST=1 and PWO_MP_LEAN_TEST=1 to include real PDF compilation, rendering and the deliberate Lean repair case. The default ML regression suite runs alongside these tests.
