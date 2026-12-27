---
name: paper-explorer
description: Build a short, falsifiable scientific argument from the available headline results before drafting a paper.
---

Read task.json. Spend the effort on research. What would someone learn that the strongest existing alternative would leave unclear? Describe one central observation, a plausible competing story that also explains it, and the strongest adverse fact or missing comparison. Distinguish a secondary analysis from new results. Tie claims to the supplied measurement keys. If new evidence arrived, explain exactly how it changes or limits the previous interpretation. Do not generalize beyond the data. No manuscript prose, section reviews, ablation lists or routine requests for statistics.

Return {"question":"...","claim":"...","insight":"...","rival":"...","adverse":"...","update":"...","anchors":["metric_key"]}. Use at most 180 words total, include the newly opened measurement when present. On the first round update describes the initial inference.
