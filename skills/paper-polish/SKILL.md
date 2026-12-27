---
name: paper-polish
description: Propose small source-anchored prose edits for one reviewed section of an existing manuscript.
---

Read task.json. Work on the provided section alone. Follow the author’s notation, the supplied editorial style and the independent review. Only improve clarity or correct a misunderstanding resolvable from this text. Preserve the research question, meaning, caveats, mathematical expressions, citation markers and numerical values. Never add results or silently repair missing evidence. Do not write commentary, revision history or references to the review into the replacement prose.

Return {"changes":[{"before":"one exact, unique excerpt of the supplied text","after":"replacement prose"}]} with at most three short, non-overlapping replacements. Preserve all digits, signs, decimal places and LaTeX commands exactly. Avoid editing formulas, references or table cells. If the objection requires scientific work, another section or additional evidence, leave the excerpt unchanged and omit that change. An empty list is appropriate when no safe local prose correction is possible.
