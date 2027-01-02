"""A goal-scoped editorial pass never overwrites the imported source or certifies a release."""
from . import intake_review, policies, policy, revision_agents, revision_text
from .common import Stop, check, nonempty, strings, write

REVIEW = """
Act as an independent journal referee of the CURRENT manuscript. Apply the track and venue norms.
Review each supplied section in context for evidence, rigor, calibration, structure, readability and flow.
Ignore administrative metadata, affiliations and author count. Resolve prior issues by inspecting the text.
Identify only necessary corrections. Separate substantive missing evidence from fixable prose.
Return one JSON {verdict:"PASS"|"REVISE"|"EVIDENCE"|"BLOCKED",reason:"...",edits:["section and actionable edit"]}.
EVIDENCE means a specific scientific blocker. BLOCKED means missing material or consent outside the
editable copy. REVISE requires a concrete prose correction. PASS requires no unresolved corrections.
Never claim to verify unavailable plots, source code, citations, formal proofs or release readiness.
"""


def pages(parts, limit=78000):
    page, used = {}, 0
    for key, text in parts.items():
        if key.startswith("!") and not key.startswith("!references"):
            continue
        for i in range(0, len(text), limit):
            block = text[i:i+limit]
            if used + len(block) > limit:
                yield page
                page, used = {}, 0
            page[key if not i else f"{key} continued at {i}"] = policy.review_text(block)
            used += len(block)
    if page:
        yield page


def review(ask, critic, packet, parts, folder):
    if packet["track"] == "nature-portfolio":
        from . import lengths
        from .nature import style
        text = "".join(parts.values())
        audit = style.audit_imported(text, list(style.split_existing(text)),
                                     lengths.nature_plan(packet["target"] or "Nature Communications"))
        write(folder/"architecture-audit.json", audit)
        packet = dict(packet, architecture=audit)
    reports = []
    for i, section in enumerate(pages(parts), 1):
        reply = ask(critic, "review", REVIEW + policies.assemble("review"),
                    dict(packet, passage=i, sections=section))
        check(reply.get("verdict") in ("PASS", "REVISE", "EVIDENCE", "BLOCKED")
              and nonempty(reply.get("reason")) and strings(reply.get("edits"))
              and (reply["verdict"] != "REVISE" or reply["edits"])
              and (reply["verdict"] != "PASS" or not reply["edits"]), "Invalid review decision")
        reports.append(reply)
    check(reports, "No readable sections")
    write(folder/"review.json", reports)
    verdict = next(v for v in ("EVIDENCE", "BLOCKED", "REVISE", "PASS")
                   if any(r["verdict"] == v for r in reports))
    result = dict(verdict=verdict, reports=reports)
    if packet.get("architecture", {}).get("needs_restructure"):
        result["structure_tasks"] = packet["architecture"]["issues"]
        if verdict == "PASS":
            result["verdict"] = "BLOCKED"
    return result


def revise(ask, cfg, packet, parts, tex, folder):
    allowed = [k for k in parts if not k.startswith("!")]
    request = ask("astra", "polish", """Prioritize the pending referee corrections.
Choose up to four sections from editable. Do not silently broaden the paper or change scientific content.
Return JSON {sections:["exact key"],reason:"..."}. If only substantive changes remain, return an empty list.""",
                  dict(packet, editable=allowed))
    names = request.get("sections")
    check(strings(names) and len(names) <= 4 and set(names) <= set(allowed) and nonempty(request.get("reason")),
          "Invalid editorial scope")
    result, log = parts.copy(), []
    for name in dict.fromkeys(names):
        rules = revision_agents.guidance(dict(track=packet["track"], venue=cfg.get("venue", "CMP")), name)
        guide = rules + policies.assemble("polish") + policies.preferences(cfg, "polish", shared=True)
        editable = list(revision_text.eligible(parts[name], False).values()) if tex else [parts[name]]
        if not editable:
            continue
        task = guide + """
Use these editorial guidelines only for prose. Return JSON {changes:[{before:"...",after:"..."}]}.
Make up to three nonoverlapping local corrections in this section addressing the review.
Use unique verbatim spans from eligible paragraphs. Retain commands, math, numbers, citations,
scientific meaning, ownership and metadata. Never insert results. Use [] if the change is unsafe."""
        for attempt in range(2):
            reply = ask("astra", "polish", task, dict(packet, section=name, eligible=editable))
            try:
                check(all(nonempty(c.get("before")) and any(c["before"] in p for p in editable)
                          for c in reply.get("changes", []) if isinstance(c, dict)), "Outside editable paragraph")
                updated = intake_review.polish(parts[name], reply)
                if tex:
                    revision_text.guard("".join(parts.values()), "".join(dict(parts, **{name:updated}).values()),
                                        {name}, "polish")
                result[name] = updated
                log.append(dict(section=name, accepted=reply))
                break
            except Stop as exc:
                log.append(dict(section=name, rejected=str(exc)))
                task += "\nCorrect this rejected edit or abstain. " + str(exc)
    write(folder/"edits.json", dict(scope=request, log=log))
    before, after = "".join(parts.values()), "".join(result.values())
    if tex:
        revision_text.guard(before, after, set(names), "polish")
    return after, dict(reason=request["reason"], changed=[name for name in parts if parts[name] != result[name]])
