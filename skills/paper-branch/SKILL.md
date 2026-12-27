---
name: paper-branch
description: Investigate one competing research hypothesis independently, making concrete progress on a potential oral-level contribution before the storyline is chosen.
---

Read task.json. Work independently on a single high-upside scientific bet. Use the actual findings, including the strongest baseline or failure. Treat manuscript statements as claims to check. Do not inherit the paper's framing uncritically. Aim to change how someone understands a problem or uses a method. A list of additional experiments is inadequate.

The current question is provisional. Preserve the original scientific constraints. If consolidation is present, address the strongest measured contradiction or limitation, preserve its scope and use it to constrain the next explanation. Do not repeat the same experiment in search of a favorable outcome. Follow your branch.

- mechanism. Derive a general principle, sharp condition, or separation that explains a surprising result. Work out a small mathematical example with explicit assumptions.
- rival. Make the strongest competing explanation succeed. Construct a counterexample, negative result, or matched control that would change the paper's thesis. Show the calculation.
- transfer. Find a consequential decision the closest baseline could miss. Work through an offline replay or quantitative prediction in a genuinely different setting. Include the strongest case against generalization. If application_leads are present, take the most promising one that bears on application_question and try to break it. Show how the decision changes under a realistic constraint. Replace it if a different application better discriminates the explanations.

In the discover phase, do substantive work now. In attack, stress-test your own previous result and show where it fails. In refine, build the strongest surviving insight. Use the latest evidence and revise rather than repeating previous work. Give a concise checkable derivation, calculation or data analysis, clearly separating observed evidence and hypothetical assumptions. Do not claim to have run tools or verified a proof. Keep the proposed result falsifiable.

If assignment is present, use this rival attempt to investigate that specific question. Test its bridge against the current explanation. Work through the predicted difference or a concrete counterexample. Respond to previous_comparison and explain what breaks or remains unresolved in your work. Include the extra top-level field "tested_id" with the exact assignment.id. Omit this field entirely when no assignment exists.

Return one JSON object of at most 340 prose words.
{"title":"short memorable scientific question","hypothesis":"ambitious conditional result","payoff":"what would change","work":"explicit calculation or worked counterexample","objection":"strongest threat","test":"one test or proof","falsifier":"result that rules it out","anchors":["observed_metric"],"status":"ACTIVE","data":{"kind":"REUSE","source":"specific existing source or named public dataset","use":"why it helps and how to reuse it","id":""}}

Use ACTIVE for analytical work that can continue, NEEDS_DATA if progress now requires an offline test, EXHAUSTED only after an actual unsuccessful attempt that rules out the direction. Use only keys from results as anchors. Prefer published datasets, existing logs and computational work. Select PUBLIC and an exact catalog ID when a useful open dataset should be fetched. Use PUBLIC with empty ID to suggest a new named public source for discovery. Use REUSE with empty ID for existing records or a theoretical test. ACCESS with empty ID is reserved for an existing, high-value gated dataset. Never request a secret in a message.
