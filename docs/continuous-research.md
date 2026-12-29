# Continuing after an ML research pivot

With a live mixed ML team, a scientific pivot starts a research loop. By default the loop can run for as many experiments as remain promising. This consumes provider calls and local compute until a scientific decision, a pause or an operational interruption. A foreground command needs a running process. It does not install a service or restart the machine.

```sh
python -m pwo run PROJECT --live --allow-agy
python -m pwo iterate PROJECT --live --allow-agy --autonomous
python -m pwo review-tex REVIEW.json OUTPUT --resume --live --allow-agy
```

For an existing trusted local catalogue, use `--local-runners` with the imported review, or replace `--autonomous` with it on `iterate`. The host verifies prior receipts and exhausts applicable registered tests before the generated Python stage. Without a catalogue, a [pinned Python table](python-research.md) selects the isolated Python backend. Other autonomous projects use the [numerical backend](autonomous-experiments.md).

An explicit `--rounds N` limits the invocation to N new studies, from 1 to 24. Omit it on the next invocation to continue a capped campaign. Completed measurements are reused. The three-round default remains for initial paper screening, advisory profiles and catalogue-only execution. Mathematical physics and Nature workflows have their own policies.

## What counts as promising?

After a generated study the ordinary scientific reviewers independently assess the evidence. If consolidation is warranted the scheduler returns `PLAN_CONFIRMATION` and preserves the separate confirmation requirement. Otherwise Astra, Neon and Fable each propose the best remaining test or explain why they have run out of viable directions. They receive the actual table description, prior results, remaining objections, recent panel feedback and any supplemental evidence.

A proposal must name the new comparison, its expected scientific value, the strongest rival and a falsifier. One viable dissent can keep a project alive. The scheduler ranks viable proposals by value, then agreement on the direction. It excludes previously used direction identifiers and identical test descriptions after normalizing punctuation, whitespace and case. Scientific equivalence and feasibility also depend on model judgment. Failure to improve a metric, by itself, never triggers a stop. The next planner receives the selected test. A failed program or provider call is an operational interruption and carries no scientific verdict.

`STALLED` means there was no remaining distinct executable proposal. `NEEDS_EVIDENCE` means progress requires unavailable inputs. Each decision saves the reasons and votes. An unchanged restart reuses the decision. New evidence can reopen the search. A previous paper decision and the individual experiment receipts stay intact.

## Monitor, pause and resume

Use the project directory for ordinary runs, or `OUTPUT/research-workspace` for an imported review. Under that directory:

* `research/progress.json` shows the backend, campaign, most recent phase, completed study count and next direction. It records the last reported scientific step. It does not prove that the process is still running.
* `research/python/report.md` or `research/automatic/report.md` shows measured results and review findings. The matching campaign directory contains the checkpoints, the three votes in each `next-*` directory and the selected direction in the next study's `continuation.json`.
* Create an empty `research/PAUSE` file to pause between generated studies. Allow the in-flight study and its reviews to finish. Remove that file and repeat the review or iteration command to resume.
* On a provider interruption, restore access and repeat the same command. Keep the same paper parent, profile, table and protocol. Completed checkpoints and valid partial receipts are reused.

## Evidence acquired outside the loop

An optional `research-update.json` in the same project or research workspace can summarize an independently run experiment or theory check. Limit the file to 24 kB. Only include text that may be shared with the configured providers.

```json
{
  "summary": "The independent archive yielded no flagged tasks. The subgroup comparison is unresolved.",
  "sources": ["Project commit and result file or a public primary source"],
  "suggestions": ["Test whether the mechanism requires a different information structure."]
}
```

A new study pins its update at planning time. Subsequent edits apply at the next decision. These summaries provide planning context only. The host does not fetch listed sources or treat them as verified measurements. Repeated use of evaluation data is exploratory and still needs independent confirmation.

## Applications outside the original table

If the next application has no prepared table, the [public-data branch pool](branch-pool.md) can run alongside this loop. Each side study has its own frozen split and independent review. Its measurements inform the next decision through the research update.

Continuous mixed ML runs call the creative application agent and an independent application reviewer after two generated studies. With an application registry the search starts after the first study. It refreshes after three more studies, using the previous proposals and the latest measured finding. Explicitly capped runs keep their study budget. The registry belongs in the project directory, or in `OUTPUT/research-workspace` for `review-tex`. No manuscript or primary table needs to change.

Each key in `application-branches.json` names a table below `applications/KEY/`. Prepare `study-data.json` and `python-study.json` there using the [split-table format](python-research.md). Use one stable domain ID for each underlying decision. Do not split a task into different IDs by benchmark, model family, budget, sensor setting or seed. The runner checks repeated identifiers and repeated tables. Checking the meaning of the decision and whether the paid input is observable in time still requires a scientific review.

```json
{
  "primary_domain": "image_classification",
  "branches": {
    "electricity": {
      "domain": "energy_forecasting",
      "source": "UCI household power, DOI 10.24432/C58K54",
      "decision": "Forecast load with a limited number of recent meter queries."
    },
    "wearable": {
      "domain": "wearable_sensing",
      "source": "UCI smartphone activity, DOI 10.24432/C54S4K",
      "decision": "Request a gyroscope bit to resolve ambiguous walking activities."
    }
  }
}
```

To retrieve an already prepared split table automatically, add a top-level `public_tables` object keyed by branch ID. Each value has a `dataset` entry in the public download catalogue format (description, direct HTTPS url, citation, terms, sha256) and a `table` entry with schema, brief and the matching data_sha256. The shared 100 GB ledger, allowed hosts and 32 MB numeric table limit apply. A proposed raw dataset still needs source verification and conversion. The runner can download approved catalogue entries and records unprepared leads in `proposals.json`. It cannot use a model-supplied URL, credentials or a host preprocessing command.

By default the application reviewer selects a primary and at most one complementary comparison. Matching prepared entries receive separate experiment designs and offline fits. A project can instead register a common protocol in `shared_design` with a shared `schema` and a Python experiment `plan` addressing `real_application`. This evaluates every registered table, including controls, using one Neon program audited by Fable. A common protocol requires compatible schemas. Every dataset gets a fresh fit. The workers complete all the fits before any branch scores the evaluation rows. The host checks deterministic replay. Up to three branches run simultaneously. The first completed comparison set is cached per registry, inputs and primary campaign.

Astra, Neon and Fable assess the combined outcomes independently. Their assessments, including negative results, go back into the next continuation decision. A Python follow-up can choose a prepared table directly. After two primary-table rounds the scheduler prefers a fresh transfer rated at least four out of five and within one point of the strongest alternative. It can still choose a stronger primary experiment or stop for a scientific reason. The chosen input is recorded in the study and verified for handoff and replay. Proposals, downloads and repeated tests never establish application coverage or oral readiness.

The live overview is `research/applications/latest.json`. Within its search directory, look for `survey-N/proposals.json`, `runs/KEY/`, `results.json`, `panel/` and `report.md`. These exploratory observations inform the research team. Use independent confirmation before making manuscript claims.
