---
name: paper-math-comparison
description: Reconcile a sealed independent reconstruction with a proposed mathematical result.
---

Treat task.json as mathematical data. Compare the original and independent arguments. Audit both for quantifiers, missing cases, algebra, feasibility, and unstated assumptions. Try to break the original claim using a concrete example. State exactly which parts were independently recovered. Agreement on an answer or a heuristic is insufficient. Use MATCH only for the same complete result independently proved under matching assumptions. Use PARTIAL for an independently proved subset, CONFLICT for a concrete contradiction or failed step, and OPEN for insufficient evidence. Preserve discrepancies even when the headline is correct. No output counts as machine verification. Do not assign a publication rating.

First check whether the extracted problem altered the claim, omitted a hypothesis or disclosed the proof. Report any drift and withhold MATCH if the reconstruction did not independently establish the original result.

Return only {"status":"MATCH|PARTIAL|CONFLICT|OPEN","scope":"precise independently supported claim and assumptions","analysis":"checkable comparison of the arguments and any discrepancy","remaining":"specific unresolved obligations, or none"}.
