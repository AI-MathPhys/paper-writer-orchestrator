# From a scientific objection to another experiment

The research loop starts from a frozen manuscript cycle whose verdict is `PIVOT_TO_RESEARCH`. Pure editorial revisions, an unfinished review or a missing model login alone should not trigger experimental work. The original paper decision and its open findings remain the record of what the panel saw.

## Run the loop

When live mixed reviews exhaust the catalogue, unused rounds now go to [new Python experiments](python-research.md). Set up the offline guest first. To keep the original catalogue-only behavior, add `--registered-only`. The instructions below describe the native catalogue stage.

Register a trusted study catalogue in the paper workspace first. Append these flags to a live paper run to activate the loop immediately after a pivot.

```sh
python -m pwo run local/paper --live --allow-agy --auto-research --local-runners --rounds 4
```

For a previously reviewed paper, start at the last pivot without rewriting it. Use the same provider profile as that paper.

```sh
python -m pwo iterate local/paper --live --allow-agy --local-runners --rounds 4
python -m pwo iterate local/advisory --live --codex-only --local-runners --rounds 3
```

`--rounds` permits one to 24 **new** studies per invocation. Omit it for [continuous mixed ML research](continuous-research.md) after a scientific pivot. The original three-round defaults still apply to the initial screen and advisory and catalogue-only runs. The existing `--experiments` switch controls the separate benchmark and project-command paths. The `--local-runners` switch explicitly authorizes only the operator's research catalogue. Each program runs locally as the signed-in user with the workspace as its working directory. Review the code, imports, inputs and resource costs before enabling it. The host does not sandbox these programs. Do not enable a catalogue supplied by an untrusted repository.

The mixed profile consults Astra, Neon and Fable on experimental planning. Neon selects a study. Fable critiques the individual measurements. All three then assess novelty, theory and empirical evidence independently before confirmation. The advisory profile uses Codex for study selection and review, and the host runs existing local programs. Neither path executes code, commands, filenames or parameters returned by models. The public-data policy, independent validation requirements and confirmation runner stay in force.

## Register the tests in research.json

Use an existing blocker ID or a discipline such as `theory`, `empirical`, `novelty` or `chair` to cover future cycles. Include complete protocol text with the baseline, measurement unit, seed range, primary comparison and failure condition. Each key in `metrics` must be unique across the project and eligible studies. Declare the runner's local data and source dependencies for change detection. Keep credentials and unrelated records out of model-visible text and study output.

```json
{
  "question": "Does the policy save cost at fixed error?",
  "context": "Lower charged cost is better. Unfinished trials pay the cap plus one.",
  "timeout": 1800,
  "studies": {
    "matched": {
      "addresses": ["empirical"],
      "protocol": "Repeat the paired comparison on seeds 100–199. Report the mean cost of the policy minus the direct baseline. A nonnegative difference rules out the predicted saving on this sample.",
      "runner": "studies/paired.py",
      "sources": ["studies/test.csv"],
      "parameters": {"start": 100, "n": 100},
      "metrics": {"paired_gap": "Mean paired cost difference"}
    },
    "mechanism": {
      "addresses": ["empirical"],
      "after": ["matched"],
      "when": [["paired_gap", "ge", 0]],
      "protocol": "If the predicted saving fails, repeat on 100 new seeds with only the reference price changed. Check if a lower price reverses the gap.",
      "runner": "studies/price.py",
      "sources": ["studies/test.csv"],
      "parameters": {"start": 200, "n": 100, "price": 2},
      "metrics": {"price_gap": "Mean paired cost difference at price two"}
    }
  }
}
```

The filenames above illustrate the interface. Supply the actual research programs under `studies/`. Each program receives the paths to a read-only-by-contract request and a new result as its last two arguments. All fields below are examples.

```json
{"study":"matched","parameters":{"start":100,"n":100}}
```

Write the complete output as UTF-8 JSON. Every declared metric must be a finite number. Report limits and uncertainty in the nonempty details object. Keep the returned JSON within 35 kB. Put larger raw records alongside the result. Receipts hash these files without copying their contents into review prompts.

```json
{"metrics":{"paired_gap":1.25},"details":{"pairs":100,"paired_interval":[-0.9,3.4],"unit":"seed"}}
```

All prerequisites in `after` must have completed. All conditions in `when` must hold. Valid comparisons are `lt`, `le`, `gt` and `ge` on measurements of declared prerequisites. This lets a failed prediction open a rival hypothesis automatically. The planner sees the available study IDs, protocols, labels, earlier results and objections. The experiment receives only the study ID and fixed operator parameters.

## Inspect and continue

1. The host verifies the Git tag, paper snapshot and recorded decision. The planner saves a prediction, rival and falsifier before the experiment runs.
2. A reviewer compares the measurements with the prediction and identifies a consequential next test. A supported prediction may be a prediction that the proposed method will lose. Read the measurements and scientific takeaway.
3. Repeat until the budget or eligible catalogue is exhausted. The novelty, theory and empirical reviewers then independently read the protocols and outcomes without peer votes. They can recommend independent confirmation. No experimental vote changes the original submission decision.
4. Read `research/report.md` and `research/latest.json`. Use the campaign ID to inspect numbered folders under `research/` with the plan, request, results, raw records, hashes and critique. The host verifies all receipts before carrying measured results into a subsequent exploration or writing cycle with the same paper parent and provider profile. The next frozen evidence includes `evidence/raw/review-tests.json`. Hypotheses and reviews do not become measurements.

| Result | Meaning |
|---|---|
| EXPLORE | More tests are eligible. Repeating the command spends only the new round budget. |
| NEEDS_RUNNER | The native catalogue is exhausted. In mixed mode the scheduler forwards the feedback to the Python team unless you selected catalogue-only operation. |
| NEEDS_EVIDENCE | A real-data question requires an available, pinned split table. |
| PLAN_CONFIRMATION | All three lenses see an oral case worth independent confirmation. The normal screening and consolidation gates still apply. |
| ADVISORY_ONLY | A single-provider recommendation requires independent review. |

A failed run can be restarted with the same command. Completed studies are checked and reused. A missing receipt leaves the interrupted outputs intact and starts a separate attempt. A changed artifact blocks reuse. Appending a dependent study preserves earlier receipts when its availability would have left every old planner's choices unchanged. Changing a registered program or an earlier choice set starts a new campaign. Keep sources deterministic, freeze every dependency and use independent data to confirm an exploratory discovery.
