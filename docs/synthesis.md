# Research coverage before drafting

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

## Handoff

PROJECT/research/synthesis/latest.json identifies the inventory by hash. Its first 20 characters name the folder under research/synthesis. The folder contains inventory.json, independent receipts under panel, the chair's receipt under reconciliation, review.json, report.md and a writing directory with full per-result orders. Resume reuses validated responses only for matching assignments. Changing the linked manuscript, research or verification records requires a fresh synthesis.

A NEEDS_RECONCILIATION result leaves the proposed orders available for inspection. Resolve the recorded issues and repeat synthesis before starting a revised draft. A READY_FOR_DRAFT result covers scope and inclusion only. The normal scientific and release checks still apply. Native strategic ML drafts call pwo.synthesis.writing_plan(root) before writing. External LaTeX adapters must call the same function and read the retained orders in the agreed dependency order. Pass full source arguments to proof writers. Divide long writing jobs by theorem when approaching a provider limit. Avoid a single fixed word budget. The native layout report flags supplementary theory above 100 pages for editorial inspection.

The standalone benchmark command, imported paper review without drafting, fixture runs and the mathematical physics and Nature workflows retain their existing entry points.
