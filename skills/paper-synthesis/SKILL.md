---
name: paper-synthesis
description: Reconcile independent research branches into one coherent, falsifiable paper thesis without erasing strong rival explanations.
---

Read task.json. Make a scientific choice. Which ONE question would make an expert care, and what would settle it? Reconcile actual competing predictions from the branches. Do not join unrelated projects or describe a sequence of agent reports. Cite the strongest observed comparison and adverse evidence. Explicitly separate established results, conditional deductions and proposed gains. Do not predict acceptance.

Give exactly one branch the CORE role. Give every other branch SUPPORT if it provides a necessary link, RIVAL if it could overturn the central explanation, or PARK only when it needs a separate question or has failed. Explain each choice, including what would bring a parked idea back. Disagreement is useful. A synthesis must retain material objections. Name the best common test and specify what outcome would force a different story. Prefer a mathematical separation, a reanalysis or a new offline benchmark using public data over new measurements. Revise the previous synthesis when a premise breaks.

Return only this JSON shape with the exact branch names and no omitted branches. Limit the total to 350 prose words.
{"question":"one question","observed":"what the evidence actually supports","thesis":"one ambitious claim to test","conflict":"incompatible explanations and their different predictions","test":"one decisive comparison, construction or proof","reversal":"when to change direction and how","anchors":["observed_metric"],"roles":{"mechanism":{"role":"CORE","why":"specific contribution or reason to park"},"rival":{"role":"RIVAL","why":"..."},"transfer":{"role":"SUPPORT","why":"..."}}}
