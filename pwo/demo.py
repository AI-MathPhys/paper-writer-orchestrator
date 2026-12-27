"""Canned messages for exercising real plumbing without model calls."""
from .agents import PANEL


def reply(role):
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
                "visual": "Put means, intervals and completion in one table.",
                "anchors": ["joint", "leaf", "dag"]}
    if role == "outline":
        return {"question": "How much search is needed to justify the initial action?",
                "contribution": "Two policies reach the same completion count at different costs.",
                "sections": ["Introduction", "Methods", "Experiments", "Discussion"],
                "query": "first action certification shared search graphs",
                "visual": "Compare means and marginal intervals alongside completion in a single table."}
    if role == "literature":
        return {"sources": {"dag": "The abstract defines certification of an initial action."},
                "gaps": ["No broader literature search in fixture mode."]}
    if role == "writer":
        return {
            "title": "How much search does the first move require?",
            "abstract": "A search algorithm often has to recommend an initial action while many "
                        "possible continuations remain uncertain. When different actions can lead "
                        "to the same outcome, distinguishing between those continuations may do "
                        "little to improve the recommendation. We examine this distinction in a "
                        "published experiment on a synthetic graph where the order of some moves "
                        "does not matter. We compare a policy designed to certify the initial "
                        "decision with a policy that searches for the best terminal outcome. "
                        "Both policies issued a certificate in every campaign, yet the decision "
                        "policy used fewer evaluations on average. The difference raises a "
                        "question about which shared outcomes matter. Moving a strong candidate "
                        "from one branch to a region reachable through several branches would "
                        "change the information needed to justify a move while leaving the graph "
                        "itself intact. Such a comparison could help explain the observed gap.",
            "sections": [
                {"heading": "Introduction", "paragraphs": [
                    "Suppose two routes lead to the same promising destination. Learning which "
                    "destination is best may be expensive, even when one route already reaches "
                    "every plausible winner. How much search does the first turn require?",
                    "Joint Root Certification formalizes the question of when the available "
                    "information justifies an initial action [@dag]. We examine a published "
                    "comparison in which both search policies finish every campaign. This "
                    "allows us to ask how their evaluation costs differ at equal completion."]},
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
                    "finds useful evidence.",
                    "A discriminating experiment would hold the graph fixed and move its "
                    "strongest terminal reward between a shared and an exclusive outcome. "
                    "Running both policies on each instance would reveal whether the cost gap "
                    "changes with the location of the winner."]}
            ],
            "appendix": [
                {"heading": "Extended related work", "paragraphs": [
                    "Pelissier considers certification as the search graph grows [@dag]. The "
                    "comparison here isolates the difference between two policies at a common "
                    "depth. It cannot establish how their costs scale as graphs grow."]},
                {"heading": "Extended theory", "paragraphs": [
                    "If two plausible winners remain and both are reachable through the same "
                    "action, resolving their order is unnecessary for that choice. If instead "
                    "each is reachable only through a different action, the two cases require "
                    "different recommendations. This set argument describes a sufficient "
                    "condition and gives no bound on the cost of learning it."]},
                {"heading": "Reproducibility", "paragraphs": [
                    "The analysis uses published aggregate statistics [@dag]."],
                 "subsections": [
                     {"heading": "Data sources", "paragraphs": [
                         "Select the depth-ten commuting scaling results for Growing CD-Joint "
                         "and Growing Best-Leaf. These policies address the two search goals "
                         "under comparison."]},
                     {"heading": "Preprocessing", "paragraphs": [
                         "Retain the campaign counts, certification counts and restricted "
                         "mean evaluations for each policy. Display the means to two decimal "
                         "places without pooling observations across policies."]},
                     {"heading": "Quality control", "paragraphs": [
                         "Each policy and depth selection returned a single record. We compared "
                         "the certification count with the campaign count for each policy. "
                         "Individual trials were unavailable for a paired analysis."]}]}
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
