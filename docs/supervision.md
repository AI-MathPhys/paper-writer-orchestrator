# Scientific supervision

The supervisor evaluates whether the next investigation can change the central claim. A correctness objection, a possible extension and a new project call for different actions. The scientific reviewers identify the issue. The shared policy decides which actions remain eligible, and each track applies its own stricter evidence and resource checks.

## Deciding whether to continue

| Proposed work | What the supervisor looks for | Usual response |
| --- | --- | --- |
| Core repair | A specific defect in the evidence, assumptions, proof or comparison | Repair the claim, test it again or narrow its scope. An exhausted extension budget cannot establish correctness. |
| Headline improvement | A feasible change to the question the paper answers or to the significance of the answer | Attempt a focused, falsifiable test within the remaining allowance. |
| Discovery | The central explanation is still taking shape | Compare alternative mechanisms or applications before narrowing the paper. |
| Incremental extension | Another setting or calculation adds little to the claim | Defer it. |
| Independent question | A separate contribution survives the attempt to connect it to this paper | Preserve it for [companion review](companions.md). |

The record gives the proposed test, gain and stopping condition. The expected value is a qualitative scientific judgment. When a panel specifies a cost or a challenge allowance, the record preserves it. A new opportunity can remain interesting after the allowance runs out. The approval to run it ends separately.

## How the tracks use the policy

### Machine learning

Standard exploration reports the leading question and its falsifier in the exploration brief. Strategic reviewers assess the evidence and rank tests independently. A CORE proposal rated 3 identifies a threat to the existing result. If at least two voters support that test, it takes precedence over optional extensions and a finding of diminishing returns. If the final challenge has no slots left, the supervisor holds the decision for new evidence. The existing limit of five final tests and the requirement for fresh evidence to reopen a challenge still apply. Parallel allocations distinguish the tests that run now from work held until another worker finishes.

The final chairs separately rate the current paper's scientific ambition. A complete panel supplies an ordered tier per participating chair. The aggregate uses the lower middle vote, so a two-chair split retains the more conservative rating. The individual ratings remain in the decision. A legacy chair report without a tier cannot inherit an exploration rating. A new panel can identify a sound manuscript that still falls below the spotlight or oral goal.

### Mathematical physics

The challenger first examines correctness, closest prior results and physical scope. A credible threat takes precedence over another theorem. Once the central case is established, one feasible headline extension can earn a focused attempt. The editor receives the outcome and a record of any remaining defect. Later extensions go to follow-up work. An unresolved optional challenge can be archived while the supported core proceeds. A defect in that core stays open.

The [journal workflow](mathematical-physics.md) retains its existing protection against repeated repairs and its separate test of journal fit. Recommending a specialist journal requires a recorded scientific limitation. The configured target and the recommendation remain independently visible.

For both journal tracks, a writing-only objection from the evidence panel goes to the writer during a full run. The assembled manuscript still receives a fresh scientific audit. A command limited to screening or consolidation returns the revision request and stops without launching new experiments.

### Nature Portfolio

The venue panel continues to protect the highest plausible target and the dedicated quantum route. Before an autonomous pilot, the reconciliation step records its purpose, expected gain and stopping condition. A proposal limited to incremental or independent work stays in the research history. A protocol that already produced a diagnostic on the same registered observations pauses before a second execution. The comparison uses the protocol text with normalized whitespace and a fingerprint of the measured anchors. Reviewers still need to recognize equivalent proposals expressed in different words.

Neither a pilot nor a pause establishes a scientific ceiling. On the next run the panel can propose a different test or review changed evidence.

## Reading a decision

The three judgments in the supervision record serve different purposes.

* **Scientific validity** records unresolved issues, the relevant panel outcome or the absence of an assessment. A panel pass describes the checks performed. Human verification and replication remain separate.
* **Manuscript readiness** distinguishes research, a held decision, consolidation before drafting, revision, author review and internal submission advice.
* **Scientific ambition** records support for the target, a lower rating, a recommended alternative or an unresolved assessment. It makes no prediction about acceptance.

The current cycle keeps the record under `last.supervision` in `state.json`. ML also includes it in the decision report, and both journal workflows write `supervision.md` in the cycle snapshot. Strategic ML hearing reports and the compact mathematical physics editor report include the same judgments. Older snapshots remain readable without these fields. Scripted examples and single-provider advisory runs cannot certify submission readiness.
