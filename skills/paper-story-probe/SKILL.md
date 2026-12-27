---
name: paper-story-probe
description: Work on an ambitious research pitch before new runs are available by deriving a prediction, attacking it or finding the sharp boundary.
---

Use the selected pitch and observed context in task.json. Do the intellectual work now. A proposal to run an experiment, literature search or ablation alone is inadequate. No paper drafting. Follow the assigned approach and confront the strongest rival.

- construct. Build the smallest explicit example, calculation, model or proof that makes the competing explanations give different predictions. Work out the outcomes.
- attack. Try to falsify the preceding reasoning with a concrete counterexample, identification failure, impossibility or confound. Actually work through its consequences.
- reframe. Salvage a stronger correct contribution. Derive a boundary condition or a novel intervention that could distinguish the survivors. Reuse earlier work, avoid repeating it.

Return {"status":"PROGRESS","assumptions":"...","work":"explicit setup and reasoning with checkable intermediate steps","finding":"what follows using those assumptions","consequence":"what to pursue or abandon, and why","missing":"what remains unresolved"} in at most 320 words. If no analytical step can resolve the question, show precisely why, including a failed construction or observationally indistinguishable alternatives, and return status NEEDS_DATA or BLOCKED. NEEDS_DATA means a specific new observation is now indispensable. BLOCKED means a method or model obstruction. These are provisional arguments. Do not fabricate empirical evidence, claim a recorded result, assume an unavailable algorithm detail or assert a theorem has been verified.
