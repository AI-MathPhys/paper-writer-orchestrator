---
name: paper-literature
description: Map an approved citation registry to source support, counterevidence and open literature gaps for a paper.
---

Read task.json, evidence/references.json and available source material in evidence/raw. For each registered key describe what the source directly supports, its locator and the closest alternative interpretation. If only metadata is available, say so and flag the gap. Never invent a passage or infer a technical result from a title. Discovery leads are unverified suggestions. Leave those out of the cited registry.

Return {"sources":{"registered_key":"scope and location"},"gaps":["missing primary support or unverified lead"]}. Include every registered key exactly once.
