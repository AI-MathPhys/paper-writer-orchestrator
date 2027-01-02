# Mathematical physics projects

The existing ML commands and unmarked projects keep their original routing. The journal profile is selected once at initialization. It uses the same Git workspace conventions, source import, model drivers, numerical isolation, bibliography records and axiom inspection, with separate research and editorial policies.

## Start here

Run from the repository root with dependencies from requirements.txt. PDF production uses pdfLaTeX, Latin Modern, the AMS packages, TikZ, cleveref, aliascnt, needspace and Poppler. On Debian install texlive-latex-base, texlive-fonts-recommended, texlive-latex-recommended, texlive-latex-extra, texlive-pictures, lmodern and poppler-utils. A Git identity for the machine is unnecessary. The workspace supplies a local identity for its own commits.

```sh
python -m pwo init local/geometry --profile mathematical-physics --venue ATMP --source notes.tex
python -m pwo init local/dynamics --profile mathematical-physics --venue CMP --formalization full --idea "When does an exact invariant persist in the continuum limit?"
```

Use fresh output directories. Sources may be local notes, TeX, PDF, DOCX, supported folders or GitHub URLs. Repeat --source as needed. No measurements are required. Use --example without sources to create an offline teaching paper on either profile. It has a deliberately simple proof and two diagrams. Its role responses are scripted. The real host compiles the manuscript and, when enabled, the Lean declarations.

```sh
python -m pwo init local/example --profile mathematical-physics --venue ATMP --example
python -m pwo run local/example
python -m pwo verify local/example
python -m pwo feedback local/example --section math-1
```

## Live research

For an offline test with substantive quantum-channel calculations, see the [causal stopping example](../examples/quantum-stopping/README.md). It includes independent Kraus-word and interval checks, a private-memory witness and a project brief suitable for CMP exploration.

A live run transmits selected material to the signed-in providers. Check account access and usage before starting. Astra leads the mathematics and outline, Neon proposes computations, Astra at max produces figures and Opus handles formalization when enabled. Neon and Astra coauthor each section in sequence. The Codex-only route uses Astra calls and ends with an advisory assessment. No workflow submits or pushes a paper.

At the evidence and final manuscript stages, Astra, Neon and Opus independently assess every assigned scientific question. Astra uses extra-high effort for rigor. Each report in `referees.json` includes the individual votes and claim assessments. A request for research reopens exploration. A revision request prevents final approval. Focused editorial feedback remains separate.

```sh
python -m pwo intake local/geometry --live --codex-only --assess-only
python -m pwo intake local/geometry --live --codex-only --goal polish
python -m pwo explore local/dynamics --live --allow-agy --rounds 2 --experiments
python -m pwo consolidate local/dynamics --live --allow-agy
python -m pwo run local/dynamics --live --allow-agy --refresh
```

Explicit live goals for imported articles follow the [shared manuscript loop](manuscript-goals.md). Finalization stages edits and rechecks the revised copy. A missing scientific result requires a research goal.

For an existing manuscript, polish or run --review-only returns section-specific feedback in intake/section-reviews.json without altering the source. This path is an editorial review only. Prose extraction is heuristic. Long sections are chunked and source previews are capped at 56,000 characters divided across imported documents. A long or highly technical project may need focused inputs. Model packets are limited to 240 kB. New manuscripts use the shared author template below.

For live citations, populate project.json references and references.lock.json using the existing bibliographic schema. A live `--refresh` verifies the references and can use keywords from the public records to search Crossref, arXiv, HAL, Zenodo and alphaXiv. Set `public_query` to focus the [search](literature-search.md) or use `false` to disable discovery. Metadata does not establish that a reference supports a claim. The scientific referee must check that separately.

## Choosing when to write

In supervised CMP and ATMP runs (`--until-final`), an independent scope editor compares the original question with the claim graph, source coverage, reviewer objections and earlier decisions. When the challenger recommends consolidation, the editor selects one headline and the results needed to support it **before** the evidence panel and outline. The host follows declared dependencies and mathematical cross-references. The panel and writers receive the selected graph. A prose revision retains that selection. The full graph stays in the research checkpoint. Compare `snapshot/scope.json`, `round-1/selected-graph.json` and `round-1/graph.json` inside the snapshot.

When research is reopened, the editor can choose a smaller self-contained paper, propose a decisive test or pause. It sees the claims that were reviewed. An assigned high-impact test and the option to draft a narrower paper take precedence over a whole-graph stall. A new request for unrelated work cannot reset that stall.

* **EXPLORE** protects an already assigned ambitious test. Otherwise the editor must name a concrete obstacle, a next test, what success would change and how to know when to stop. These go to the branches and synthesis. The editor distinguishes progress on the obstacle from extra results elsewhere.
* **DRAFT** freezes the compact claim set and starts the manuscript. Section, figure and scientific reviews still run. Two further passes may repair those claims and the exposition. Any open issue after the second pass pauses work and preserves the latest PDF and reviews. Repeating the same compact command reuses saved drafts.
* **PAUSE** identifies a missing input or an exhausted route when even a narrower paper would be unsupported. Two tests without progress on the core trigger a pause even if the agent keeps changing objections. Continued exploration on the basis of progress requires evidence from the preceding test. Two ordinary manuscript revisions with open edits also trigger a pause. The whole-run stagnation check remains in effect.

Journal fit and scientific validity are separate. The editor retains the ambitious target while a consequential test remains. To recommend a specialist venue it must cite a recorded negative result from a challenger or editor assignment, explain the limitation and name the audience and the result that would justify the higher target. The host checks the test ID and supplies the recorded outcome. An inconclusive attempt or an unverified ID leaves the original target in effect. The relevance of the evidence remains an editorial judgment. The recommendation informs drafting while retaining the mathematical physics template. It does not change the configured venue, submit the article or relax review.

To request a working draft immediately from the latest verified live checkpoint, use the original provider mode.

~~~sh
python -m pwo.mathphys.compact local/project --codex-only
~~~

An optional --context file supplies an attribution string, additional references keyed by citation ID and a required_citations list. This context goes to the writing and review agents. Keep it within the authorized provider scope. The compact draft lives under work/consolidation. Open latest.json for its directory. Read editor.md for the decision, selection.json for selected and archived claims, and each draft-N/decision.json for open issues. A compact draft is separate from the original tagged research snapshots. The Codex-only route can reach ADVISORY_ONLY. A paused draft has outstanding issues.

## Reading public sources

For supervised CMP and ATMP projects, set `public_literature` to true in project.json before the first launch, or create `work/literature/links.json` containing an empty object in an existing workspace. The latter preserves the research checkpoint. Public arXiv identifiers go directly to arXiv. DOI lookups check OpenAlex and Semantic Scholar for open arXiv copies. The host sends only public identifiers and public search terms to the indexes. It excludes private drafts and project notes. No source text is executed. A dedicated Codex reader sees the public text and relevant private review context through the same authorized account as the supervisor.

The links file may pin a preprint for a registered citation key using `{"memory":{"arxiv":"1112.3853"}}`. A manually downloaded public PDF in the same directory needs file (a simple PDF filename), sha256, url and edition in place of arxiv. With search results, the reader can scout up to four missing primary papers. Set `"_discover": false` to skip scouting or `true` to request it even without hits. The host checks new identifiers against public metadata, matches the PDF title and author and checks page evidence before adding supported papers to the cycle bibliography. Suggestions alone carry no evidentiary weight.

The reader needs pdftotext. It prioritizes references named by reviewers, processes up to twelve sources and four batches per document within the first 300 pages, and checks short text anchors on the specified PDF pages. The first research question and reviewer requests are cached for that input set. PDF files and raw receipts stay under work/literature. Check snapshot/source-reviews.json for editions, checksums, page locators and reported limitations. The review packet has a separate size budget and monitor events list omissions. A matching anchor confirms the cited passage exists. Reviewers must still assess the interpretation. Missing material and differences from the published edition must be disclosed.

## Supervised exploration

Use this mode for a real project when repeated model calls have been authorised. Imported documents, mathematical results, figure previews and reviews are sent to the selected providers. Keep the workspace private. Configure formalization in project.json and register a checked bibliography and matching references.lock.json first. Mixed review uses the signed-in Codex, Claude and Antigravity accounts and refreshes the literature metadata. Codex-only mode uses separate sessions of a single provider and preserves the advisory label. It also supports an explicit `--refresh`.

```sh
python -m pwo run local/project --live --codex-only --until-final
python -m pwo.mathphys.supervise local/project --status
```

The first command runs in the foreground. The second can be run in another terminal. Replace `--codex-only` with `--allow-agy` for mixed review. Supervision uses a checkpoint per cycle. Regular bounded runs still use `--rounds`. There is no fixed total round count in supervised mode. The computational branch may run its proposed diagnostic in the isolated worker. Failure is reported and does not count as evidence.

Each supervised exploration runs all nine branches and their separate investigations. Two independent sessions answer different questions.

1. **Can the present argument survive review?** The challenger looks for a proof defect, a prior result that undermines the contribution or a physical assumption that invalidates the headline. Every blocker identifies the affected claim, evidence and required repair. An incomplete synthesis or a confirmed blocker sends the work back to research.
2. **What one result could change the paper?** When the core is ready, the opportunity reviewer compares the current and proposed title, abstract claim or reason for a reader to care. A coherent, feasible, untested change to one of these earns one focused exploration round. A new constant with no interpretive consequence belongs in the follow-up list.

The checkpoint fixes the question, attack, success criterion and falsifier before the focused round begins. All nine branches see that assignment. The challenger assesses it as met, refuted or unresolved. A positive result requires support in the proved claims. If an upgrade fails, synthesis must preserve the strongest supported core and report adverse evidence. A successful attempt cannot buy another optional round. The next idea goes to follow-ups. A genuine scientific defect can always reopen research, including one exposed by the test itself or by the manuscript referees. No round limit applies to these repairs.

When referees reopen a consolidated argument, branches receive the objections, evidence and claim graph. The host removes the archived opportunity and its test from the previous challenge before dispatch. The branches and synthesis assess repairs to the existing paper. Missing sources stay unresolved until the relevant evidence is available.

Inspect `snapshot/round-1/core-review.json`, `opportunity.json` when requested, `challenge.json` and `agenda.json` within the saved cycle. `snapshot/follow-ups.json` records deferred ideas across checkpoints. The extension decision persists through editorial revisions and scientific repairs for the same project inputs. When resuming an older EXPLORE checkpoint with a challenger assignment, the new supervisor evaluates its recorded test once. It never retroactively approves that assignment.

Editorial revisions reuse the consolidated claims and include the preceding draft. A manuscript with no citations cannot finish. Neither outcome submits a manuscript.

The supervisor checks for repeated or alternating proof states and asks whether the latest cycle changed the substance of the argument. A stalled attempt triggers a different approach. Three consecutive unproductive comparisons yield `STALLED`. Genuine progress resets this counter. Use `python -m pwo.mathphys.supervise local/project --codex-only --stagnation 4` to change the threshold. Persistent infrastructure failures are reported separately after retries. A new invocation reuses matching input-bound receipts from the interrupted cycle.

Under `work/monitor/`, the local event log records starts, finishes, cached replies, failures and decisions. The status command rebuilds `status.md`, `status.json` and `calls.csv`. The reports distinguish exploration rounds from editorial cycles, show overlapping call durations and record the actual model route and agent assignments. Elapsed time starts with the first launch and includes interruptions. Per-agent durations can add up to more than elapsed time. Review the hashed cycle snapshots for full derivations and the manuscript. Re-running a model call after a formatting problem counts as another call, while reading a cached answer does not.

## Article layout

Both journals use the [author template](../profiles/mathematical-physics/article.tex). The renderer fills its fields and writes a single self-contained main.tex. The layout uses 11-point article, Latin Modern, 1.02-inch margins, a bold title, no date, an abstract, keywords and blue links. Results share a counter within each section. Display equations have their own section-based counter. The inline bibliography follows any appendices. This is a working manuscript layout. Check the publisher's requirements before submission.

The default byline is empty. To reproduce the author and correspondence block, add a top-level field like this to project.json before starting a project.

~~~json
"byline": {"author": "Example Author", "correspondence": "author@example.org"}
~~~

Omit correspondence to print just the name. The renderer reads these plain text fields locally. The byline appears in the project configuration and output files and can be visible on a rendered page sent for figure review. The template supplies no identities, manuscript-specific notation, verification claims or repository URLs.

The [AI use statement](publication-statements.md) follows the main argument, before references and appendices. In [Grand Tensor AI mode](publication-statements.md#grand-tensor-ai), the disclosure and research record occupy the same position. Link the independent AI referee reports there. Verification files stay in the project, and Lean checking works independently of the printed statement. A legacy verification_note is ignored.

## Writing and review

Read the [article sample](mathphys-sample.md) and [proof placement and page guidance](section-budgets.md#cmp-and-atmp). [ATMP](../profiles/mathematical-physics/ATMP.md) and [CMP](../profiles/mathematical-physics/CMP.md) share a [section guide](../profiles/mathematical-physics/writing.md). The introduction starts with the wider question and explains the obstruction, earlier approaches and the main advance before introducing machinery. The planner chooses keywords, identifies the central proofs and explains how the sections depend on one another. Four mathematical sections are a starting point. There is no ML page target, checklist, compulsory simulation, graphical abstract or application count.

Each writing session receives its own task and the purposes of adjacent sections. Writers can place a numbered subsection with {{subsection:Conservation along an orbit}} or a run-in heading with {{paragraph:Scope and outlook.}} as a separate paragraph string. The renderer inserts consolidated statements and proofs at their exact markers. Prose must lead into and follow each heading and result. A local reviewer checks the reasoning and interpretation at these transitions. Several appendices trigger a separately reviewed guide.

The writer of Interpretation and discussion receives the actual introduction and each mathematical section's closing paragraph. For a short paper the outline may justify integrating that discussion into the final mathematical section. The abstract comes last. A blind reader sees only the opening. The alignment reviewer compares that reading to the claims and closing interpretation and checks the actual prose on both sides of each section break. Required edits return through the existing revision cycle. Use the feedback command with --section alignment, --section conclusion or --section appendix-guide when those targets are present.

The director selects up to three useful local illustrations. Each receives a maker and a visual reviewer. The host renders vector drawings from validated coordinates, curves, regions, arrows and labels, checks the actual figure pages and allows one repair pass. A zero-figure article is valid. The trusted renderer supports common inline and display mathematics and keyed citations. It rejects arbitrary TeX programs, unregistered commands and free-form environments.

## v0.16 · Research rounds

Each ordinary exploratory round runs nine [research lenses](../profiles/mathematical-physics/research.md). Separate investigators challenge the proposals and rank them for impact and fit. A mature manuscript can start with the counterexample, alternative proof and literature checks. A synthesis agent preserves unresolved alternatives and proposes a dependency graph. Speculative inputs cannot silently become premises of a proved result. A rigorous main result is required to enter automated drafting. Physics assumptions are explicit.

Numerical diagnostics are optional. With --experiments the computational branch may propose a self-contained JavaScript diagnostic for the bounded numerical worker. A deterministic replay is mandatory. Numerical observations never become proofs. Without the flag, proposals remain unexecuted. For an existing journal cycle, iterate --autonomous also enables diagnostics and stops before writing.

Research objections return to exploration with the prior claim graph, objections and earlier directions. The default is three rounds per invocation, up to 24. An unresolved issue saves EXPLORE. An early stop can yield SCREENED or CONSOLIDATED. The mixed workflow can reach READY_FOR_AUTHOR_REVIEW only after independent scientific and editorial checks. Author review remains necessary. Repeating a failed command with unchanged inputs reuses matching role receipts. A cycle with REVISE reuses the claims and carries the outstanding changes into the next writing pass.

## v0.17 · Optional Lean

New CMP and ATMP projects default to `off`. Dependency checks, counterexample searches and mathematical reviews remain active. Enable Lean at initialization with `--formalization full`. Existing workspaces retain their `formalization` setting in `project.json`. Pass `--no-lean` to explore, consolidate or run to skip Lean for one invocation. Off mode leaves any earlier proof repository untouched.

Full mode needs elan and the pinned leanprover/lean4:v4.37.1 toolchain. It maintains a separate local Git and Lake project in formalization/. The architect proposes a type, the formalizer supplies a proof term, and a debugger can try twice after failure. Lean checks the term and reports axioms. An independent reviewer compares the checked declaration to the mathematical claim. An affected downstream statement gets a new revision fingerprint whenever a dependency changes. The host rebuilds checked declarations, records retired results and excludes blocked or mismatched claims. Unresolved rigorous items produce LEAN_PENDING before drafting.

Automatic checking currently supports single-line pure terms over Lean Std. It excludes arbitrary model-authored imports, tactic scripts and custom metaprograms. Deep library-dependent constructions can require additional manual work. The separate existing formalize command remains available for a trusted custom Lake project. It does not automatically clear this profile's gate. Definitions, physical assumptions, conjectures and heuristics are recorded as context. Formal claims are only as faithful as their translation. The equivalence check is a model assessment, not a kernel proof of correspondence with prose.

## Inspect an outcome

Open cycles/0001/snapshot/decision.json for the verdict and round number. Within round-N inspect branches.json, synthesis.json, graph.json, referees.json and optional lean/coverage.json. The manuscript directory contains outline.json, article.json, reading.json, feedback.md, individual reviews, final referees, and paper/main.tex with paper/main.pdf. Use feedback without a section to list targets. Add --live to request a new isolated review of an existing target.

The regression tests use scripted providers. Set PWO_TEX_TEST=1 and PWO_MP_LEAN_TEST=1 to include real PDF compilation, rendering and the deliberate Lean repair case. The default ML regression suite runs alongside these tests.
