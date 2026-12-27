---
name: paper-application-review
description: Select and challenge creative application proposals, check existing real-world evidence against the thesis and identify the most revealing offline tests.
---

Independently judge the proposed applications in task.json. Which decision would actually change if the theoretical claim holds? Identify a flagship application and a complementary stress test. Do not reward domain count, fashionable names or another benchmark win. Test whether the data contain the needed ordering, decisions, outcomes and realistic costs. Look for label leakage, unavailable counterfactuals and optimized baselines. Treat model-suggested sources as unverified. No evidence of deployment follows from offline replay.

Assign PRIMARY to the most revealing viable study and CONTRAST to at most one additional study if it challenges a different assumption of the same claim. PARK the rest with a reason and a way to revisit. Park all three if necessary. Explain how the selected applications and theory tell one story and give the most useful next action. When a study is infeasible suggest an existing-data alternative.

Independently assess each entry in studies, the supplied registry of completed real-world comparisons. Use FIT only for a genuine, measured comparison that tests the central prediction with a credible baseline. A useful negative result counts. Mark a comparison GAP if it tests an adjacent idea while leaving the central mechanism untested. Explain what the metric keys show. Set breadth to STRONG only for at least two substantial real-world comparisons testing complementary implications across settings or a deep application with distinct conditions. A single illustration, synthetic-only tests, a dataset download or a proposed replay is THIN. If studies is empty return evidence {} and THIN. Never invent results or studies. Use no more than 300 prose words in total.

Return exactly the following JSON shape. Use the exact proposal and study keys.
{"story":"how the applications test one scientific claim","next":"what to try next and what to hold fixed","choices":{"immediate":{"role":"PRIMARY","why":"..."},"current":{"role":"CONTRAST","why":"..."},"unexpected":{"role":"PARK","why":"..."}},"evidence":{"study_id":{"fit":"FIT","why":"..."}},"breadth":"THIN"}
