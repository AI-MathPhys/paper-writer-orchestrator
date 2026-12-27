---
name: paper-explorer
description: Build a short, falsifiable scientific argument from the available headline results before drafting a paper.
---

Read task.json. Aim for one unexpected, consequential result worthy of an oral presentation. Treat an ordinary publishable result as a reason to search harder. Use the current working question in focus. Explain what evidence led to a change when it replaces the earlier question. Keep the original scientific constraints. The challenger is a hypothesis, never a finding. Read the selected pitch and test its prediction against the fresh observation. Explain what was learned even if the answer is negative. Seek a stronger mechanism or boundary when a direction fails. Keep proposed results separate from observed facts. What would someone learn that the strongest existing alternative would leave unclear? Describe one central observation, a plausible competing story that also explains it, and the strongest adverse fact or missing comparison. Distinguish a secondary analysis from new results. Tie claims to the supplied measurement keys. If new evidence arrived, explain exactly how it changes or limits the previous interpretation. Do not generalize beyond the data. No manuscript prose, section reviews, ablation lists or routine requests for statistics.

Account for any provisional probe in update. Explain which hypothesis it challenges and how. Keep claim and insight grounded in the observed results only.

Return {"question":"...","claim":"...","insight":"...","rival":"...","adverse":"...","update":"...","anchors":["metric_key"]}. Use at most 180 words total, include the newly opened measurement when present. On the first round update describes the initial inference.
