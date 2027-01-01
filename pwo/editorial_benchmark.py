"""Offline, paired evaluation. Neither candidate generation nor judging calls a remote service."""
from collections import defaultdict
from difflib import SequenceMatcher
import random
import re
import statistics

from .common import Stop, check, nonempty, strings
from .formal import fingerprint
from .policies import TRACKS
from .revision_science import assert_preserved
from .prose import protect

SPLITS = ("development","holdout")
FIELDS = ("original","criticism","approved","project","track","section","split")
TESTS = ("keep","avoid","order")


def _normal(text):
    return " ".join(text.casefold().split())


def _identity(text):
    return fingerprint(re.sub(r"\W+","",text.casefold()))


def add(store, item):
    """Keep all passages from a manuscript on one side of the split."""
    from .personal_library import key
    check(isinstance(item,dict) and set(item)<={"id",*FIELDS,*TESTS} and
          all(nonempty(item.get(k)) for k in FIELDS),"Incomplete benchmark case")
    key(item.get("id"))
    key(item["project"])
    check(item["track"] in TRACKS and item["split"] in SPLITS,"Unknown benchmark track or split")
    check(all(strings(item.get(k,[])) for k in TESTS),"Use lists of literal constraints")
    ids = {_identity(item[k]) for k in ("original","approved")}
    if item["split"]=="holdout":
        for lesson in store.rows("lessons"):
            check(lesson["project"]!=item["project"] and
                  not ids.intersection(_identity(lesson[k]) for k in ("before","after") if k in lesson),
                  "Previously learned material cannot be held out")
    for old in store.cases():
        check(old["id"]!=item["id"],"Case ID already exists")
        check(_identity(item["original"])!=_identity(old["original"]),"Repeated benchmark passage")
        if old["split"]!=item["split"]:
            check(old["project"]!=item["project"] and
                  not ids.intersection(_identity(old[k]) for k in ("original","approved")),
                  "Project or passage would cross the held-out boundary")
    check(_criteria(item,item["approved"]) is not False,"The approved text violates its stated criteria")
    store.save("cases",item["id"],item)


def _criteria(item,text):
    if not any(item.get(k) for k in TESTS):
        return None
    text = _normal(text)
    if any(_normal(x) not in text for x in item.get("keep",[])):
        return False
    if any(_normal(x) in text for x in item.get("avoid",[])):
        return False
    start = 0
    for term in item.get("order",[]):
        offset = text.find(_normal(term),start)
        if offset<0:
            return False
        start = offset+len(_normal(term))
    return True


def _metrics(case, text):
    original, approved = case["original"], case["approved"]
    try:
        assert_preserved(original,text)
        fidelity = protect(original)[1]==protect(text)[1]
    except Stop:
        fidelity = False
    restraint = text==original if original==approved else None
    similarity = SequenceMatcher(None,_normal(approved).split(),_normal(text).split(),autojunk=False).ratio()
    return dict(fidelity_screen=fidelity,author_criteria=_criteria(case,text),unchanged_control=restraint,
                approved_word_similarity=similarity)


def start(store, name, data, split):
    """Create a fixed comparison, using versioned outputs prepared separately."""
    from .personal_library import key
    key(name)
    cases = {c["id"]:c for c in store.cases() if c["split"]==split}
    check(split in SPLITS and cases and isinstance(data,dict) and data and "original" not in data,
          "Supply candidate versions and at least one case in the requested split")
    for version, items in data.items():
        key(version)
        check(isinstance(items,dict) and items.keys()==cases.keys() and all(nonempty(v) for v in items.values()),
              "Every version must cover every case in this split exactly once")
    candidates = {"original":{k:c["original"] for k,c in cases.items()},**data}
    scores = {k:{v:_metrics(case,rows[k]) for v,rows in candidates.items()} for k,case in cases.items()}
    manifest = {k:dict(track=c["track"],case=fingerprint(c)) for k,c in cases.items()}
    store.save("runs",name,dict(split=split,manifest=manifest,candidates=candidates,scores=scores))


def ballot(store,name,reviewer):
    """Prepare an independent, randomized local ballot. Identical alternatives share a slot."""
    from .personal_library import key
    key(reviewer)
    run = store.load("runs",name)
    for prior in store.rows("keys"):
        check((prior["run"],prior["reader"])!=(name,reviewer),"Reader already has a ballot")
    ident = "b-"+fingerprint([name,reviewer])[:20]
    answers, code = {},{}
    for k,meta in run["manifest"].items():
        groups = defaultdict(list)
        for v,items in run["candidates"].items():
            groups[items[k]].append(v)
        order = list(groups)
        random.SystemRandom().shuffle(order)
        options = {str(i+1):text for i,text in enumerate(order)}
        answers[k] = dict(track=meta["track"],options=options,winner="",
                          flow={i:None for i in options},fidelity={i:None for i in options})
        code[k] = {i:groups[t] for i,t in options.items()}
    form = dict(id=ident, cases=answers)
    store.save("keys",ident,dict(run=name,reader=reviewer,code=code,form=fingerprint(form)))
    store.save("ballots",ident,form)
    return ident


def record(store,form):
    """Use explicit judgments only. Proxy scores never cast votes."""
    check(isinstance(form,dict) and set(form)=={"id","cases"} and isinstance(form["cases"],dict),
          "Expected a completed ballot")
    mapping = store.load("keys",form["id"])
    check(form["cases"].keys()==mapping["code"].keys(),"Incomplete ballot")
    scores, blank = {},{}
    for k,row in form["cases"].items():
        code = mapping["code"][k]
        check(isinstance(row,dict) and all(isinstance(row.get(f),dict) and row[f].keys()==code.keys()
              for f in ("options","flow","fidelity")) and row.get("winner") in [*code,"tie"],
              "Choose a winner or tie and score every slot")
        check(all(type(v) is int and 1<=v<=5 for v in row["flow"].values()) and
              all(type(v) is bool or v=="unknown" for v in row["fidelity"].values()),
              "Rate flow 1–5 and fidelity true, false or unknown")
        blank[k] = dict(row,winner="",flow=dict.fromkeys(code),fidelity=dict.fromkeys(code))
        scores[k] = {version:dict(blind_preference=(None if len(code)==1 else .5
                     if row["winner"]=="tie" else float(i==row["winner"])),reader_flow=row["flow"][i],
                     reader_fidelity=(None if row["fidelity"][i]=="unknown" else row["fidelity"][i]))
                     for i,versions in code.items() for version in versions}
    check(mapping["form"]==fingerprint(dict(id=form["id"],cases=blank)),"Ballot text or slots changed")
    store.save("votes",form["id"],dict(run=mapping["run"],scores=scores))


def summary(store,name):
    run = store.load("runs",name)
    votes = [v for v in store.rows("votes") if v["run"]==name]
    groups = {}
    for track in ("all",*TRACKS):
        keys = [k for k,c in run["manifest"].items() if track in ("all",c["track"])]
        if not keys:
            continue
        scores = {}
        for version in run["candidates"]:
            values = defaultdict(list)
            for k in keys:
                for row in [run["scores"][k][version],*(v["scores"][k][version] for v in votes)]:
                    for metric, value in row.items():
                        if value is not None:
                            values[metric].append(value)
            scores[version] = {k:dict(mean=round(statistics.mean(v),4),n=len(v)) for k,v in values.items()}
        groups[track] = dict(cases=len(keys),versions=scores)
    return dict(split=run["split"],readers=len(votes),groups=groups,
                note="Unscored measures are omitted. Screens and word similarity are proxies. "
                     "Blind preference uses one point for a win, half for a tie and zero for a loss.")
