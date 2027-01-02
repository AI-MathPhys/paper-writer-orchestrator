# Run public-data studies alongside the main experiment

For a single public diagnostic, all three tracks can [request a dataset during research](manuscript-goals.md#public-studies-before-a-manuscript-exists). The host uses the same source checks, cache and shared 100 GB allowance. No separate pool or Python guest is needed for a small numeric table.

Use a branch pool when one scientific question has several plausible applications and the data still need to be found. A pool can start while a primary Python experiment is running. It uses its own lock and directories. The primary study keeps its original inputs through scoring.

## Set up the pool

Install the [offline Python guest](python-research.md#install-the-optional-guest-once) and sign into the configured Astra, Neon and Opus CLIs. For the optional one-bit screen install NumPy and SciPy in the host environment too, with `python -m pip install "numpy>=1.26,<3" "scipy>=1.12,<2"`.

Put `branch-pool.json` at the project root, or in `OUTPUT/research-workspace` for an imported manuscript review. Set `target` to an integer from 3 through 5. The primary campaign runs separately. Three slots plus one primary study give four concurrent investigations. To allow the agent to choose all starting domains use an empty `leads` list.

```json
{
  "target": 3,
  "question": "When does the best measurement change if a forecast can use it only occasionally?",
  "protocol": "one_bit",
  "leads": [
    {
      "id": "traffic",
      "domain": "traffic_forecasting",
      "proposal": "Predict next-hour volume. Compare recent local counts with weather at half access against a refitted full-access design.",
      "scope": "Use exact hourly lags, hold out future weeks and exclude ambiguous timestamps."
    },
    {
      "id": "industrial",
      "domain": "equipment_diagnosis",
      "proposal": "Compare optional pressure and vibration measurements for classifying valve condition at quarter access.",
      "scope": "Separate operating regimes and identify whether the data come from only one rig."
    },
    {
      "id": "sensors",
      "domain": "air_monitoring",
      "proposal": "Test whether one of several sensors can improve estimation of a reference concentration at three-quarter access.",
      "scope": "Use a time gap and measure the effect of seasonal drift."
    }
  ]
}
```

Run these commands from the orchestrator checkout. Use a separate terminal for the status command.

```sh
python -m pwo branches PROJECT --live --allow-agy
python -m pwo branches PROJECT --status
```

The live command consumes provider capacity and may continue indefinitely. It can share research questions, source descriptions, schemas, programs, audit findings and aggregate results with the configured providers. Public archive files and prepared records stay local. The `--status` command does no research or authentication.

## What each worker does

1. Astra proposes search terms and UCI IDs. The host verifies the catalogue entry, DOI, direct archive and displayed license. Opus ranks viable records and describes the strongest defensible test. If no source fits, the worker records the limitation. The host never follows a model-supplied download link.
2. The shared public cache tracks completed and interrupted archive downloads against its decimal 100 GB limit. The reader accepts bounded delimited files and numeric matrices, including supported ZIP and gzip members. It reads entries in memory. Unsupported archives, restricted access and large tables can leave a lead untested. Check each source's recorded reuse terms before publication.
3. Neon proposes a numeric transform and split. The host separates raw rows by time, order with an optional gap, or deterministic group assignment before fitting in the guest. Development failures and Opus's audit can trigger up to three preprocessing attempts in total. The host freezes the chosen transform, split hashes, fit, runtime and audit before transforming evaluation data. It rejects invented or repeated row IDs, shared blocks and inconsistent schemas. Temporal ordering, the meaning of each block and feature availability still need scientific scrutiny.
4. The default `general` protocol goes directly to experiment design. The optional `one_bit` protocol first compares a budget-specific choice of one binary measurement with adaptive refitting over full-access minimizers and uniform querying. It reports reductions in worst-class error and the change in mean error relative to the free prediction. A mean-error increase above one percentage point breaches the guard. Purchase rates are matched in expectation using the evaluation batch's unlabeled state frequencies. The paired block resampling ranges are descriptive. Costs represent access to information.
5. Astra, Neon and Opus propose independent designs. Neon implements a new Python experiment, Opus audits it, and the guest checks the fit and replays scoring. All three models assess the measured result. A reused holdout makes these follow-ups exploratory. Independent confirmation is still required.

## Keeping track of live work

`research/branches/status.json` records the scheduler heartbeat, active branches, queue, and each worker's stage. If the heartbeat is more than a minute old the status command reports `STALE` and lists the previously active IDs separately. A planning stage can already have provisional screen metrics. Only `COMPLETE` means the new experiment and all three reviews finished.

The reserve planner proposes distinct high-value domains using prior proposals, reviewer suggestions and recent outcomes. A queued idea has no worker until a slot opens. A branch can be parked or interrupted without cancelling its siblings. The pool can run below target while waiting for a replacement. It reports `EXHAUSTED` when no further worthwhile lead is available. Provider errors are interruptions. The pool never counts the reserve planner as a study.

The pool writes measured results to `research/branches/evidence.json` and appends a compact summary to `research-update.json` for subsequent primary decisions when space permits. It preserves earlier sources, suggestions and the user summary. Inspect each branch's `state.json`, source directory and `completed.json` for provenance. Keep the workspace private, as it includes local data, provider responses and experimental code.

Create `research/branches/PAUSE` to drain workers without starting replacements. The shared `research/PAUSE` also pauses the main campaign between studies. To resume, remove the relevant marker and rerun the live command. Use `--retry` to reopen interrupted leads from verified receipts. Use `--once` to drain the current queue without recruiting more leads. Keep the question, protocol and seed leads unchanged when resuming.
