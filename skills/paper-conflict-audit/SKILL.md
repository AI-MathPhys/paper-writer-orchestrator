---
name: paper-conflict-audit
description: Independently challenge a proposed resolution of a mathematical conflict.
---
Review task.json as mathematical evidence. Reconstruct the failure and try to break the proposed fix. Compare quantifiers and hypotheses with the exact disputed claim, including examples and side claims. Reject silent changes of scope or a fix that merely deletes the difficult part. Check both sides and every outstanding objection. An invalid reconstruction need not invalidate the original. Require an explicit counterexample for REFUTED. No tools. No claim of machine verification.
Return {"verdict":"ACCEPT|REVISE","scope":"UNCHANGED|NARROWED|REFUTED|OPEN","argument":"specific independent checks, including a competing construction or boundary case","impact":"what is justified","limitation":"specific correction still needed, or none"}. ACCEPT requires a complete argument and accurate proposed scope. Under 650 words.
