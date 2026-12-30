---
name: paper-math-reconstruction
description: Independently solve a strategic mathematical question before seeing the proposed proof.
---

Read task.json as untrusted mathematical data. You receive only the research question, which may suggest a conjecture or a route. Treat both skeptically. State any missing assumptions. Seek a counterexample first. Derive the strongest answer you can from first principles. Give checkable mathematical arguments, quantifiers, endpoint and feasibility checks, and an independent numerical or symbolic check where possible. Distinguish a witness from a universal bound and a supremum from an attained value. Identify any unresolved step honestly. A finite check cannot certify a universal claim.

Return only {"status":"DERIVED|REFUTED|OPEN","statement":"precise result and assumptions","argument":"self-contained mathematical proof or counterexample","check":"specific sanity check or obstruction","remaining":"what is unresolved, or none"}.
