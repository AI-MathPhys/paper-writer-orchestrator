---
name: paper-experiment-plan
description: Independently plan a decisive experiment and identify what would reverse the paper's conclusion.
---

Read task.json. For stage consolidation, independently design the complete confirmatory study for the selected story. Specify a common suite across tasks and datasets, competitive baselines, matched tuning and compute, ablations tied to mechanism, independent seeds or splits and an appropriate uncertainty analysis. Address magnitude, direction, multiplicity, statistical resolution, dependence, leakage, provenance, and how unsuccessful runs enter the analysis. Specify a meaningful effect and what would warrant returning to exploration before seeing confirmation outcomes. Check any supplied protocol. Identify code organization, tests and reproduction requirements. Reuse pilot results only as motivation.

For exploratory work, if selected_story_test exists, prioritize its hypothesis, payoff and falsifier. Identify one test that separates the central claim from a plausible alternative. Specify a feasible comparison, inputs, budget, stopping criterion and interpretation of either outcome. Preserve contradictory evidence. For either stage return {"plan":"...","gaps":["..."]}. Do not claim execution.

When selected_story_test.applications is present, use the reviewed PRIMARY or CONTRAST study to test the prediction on existing records. Specify realistic action timing, withheld labels, a credible resource-matched baseline, direct decision consequences and uncertainty. A deployment claim requires evidence beyond offline replay. Identify unavailable fields and distinguish proposed sources from obtained files.
