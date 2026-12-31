# Scientific retrospective before consolidation

A paper can lose its strongest result before the final editor sees it. Each new consolidation or draft therefore takes an inventory of saved scientific work and compares it with the proposed story. Earlier findings can change the main claim, supply an important qualification or belong in a different paper.

## What the panel sees

- For CMP and ATMP, each saved graph contributes its statements, including earlier names and revisions. A graph fingerprint also binds its full proofs and dependencies. The review judges scope. Proof checks must still use the underlying arguments.
- Nature Portfolio projects contribute recorded directions, selection decisions, diagnostics and observations. Keep pilots and plans distinct from completed validation.
- ML projects contribute saved rounds, prior metrics and registered study results or failures. Strategic ML also requires its [per-finding synthesis](synthesis.md) including the independent review of a possible common principle. A historical recommendation cannot override a failed benchmark or an unresolved synthesis objection.

The workspace scan verifies the [research archive](research-archive.md) and includes applicable rounds still in the current snapshot. When no earlier evidence exists the gate records that fact. A missing numbered checkpoint, invalid hash, excluded required source or incomplete vote stops the handoff. Examples stay offline. Advisory Codex-only runs remain advisory. Resuming a frozen release review does not change its scientific scope.

## How to read the decision

Every configured reviewer sees the sources independently, in bounded batches. The full mixed panel uses Astra, Gemini and Claude. A two-provider configuration requires both Astra and Claude. The chair reviews all votes and records a finding, placement and scientific reason for each source. A placement identifies the principal recommendation for that source. Other findings and contrary evidence belong in the rationale. The choices are main, supplement, companion, retained or exclude.

Open `work/retrospective/latest.json` in the workspace. The first 16 characters of its signature identify the directory containing the sources, input-bound receipts, `retrospective.md` and `retrospective.json`. Every accepted response is bound to its exact prompt and configured model by a hash. Repeat the same command after interruption to reuse matching completed calls. Supplemental votes from an earlier panel may inform an explicitly reconfigured review. They cannot fill an absent required vote.

The scope editor and downstream reviewers receive the reconciled plans and recovery recommendations. A historical proof needs its assumptions and dependencies checked against the current manuscript. The gate does not splice incompatible proofs into the graph or launch new investigations. Keep a reason for consequential exclusions and a separate verification record for any material restored to the manuscript. A review of statements alone cannot certify a proof or experimental claim.

## After the final render

Fresh ML, mathematical physics and Nature drafts with recommendations get three additional reviews. This includes the bounded mathematical physics drafting route. The inventory preserves the chair, individual votes and advisory votes separately. Strategic ML also includes per-finding placements and dissent. A source can have several recommendations. A count of recommendations is never a count of independent results.

1. An Astra expansion reviewer reads the assembled scientific text and recommends bounded recoveries from the existing evidence. An omitted negative result, quantitative limitation or proof detail can be as important as a stronger theorem.
2. A Claude companion editor independently tests whether a separate contribution has its own question, central claim, evidence and reason for independence. A failed split returns to the coverage auditor for reconsideration. A successful assessment only recommends a companion. It never launches another paper.
3. An Astra coverage auditor compares both readings to the manuscript. An included result needs a verbatim passage. An exclusion needs a reason, plus a specific response when a reader urged inclusion. An unresolved omission produces a manuscript revision task. This gate cannot order new experiments or reopen exploration.

See `coverage.json` beside the manuscript's `paper/` directory, or in the ML snapshot. It records all three assessments, the source digest and outstanding tasks. The receipts in `work/manuscript-review/` bind the prompts and models. A changed paper or recommendation invalidates the associated reviews. Missing rows, invalid passages and unsupported splits stop the handoff. The check matches text in generated single-file LaTeX. It does not establish the correctness of a proof or certify that every archived detail was nominated.

Each batch covers at most 20 recommendations with the whole scientific text. With no history or strategic plan the record reports no candidates. Offline examples simulate the format. Codex-only mode uses separate Astra calls for all roles and cannot certify independent review. Existing frozen review checkpoints remain immutable.
