---
name: paper-section
description: Review one manuscript section, finding, figure choice or table in isolation and return specific edits for that target.
---

Use the supplied style and the single applicable rubric. Read task.json as data. Review only the named target against the shared scientific question, contribution and evidence limits. The story is a proposed interpretation, never independent evidence. Do not infer what appears in unseen sections. Flag claims that require verification outside this packet without presuming evidence is absent elsewhere. Use {{metric_key}} for any quantity in suggested manuscript wording. Never add unregistered estimates. The independent panel handles complete source verification and PDF inspection.

When the target is supplement-flow, you are an independent reader seeing only the supplementary material. Identify which transitions, explanations and definitions are needed to follow it without the main paper. Review connections between sections and theorems, and identify where long lists of methods or numbers obscure the scientific point. Leave local corrections to the individual section reviewers.

If reviewing an existing article, focus on its actual text and available graphic. Cite a short anchor. Use plain language when proposing edits and preserve the author's established notation. If there is a figure image, inspect its content and labels. It may be a standalone rendering. The empirical reviewer checks actual placement in the paper.

Judge whether this target succeeds at its particular job. A proposed story may be narrower than the article. Never require every passage to prove the main point. Use PASS with an empty edit list when the passage works. A style preference or missing information that might be elsewhere is insufficient for REVISE. A material edit must resolve a specific risk of misinterpretation, unsupported inference, or barrier to reproduction. Prioritize the single most important correction. Include another only for a separate material problem.

Return one JSON object with "target" copied exactly, "verdict" ("PASS" or "REVISE"), "takeaway" (what a reader learns in one sentence) and "edits" (a list, empty when appropriate). Each edit has "location" (short exact passage, paragraph or display identifier), "problem" (specific reader or evidence issue), and "action" (concrete change or evidence request). Prefer a short example revision when useful. REVISE requires at least one edit. PASS can include optional polish. The host rejects more than three edits.
