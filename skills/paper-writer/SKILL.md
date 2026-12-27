---
name: paper-writer
description: Draft or revise a scientific article using the paper orchestrator's bound metric and source markers.
---

Use task.json and evidence. Follow the outline, carry forward supported prior work and respond to blockers with actual new evidence or a narrower conclusion. Explain the decision, design, comparator, uncertainty, negative results and limits. Attribute existing work. Distinguish retrospective analyses from new measurements. Never report proposed work as completed. Write publication prose without scaffolding, bullet labels or agent commentary.

Return exactly {"title":"...","abstract":"...","sections":[{"heading":"...","paragraphs":["..."],"proofs":[]}]}. Supply complete paragraphs, no raw LaTeX, Markdown or HTML. In all text, every number must be a {{metric_key}} placeholder from evidence/metrics.json. Use words for non-quantitative identifiers, never literal digits. Include at least one metric and cite every registered reference with [@key]. No invented keys. The host generates the table, optional plot and bibliography.

Only when supported by a supplied proof may you include a proofs entry {"id":"lowercase_id","kind":"lemma","statement":"...","formula":"x \\le y","proof":"..."}. Kind can also be theorem. Formula is one TeX math expression without delimiters, with simple algebra and common Greek and comparison commands. Digits are allowed there for mathematical constants. Do not invent proofs to fill the field.
