# Autonomous experiments during exploration and after scientific review

Before the first draft, the [oral opportunity reviewer](exploration-and-lean.md#testing-the-strongest-claim) can select a numerical pilot that tests the strongest unproven claim. The same planner, implementation agent, isolated runtime and code audit also support new experiments after a `PIVOT_TO_RESEARCH` decision. You can start with no study catalogue. Previously verified measurements from registered studies on the same paper inform the new designs.

Early pilots stay under `exploration/pilots/`. Each selected test gets a frozen protocol and seed. The next round reads the measured outcome and limitations, including negative findings. Pilot results inform the research direction and require independent confirmation before they can support the paper. When the open question calls for archived observations and no numeric table is available after a pivot, the host records `research/automatic/evidence-request.json` and retains the question for further work. Synthetic results cannot answer a request for real data.

## Start a campaign

Install the dependencies in the same Python environment used for the paper. Mixed live ML cycles and imported manuscript reviews automatically dispatch scientific pivots to bounded numerical research. Use `--stop-after-review` to stop before research. Reduced advisory reviews and `run --review-only` preserve their original scope by default. The explicit flags below also enable pre-draft pilots.

```sh
python -m pip install -r requirements.txt
python -m pwo run local/paper --live --allow-agy --auto-research --autonomous --rounds 2
```

To continue a frozen rejection use the same review profile as the original cycle. Choose one of these commands.

```sh
python -m pwo iterate local/paper --live --allow-agy --autonomous --rounds 2
python -m pwo iterate local/advisory --live --codex-only --autonomous --rounds 2
```

A round here means **one new study**, with a new prediction, program, pilot, code audit, main run, result critique and scientific review. Remove `--rounds 2` above for [ongoing mixed ML research](continuous-research.md) after a pivot. An explicit limit accepts 1–24 studies. The mixed team consults all three model families for planning. Neon implements and Fable audits the program. Astra, Neon and Fable each assess novelty, theory and empirical evidence. All nine judgments must support consolidation. The explicit Codex-only profile uses separate Astra calls for each role. It cannot authorize confirmation. Neither profile approves a paper or changes its recorded decision. Time and model usage depend on the number of studies, repairs and consultations.

A second invocation continues from the last completed round. It consumes the previous panel's next tests and the earlier measurements, critiques and failed predictions. A unanimous oral case can lead to independent confirmation or provider review. Below the breadth goal, every panelist must also justify stopping early. The invocation otherwise pauses at the requested budget and preserves its progress. Passing only formatting or administrative feedback to this loop does not start a study.

## Explore across systems

Aim for 24 distinct systems serving one scientific question. To authorize a larger batch after a scientific pivot, use the same profile as the original cycle.

```sh
python -m pwo iterate local/paper --live --allow-agy --autonomous --rounds 24
```

The planner names the system and comparison before generating code. Its next packet includes the history, failed predictions and gaps. The progress report distinguishes completed studies, unique systems, and unique system and comparison pairs. A repeated comparison adds no breadth. Counts depend on stable identifiers. Reviewers should challenge cosmetic changes, aliases or irrelevant systems. Older unlabelled studies stay available without inflating these counts.

A mature body of evidence, a direction that would break the story, or a demonstrated technical limit can justify stopping early. Hitting the goal never establishes scientific readiness by itself. Only verified comparisons in real use cases can satisfy the separate two-application requirement. Pure simulations and proposals never count toward it.

## What the agents can run

The implementation is a complete synchronous JavaScript function. It can create simulations, implement unfamiliar estimators or algorithms, test counterexamples, and evaluate local numerical data. It receives a count, a seed, uniform and standard normal generators, and optionally a numeric table. It returns one row per replicate with the declared measurements. The host computes column means, Monte Carlo standard errors, marginal normal intervals and exact one-sided binomial upper limits for binary observations. A paired comparison needs a difference column. A zero count is not proof that risk is zero. Statistical assumptions, the independence of rows and the scientific meaning of each column require review.

A tiny deterministic replay checks interface compliance. The planner's question, protocol, baseline, predictions, falsifiers and metric names are fixed before coding. A separate reviewer reads the source before the main run. Up to three implementation attempts are permitted. Rejected programs and pilot failures remain in the study record.

If those attempts fail and an audit identified a contradictory sanity check, a separate referee may explain and correct the check before observations. The referee can reuse a pilot-compatible candidate, with a host wrapper for consecutive row seeds when required. The host retains the original check, the correction and its rationale. It preserves the original protocol, measurements and rejection criteria. A fresh pilot and independent audit must approve the corrected implementation. Otherwise the study stops without measurements.

For a consecutive seed schedule, an additional host repair can independently initialize the middle replicate and check every metric exactly. A fresh audit is required before using this adapter. The checked row enters the analysis once. A mismatch rejects the trial.

The final seed and program are recorded before the full trial. The host saves raw rows before asking for interpretation. Interrupted reviews can resume without rerunning already recorded experiments. No pilot estimate is combined with the main evidence.

The worker uses [MiniRacer's V8 isolate](https://bpcreech.com/PyMiniRacer/architecture/) in a disposable Python process. The guest has no provided shell, file, package, network or Python callback API. The worker receives the selected numeric inputs, never a repository path or a command from the model. The normal run has a 90-second guest timeout, a 160 MiB V8 heap limit, a monitored 512 MiB process threshold and bounded output. Resource monitoring is best effort. This is not a virtual machine or a guarantee against engine flaws. Use a maintained engine and a trusted project. Use an external isolated machine for hostile inputs. The separate registered-runner mode permits trusted local Python programs and cannot be combined with the autonomous switch. Training jobs, GPU access, arbitrary package installation and network collection are outside the generated program's capabilities.

## Optional local data

The paper workspace may contain `autonomy.json` with just a `brief` describing a scientific objective. To enable data access, put a rectangular finite numeric JSON array in `study-data.json` in the paper workspace. Pin its file digest and supply a precise column description including units, access restrictions, provenance, preprocessing and split. For instance

```json
{
  "brief": "Test whether a cheap proxy can eliminate unnecessary reference purchases.",
  "data_description": "Rows are independent archival test cases. Column 0 is a split indicator, 1 is the proxy and 2 is the reference. Use the reference only for scoring.",
  "data_sha256": "<actual SHA-256 of study-data.json>"
}
```

The file limit is 8 MB. Without a table omit both data fields. The raw table remains local in this interface. Agents receive descriptions, generated code, protocols, aggregate outputs and review records. A generated statistic can still reveal sensitive values. Use only data suitable for this computation and review profile. Do not include secrets. Never count resampling from one test set as fresh external validation.

## Inspect the evidence

To verify every row and summary of the first study with the same engine and inputs, use the offline replay command. It requires no model login.

```sh
python -m pwo replay-study local/paper 1
```

Read `research/automatic/report.md` and `research/automatic/latest.json`. Each numbered folder inside the campaign contains the design, candidate sources, pilot and audit receipts, accepted `experiment.js`, `freeze.json`, `rows.json`, `result.json` and reviews. File hashes bind the outputs to the accepted source, input, seed and runtime. Changes to completed artifacts prevent reuse. If a scientific input changes, run a new campaign before writing. Preserve the earlier folders for comparison.

The next live exploration or writing cycle checks these records and merges the measurements with verified registered studies in `evidence/raw/review-tests.json`. The host prefixes each new measurement with its study number. The designer fixes one to three headline measures and a short protocol before observing outcomes. For up to eight studies the handoff contains all measures. In larger campaigns the scientific research panel still receives every measured outcome, standard error and applicable binomial upper limit. It sees summaries of older protocols. The manuscript workflow receives the prespecified measures, their uncertainty, the short protocol and an archive digest from **every** new study. This includes failures. Legacy studies without a frozen summary retain the full handoff. The archive retains the complete protocols, secondary analyses and rows. Inspect them for contradictions before making a general claim. Use independent confirmation to register the full comparisons chosen for publication. A review vote cannot become a measurement. Independent confirmation, citation checks and proof obligations still apply.
