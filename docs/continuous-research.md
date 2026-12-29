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
