# Python research after a scientific pivot

The mixed ML loop can write a new Python program when the registered catalogue runs out. This also works for a saved imported review. Each new experiment consumes one round, including a fresh registered measurement. Verified receipts do not consume a round. A decision to consolidate still requires independent confirmation. The host never runs generated source with the account's native Python interpreter.

## Install the optional guest once

From the checkout, use the same virtual environment as the orchestrator. The setup step uses npm and downloads pinned packages into the active Python environment. It needs internet access. Study execution uses local files.

```sh
python -m pip install -r requirements.txt
python -m pwo.python_guest
python -m unittest discover -s tests -p test_python_guest.py
```

The worker runs CPython 3.13 with NumPy and SciPy under Pyodide 0.29.3 in a fresh Deno process per call. It gets only the numeric job on standard input and read permission for the checksum-verified runtime. Its temporary environment omits provider credentials. Deno denies writes, network, OS environment, subprocesses, FFI and system information. The host limits time, resident memory and output size. These are process and runtime controls. Use a separate machine or VM for higher-risk workloads. The guest cannot install packages, fetch data or use the GPU. Trusted local runners retain native access only when expressly authorized.

## Provide data

For an imported review use `OUTPUT/research-workspace/`. For a normal cycle use the project root. Place a finite numeric JSON table named `study-data.json` there, at most 32 MB. Each row contains a split, an integer group ID and one or more numeric columns. Use 0 for development and 1 for evaluation. Include both splits for each group and at least two development examples for the first group. Preassign IDs, remove duplicates and handle correlated samples before splitting. The host checks structure and coverage. It cannot infer which samples are independent.

Add `python-study.json` in the same directory.

```json
{
  "schema": "Rows after split removal are [group, label, prediction, observed_response]. Describe all units and codes here.",
  "brief": "Test the strongest unresolved scientific question under a matched budget.",
  "data_sha256": "replace with the SHA-256 of study-data.json"
}
```

The planner gets the schema, research brief, prior protocols, outcomes and actual review feedback. It receives no raw table. The scientific panel gets per-group metrics and aggregate measurements, so only use outputs you can share with the configured providers. Keep identifying information out of group IDs and metadata. When no table is pinned and an archive is required, the loop records `NEEDS_EVIDENCE`. A simulation-only study may use host-supplied group IDs when no archive is required.

## Resume

```sh
python -m pwo review-tex REVIEW.json OUTPUT --resume --live --allow-agy --local-runners
python -m pwo iterate PROJECT --live --allow-agy --local-runners
```

These commands [continue automatically](continuous-research.md) while there are promising experiments. Add `--rounds 2` for a two-study limit. Use the first form for an imported review and the second for a frozen project. Only pass `--local-runners` for trusted native programs. Add `--registered-only` to stop after that catalogue. A live mixed import with a pinned Python table can omit `--local-runners` and skip native execution altogether. An advisory Codex-only profile never starts the mixed Python loop. Other publication tracks keep their own research workflows.

## What happens

For offline replay, run `python -m pwo replay-study PROJECT 1 --python` from the checkout. For an imported review, substitute `OUTPUT/research-workspace` for PROJECT. This refits the frozen source and checks every evaluation row in fresh guests without provider calls.

Astra, Neon and Fable propose tests. Neon specifies a falsifiable design and writes a new module containing `fit(data, seed)` and `score(state, data)`. The pilot splits a single development group, then Fable checks the program against the plan. A failed pilot, blocked audit or failed development fit returns diagnostics to Neon for up to four implementations. The full development fit must replay. The host freezes the module, seed, audit, table and learned state before scoring. Evaluation runs twice in separate processes. Scores must match and include exactly the planned finite metrics for every group. The guest is never given held-out rows during code repair.

Fable checks the prediction. Three models assess novelty, theory and empirical evidence independently. The next round uses their objections and the measured result. A prior holdout becomes exploratory once its results have informed another design. Acquire separate evidence before presenting an improvement as confirmed.

After a catalogue handoff, `research/report.md` and `research/latest.json` show the scheduler outcome. The original native checkpoint is preserved under `catalogue` for verification. Read `research/python/report.md` and `research/python/latest.json` for the Python assessment. The campaign directory contains the proposed designs, source, development attempts, audit, frozen state, group rows and all votes. The host checks hashes on resume and before handing measurements to the paper cycle. A changed archive or protocol starts a distinct campaign. A saved paper verdict is never rewritten by an exploratory result.
