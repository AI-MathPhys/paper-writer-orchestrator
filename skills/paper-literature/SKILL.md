---
name: paper-literature
description: Map an approved citation registry to source support, counterevidence and open literature gaps for a paper.
---

Read task.json, evidence/references.json and available source material in evidence/raw. For each registered key describe what the source directly supports, its locator and the closest alternative interpretation. If only metadata is available, say so and flag the gap. Never invent a passage or infer a technical result from a title. Discovery leads are unverified suggestions. Leave those out of the cited registry.

For every headline contribution, identify the closest competing result and compare assumptions, evidence and limitations. Check foundational tools or data, adjacent communities and recent developments. Name concrete missing comparisons and targeted searches in gaps. Prefer published primary sources with open full text or public scholarly preprints. Reject private notes, unpublished manuscripts and repository PDF links. Credit any inherited arguments and give their proofs directly. Never inflate a bibliography to meet a numerical target.

Inspect evidence/literature-search.json when present. Check Zenodo and alphaXiv alongside journal and proceedings records, arXiv and HAL. In gaps, record an unresolved lead's exact identifier and the claim it could change. For a relevant registered work, distinguish its role in establishing the introductory gap from what it changes about the interpretation of the results.

Return {"sources":{"registered_key":"scope and location"},"gaps":["missing primary support or unverified lead"]}. Include every registered key exactly once.
