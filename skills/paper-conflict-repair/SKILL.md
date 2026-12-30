---
name: paper-conflict-repair
description: Resolve one explicit contradiction without changing the historical theorem.
---
Treat task.json as evidence. Locate the first invalid inference. Check both the original and its reconstruction, including exact counterexamples, couplings, infima versus attainment, and quantifier order. Diagnose extraction errors separately. Rework the proof from definitions. Retain every valid conclusion. If the original is wrong, exhibit the failure and state exactly what survives. Identify added assumptions explicitly. Never solve a weaker problem silently. Address all prior objections, including a failed Lean correspondence check if present. Never claim formal verification.

Return a JSON object with string fields
{"scope":"UNCHANGED|NARROWED|REFUTED|OPEN","diagnosis":"precise discrepancy and which side fails","change":"exact change to the hypotheses or conclusion, or none","test":"standalone corrected mathematical problem including every definition, no proof hints","argument":"self-contained rigorous proof or counterexample","impact":"consequence for the paper","limitation":"what remains unsolved and what must be withdrawn"}.
Use REFUTED only for an explicit refutation of the original proposition. Distinguish the result from its proof. If no defensible resolution exists use OPEN and explain the obstruction. Keep the argument under 2800 words.
