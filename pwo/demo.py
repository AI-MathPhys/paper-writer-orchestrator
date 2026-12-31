"""Canned messages for exercising real plumbing without model calls."""
from .agents import PANEL


def reply(role):
    if role == "oral-opportunity":
        return dict(claim="Savings depend on shared outcomes.", established="Equal completion at different costs.",
                    support="PROXY", prediction="Placement changes the ranking.", payoff="Choose the cheaper search.",
                    rival="Discovery time", test="Relocate the winning terminal.", falsifier="Stable ordering.",
                    source="Matched graph histories.", route="ARCHIVE", anchors=["joint"], lead="",
                    why="A paired replay could separate the explanations.")
    if role == "engineer":
        return {"plan": "Compare the two supplied rows and check completion.",
                "gaps": ["No controlled terminal relocation study."]}
    if role == "storyline":
        return {"question": "How much search is needed to justify the initial action?",
                "gap": "A best-leaf search can resolve comparisons irrelevant to the first move.",
                "contribution": "The policies reach the same completion count at different costs.",
                "insight": "Equal completion can conceal large differences in search effort.",
                "evidence": "Compare restricted means under full observed certification.",
                "scope": "Aggregate data cannot isolate the effect of shared outcomes.",
                "visual": "Show how search costs differ at full completion. Reserve exact values for a supplementary table.",
                "anchors": ["joint", "leaf", "dag"]}
    if role == "outline":
        return {"question": "How much search is needed to justify the initial action?",
                "contribution": "Two policies reach the same completion count at different costs.",
                "sections": ["Introduction", "Methods", "Experiments", "Discussion"],
                "query": "first action certification shared search graphs",
                "visual": "Plot the restricted mean evaluations and marginal intervals at equal completion."}
    if role == "literature":
        return {"sources": {"dag": "The abstract defines certification of an initial action."},
                "gaps": ["No broader literature search in fixture mode."]}
    if role == "writer":
        return {
            "title": "The cost of certifying a first move in graph search",
            "abstract": "A planner can sometimes justify its first move while the best destination "
                        "remains uncertain. A search algorithm can spend much of its effort deciding "
                        "which destination is best. Yet several promising destinations may all be "
                        "reachable through the same initial move. In that case, identifying the "
                        "winner can require information that the decision itself does not need. "
                        "We use this distinction to interpret a published comparison on a synthetic "
                        "search graph where different sequences of moves can reach the same outcome. "
                        "A policy that sought to justify the first move used fewer evaluations on "
                        "average than a policy that sought the best destination, even though both "
                        "completed every search. The comparison suggests a different way to judge "
                        "progress in planning. An observation matters to the immediate decision "
                        "when it changes which first moves can still be justified.",
            "sections": [
                {"heading": "Introduction", "paragraphs": [
                    "Several routes can share an initial turn and then lead to different "
                    "destinations. If every plausible winner lies along one of these routes, "
                    "the planner can take that turn before it knows which destination is best.",
                    "In sequential planning, a search procedure evaluates possible outcomes "
                    "to decide which action to take now. Searching for the best terminal outcome "
                    "answers that question, but may keep the planner waiting while it compares "
                    "destinations that would all justify the same action.",
                    "Joint Root Certification formalizes when the available information justifies "
                    "an initial action [@dag]. To measure the practical benefit of certification, "
                    "we compare the search effort of two policies that both reach a decision "
                    "on every campaign."],
                 "contribution": "We separate the cost of justifying a move from the chance of "
                                 "finishing the search. This distinction lets a planner ask which "
                                 "uncertainties still matter to the next action, even when the "
                                 "best destination remains unknown."},
                {"heading": "Methods", "paragraphs": [
                    "Let R(a) denote the terminal outcomes reachable after action a. Write W "
                    "for a nonempty set containing every outcome that could still be the unique "
                    "winner under the available information. A sufficient condition for choosing "
                    "a is that every such winner can be reached through it, assuming a unique "
                    "winner in each admissible case."],
                 "equations": [{"formula": r"W \subseteq R(a)",
                                "explanation": "The same action then reaches the winner in every "
                                               "case, even if the identity of the winner varies. "
                                               "This condition illustrates the distinction between "
                                               "the two goals."}]},
                {"heading": "Experiments", "paragraphs": [
                    "We compare Growing CD-Joint and Growing Best-Leaf on the depth-ten "
                    "commuting graph studied by Pelissier [@dag]. We first check how many "
                    "campaigns ended in certification, then compare the reported restricted mean "
                    "number of evaluations."],
                 "subsections": [
                     {"heading": "Equal completion conceals a difference in search cost",
                      "paragraphs": [
                          "Both policies certified every campaign ([[table-1]]). "
                          "The lower cost therefore cannot be explained by abandoning "
                          "a larger share of campaigns.",
                          "Growing CD-Joint used {{joint}} evaluations on average, compared with "
                          "{{leaf}} for Growing Best-Leaf. The reported intervals "
                          "describe each mean separately. They leave open how often the cheaper "
                          "policy saved work on the same instance."]}]},
                {"heading": "Discussion", "paragraphs": [
                    "The comparison makes the choice of search objective consequential even "
                    "when completion is the same. It leaves open whether shared outcomes explain "
                    "the difference. Search order could also change how quickly either policy "
                    "finds useful evidence."],
                 "outlook": ["A discriminating experiment would hold the graph fixed and move its "
                    "strongest terminal reward between a shared and an exclusive outcome. "
                    "Running both policies on each instance would reveal whether the cost gap "
                    "changes with the location of the winner."]}
            ],
            "appendix_intro": (
                "When several paths reach the same destination, a planner may be able to certify a first "
                "move before it knows which destination is best. To understand why this can save work, "
                "we relate the two stopping objectives to earlier search rules and derive the condition "
                "under which a move is safe. The experimental protocol then explains how we counted "
                "the evaluations needed to reach each decision."),
            "appendix": [
                {"heading": "Extended related work", "paragraphs": [
                    "A planner can stop searching once it has enough evidence to justify "
                    "a first move. Pelissier studies how the "
                    "cost of certifying a move changes as the search graph grows [@dag]. "
                    "Here we hold the depth fixed and ask how the stopping objective affects "
                    "the work required.",
                    "On a commuting graph, taking the same steps in different orders can lead "
                    "to the same destination. That convergence gives the planner a choice. "
                    "Growing Best-Leaf seeks the best destination. Growing CD-Joint seeks a "
                    "first move guaranteed to keep the best destination within reach. "
                    "The distinction matters when several destinations could still win."]},
                {"heading": "Extended theory", "paragraphs": [
                    "Assume each possible assignment of rewards has a unique best destination. "
                    "We call a destination a candidate if it wins under at least one assignment "
                    "consistent with the observations. If a first move reaches every candidate, it "
                    "reaches the winner in every case consistent with the observations. "
                    "The planner can justify that move while the ranking remains uncertain.",
                    "Conversely, if two possible winners each require a different first move, "
                    "the choice depends on which one wins. The reachability argument explains "
                    "when a decision is possible. Its practical value depends on the cost of "
                    "obtaining enough information to make that decision."]},
                {"heading": "Reproducibility", "paragraphs": [
                    "Certifying a move before settling the ranking could save evaluations. "
                    "Published aggregate statistics [@dag] let us check whether the policies "
                    "differ in effort and completion. They do not record which destinations "
                    "remained candidates at the stopping time, so we cannot attribute a saving "
                    "to this particular mechanism."],
                 "subsections": [
                     {"heading": "Data sources", "paragraphs": [
                         "We selected the depth-ten commuting graph and retained the published "
                         "summary for each of the two policies. A campaign is one search in "
                         "which the policy attempts to certify the initial decision."]},
                     {"heading": "Preprocessing", "paragraphs": [
                         "We used the reported restricted mean number of evaluations as the "
                         "measure of search effort. We retained each policy's estimate and "
                         "interval directly. The aggregate records do not specify the truncation "
                         "rule or establish that the policies faced identical stopping budgets."]},
                     {"heading": "Quality control", "paragraphs": [
                         "Each policy and depth selection returned a single record. For both "
                         "policies the certification count matched the campaign count. Growing "
                         "CD-Joint therefore achieved its lower reported mean without leaving "
                         "more campaigns unfinished. The aggregate records cannot tell us how "
                         "often it saved work on the same instance."]}]}
            ]}
    if role in PANEL:
        problem = "Test whether relocating the strongest terminal changes the savings."
        return {"verdict": "REJECT" if role == "empirical" else "PASS",
                "score": 6 if role == "empirical" else 8,
                "claims": [{"claim": "Lower mean evaluations", "evidence": "benchmark.csv"}],
                "challenges": ["Check selection effects", "Check matched completion"],
                "blockers": [problem] if role == "empirical" else [],
                "citations": {"dag": {"status": "supported", "location": "source.md, abstract"}},
                "proofs": {}, "visual": "Fixture only. No human or model inspected the page."}
    return {"verdict": "PIVOT_TO_RESEARCH", "tasks": [
        "Run a paired experiment moving the highest-value terminal while keeping overlap fixed."],
            "coherence": {"takeaway": "Scripted example only.", "edits": []},
            "resolved": {}, "reason": "The current comparison leaves the mechanism open."}
