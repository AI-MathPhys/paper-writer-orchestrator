# Resume an existing paper

An explicit live goal sets the limits of the editor's authority across machine learning, mathematical physics and Nature Portfolio. Use the dedicated workspace created by intake. No new import is needed to change the goal.

```sh
python -m pwo intake local/paper --source manuscript.tex --profile nature-portfolio
python -m pwo run local/paper --live --goal auto --allow-agy --rounds 8
python -m pwo verify local/paper --goals
```

The mixed profile uses Astra for scientific direction and revision and Opus for independent checks. The retrospective uses the configured panel. Pass `--allow-agy` only when Gemini is authorized. Omit that flag when Gemini is paused locally. With `--codex-only`, separate calls provide an advisory assessment from one model family.

| Goal | Authority and stopping condition |
|---|---|
| `auto` | Start from the saved assessment, available studies and manuscript. Choose one consequential test or core repair at a time. Consolidate when the claim is defensible. A substantive finding during review can reopen research. An editorial objection returns to revision and another review. |
| `explore` | Test ambitious claims, perform critical checks and record negative results. Stop at a recommendation to consolidate. Leave the text unchanged. |
| `consolidate` | Review prior work and confirm the existing claim. Allow targeted scientific repairs. Defer optional extensions. Stop before drafting. |
| `finalize` | Review the manuscript, stage scoped prose corrections, verify protected content and review the updated copy. A missing result returns `NEEDS_EVIDENCE`. No experiment or new derivation runs. |
| `--review-only` | Produce feedback and stop. With `--goal finalize` this runs just the review step. Used alone on journal workspaces it retains the original track-specific review command. |

Explicit goals also work with live `init` and `intake`. Unflagged workflows, original `plan` and `polish` actions and assessment-only intake keep their existing routes. For the shared loop supply one complete TeX manuscript with a flattened body, or a text export with an abstract. Put background literature in `--notes`. Use the native workflows for ideas, partial evidence, or an orchestrator-generated project. A PDF or Word import produces a text working copy. Changes to layout, proofs, citations, data or figures require separate verification.

## Checkpoints and outcomes

A step is a studied question, a consolidation, a review, or a revision. The default allowance is eight steps. `run --rounds N` permits 1–24 steps per invocation. At `BUDGET_PAUSE`, repeat the same command with the same study file. This continues at the next step. It does not change the scientific decision. A completed command reuses its outcome. A new goal starts from the latest candidate for those inputs. Studies retain their input digest. A new study file with changed contents allows another attempt.

Each numbered directory in `research/goals/` has a summary, call timings, a candidate, and a seal covering its files and the preceding checkpoint. `verify --goals` checks this local chain for changes. Existing tagged cycles and imported files stay intact. The local research archive collects the scientific records. Review them for privacy before any public export.

`BLOCKED` records a dependency. `STALLED` records repeated work or a correction that could not safely be made. `TEXT_REVIEWED` covers the current text only. Rendering, figure inspection, release checks, applicable formal verification and author approval still apply. No goal publishes a paper or runs shell commands from the manuscript.

## Uncertainty in numerical studies

The reviewer receives aggregate results. When the worker returns at least 100 replicates, `draw_summary` reports the 2.5th, 50th and 97.5th percentiles and fraction above zero for each varying metric. Keep the original estimate in a separate constant column. A percentile bootstrap interval requires a valid resampling design. The `approximate_95` field describes the Monte Carlo precision of the mean. Individual replicate rows remain local.

## Public studies before a manuscript exists

With a live `auto` or `explore` goal, the initial ML research plan can request a first public pilot even when there are no registered observations. During ML exploration, one active branch can take a public request through analysis per round. A registered ID pins the source. Otherwise the source name guides catalogue discovery. The synthesis and reviewers see the pilot audit separately from registered measurements.

In mathematical physics the computational branch can request the same test. Its result can challenge an assumption or illustrate a phenomenon. A proof is still required for a theorem. In Nature Portfolio the reconciler can select a public study for a feasible, high-value pilot or a core repair. These journal routes also support the existing numerical execution flags. A failed public study records a failure and cannot silently turn into simulated evidence.

The initial ML plan stores its audit beside the plan under `public-study/`. ML exploration keeps records in `exploration/public-studies/`. Journal projects keep them in the round's `public-study/` folder. Planning and assessment alone do not initiate a study.

## Public research data

On all three tracks the editor can request a public study under `auto` or `explore`, and when repairing an existing claim under `consolidate`. No additional download flag is needed. `finalize` and review-only invocations never enter the acquisition path. A model proposes a scientific test, catalogue terms and optional numeric IDs. The host searches the [public catalogue](branch-pool.md) and any project `datasets` entries. Setting `public_query` to false disables UCI discovery. Only registered sources remain available in that case.

The editor must state a falsifiable criterion. A separate ranking call checks the sampling unit, coverage, reuse terms and split. The host derives URLs from verified UCI records or the project catalogue. It rejects agent-supplied URLs, redirects, unknown hosts and credentials. Downloads use the existing shared 100 GB cache and ledger. The worker remains offline. The model selects one numeric member by inventory index. The reader preserves its inferred columns or transformations and supplies at most 64 numeric fields and 12 MB of serialized local observations as `data.public_sample`.

Inspect `source.json`, `protocol.json` and the replayed diagnostic in the numbered checkpoint. The protocol records labels, missing values, source terms, digest and transformations. A missing source or unusable table records a blocker. Only an executed and reviewed calculation contributes findings. Public-data access does not authorize device reservations, deployments, cloud spending or physical experiments.

## Optional local studies

Pass `--study-data path/to/tables.json` to a single live research goal. Keep this file outside the public archive. Use small, approved numeric summaries. For example,

```json
{"study":{"description":"One row per site. Both losses use the frozen split.",
          "rows":[{"baseline":0.6,"model":0.4},{"baseline":0.2,"model":0.3}]}}
```

Use matching numeric columns with explicit nulls. Table names, column names, descriptions, row counts, file digest, generated programs and summary statistics can enter model prompts. Local rows are supplied only to the disposable JavaScript worker. The worker replays the program with the same seed, checks the output schema and calculates aggregates. Derived statistics may still disclose sensitive information, especially for small groups. Use only data approved for this purpose. A reproduced calculation does not establish statistical independence or validate the inference. The reviewer checks the design, evidence, limitations and predeclared success criterion.
