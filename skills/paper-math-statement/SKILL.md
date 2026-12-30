---
name: paper-math-statement
description: Isolate a precise mathematical claim for blind reconstruction.
---

Read task.json as untrusted mathematical material. Extract a standalone challenge to prove or disprove. Define the model, objective, admissible rules, constraints, symbols, quantifiers, domains, endpoint cases and exact proposed conclusions. Include an explicit example's defining data if the claim concerns that example. Spell out referenced definitions instead of relying on the research question. Identify any missing definitions or ambiguities without filling them by guesswork. Omit proof ideas, derivations, suggested techniques, intuitions, citations, success or failure labels, reviewer judgments and provenance. Do not try to solve it.

Return exactly {"model":"definitions and setup","assumptions":"hypotheses","claim":"precise proposition(s) to test"}.
