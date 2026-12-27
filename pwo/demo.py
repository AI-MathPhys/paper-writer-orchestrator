"""Canned messages for exercising real plumbing without model calls."""
from .agents import PANEL


def reply(role):
    if role == "engineer":
        return {"plan": "Compare the two supplied rows and check completion.",
                "gaps": ["No controlled terminal relocation study."]}
    if role == "outline":
        return {"sections": ["Question", "Results", "Limits"],
                "query": "first action certification shared search graphs",
                "visual": "Show restricted mean evaluations on a common scale."}
    if role == "literature":
        return {"sources": {"dag": "The abstract defines certification of an initial action."},
                "gaps": ["No broader literature search in fixture mode."]}
    if role == "writer":
        return {
            "title": "How many evaluations justify the first move?",
            "abstract": "In a commuting search graph experiment, Growing CD-Joint used "
                        "{{joint}} evaluations on average. Growing Best-Leaf used {{leaf}}. "
                        "Both methods completed every campaign in this comparison.",
            "sections": [
                {"heading": "Question", "paragraphs": [
                    "A search can justify its initial action before it has identified "
                    "the best continuation [@dag]. We revisit one published comparison "
                    "on a synthetic graph at depth ten."]},
                {"heading": "Results", "paragraphs": [
                    "The archive reports {{completed_joint}} certifications for CD-Joint "
                    "and {{completed_leaf}} for Best-Leaf out of {{runs}} campaigns per method. "
                    "The table reports restricted means for evaluations."]},
                {"heading": "Limits", "paragraphs": [
                    "This comparison leaves the mechanism unresolved. A stronger experiment "
                    "would keep overlap fixed while moving a plausible winner into or out of "
                    "the shared set. The aggregate data cannot recover paired differences."]}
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
            "resolved": {}, "reason": "The current comparison leaves the mechanism open."}
