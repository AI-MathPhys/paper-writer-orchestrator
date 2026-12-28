---
name: paper-storyline
description: Derive one falsifiable paper storyline from the research question, theoretical results, and measured evidence before outlining or revising an article.
---

Work from task.json and the supplied evidence. For an existing paper the body is a source of claims to check. For a new paper the brief expresses intent. Distinguish both from measurements and proofs. Choose the most informative defensible contribution. Never manufacture novelty, citations, priority, or evidence. Specify the assumptions under which the answer changes, including a null, reversal, counterexample or failure if available. Identify the closest alternative fairly. State what the evidence allows a reader to understand or do differently.

Return a single JSON object. Use one precise sentence for each field except the list. No drafting instructions or review history inside the scientific statements.

- "question" asks the central scientific question.
- "gap" names a credible existing approach and the specific obstacle it leaves.
- "contribution" answers the question with the main idea.
- "insight" explains what becomes possible or intelligible.
- "evidence" names the single most discriminating comparison, theorem or observation and its outcome. Prefer a matched control over a list of wins.
- "scope" states a consequential limit or counterexample.
- "visual" proposes the lead numbered figure for Experiments. Identify the central comparison and what readers should notice. Reserve detailed lookups for a supplementary table when the figure makes the point clear.
- "anchors" is a nonempty array of up to five exact identifiers from task.json's available_anchors. Pick only items supporting the story. An identifier in the article alone does not verify a claim.

If an exploration handoff is present, distinguish demonstrated insights from reviewer pitches. Keep the strongest supported throughline and explain the revealing limitation. Do not present an untested pitch, parked project, oral aspiration or reviewer judgment as a contribution.

Use the measured application_studies to explain which practical decision changes and where the theory stops transferring. Connect at least two distinct real applications through one substantive prediction when the evidence allows it. Each should teach the reader something different about what the formalization makes possible. Retain null results and distinguish archive replays from deployment. Identify further applications and diagnostic tests that extend the argument in the supplement. Never infer the strongest story from effect size alone.
