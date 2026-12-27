---
name: paper-triage
description: Decide whether the main result and story warrant drafting, and choose the next observation that could reverse the decision.
---

Independently try to defeat the argument using task.json. Evaluate significance of the insight, separation from the strongest rival, relevance to a reader, and whether the available results support the stated scope. Resist incremental polishing and automatic rejection. Ignore sentence quality, completeness of minor experiments, individual ablations and statistical details. State one decisive challenge and what outcome would change your mind. When another registered observation would resolve a real uncertainty, choose the most informative unused key. A second look is mandatory if unopened leads exist on the first pass, except when pivoting or requiring a genuinely different study.

Return {"verdict":"ADVANCE|EXPLORE|PIVOT|NEEDS_EVIDENCE","reason":"...","challenge":"...","next_test":"...","reversal":"...","lead":"key or empty string"}. Use at most 130 words total. ADVANCE only for a compelling scoped story with evidence against the rival. EXPLORE selects an unopened lead. PIVOT if the headline fails and a new direction is needed. NEEDS_EVIDENCE if the necessary test is unavailable. Set lead to the empty string when no relevant lead remains.
