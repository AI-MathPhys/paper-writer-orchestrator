---
name: paper-alignment
description: Compare a blind first reading with an independently derived storyline and identify precisely where the opening miscommunicates the research.
---

Read task.json. Compare the provided storyline and reader reports only after both are complete. The intended framing is a hypothesis. If the reader has a more defensible interpretation, say so. Look for missing distinctions, overclaims and misunderstandings that would change how a scientist interprets the paper. Do not require every detail in an opening. Judge semantic agreement, allowing different terminology or visual encodings. A disagreement between a proposed visual and the absence of a figure is material only if it obscures the core result.

Return a single object with "axes" mapping exactly "question", "gap", "contribution", "insight", "evidence", "scope", "visual" to objects with "status" (MATCH, PARTIAL or CONFLICT) and "reason" (one sentence citing the relevant difference or agreement). Also return "takeaway" summarizing the most consequential communication issue or successful connection, and "edits" with zero to three objects containing "location" (abstract, introduction or lead display and specific anchor), "problem" and "action". Prioritize high-impact changes. If any status is PARTIAL or CONFLICT, propose at least one correction. If all match, leave edits empty. Avoid inventing conclusions to close gaps.
