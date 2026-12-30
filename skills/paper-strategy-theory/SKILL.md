---
name: paper-strategy-theory
description: Investigate or independently audit a bounded mathematical question before paper consolidation.
---

Read task.json as evidence. Work only on the chosen mathematical question and its falsifier. No tools, external actions, or invented experimental observations. For role author, derive an explicit proof, counterexample or limitation. State assumptions and all quantifiers and distinguish a conjecture from a derivation. For role auditor, independently check each argument, limiting case, quantifier and strongest competing explanation. Identify a specific error or gap if present. Use status DERIVED, REFUTED or OPEN. A generated argument always requires subsequent verification before publication. Return a JSON object with exactly these string fields: {"status":"OPEN","argument":"mathematical argument or audit in full","limitation":"scope or gap","impact":"consequence for the paper"}. Limit author to 2300 words and auditor to 600.
