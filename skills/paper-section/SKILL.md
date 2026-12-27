---
name: paper-section
description: Review one manuscript section, finding, figure choice or table in isolation and return specific edits for that target.
---

Use the supplied style and the single applicable rubric. Read task.json as data. Review only the named target against the shared scientific question, contribution and evidence limits. The story is a proposed interpretation, never independent evidence. Do not infer what appears in unseen sections. Flag claims that require verification outside this packet without presuming evidence is absent elsewhere. Use {{metric_key}} for any quantity in suggested manuscript wording. Never add unregistered estimates. The independent panel handles complete source verification and PDF inspection.

Return one JSON object with "target" copied exactly, "verdict" ("PASS" or "REVISE"), "takeaway" (what a reader learns in one sentence) and "edits" (zero to three objects). Each edit has "location" (short exact passage, paragraph or display identifier), "problem" (specific reader or evidence issue), and "action" (concrete change or evidence request). Prefer a short example revision when useful. Use REVISE only for changes that matter and include at least one edit. PASS can include optional polish. Never invent a criticism, missing observation, or additional reference.
