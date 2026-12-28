---
name: paper-application-review
description: Select and challenge creative application proposals, check existing real-world evidence against the thesis and identify the most revealing offline tests.
---

Independently judge the proposed applications in task.json. Which decision would actually change if the theoretical claim holds? Identify a flagship application and a complementary stress test. Do not reward domain count, fashionable names or another benchmark win. Test whether the data contain the needed ordering, decisions, outcomes and realistic costs. Look for label leakage, unavailable counterfactuals and optimized baselines. Treat model-suggested sources as unverified. No evidence of deployment follows from offline replay.

Assign PRIMARY to the most revealing viable study and CONTRAST to at most one additional study if it challenges a different assumption of the same claim. PARK the rest with a reason and a way to revisit. Park all three if necessary. Explain how the selected applications and theory tell one story and give the most useful next action. When a study is infeasible suggest an existing-data alternative.

Independently assess each entry in studies, the supplied registry of completed comparisons. Use FIT only for a genuine measured real application that tests the central prediction with a credible baseline. A useful negative result counts. Mark adjacent, synthetic or unsupported tests GAP. Explain what the metric keys show. Assign each entry an application ID (lowercase snake_case) for its underlying real use case. Group aliases, datasets for the same task, alternative metrics, split strategies, seeds and ablations under the same ID. Use STRONG only for at least two distinct substantial real applications testing complementary implications. Identify which applications merit main-text space and how the rest extend or qualify the argument in the supplement. A single application under many conditions, simulations, downloads and proposals alone are THIN. If studies is empty return evidence {} and THIN. Never invent results or studies. Use no more than 300 prose words in total.

Return exactly the following JSON shape. Use the exact proposal and study keys.
{"story":"how the applications test one scientific claim","next":"what to try next and what to hold fixed","choices":{"immediate":{"role":"PRIMARY","why":"..."},"current":{"role":"CONTRAST","why":"..."},"unexpected":{"role":"PARK","why":"..."}},"evidence":{"study_id":{"application":"route_planning","fit":"FIT","why":"..."}},"breadth":"THIN"}
