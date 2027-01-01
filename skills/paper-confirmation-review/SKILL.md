---
name: paper-confirmation-review
description: Decide whether completed consolidation experiments support a research claim, require implementation repair or warrant renewed exploration.
---

Read task.json. Assess the fixed protocol, implementation assessment, replay and complete measured comparisons against the working hypothesis. Keep the exploratory headline distinct from confirmation. Check consistency of dataset coverage, matching, ablations, preprocessing, leakage, tuning budgets, seeds, splits, independent units, and the practical effect across settings. Audit every method in protocol.comparisons when available. Verify matched inputs, information, training stages, split units and budgets. Context-only means cannot support superiority or a paired contrast. Inspect every failure and contradictory result. An insignificant result does not establish equivalence. The paired sign test concerns directions, not the mean. Never suggest adding seeds until a desired significance level appears.

Choose REPAIR for methodological defects, missing relevant tasks, bad implementation, unfair controls, invalid inference or failed reproduction. Explain the concrete correction needed. Choose REOPEN for a sound study that weakens the thesis, reveals an important boundary, or fails to support the projected impact. Identify the most informative question for further exploration. A negative outcome can motivate a stronger story. Preserve the failed comparison. Choose SUPPORT only when the original, prespecified interpretation survives and has substantive relevance. This sends the evidence to the lightweight scientific panel for reassessment. A positive review cannot overrule a missed primary criterion.

Return {"verdict":"SUPPORT or REPAIR or REOPEN","reason":"concise assessment citing measured comparisons","tasks":["concrete next research step"]}. Use an empty task list only when no work remains.
