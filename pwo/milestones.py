"""Bound expensive editorial work to material changes and explicit milestones."""
from collections import Counter
from hashlib import sha256
import re

from . import policies
from .common import check, read, write
from .formal import fingerprint


def profile(track):
    if track in ("CMP","ATMP"):
        return "mathematical-physics"
    check(track in policies.TRACKS,"Unknown manuscript track")
    return track


def stage(config):
    value = config.get("editorial_stage","auto")
    check(value in ("auto","minor","major","final"),"Choose editorial_stage auto, minor, major or final")
    return value


def plan(config, allowed):
    """Decide the writing budget before new calls. Never promote corrections by subject alone."""
    level, mode = stage(config), config["mode"]
    if level=="auto":
        key = {"introduction","abstract","conclusion","conclusions","discussion","outlook"}
        combined = mode=="polish" and config.get("auto_edit") and len(key & allowed)>=2
        level = ("final" if mode=="finalize" else "major" if mode=="integrate" or combined else "minor")
    heavy = level in ("major","final")
    compete = bool(heavy and config.get("auto_edit") and mode in ("targeted","polish"))
    if "competition_sections" in config:
        check(compete,"Specify major or final with automatic polish or targeted editing for competition")
        from .competition import sections
        check(sections(config,allowed),"Name at least one open competitive section")
    readers = config.get("skim",heavy)
    return dict(stage=level,competitive=compete,readers=heavy and readers,skim=readers and not heavy,
                calibration=bool(heavy and config.get("auto_edit") and config.get("literature_examples")))


def brief(root, output, config, track, mode, **context):
    """An editorial analogy has no standing as evidence about the current paper."""
    if stage(config)=="minor":
        return ""
    from . import literary
    # Never forward a full project, revision plan, prior writing or personal settings.
    settings = {k:config[k] for k in ("references","literature_examples","venue") if k in config}
    if "ml_article" in config:
        settings["ml_article"] = {"type":config["ml_article"].get("type","method")}
    report = literary.prepare(root,output,settings,profile(track),mode,context=context)
    if report["status"]!="READY" or not report.get("brief"):
        return ""
    return ("Structural comparisons only. Use the lessons for exposition within this article's evidence "
            "and writing rules. Never reuse source language or infer a scientific claim from the brief.\n"
            + report["brief"])


def _signature(tex, history):
    # Compare to the last completed milestone. Small edits accumulate against the same baseline.
    from . import embedded
    from .revision_science import SCOPE_PATTERNS, NUMBERS, clean
    text = clean(embedded.prose(tex))
    words = re.findall(r"\w+|[^\w\s]",text)
    triples = Counter(sha256(" ".join(words[i:i+3]).encode()).hexdigest()[:20] for i in range(len(words)))
    scientific = [r["revision"] for r in history.get("registry",{}).get("claims",{}).values()]
    art = {k:v for k,v in history.get("assets",{}).items() if not k.endswith(".tex")}
    limits = [p.findall(text) for p in [NUMBERS,*SCOPE_PATTERNS]]
    return dict(terms=triples,science=fingerprint([sorted(scientific),art,limits]))


def _minor(old, current):
    if old["science"]!=current["science"]:
        return False
    a, b = Counter(old["terms"]), Counter(current["terms"])
    # One replacement changes at most three triples. Cap both relative and absolute growth.
    difference = max(sum((a-b).values()),sum((b-a).values()))
    return difference<=min(120,max(3,int(.025*sum(a.values()))))


def native(root,output,tex,track,mode,intent,history,*,config=None,paper=None,blocked=False):
    """Run one blind review path. Keep editorial actions out of exploration."""
    from . import audience, skim
    if config is None:
        config = read(root/"project.json") if (root/"project.json").is_file() else {}
    level = stage(config)
    track = profile(track)
    path = root/"work"/"editorial-milestones"/(track+"-"+mode+".json")
    live = mode not in ("offline","fixture","example")
    current = _signature(tex,history) if live and not blocked and level!="minor" else None
    if level=="auto":
        level = "major"
        if current and path.is_file():
            prior = read(path)
            check(prior.get("seal")==fingerprint(prior.get("signature")),"Changed editorial baseline")
            if _minor(prior["signature"],current):
                level = "minor"
    details = dict(manuscript=sha256(tex.encode()).hexdigest(),stage=level,
                   status="DEFERRED" if blocked else "NOT CHECKED",tasks=[])
    if blocked:
        details["reason"]="Resolve existing objections before additional reading."
    elif level=="minor":
        details["reason"]="Local revision. No additional reader panel."
    elif (tasks:=skim.audit(root,output,tex,track,mode,intent)):
        details.update(status="DEFERRED",reason="Address the initial reading first.",tasks=tasks)
    elif live:
        report = audience.audit(root,output,tex,track,mode,intent,paper=paper or output/"paper/main.tex",config=config)
        details.update(status=report["status"],route=report["route"],tasks=report["tasks"])
        if report["status"]=="PASS" and not report["tasks"] and report["route"]=="KEEP":
            write(path,dict(signature=current,seal=fingerprint(current)))
    else:
        # The offline skim preserves the earlier inspection artifact. It is never a vote.
        audience.audit(root,output,tex,track,mode,intent,paper=paper or output/"paper/main.tex",config=config)
    write(output/"editorial-schedule.json",details)
    return details["tasks"]
