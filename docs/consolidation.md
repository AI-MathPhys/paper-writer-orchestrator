# From an exploratory result to a defensible paper

An exploratory test can show why a question matters. Consolidation asks whether the answer survives the same conditions across tasks. It starts before the team drafts sections or polishes figures.

## Manuscript language across tracks

The [academic tone rule](../writing/TONE.md) applies to machine learning, mathematical physics and Nature Portfolio papers. Keep questions in research plans and reviewer prompts. During consolidation, express each purpose, limitation or open problem in declarative prose. Apply the same rule to imported passages, proofs, supplementary material and every label, heading and caption in the artwork.

Writers and visual reviewers check the wording in context. The final manuscript check also flags common direct questions in the assembled LaTeX and generated figure text for editorial revision. Preserve literal source material and mathematical notation. A wording correction alone requires no new research.

## Choosing the next state

A normal mixed-model `run` starts consolidation on the first ADVANCE from exploration. If the project has a `consolidation` section, NEEDS_EVIDENCE can also start the study. This lets the team collect missing evidence while the contribution is still provisional. An active exploration round continues as usual. For a deliberate study of a saved question, run `consolidate` after `explore`. Neither standalone command writes the paper.

| State | What happens next |
|---|---|
| PLANNING | Three independent planners specify controls, tasks, baselines, ablations and the minimum result that would matter. Gemini Neon reconciles them into a protocol and reviews the implementation. |
| NEEDS_CODE | Inspect the proposed source files and reproduction instructions. Adopt reviewed changes in the dedicated project and register the actual runner and sources. |
| READY_TO_RUN | The protocol is frozen. The next authorized invocation can start the grid. |
| RUNNING | The host evaluates every registered method on each matched benchmark, split and seed. A batch limit saves progress. |
| BLOCKED | A command failed or produced an invalid job. Resolve the execution issue and resume. No incomplete comparison can go to review. |
| REPRODUCIBILITY | Repeat the first job of each benchmark and compare every score against the declared absolute tolerance. |
| ANALYSIS | Compute method means, paired gains, their spread and direction counts. Apply the prespecified statistical procedure when appropriate. |
| REVIEWING | Astra, Neon and Opus independently review the full suite, code assessment, assumptions, contrary evidence and replay. |
| REPAIR | Correct the design, implementation or reproducibility issue. An unchanged study keeps its decision. |
| RETURN_TO_EXPLORATION | A primary criterion failed or the reviewer found the claim inadequate. The next exploration receives the measurements, objections and research tasks. The unchanged failed study cannot advance. |
| REASSESS | The measured evidence returns to the lightweight panel. Only a new ADVANCE on the same question can start normal drafting. |

A normal invocation returns at the study checkpoint. Repeat `run` for the next research decision. The existing `--full` override explicitly bypasses both research stages. Resume and review-only workflows for existing articles remain separate.

## Try the offline example

Run from the orchestrator checkout.

```sh
python -m pwo init local/demo
python -m pwo explore local/demo --rounds 5
python -m pwo consolidate local/demo --batch-size 7
python -m pwo consolidate local/demo
```

The [example runner](../examples/consolidation/runner.py) generates independent synthetic training and evaluation draws for two classification tasks. It compares a centroid classifier with a majority baseline and an ablation that masks the informative features. The [protocol](../examples/consolidation/protocol.json) specifies ten draws and three training subsamples per draw. The host performs 60 matched jobs and two replay checks. The teaching example deliberately returns to exploration. These classification results say nothing about the DAG-Cert project that provided the initial question. They never enter that paper’s evidence.

## Set up a live study

The mixed team uses Astra, Neon and Opus for independent experimental plans. Neon prepares the protocol and code. Each model reviews the completed study in a fresh session. A methodological repair takes priority over interpreting the evidence. A request to reopen research prevents advancement. The Codex-only advisory profile has no benchmark execution route.

Add a `consolidation` object to the dedicated workspace's `project.json`. An empty object is enough to ask the agents for a proposal. For an existing implementation the following fragment illustrates the registration format.

```json
{
  "consolidation": {
    "scope": "Compare both tasks at equal tuning budget. Include the nearest baseline and remove the acquisition rule separately.",
    "sources": ["runner.py", "src/methods.py", "tests/test_runner.py", "requirements.txt"],
    "runner": ["python", "runner.py"],
    "replay_tolerance": 0
  }
}
```

Only list non-secret, reviewable source files. Neon receives their contents. The runner command itself stays local. Each declared file must be inside the workspace and at most 120 kB. The total model packet also has a size limit. Include the data version, preprocessing and QC, split construction, dependencies, failure policy, hardware constraints and test instructions. Store the data used for the study under `inputs/` or pin external versions in the configuration. The host can detect changes only to inputs, settings and declared sources.

Optionally set `consolidation.protocol` to an object with the same fields as the [example](../examples/consolidation/protocol.json). The agent cannot alter a supplied protocol. Otherwise the agent generates one from the three plans. Use short lowercase identifiers. All methods and ablations run across the entire benchmark grid. Each benchmark specifies its task, dataset, source, metric and whether higher or lower values are better. Set `target` to the primary comparator's ID and `margin` to the minimum mean gain in the original metric units. At least one benchmark must have a primary target. Use an empty target for a secondary benchmark. Supply a scientific reason when no ablation applies.

For real applications, set `consolidation.real_world` to a mapping from each eligible benchmark ID to the actual decision being evaluated. The application reviewer assesses those comparisons alongside the original registered studies. Synthetic tests do not qualify. Automatic drafting still requires accepted comparisons in at least two distinct real applications and a positive review of their contribution. Multiple conditions for one use case count once.

```sh
python -m pwo explore local/pilot --live --allow-agy --rounds 3
python -m pwo consolidate local/pilot --live --allow-agy
python -m pwo consolidate local/pilot --live --allow-agy --experiments --batch-size 20
python -m pwo consolidate local/pilot --live --allow-agy --experiments
python -m pwo run local/pilot --live --allow-agy
```

The planning call saves a separate package for review. Only the registered command runs with `--experiments`, using the local account and the dedicated workspace as its working directory. Model-generated files are staged under `package/proposed/`. The host never installs or executes them. The registered runner is responsible for implementing the protocol faithfully. The exploratory `experiment_commands` list remains available through `explore --experiments`.

### Runner interface

The host appends the absolute paths of a request file and a new result file to the trusted argument vector. The request contains `protocol` plus `job`. A runner must return the identical job and exactly one finite score per method, including every baseline and ablation. For example, a single job using the teaching protocol might return the following illustrative values.

```json
{
  "job": {"id": "job-00000", "benchmark": "axis", "split": "draw0", "seed": 11},
  "scores": {"centroid": 0.8, "majority": 0.5, "without_signal": 0.49}
}
```

Apply identical data partitions, preprocessing rules and resource budgets. Define how to score legitimate algorithmic failures before starting. An infrastructure error should stop the job. The host rejects missing methods, duplicate or mismatched jobs and nonfinite scores. Changing source files, configuration or input data starts a separate study. Retain previous studies and explain any design changes.

### Interpreting uncertainty

Use `unit` to choose the independent replication dimension. With `split`, average seed repetitions within each split before comparing the paired scores. With `seed`, average over the fixed splits for each seed. Random seeds alone do not establish generalization across new datasets. Overlapping cross-validation folds can be dependent. Use `descriptive` when the independence assumption cannot be defended, and explain the limitation in `rationale`.

For `paired-sign`, the host computes exact two-sided sign tests, drops tied differences and applies Holm adjustment across all benchmark and comparator pairs. A primary comparison must exceed its prespecified practical margin and show more wins than losses with adjusted p at most 0.05. The test addresses directional consistency. It does not test the mean gain against the margin. A design where even unanimous signs cannot pass the first Holm cutoff returns for repair before execution. Never extend a completed study merely to obtain a smaller p value. A useful failure can motivate a different claim in exploration.

### Inspect and reproduce

Read `consolidation/report.md` and `consolidation/latest.json`. The linked study folder preserves the plans, evaluated source copies, proposed revisions, protocol, per-job receipts, replay, analysis and independent review. Resume uses the same evidence and provider profile. The manuscript snapshot includes the exact scores and protocol. The renderer binds each number to the ledger and places full comparisons in the appendix for independent table review.
