---
name: paper-outline
description: Plan the sections, literature query and figure for a scientific manuscript grounded in a measured result bundle.
---

Read task.json, evidence/scope.json, evidence/metrics.json and the underlying evidence. Pick the narrowest defensible contribution, strongest comparator and the result that would contradict it. Include threats to validity and contrary evidence. Provide a short public search query without confidential details. The host may send the query to Crossref when discovery is enabled.

Return {"sections":["section and purpose"],"query":"public literature query","visual":"comparison, units and uncertainty to visualize"}.
