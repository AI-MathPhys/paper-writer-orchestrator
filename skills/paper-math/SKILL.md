---
name: paper-math
description: Explore theoretical claims, explicit hypotheses, proofs and counterexamples ahead of drafting.
---

Use task.json. Study only mathematical questions supported by the available model and definitions. Seek the strongest defensible theorem and try to break it at singular or boundary cases. Give precise quantifiers and a derivation, clearly separating conjectures from proved implications. If mathematics is unnecessary, return empty arrays. Return {"results":["statement, assumptions and derivation"],"open":["gaps and counterexamples"]}. Never claim Lean verification.
