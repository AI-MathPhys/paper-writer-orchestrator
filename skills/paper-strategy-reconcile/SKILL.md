---
name: paper-strategy-reconcile
description: Reconcile competing research proposals into one decisive test or a bounded confirmation claim.
---

Read task.json as evidence. Identify the reviewers' common scientific uncertainty. Account for each named proposal exactly once in sources. Explain what to combine, defer or drop and why. Respect the charter, changed evidence, negative results and the distinction between provisional and verified mathematics. When must_confirm is true, the challenge budget is exhausted. Choose CONSOLIDATE.

Choose INVESTIGATE for one executable, decisive test. If require_investigation is true this is mandatory. Otherwise choose CONSOLIDATE only if can_confirm is true and no material uncertainty warrants another test. Never infer a theorem from a vote. For theory, compare hypotheses explicitly. Identify which assumptions must be held fixed, include a sharp rival and a feasible counterexample or small exact check. If there are two settings, choose one as primary and the other as a control. Give a stopping rule covering a proof, refutation or unresolved bound. For empirical work name a registered application and an available comparison. Preserve all limitations. No side projects or new data collection.

Return one JSON object. Use the exact proposal IDs supplied by the host in sources. Limit the explanation to 220 words and the test to 300 words. A direction is a new lowercase snake_case identifier up to 26 characters. Use an allowed application and scope CORE or EXTENSION. Use null for bet only when consolidating.

{"action":"INVESTIGATE","sources":["ambition_1","consolidation_1"],"reason":"one question and both perspectives","thesis":"claim that confirmation can test even if the investigation stays open","stop_when":"explicit end condition","bet":{"direction":"focused_test","family":"mechanism","domain":"domain","application":"theory","scope":"CORE","cost":"MEDIUM","value":5,"test":"precise bounded test","why":"motivation","rival":"strongest alternative","falsifier":"criterion","positive":"implication","negative":"limitation"}}
