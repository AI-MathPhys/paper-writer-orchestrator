"""Compare scoped prose edits in fresh sessions and keep the source by default."""
from collections import defaultdict
from random import SystemRandom
import re

from . import agents, prose, revision_text, skim
from .common import Stop, check, nonempty, strings, write
from .formal import fingerprint
from .scientific_inventory import _batches

IMPORTANT = re.compile(r"^abstract(?: #\d+)?$|\b(?:intro(?:duction)?|discussion|outlook|conclusions?)\b",re.I)
LENSES = ("Clarify the question, the missing step and what the evidence permits a reader to infer.",
          "Improve the sequence of ideas and remove distractions while retaining precise qualifications.")
JUDGE = """Compare three anonymous versions of each passage. The order varies. Use only the supplied
words. Disregard guesses about origin, novelty, length or polish. Ask which wording best connects
the scientific question, evidence and implication for a reader of this section. Penalize any lost
qualification, precision, natural voice, or logical step. Distinguish material improvements from
stylistic preferences. Choose tie whenever there is no clear winner over BOTH alternatives.
Return an object keyed by every passage ID. Each value has winner (A, B, C or tie), merit
(material, minor or none), worth_changing (boolean), improvement (one concrete sentence identifying
what a reader learns or understands better), regressions (array of concrete losses or risks for the
winner, [] if none) and quotes (object with A, B, C, each a short exact phrase of 2 to 16 words
showing the relevant difference). The winner's quote must distinguish it from both alternatives.
Include that exact quote in improvement and explain the benefit in at least five additional words.
Use at most 300 characters per explanation. Do not rewrite any version."""
FIDELITY = """Independently test each proposed passage against its source in BOTH directions.
Check quantifiers, assumptions, causal language, uncertainty, attribution, comparisons, evidence
type, scope of proof, definitions, numerical meaning and implied consequences. Use the neighboring
text to check the logic. Veto even smooth wording if any claim or qualification is lost, added,
strengthened, weakened or unclear. Return an object keyed by every passage ID. Each value has
equivalent (boolean, true only when certain), reason (one specific sentence about the scientific
content checked, up to 300 characters) and concerns (array of issues or uncertainties, [] if none).
Do not rewrite either passage."""


def sections(plan, allowed):
    """An explicit selection can narrow or redirect a competition, never open a section."""
    if "competition_sections" in plan:
        names = plan["competition_sections"]
        check(strings(names) and len(names)==len(set(names)) and set(names)<=set(allowed)
              and all(not name.startswith(("!","@")) for name in names),
              "Use distinct exact open names in competition_sections")
        return set(names)
    if plan["mode"] not in ("polish","targeted"):
        return set()
    return {name for name in allowed if not name.startswith(("supplement/","!"))
            and IMPORTANT.search(name)}


def _restore(old, proposed):
    check(nonempty(proposed),"Missing draft")
    # Preserve the original paragraph boundary, including the newline before a TeX command.
    proposed = proposed.strip()+old[len(old.rstrip()):]
    text = prose.restore(old,proposed.replace("\r\n","\n"))
    if "\r\n" in old:
        text = text.replace("\r\n","\n").replace("\n","\r\n")
    heading = revision_text.HEAD.match(old)
    check(not heading or text.startswith(heading[0]),"Moved section heading")
    return text


def _specific(text):
    return nonempty(text) and len(text.split())>=5 and len(text)<=300


def _merit(row, options, record):
    """Require evidence tied to the compared wording before paying for a fidelity reading."""
    winner = row.get("winner")
    check(winner in ("A","B","C","tie"),"Missing or invalid comparison")
    record["winner"] = winner
    if winner=="tie" or record["order"][winner]=="original":
        record["reason"] = "tie" if winner=="tie" else "original preferred"
        return False
    merit, losses = row.get("merit"),row.get("regressions")
    check(merit in ("material","minor","none") and strings(losses)
          and type(row.get("worth_changing")) is bool,"Incomplete comparison")
    record.update(merit=merit,regressions=[s[:300] for s in losses[:3]],
                  worth_changing=row["worth_changing"])
    if losses or merit!="material" or not row["worth_changing"]:
        record["reason"] = "regression" if losses else "insufficient improvement"
        return False
    quotes = row.get("quotes")
    if not (isinstance(quotes,dict)
            and quotes.keys()==options.keys()
            and all(nonempty(q) and 2<=len(q.split())<=16 and len(q)<=200 and q in options[k]
                    for k,q in quotes.items())
            and _specific(row.get("improvement")) and quotes[winner] in row["improvement"]
            and _specific(row["improvement"].replace(quotes[winner],""))
            and all(quotes[winner] not in text for k,text in options.items() if k!=winner)):
        record["reason"] = "unsubstantiated improvement"
        return False
    record.update(improvement=row["improvement"],quotes=quotes)
    return True


def _review(root, track, model, stage, prompt, rows):
    def validate(response):
        check(isinstance(response,dict) and response.keys()==rows.keys(),
              "Missing or invented passage in "+stage)
    return skim.call(root,model,"audit",stage,prompt,dict(track=track,passages=rows),{},validate)


def compare(root, plan, parts, contests, *, codex_only=False):
    """Batch across sections. Neither writer sees another draft or any reader's verdict."""
    writers = ("astra","astra-math" if codex_only else "opus")
    judge = "astra-max"
    track = plan["track"]
    passages, records, changes, blocked = {},{},[],[]
    for name,(paragraphs,_) in contests.items():
        for offset,old in paragraphs.items():
            key = "p"+str(len(records)+1)
            passages[key] = old
            records[key] = dict(section=name,offset=int(offset),selected="original",source=fingerprint(old))

    def reject(key, reason):
        record = records[key]
        record["reason"] = reason
        blocked.append(f"{record['section']} paragraph {record['offset']}: {reason}")

    for batch in _batches(passages,40000,24):
        nearby, rules = {},{}
        for key,old in batch.items():
            record = records[key]
            name, start = record["section"],record["offset"]
            end = start+len(old)
            nearby[key] = dict(section=name,before=parts[name][max(0,start-650):start],
                               after=parts[name][end:end+650])
            rules[name] = contests[name][1]
        context = dict(track=track,request=plan.get("request",""),nearby=nearby,section_guidance=rules)
        drafts = {}
        try:
            for model,lens in zip(writers,LENSES):
                _,edits,_ = prose.propose(root,"selected passages",context,batch,
                    guidance=lens+" Follow section_guidance for the section of each passage.",model=model)
                check(edits.keys()==batch.keys(),"Missing or invented draft passage")
                drafts[model] = edits
        except Stop:
            for key in batch:
                reject(key,"incomplete draft comparison")
            continue

        ballots = {}
        for key,old in batch.items():
            record = records[key]
            try:
                variants = dict(original=old)
                variants.update({m:_restore(old,drafts[m][key]) for m in writers})
            except Stop as error:
                reject(key,"unsafe draft — "+str(error)[:200])
                continue
            record["drafts"] = {m:fingerprint(variants[m]) for m in writers}
            if len({" ".join(s.split()).casefold() for s in variants.values()})<3:
                record["reason"] = "indistinguishable versions"
                continue
            names = list(variants)
            SystemRandom().shuffle(names)
            record["order"] = dict(zip("ABC",names))
            options = {k:variants[m] for k,m in record["order"].items()}
            ballots[key] = dict(section=record["section"],options=options)
        if not ballots:
            continue
        try:
            verdicts = _review(root,track,judge,"competition-judge",JUDGE,ballots)
        except Stop:
            for key in ballots:
                reject(key,"comparison unavailable")
            continue
        checks = defaultdict(dict)
        for key,ballot in ballots.items():
            row, record = verdicts[key],records[key]
            try:
                check(isinstance(row,dict),"Missing comparison")
                if not _merit(row,ballot["options"],record):
                    continue
            except Stop as error:
                reject(key,str(error))
                continue
            chosen = record["order"][row["winner"]]
            reviewer = writers[1] if chosen==writers[0] else writers[0]
            record["reviewer"] = reviewer
            checks[reviewer][key] = dict(source=batch[key],proposed=ballot["options"][row["winner"]],
                                         context=nearby[key])
        for reviewer,rows in checks.items():
            try:
                review = _review(root,track,reviewer,"competition-fidelity",FIDELITY,rows)
            except Stop:
                for key in rows:
                    reject(key,"fidelity review unavailable")
                continue
            for key,pair in rows.items():
                record, finding = records[key],review[key]
                if not (isinstance(finding,dict) and _specific(finding.get("reason"))
                        and type(finding.get("equivalent")) is bool and strings(finding.get("concerns"))):
                    reject(key,"incomplete fidelity review")
                    continue
                record["fidelity"] = dict(equivalent=finding["equivalent"],reason=finding["reason"],
                                          concerns=[s[:300] for s in finding["concerns"][:3]])
                if not finding["equivalent"] or finding["concerns"]:
                    reject(key,"fidelity veto")
                    continue
                record.update(selected=record["order"][record["winner"]],reason="material gain confirmed")
                changes.append(dict(section=record["section"],before=pair["source"],after=pair["proposed"]))
    write(root/"competition.json",dict(version=1,track=track,writers=writers,judge=judge,
        provider_families=sorted({agents.family(m) for m in writers}),passages=records))
    return changes,blocked
