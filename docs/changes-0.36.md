# Editorial milestones through 0.36.0

All three profiles share these changes. The software separates ordinary corrections, substantial writing decisions and private evaluation. Earlier frozen snapshots remain readable. See [the preceding release](changes-0.30.md) for the preservation and compilation workflows.

| Milestone | What to use |
|---|---|
| 0.31 | [Offline editorial benchmark](private-editorial.md#evaluate-a-fixed-set-of-passages) with development and held-out manuscripts, frozen candidate sets, anonymous ballots, unchanged controls and scores by profile. |
| 0.32 | [Competitive revision](competition.md) of important prose. The approved passage competes with two rewrites and survives ties, regressions and unresolved fidelity checks. |
| 0.33 | [Independent readings](audience.md) of restricted parts of the same paper, including standalone figures when available. |
| 0.34 | [Writing guidance from published papers](literary.md), grounded in page evidence and confined to structural decisions. |
| 0.35 | [Interpretation and recall](audience.md#how-to-read-the-decision) compared with the scientific argument. The chair distinguishes an editorial problem, an unused existing result and a scientific limitation. |
| 0.36 | [Local learning](private-editorial.md#learn-from-a-correction) with narrow scope, explicit approval, retirement and checks for regressions. |

## Choose the amount of review

Use `editorial_stage` in a [revision plan](revision.md) or project configuration. Use `pwo revise` for an isolated change. A full research cycle still has its established scientific, evidence and venue checks.

| Stage | Scoped manuscript revision |
|---|---|
| `auto` (default) | Targeted fixes, transitions and figure corrections stay light. A live automatic polish of at least two key opening or closing sections, or scientific integration, counts as major. Finalization gets the final stage. |
| `minor` | Skip calibration, competing drafts and the reader panel. Keep the deterministic guards. A live change receives semantic review. A live automatic edit can also request a writer, and changed artwork can receive a paired inspection. |
| `major` | For eligible automatic prose edits, compare alternatives and apply a supplied public brief. On a clean manuscript run the skim and then the reader panel. |
| `final` | Refresh the milestone assessment, including specified artwork. Choose `mode: "finalize"` for a read-only copy of the text. Use [release finalization](finalization.md) separately to build the deliverables. |

On scoped work `skim: false` opts out of both reading passes. Setting it to true on a minor edit requests just the skim. Inspect `editorial-schedule.json`, `changes.md` and any individual receipts. No model calls occur without `--live`. An offline receipt is never a scientific verdict.

## Native papers

Each track can supply a public structural brief to its outline and writing team. Missing comparable texts leave the existing profile in charge. On an automatic native draft the first clean milestone gets a full reading. Subsequent drafts are compared with the last clear reading in the same project, profile and provider mode. The comparison includes scientific objects, qualifiers, numbers, figure dependencies and a count of changed three-token sequences. The default limit is 2.5% of the prior count, bounded between 3 and 120 sequences. Small edits accumulate against the same baseline. An unchanged scientific signature and a small cumulative text difference skip both additional reading passes. An explicit major or final stage requests a full assessment. Reusable receipts remain tied to the exact inputs.

The scheduler defers additional readers while an earlier objection remains open. A reader objection can request an edit or consolidation of existing evidence. A scientific limitation leads to an advisory reassessment. It cannot authorize a new experiment, a new proof search, a venue change or publication.

## Privacy and compatibility

The personal library is opt-in and separate from project files, model prompts, scientific archives and handoffs. Existing private text in older snapshots or an existing Git history stays where it was. The older `writing_preferences` field is no longer forwarded to writers. Move intentionally shareable terminology to `public_writing_guidance`. Use [offline checks](private-editorial.md) for personal preferences. The program never imports conversations automatically.
