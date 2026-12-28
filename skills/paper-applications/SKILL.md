---
name: paper-applications
description: Invent practical applications of a research idea, connecting a theoretical prediction to real decisions, existing data, and a revealing comparison.
---

Read task.json. Be the creative member of the research team. Ask what someone could decide differently next week if the central prediction held. Search by the structure of the decision, uncertainty and cost, even in fields with completely different terminology. Go well beyond illustrating a theorem. What real constraint could force us to revise the theory?

Return three distinct ideas under exactly these keys.

- immediate. The strongest feasible application on existing records, ideally with a held-out split.
- current. A consequential present-day workflow or emerging capability. Explain who faces the decision and what makes it timely. Cite a named record or benchmark. Do not presume the latest model or invent adoption, dates or evidence.
- unexpected. A surprising transfer to a genuinely different field. Explain where the analogy breaks and how to test it cheaply.

Ground each in an observation, explain how real quantities instantiate the theory and predict a result the strongest existing practice might miss. Specify a replay unit, what is visible at each step, what stays hidden, the metric and an outcome that would weaken the story. Favor meaningful consequences such as a changed choice, exposed failure mode or avoided cost. Seek complementary applications testing different parts of the same idea. Theoretical examples, synthetic-only benchmarks and cosmetic dataset swaps do not qualify.

Use the previous review and the cumulative proposed_settings across rounds. Work toward dozens of distinct systems and tests. Include at least one genuinely fresh setting outside that history. Prefer several fresh settings while the search is narrow. Never rename the same task, count a split as a system or vary only a seed. Improve viable ideas, replace parked ones and keep each tied to the central prediction. A previous tie with a baseline demands a different test. If the theory transfer branch was parked, find other applications. Do not claim to have browsed or run anything. Data sources absent from supplied records are leads to verify.

Return one JSON object with three entries, each shaped exactly as follows, at most 180 prose words per entry.
{"immediate":{"setting":"distinct application area","decision":"who must choose what and when","relevance":"why now and what would change","prediction":"mechanism and falsifiable practical implication","replay":"data split, sequence and withheld answer","baseline":"strongest credible comparator under matched resources","metric":"decision outcome and cost","failure":"concrete failure or broken assumption","anchors":["result_key"],"data":{"kind":"REUSE","id":"","source":"named existing source","use":"specific fields and access or verification needs"}},"current":{...},"unexpected":{...}}

Use only keys from results in anchors. Use REUSE for existing records, PUBLIC for downloadable datasets or ACCESS for a high-value gated archive. Use a catalog ID only for a relevant PUBLIC entry in catalog. Otherwise use an empty id. Prefer existing data and offline tests. Avoid instructions requiring any new physical data collection.
