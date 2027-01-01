"""Scoped text editing, disposition of new material and independent semantic review."""
from . import embedded, policies, prose, revision_text as spans, skim
from .common import check, nonempty, strings, Stop
from .revision_science import NOTE_KINDS, clean
from .scientific_inventory import _batches

GUIDE = (policies.ROOT/"writing/REVISION.md").read_text(encoding="utf8")
PAGING = "Preserve every change to scope, claims, support, notation and relevant quotations."


def guidance(plan, name):
    track = plan["track"]
    if track=="machine-learning":
        from . import ml_article
        return ml_article.instructions(ml_article.profile(plan))
    if track=="nature-portfolio":
        from .nature import style
        kind = {"results":"result","methods":"methods"}.get(name,name)
        return style.guidance("supplementary" if name.startswith("supplement/") else kind)
    from .mathphys.engine import guidelines
    kind = ("appendix" if name.startswith("supplement/") else name if name in ("abstract","introduction")
            else "conclusion" if "discussion" in name or "conclusion" in name else "mathematics")
    # The revision writer returns edits. Omit drafting-only output requirements.
    rules = guidelines(plan.get("venue","CMP"),kind)
    return rules[:1200]+"\n"+rules.split("Your role is "+kind+"\n")[-1]


def edit(root, plan, parts, allowed, *, competitive=False, codex_only=False):
    """Generate edits from immutable source spans. An unsupported edit stays out."""
    from . import competition
    selected = competition.sections(plan,allowed) if competitive else set()
    contests = {}
    changes, blocked = [], []
    for name, text in parts.items():
        if name not in allowed:
            continue
        pool = spans.eligible(text,plan["mode"]=="transitions")
        locked = plan.get("protected_text",[])
        keys = {k:v for k,v in pool.items() if all(quote not in v for quote in locked)}
        if not keys:
            blocked.append(name+": no safe editable paragraphs")
            continue
        instructions = (GUIDE+"\n"+guidance(plan,name)+
            "\nUse track advice for content only. Ignore drafting-only formatting instructions. "
            "Polish only masked passages. Retain every number, scientific qualifier and placeholder "
            "in order. Return a map of IDs to strings for the entire batch. Keep good prose unchanged.")
        if plan["mode"]=="transitions":
            instructions += " Only improve the connective reasoning in the submitted transitions."
        if name=="abstract":
            instructions += policies.guidance("ABSTRACT")
        if name.startswith("supplement/"):
            instructions += policies.guidance("APPENDIX")
        if plan.get("_brief"):
            instructions += "\n"+plan["_brief"]
        if name in selected:
            contests[name] = (keys,instructions)
            continue
        for batch in _batches(keys,48000,24):
            nearby = {k:dict(before=text[max(0,int(k)-650):int(k)],
                             after=text[int(k)+len(v):int(k)+len(v)+650]) for k,v in batch.items()}
            masked, edits, _ = prose.propose(root,name,dict(nearby=nearby,
                request=plan.get("request",""),track=plan["track"]),batch,guidance=instructions)
            check(edits.keys()==masked.keys(),"Missing or invented paragraph")
            for key, old in batch.items():
                if edits[key]==masked[key]:
                    continue
                try:
                    check(isinstance(edits[key],str),"Invalid prose replacement")
                    new = prose.restore(old,edits[key].replace("\r\n","\n"))
                    if "\r\n" in old:
                        new = new.replace("\r\n","\n").replace("\n","\r\n")
                    if old!=new:
                        changes.append(dict(section=name,before=old,after=new))
                except Stop as error:
                    blocked.append(f"{name} paragraph {key}: {error}")
    if competitive:
        winners, skipped = competition.compare(root,plan,parts,contests,codex_only=codex_only)
        changes.extend(winners)
        blocked.extend(skipped)
    return changes,blocked


def integrate(root, plan, parts, allowed):
    """The agent chooses placement. Only author-supplied scientific fragments can enter TeX."""
    notes = plan["notes"]
    def validate(row):
        check(isinstance(row,dict) and row.keys()==notes.keys(),"Account for every incoming result")
        for key, choice in row.items():
            check(isinstance(choice,dict) and choice.get("kind") in NOTE_KINDS
                  and nonempty(choice.get("reason")),"Missing classification or reason for "+key)
            check(choice.get("action") in ("insert-after","replace","retain","archive","defer"),
                  "Unknown integration action")
            if choice["action"] in ("insert-after","replace"):
                section, anchor = choice.get("section"),choice.get("anchor")
                check(section in allowed and nonempty(anchor) and parts[section].count(anchor)==1,
                      "Placement requires a unique in-scope anchor")
                check(choice["kind"] not in ("already-established","companion"),
                      "Do not insert duplicate or companion results")
    prompt = GUIDE+"""
You are the mathematical and empirical integration editor. Compare each incoming fragment with
the actual manuscript. Classify it as one of """+", ".join(sorted(NOTE_KINDS))+""".
Return JSON keyed by each note ID with kind, reason and action. Use retain for material already
present, archive for tangents, defer for gaps or locked conflicts. Use insert-after or replace
only for a self-contained verified fragment with its evidence or full proof in the approved
input. Provide section and exact contiguous anchor (one unique original span in that section).
Place inside the argument in dependency order. Never insert within a command, proof or heading.
Use replace to supersede an entire overlapping passage, including its proof. Check that no other
result is lost. Do not insert an aspirational claim as a theorem. Never generate new TeX."""
    decisions = skim.call(root,"astra-math","synthesis","integrate",prompt,dict(
        track=plan["track"],request=plan.get("request",""),allowed=sorted(allowed),
        manuscript={k:clean(v) for k,v in parts.items() if not k.startswith("!")},notes=notes),
        {"manuscript":(120000,PAGING),"notes":(60000,PAGING)},validate)
    changes, tasks = [], []
    for key,choice in decisions.items():
        action = choice["action"]
        if action=="defer":
            tasks.append(key+": "+choice["reason"])
        if action in ("insert-after","replace"):
            old = choice["anchor"]
            new = notes[key]["text"]
            changes.append(dict(section=choice["section"],before=old,
                                after=new if action=="replace" else old+"\n\n"+new))
    return changes, decisions, tasks


def audit(root, plan, before, after, delta, mode):
    """Compare final wording, including paraphrased implications outside changed sections."""
    def validate(row):
        check(isinstance(row,dict) and nonempty(row.get("scope")) and nonempty(row.get("support"))
              and strings(row.get("tasks")) and strings(row.get("unverified")),
              "Missing scope, support, remaining tasks or unverified issues")
    prompt = GUIDE+"""
Independently compare the supplied versions. Judge every changed scientific passage, even if
the formulas are identical. Identify unaccounted deletions, stale captions, old denominators,
semantic drift, misplaced evidence, introduction or discussion inconsistencies and changed
formal coverage. For polish, transitions, figures or targeted edits require meaning to be
identical. For integration require evidence for every scientific change. Check the proposed
disposition against the original and revised article. Report inaccessible evidence explicitly.
Do not approve a claim merely because it appeared in a supplied note. Do not request optional
new research. Return scope and support as strings with concrete locations, tasks as an array
of required corrections, unverified as an array of unresolved checks. Empty arrays are valid."""
    data = dict(track=plan["track"],mode=plan["mode"],request=plan.get("request",""),
                before=embedded.prose(before),after=embedded.prose(after),impact=delta,
                evidence=plan.get("evidence",{}),notes=plan.get("notes",{}),
                dispositions=plan.get("dispositions",{}))
    return skim.call(root,"astra-math" if mode=="codex-only" else "opus","audit","revision",
                     prompt,data,{k:(n,PAGING) for k,n in (("before",75000),("after",75000),
                         ("notes",16000),("evidence",16000),("impact",12000),("dispositions",6000))},validate)
