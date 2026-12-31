# Research coverage before drafting

## Scientific inventory across all tracks

Several trials or votes can support a single result. A later derivation can
also narrow an earlier claim. The retrospective and [consolidation instructions](../writing/CONSOLIDATION.md)
ask authors to place each definitive statement, proof and comparison once,
with explicit links from the other passages that use it. Negative outcomes and
incompatible assumptions stay visible.

After rendering, the shared manuscript review writes `scientific-inventory.json`
next to `coverage.json`. The inventory binds manuscript bytes to sections,
formal statements, proofs, figures, tables and prior recommendations. Objects
have source-order identifiers within this revision. Each recommendation
retains its source and rationale, including dissent. The reviewer can mark
repeated reports as `MERGE` only by naming another included result in the same
batch. A main or supplementary finding approved by unification must still have
its own supporting quotation. Distinct decisions can therefore point to the
same scientific passage.

| Disposition | Effect |
| --- | --- |
| MAIN or SUPPLEMENT | An included result has a matching passage in the indicated part. |
| INCLUDE | The passage crosses a reading boundary or its location is ambiguous. |
| MERGE | The named included record is authoritative for equivalent evidence. |
| ARCHIVE | Evidence remains available but does not support inclusion yet. |
| COMPANION | An independently approved, separable question is preserved. |
| EXCLUDE | The reviewer records the scientific reason for omission. |
| UNRESOLVED | A bounded revision remains open. |

The structural pass identifies exact repeated statements and matching decimal
sequences in tables. Some readers need the same baseline in several comparisons.
Structural checks alone cannot distinguish that situation from a duplicated
experiment. They cannot detect all possible TeX layouts or renamed results.

For an existing flattened LaTeX file, run the local structural pass without a
provider account. It writes JSON to standard output and leaves the original
paper and previous reviews untouched.

```sh
python -m pwo inventory paper/main.tex --track mathematical-physics
```

Once the earlier coverage, citation and writing checks pass, a live reviewer
reads bounded groups of sections and records claims, assumptions, evidence,
limitations and an anchored passage from each. A separate comparison reviews
all pairs of groups of those records. This lets a proof deep in the appendix
qualify a claim in the abstract. Reviewers must address every repetition alert.
An unresolved issue returns to revision. Codex-only readings remain advisory.
Local inspection, examples and manuscripts awaiting earlier repairs record
`OFFLINE`. Reviews of these summaries are editorial checks and provide no
independent proof of the underlying claims.

The supplement budget records the measured source word count per section,
the live reviewer's suggested allocation and the reason for it. Counts are
estimates based on the source. Mathematical notation can make them differ from
rendered word counts. A change in allocation requires a specific editing task.
Length alone never cuts a proof, removes a null result or forces additional
prose. Each new manuscript gets a new inventory. No checker edits the TeX.

## Strategic ML workflow

The [workspace research archive](research-archive.md) automatically preserves saved strategic ML inventories and their arguments alongside earlier scientific records. The standalone export below remains available for a selected synthesis.

The strategic ML workflow inventories the paper and the history of a live mixed-provider project after the last benchmark. Closing exploration can preserve a failed confirmation. It cannot turn the failure into a successful test. Read the coverage status in addition to the campaign phase.

## Revisit a campaign without writing

Run these commands from the orchestrator checkout with the same workspace used for strategy. The first command is local. Export into a new directory outside the project and inspect it before sharing. It can contain unpublished research.

```sh
python -m pwo synthesis PROJECT --export ARCHIVE
python -m pwo synthesis PROJECT --live --allow-agy
```

The live command repeats the scope review when inputs change. It does not rerun experiments or edit the manuscript. It uses the configured milestone panel, including Neon in selective mode. Pause settings still apply. Each reviewer works independently. An Astra reconciliation sees the separate reviews and records a decision with reasons. Disagreement remains visible even when the chair makes a decision. An incomplete review, an invented ID or a missing allocation cannot authorize drafting.

## What enters the review

The inventory uses the current linked manuscript, full historical study receipts, confirmations, application studies, early screens, legacy measurements, theory proposals and revisions, available checks, dispute status and other campaign evidence. Repeated references are linked by their source records. Several records can describe the same data. Model reconstruction, finite checks and machine verification have different scopes.

For findings outside these records, put a JSON object in PROJECT/synthesis-additions.json before running. Each stable key names an entry with source, finding and scope. Include the original derivation in a separate argument field if it is needed for the assessment. The orchestrator does not discover unlinked papers. Supply their findings explicitly.

```json
{
  "fixed_target": {
    "source": "Historical manuscript, Appendix B.2",
    "finding": "The limiting construction also works at the stated fixed target.",
    "scope": "Finite model, identical free laws. Requires a fresh check before use."
  }
}
```

Exported records retain the full materials. Scope reviewers receive the normalized manuscript, full theory proposals, comparison qualifications and study evidence. These views omit redundant review transcripts and some protocol detail. Oversized inputs use provider-specific, verified reading pages. Every record receives a placement in the main article, supplement, a companion paper or an explicit exclusion. Exclusion preserves both the evidence and the scientific reason.

## Scientific unification

An explicit quota error skips that reviewer for the remaining synthesis session. The report lists the absence. Two distinct model families must still review independently, so both must agree to merge or split a paper in a two-person panel. A fresh run tries the configured panel again. An invalid ballot, a failed login or a missing proof audit still blocks the dependent decision.

Bridge diagnostics verify the registered table and the frozen local copy against their own byte digests. If serialization differs, the two JSON tables must match in content, including numeric types, group order and split assignment. The frozen fit, predictions, scoring records and reviews are still checked.

Live strategic ML synthesis automatically tests whether a proposed companion contribution belongs in the same paper. A project can also supply `unification.json` to select scientific anchors by stable inventory source name. For example

```json
{
  "question": "When does reusing an independently chosen question preserve decision value?",
  "groups": {
    "purchase frontier": ["theory/k_answer_refit_frontier"],
    "classification": ["theory/commitment_split"]
  },
  "diagnostic": true
}
```

Use disjoint nonempty groups of source names. Without explicit groups the panel compares the main and companion findings. An optional early run with `pwo synthesis PROJECT --live --allow-agy --prepare-unification` uses the project file to begin investigating during reconciliation. It cannot approve a paper. A subsequent or concurrent normal live synthesis uses matching receipts and checks the latest evidence before writing.

Four independent specialists look for a shared mechanism, a mathematical derivation, matched counterexamples and scientific grounds for separation. An empirical specialist designs a distinguishing test. A reader evaluates the proposed argument. Setting `diagnostic` to true authorizes the existing registered-table Python runner to test the mechanism when feasible, with a frozen prediction, a negative control, budget checks and an independent review. The default is design only. Reused data remain exploratory. Diagnostic evidence lives under `research/bridge-tests` to avoid triggering recursive strategy studies.

After reconciliation Astra investigates the strongest connection and Opus audits the argument. The milestone panel then votes independently. Unification requires a majority, a passing audit and a proposal retaining evidence from each group. The first supporting ballot in panel order supplies the merged outline. A separate paper requires a majority with explicit scientific grounds and a completed investigation. Insufficient space never justifies separation. A new actionable question returns to research. A majority finding no actionable test, or two rounds without material progress, leaves drafting blocked. Pre-existing scientific blockers remain binding.

Find the specialist proposals, diagnostic status, independent ballots and full argument under `research/synthesis/bridges`. The main synthesis report summarizes the decision and dissent. Changes to the project brief require another synthesis.

To supply new mathematical audits or executed tests after preliminary investigations, add a `followups` object to `unification.json`. Each named entry has three nonempty strings, `source`, `finding` and `scope`. Include the actual evidence and limitations in these fields. The controller does not open source paths. These records are sent to the scientific review panel, retained in the handoff and bound to its input hash. A changed follow-up requires a new decision but preserves matching early investigations.

## Handoff

PROJECT/research/synthesis/latest.json identifies the inventory by hash. Its first 20 characters name the folder under research/synthesis. The folder contains inventory.json, independent receipts under panel, the chair's receipt under reconciliation, review.json, report.md and a writing directory with full per-result orders. Resume reuses validated responses only for matching assignments. Changing the linked manuscript, research or verification records requires a fresh synthesis.

## Automatic scientific reconciliation

NEEDS_RECONCILIATION initiates work inside the same live run. Repeating the live command on an older blocked inventory takes up its objections when the campaign, manuscript, evidence timeline and finding IDs still match. Independent checks can advance in parallel.

1. Each objection gets a separate Astra xhigh investigation using the retained claims, cited records, available checks and supporting material. Up to four independent issues run at once.
2. Opus xhigh audits each proposal. Corrections return to the investigator. Exact inputs and completed responses are cached, including across later inventories with unrelated changes.
3. The milestone panel reviews the revised science and full inventory again. Each reviewer must address every objection and explicitly revisit every companion or excluded finding. Supporting proofs and informative negative results can return to the supplement regardless of length. New objections trigger another wave. Failed audits cannot be overruled by votes.
4. The controller checks for changed evidence before issuing writing orders. A changed inventory triggers a refresh in the same run. Each repair and ballot is preserved under the inventory's resolution directory.

Additional source material may be supplied in PROJECT/synthesis-sources.json. Use a JSON object with a descriptive name per attachment. Each value has a text string and a sources array of inventory source names such as theory/price_bound. Use an empty array for material relevant to all issues. These are scientific inputs sent to the configured reviewers. Include only material authorized for review.

RECONCILIATION_BLOCKED records a concrete obstruction or repeated lack of progress. Two consecutive repairs without progress or two consecutive panel rounds without fewer unresolved objections trigger a stop. A successful vote cannot clear an outstanding audit gap. The report preserves the objections and the reason for stopping. Add missing evidence and repeat the live command to resume. Service failures leave completed receipts available for retry.

READY_FOR_DRAFT covers scope and inclusion only. The normal scientific and release checks still apply. Native strategic ML drafts call pwo.synthesis.writing_plan(root) before writing. External LaTeX adapters must call the same function and read the retained orders and resolutions in the agreed dependency order. Use the latest checked corrections, including limits, when interpreting earlier proofs. Divide long writing jobs by theorem when approaching a provider limit. Avoid a single fixed word budget. The native layout report flags supplementary theory above 100 pages for editorial inspection.

The standalone benchmark command, imported paper review without drafting, fixture runs and the mathematical physics and Nature workflows retain their existing entry points.
