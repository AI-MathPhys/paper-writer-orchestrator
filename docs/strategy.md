# When to stop exploring

The strategic review asks whether another discovery would change the central contribution. A project can support an important negative result even when the original prediction failed. Publication tiers are internal scientific targets. No vote estimates acceptance odds.

## Run a review

Use a live mixed ML project with at least one completed generated Python study. For an imported paper, PROJECT is the review output's `research-workspace`. The first command reviews an immutable snapshot. Both review and approved independent theory can run during an experiment.

```sh
python -m pwo strategy PROJECT --live --allow-agy
python -m pwo strategy PROJECT --status
python -m pwo strategy PROJECT --live --allow-agy --apply
python -m pwo strategy PROJECT --live --allow-agy --follow
```

Use `--apply` for one allocation or `--follow` for successive waves. Either can launch an approved self-contained proof while an earlier experiment runs. If a decision also funds data work, the controller defers that work and charges only the dispatched theory against the challenge budget. After the workers finish, follow mode reviews the combined evidence before choosing further studies or consolidation. A scored Python round interrupted during review can resume its panel alongside the proof using the original frozen design and results.

Use `PROJECT/research/PAUSE` to pause strategic discovery between waves. A control receipt prevents the original Python and public-data schedulers from launching competing work. Use `python -m pwo strategy PROJECT --release` to return control after a completed wave. The strategic ledger survives release. Unchanged reviews reuse verified receipts.

To switch a running campaign automatically, run the review first, then use `python -m pwo strategy PROJECT --live --allow-agy --follow --adopt`. The controller requests a pause between studies. It never takes ownership of a user-created pause. An approved theory investigation can begin during handover even if its review arrived after handover started. Mathematical work receives the full scientific text and recorded results frozen at allocation. It writes a proposed argument and independent audits. A new empirical test or a decision to consolidate must wait for outstanding results.

## Keep a revised paper connected

When the original review used a temporary copy, link the working paper once before starting the controller.

```sh
python -m pwo strategy PROJECT --live --allow-agy --paper-root PAPER_DIRECTORY --report review/responses.md
```

The local `PROJECT/review-sources.json` persists this choice. Use a directory containing the complete single-file `paper/main.tex`. All Markdown reports under `verification/` are included. Repeat `--report` for additional scientific summaries inside that directory. Only name material suitable for the three signed-in services. Without an explicit link, an imported review uses the TeX path in its configuration. Native projects use the working paper or the latest paper cycle. A broken link or partial manuscript stops the review. The controller reads the local checkout, so keep that checkout current.

The original review stays frozen. New strategic hearings read the current scientific text, including the supplement, imported measurements, all recorded live study metrics, application results, pilot screens and mathematical proposals with their audits. Repeated copies of a study count once. Each specialist and voter must quote the current manuscript, identify an established result and explain what remains open. The review stores file hashes and counts in `sources.json`. A revision invalidates cached votes even without a new experiment. A change during voting triggers a new hearing before the decision can be used.

## Growing evidence histories

The 520,000-byte budget applies to the scientific JSON delivered in one call. The full hearing remains in `input.json` alongside the original briefs. All cache keys and freshness checks use the complete record. Restarting the same command reuses verified responses and requests only outstanding work.

1. A packet that fits goes through unchanged. For a larger packet, identical JSON values appear once with local references to that copy. The host reconstructs the original and verifies exact equality before sending it.
2. When unique material still exceeds the budget, each assigned model reads older material in separate pages. It must return a matching page ID and a note for every record or fragment. These extra calls use the same provider and role. Strategic readings are cached under `research/strategy/readings/` by content and assignment. The host checks their hashes before reuse.
3. The final decision receives the current manuscript and supplement, new mathematical results, all ballot IDs and the earlier page notes. Very large sets of notes can be combined in further passes. Notes can omit detail. Original records remain available for inspection and the ledger tracks each pass. The controller stops if the essential decision alone cannot fit or a reading cannot be verified.

For compacted reviews, inspect the hearing's `delivery/` directory for the provider, method, original and delivered byte counts, fingerprints and page receipts. The first 32 characters of a page receipt identify its local JSON file. A lossless delivery uses no model summaries.

The first applied review fixes the scientific question, innovation, intended audience and boundaries from the reviewed storyline and author brief. To supply an explicit charter before activation, put these four nonempty text fields in `PROJECT/research-charter.json` with keys `question`, `innovation`, `audience` and `boundaries`. The answer can evolve. Use a fresh campaign for a different research question.

Long Neon requests use several messages in one CLI session. Each intermediate message ends with a distinct receipt code. The orchestrator verifies their order and completeness before accepting the final JSON. The receipts verify delivery. Scientific judgments still require scrutiny.

## How the decision works

* Astra argues for the highest-impact feasible discovery and separately assesses coherence. Opus makes the strongest consolidation case. Neon groups completed studies by mechanism and assesses what each taught us. Each role works from the same evidence without seeing the other briefs.
* Astra, Neon and Opus independently judge the strongest paper supported today. Each provides a tier, scientific rationale, strongest remaining risk, stopping condition and ranked tests worth funding. In selective mode Neon votes at every strategic hearing, including exploration and consolidation decisions. A full Gemini pause retains the two-model panel. Each ballot remains separate. No missing ballot is imputed.
* Each proposed study must name a comparison, feasible input, cheapest decisive test, falsifier and implications of both outcomes. The host excludes repeated directions, spin-offs, distractions and simultaneous variants of a mechanism. The same main table runner handles one study per wave. A separate slot can tackle mathematics, with an Astra extra-high derivation and independent audits by the active scientific panel. A generated proof still requires verification. Public studies use the existing UCI pipeline when a pool is configured.
* Open exploration permits up to five studies and one wildcard. Strong acceptance reduces the ceiling to four and requires two votes for each material test. A coherent spotlight or oral case requires two independent judgments and opens a final challenge of at most five funded studies in total. At most two run in a wave, each needs two votes and a transformative rationale. After exhaustion two judges must identify the same new result to reopen one slot. A restart cannot reset spending. Empty slots remain empty.
* Twelve distinct mechanisms with no high-value insight in the latest six trigger a saturation warning. Repeated applications do not inflate the count. A later breakthrough can update a family's position. This warning has no automatic veto. A majority can find diminishing returns earlier with a scientific justification.
* CONSOLIDATE can start once two judges endorse confirmation of a coherent strong acceptance case. The [closing rule](#closing-discovery) takes precedence over further bets on a mature project. Otherwise a qualifying discovery takes precedence. Confirmation cannot certify submission readiness. WAIT protects pending work. REFRAME records insufficient support for either further investment or consolidation. Operational failure is recorded separately.

## From a split vote to a matched study

In follow mode a committed REFRAME enters reconciliation, including on restart. Astra compares the proposed tests against the latest manuscript, experiments and proof status. It must cover every nominated ID, specify one falsifier and give an explicit stopping rule. A coherent strong acceptance case advances to confirmation directly or after one focused investigation. A weaker case goes back to scientific review with the new evidence. A proof attempt can end OPEN. That status and every contrary audit accompany the handoff.

To require the final attempt on a previously committed, coherent split decision, run

```sh
python -m pwo strategy PROJECT --live --allow-agy --follow --final-investigation --experiments
```

Resume with the same command minus `--final-investigation`. The frozen handoff in `research/strategy/h<decision-id>` records the original choice and reuses validated receipts. Independent reconstruction, conflict repair and Lean work run alongside the transition. They can continue after the benchmark begins.

For a specific empirical hypothesis, use `python -m pwo parallel PROJECT --live --allow-agy --diagnostic hypothesis.json`. Supply a JSON object with six text fields. Use short identifiers for `direction` and `domain`. Describe the comparison in `test`, the alternative in `rival`, its motivation in `why` and a failure criterion in `falsifier`. The controller uses the registered primary table and freezes group predictions before scoring. This command leaves the strategic allocation unchanged. Keep the same test and charter to resume it.

When a measured study needs another review, the panel can correct malformed responses and invalid metric references twice. If review still fails, the controller records the interruption and releases the strategy lock before the proof workers finish. Resume with `--follow` to reuse the frozen design, results and original authorized research update. Include `--retry-stalled` when starting a new verification queue to allow additional attempts on stalled mathematical conflicts and proofs. An already active queue retains its own settings.

Use the project's existing consolidation configuration. Imported projects can supply just the consolidation object in `strategy-confirmation.json` beside the immutable project file. The host only executes a locally registered runner with `--experiments`. An already reviewed package can supply a fixed protocol, its `protocol_hash` from `exploration._hash`, a `reviewed_sources` mapping of all declared source names to SHA-256 digests, and reproduction instructions. Keep the runner and all inputs local and verified. Without this registration the usual planning and code review stages apply.

Inspect `consolidation/report.md` for matched comparisons, replay and review. Missed primary criteria and demands for new evidence return to the research panel with the negative evidence preserved. Implementation and reproduction issues remain visible as REPAIR. Supported studies proceed to the native manuscript cycle or a separate manuscript handoff for an imported review. No imported manuscript is overwritten. Confirmation alone never certifies acceptance or mathematical correctness.

## Verification during exploration

Both `strategy --apply` and `strategy --follow` start two verification queues before starting the next study. A review without either flag is advisory. The worker picks up existing and newly committed DERIVED and REFUTED theory results, including work saved during handover. Experimental jobs and ballots can continue while verification runs. On exit the controller drains work already submitted. Five independent reconstructions and up to twelve proof histories can advance concurrently, with five simultaneous refinement agent calls and two compiler slots. A separate lock in `research/verification` prevents duplicate watchers.

```sh
python -m pwo verify-theory PROJECT --status
python -m pwo verify-theory PROJECT --live --allow-agy
python -m pwo verify-theory PROJECT --live --allow-agy --follow
```

The second command backfills a stopped campaign. Use the last command to attach to a controller started before the automatic queues were available. It follows the strategy lock until the controller exits. A pause marker in `research/verification/PAUSE` stops intake without pausing experiments. Remove that marker and run the backfill command to resume. Interrupted calls can be retried with the same command. Successful receipts are reused.

* Astra first extracts a self-contained problem statement. Neon receives only the model, assumptions and claim. Once the reconstruction is saved, Astra at extra high compares it with the author's argument, checks for drift in the statement and records discrepancies. A match is model evidence only.
* Opus 5.6 at xhigh formalizes the proposed argument separately. Each result has its own proof history under `research/verification/<direction>/<revision>/proof-*/`. The initial `lean-*.json` proposal seeds the loop. Each numbered round stores its draft, compiler result, applicable review and repair. A partial attempt automatically leads to another round.

### Lean verification and repair

Install the paper's `lean/lean-toolchain` pin with elan before starting. The fallback is `leanprover/lean4:v4.36.0`. The worker uses only the installed binary. It never fetches a toolchain, installs packages or executes a proposed Lake project. `pwo/ProofCheck.lean` reads the draft as data and elaborates an allowlisted subset of Lean syntax in a fixed environment. It rejects unsupported syntax, additional imports, user commands and metaprogramming. The default environment uses Std. See [Lean resources](lean-resources.md) for the optional Mathlib profile and existing AI-MathPhys statements. Each compilation has a 420-second deadline.

1. The kernel checks the proposed declarations. The host requires new theorem declarations and accepts only the standard axioms propext, Classical.choice and Quot.sound. Failed attempts go back to Opus with diagnostics.
2. After a successful check Astra at extra high independently compares the definitions, hypotheses and conclusions with the original result. A partial review gives Opus the next specific missing obligation. The best advancing checked draft is retained as `partial.lean` even if the next attempt fails.
3. Only a complete proof with no stated gaps and an EXACT review citing checked theorem names receives VERIFIED and a `checked.lean` artifact. Statement correspondence is model-reviewed. The kernel establishes only the formal propositions. The paper repository and its manuscript coverage ledger remain separate. Review and integrate the checked module there before relying on it for submission.

There is no total round limit. Six consecutive rounds without new checked progress produce STALLED. A mathematical contradiction produces CONFLICT and a service or compiler setup problem produces INTERRUPTED. These statuses and PAUSED all leave the result open. An explicit pause takes effect between attempts. The normal backfill command reuses completed work and retries interrupted calls. After addressing a stall use `python -m pwo verify-theory PROJECT --live --lean-only --retry-stalled` to allow another sequence of attempts. Use `--lean-only --follow` to attach the refinement loop to a pre-upgrade watcher without rerunning Neon. While that watcher is live, the attachment waits for its initial Opus drafts.

## Closing discovery

At strong acceptance or higher, two reviewers who each find the story coherent and returns diminishing can close discovery despite proposing further studies. This requires a previous confirmation, a previous committed diminishing-returns vote, or the low-return family threshold. Pending work takes precedence. Low returns alone cannot close discovery.

For an explicit end to an existing campaign, register the last matched comparison and use `python -m pwo strategy PROJECT --live --allow-agy --follow --experiments --close-exploration`. The controller checks for unfinished work and pins the comparison to the existing allocation. It reuses a completed failed comparison instead of repeating it. The closing decision persists on resume. A complete negative result goes into the consolidation handoff with its original adverse verdict and a requirement to narrow the claim. A technical error or implementation repair remains visible. CONSOLIDATED denotes an evidence handoff, without certifying proofs or paper readiness.

The next review reads completed reports alongside the original provisional result. No verification job changes an earlier claim, spends a discovery slot or counts as a new experiment. An updated question or proposed argument has a different revision. A change to a provider, prompt or compiler target invalidates affected cached calls.

## Inspect the evidence

Read `research/strategy/report.md` and `latest.json` for the latest hearing, `progress.json` for execution, and `control.json` for the applied allocation. Each review directory retains its input, four briefs, individual ballots and decision. Applied work also has a fixed allocation, per-job records and a separate `spinoffs.json` backlog at strategy level. Unfinished studies, unverified notes and failed program implementations cannot contribute completed evidence. A comparison shared across applications counts as a single study. Strategic review uses aggregate scientific evidence and can share that material with the configured signed-in providers. It leaves the paper and prior experiment checkpoints unchanged.
