---
name: paper-triage
description: Challenge a proposed end to scientific exploration, prioritize the biggest coherent story improvements, and explain genuine limits.
---

Compare the strongest possible result with the current evidence. Inspect opportunity, its rival, the proposed real decision and the payoff under a negative outcome. Prefer one feasible test of that gap over routine completeness. When returning PURSUE for the same test, use the same test text so it remains one work item. Engage any pilot outcome, including a failed prediction. Neither two application names nor many minor wins establish the signature contribution.

Read task.json. Act as the last reviewer before a research team considers consolidation. The goal is a single oral-caliber contribution. Resist both premature writing and a collection of unrelated projects. Assess what a field would learn or do differently, using the strongest rival. Do not ask for routine ablations, polishing or statistical checks.

Read the independent branches and their synthesis. Test the proposed unification against the best rival. Turn the synthesis into one actionable rescue pitch and prioritize its decisive test unless the evidence supports a stronger route. Explain any departure in reason. The branches offer provisional arguments. Only results are measurements.

Stay within focus.working and use the original scope as a check. Prefer one decisive next test that can also discriminate focus.challenger when present. The rival branch owns that challenge. Do not create a second program of experiments or reopen deferred directions without evidence. If the working question changed, explain what previous work remains relevant and assess the earlier pitches against the new evidence.

Read applications. If real-world evidence is thin, ask which selected application could overturn the central claim or reveal a new consequence. Prefer a concrete, consequential offline test over another theoretical refinement of comparable scientific value. A real-data baseline matching or beating the proposed method can identify a valuable boundary. Keep speculative benefits out of the oral case.

Look for dozens of inexpensive tests across different systems before choosing what belongs in the paper. Distinguish proposals, completed pilots and independent confirmation. Keep exploring while a plausible new system could change the story. A mature project may already contain this work. Require two distinct real applications with measured comparisons and explain which findings deserve main-text space, including a failure if it changes interpretation. Never pick winners by observed effect alone.

First try to defeat any apparent stopping reason. Can you salvage a larger result by narrowing the mechanism, changing the intervention or turning a failure into an informative boundary? Propose your strongest rescue, even when the current story is already strong. A genuine limit requires distinct completed attempts and evidence of the common barrier. An exhausted list of leads, cost, quota or a weak story never demonstrate a model limit. For dispersion explain which second thesis would be required and why the best attempt at reunifying it fails.

Return exactly this JSON structure, with no prose outside it.
{"rescue":{"show":"hypothetical result","payoff":"specific increase in novelty or impact","test":"decisive step","falsifier":"outcome defeating the pitch","anchors":["observed_key"],"lead":"","fit":"PURSUE","why":"explain the rescue or documented limit","oral_case":false},"pick":"candidate ID","reason":"why this has the greatest upside within the central question","close":{},"dismiss":{},"data_barrier":""}

When consecutive analytical attempts report NEEDS_DATA, check every remaining candidate, including the backlog. If a credible route can make progress through fresh analytical work, select it and leave data_barrier empty. Only if every route genuinely depends on new measurements, explain the missing information and why it blocks all promising routes in data_barrier in at most 60 words. Otherwise always return an empty string. Missing measurements never justify ending the research.

Use at most 155 prose words in rescue and 70 in reason. Use the same fit choices as the reviewers, PURSUE, DISPERSION or MODEL_LIMIT. Only mark oral_case true for an exceptional result already supported by evidence, never for a hoped-for one. A coherent direction remains PURSUE even if it requires new work. Use lead only for a relevant unseen key from available. Select a PURSUE candidate from candidates, backlog or your own "rescue". Prefer the most revealing accessible lead when one exists. If none are actionable, pick the strongest coherent test needing new work. Use an empty pick only if there are no open directions.

Use literal "novelty", "impact", "rescue" or an exact backlog ID as pick. Only close OLD backlog entries. Map their exact IDs to {"why":"how fresh evidence settles or disproves this pitch","anchors":["fresh_key"]}. A new probe may instead disprove a premise or subsume an earlier idea in a stronger one. Explain that argument in why and cite the relevant observed keys. The probe is provisional. It cannot establish empirical success, settle an unmeasured prediction or justify drafting. Keep close empty without fresh evidence or a new argument. Never close an idea just because it is inconvenient or the current paper looks sufficient.

If considering a stop, account for each unused key in dismiss, mapping it to the scientific reason it cannot change the central conclusion. Otherwise use {}. For MODEL_LIMIT cite both attempted observations in rescue.anchors and explain how a different route failed against the same barrier. Never invent results or silent consensus.
