"""A local-only editorial library. Never import it into a provider prompt or a project snapshot."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from .common import Stop, check, nonempty
from .formal import fingerprint
from .policies import TRACKS

SCOPES = ("once","project","author","article","track","universal")
PARTS = ("lessons","approvals","cases","runs","keys","ballots","votes")


def key(value):
    check(isinstance(value,str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}",value),
          "Use a short lowercase identifier")
    return value


def _decode(raw):
    try:
        item = json.loads(raw)
    except (UnicodeError,ValueError):
        raise Stop("Invalid private JSON input") from None
    check(isinstance(item,dict),"Use a private JSON object")
    return item


class Store:
    """Keep data in a user-owned location outside Git, workspaces and publication folders."""
    def __init__(self):
        place = Path(os.environ.get("PWO_PRIVATE_HOME",Path.home()/".pwo-private"))
        check(place.is_absolute() and place.resolve()==place,"Use an absolute, unlinked private folder")
        for parent in (place,*place.parents):
            check(not any((parent/n).exists() for n in (".git","project.json","revision.json","inputs.json")),
                  "Keep the private library outside repositories and paper projects")
        self.root = place
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        check(os.name=="nt" or not self.root.stat().st_mode & 0o077,
              "Restrict the private library to its owner")

    def path(self,part,ident):
        check(part in PARTS,"Unknown private collection")
        path = self.root/part/(key(ident)+".json")
        check(path.resolve()==path and not path.is_symlink(),"Refuse linked private files")
        return path

    def save(self,part,ident,item):
        path = self.path(part,ident)
        path.parent.mkdir(mode=0o700,exist_ok=True)
        check(not path.exists(),"Private record already exists. Use a fresh identifier.")
        # A second process cannot overwrite an existing decision or create a partial record.
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            temp = Path(folder)/"record"
            with temp.open("x",encoding="utf8") as file:
                json.dump(item,file,ensure_ascii=False,indent=2,allow_nan=False)
            temp.chmod(0o600)
            if os.name=="nt":
                temp.rename(path)  # Windows rename fails on collision.
            else:
                os.link(temp,path)

    def load(self,part,ident):
        path = self.path(part,ident)
        check(path.is_file() and path.stat().st_nlink==1,"Missing or linked private record")
        return _decode(path.read_bytes())

    def rows(self,part):
        check(part in PARTS,"Unknown private collection")
        return [self.load(part,p.stem) for p in sorted((self.root/part).glob("*.json"))]

    def cases(self):
        return self.rows("cases")


def _scope(item):
    """Default to the narrowest plausible scope. Classification confers no authority."""
    if item.get("scope"):
        return item["scope"]
    note = item["note"].casefold()
    if re.search(r"\b(this time|only here|panel|figure \d+|typo|this sentence)\b",note):
        return "once"
    if re.search(r"\b(this paper|this project|our notation)\b",note):
        return "project"
    if item.get("article"):
        return "article"
    if re.search(r"\b(i prefer|my style|my preference)\b",note):
        return "author"
    if re.search(r"\b(all papers|all tracks|every paper)\b",note):
        return "universal"
    if re.search(r"\b(cmp|atmp|neurips|iclr|icml|nature portfolio|ml papers)\b",note):
        return "track"
    return "once"


def learn(store, item):
    allowed = {"id","project","track","article","section","note","scope","avoid","require","before","after"}
    check(isinstance(item,dict) and set(item)<=allowed and all(nonempty(v) for v in item.values())
          and item.get("track") in TRACKS and "note" in item,"Supply a correction with a track and note")
    ident, project = key(item.get("id")),key(item.get("project"))
    scope = _scope(item)
    check(scope in SCOPES and (scope!="article" or item.get("article")),"Invalid lesson scope")
    check(not (item.get("avoid") and item.get("require")),"Specify one literal test per lesson")
    check(("before" in item)==("after" in item),"Supply both passages or neither")
    for case in store.cases():
        if case["split"]=="holdout":
            from .editorial_benchmark import _identity
            check(project!=case["project"] and not {_identity(item.get(k,"")) for k in ("before","after")}
                  .intersection(_identity(case[k]) for k in ("original","approved")),
                  "Do not learn from a held-out manuscript")
    row = dict(item,scope=scope)
    if "after" in row:
        check(not _violations(row,row["after"]),"Correction contradicts its literal test")
    store.save("lessons",ident,row)
    return dict(classification=scope,active=False)


def _rule(row):
    rule = {k:row[k] for k in ("scope","section","avoid","require") if k in row}
    scope = row["scope"]
    if not ("avoid" in row or "require" in row):
        rule["advice"] = row["note"]
    if scope=="project":
        rule["project"] = row["project"]
    if scope in ("track","article"):
        rule["track"] = row["track"]
    if scope=="article":
        rule["article"] = row["article"]
    return rule


def proposals(store):
    groups = defaultdict(list)
    for item in store.rows("lessons"):
        if item["scope"]!="once":
            groups[fingerprint(_rule(item))[:24]].append(item)
    result = {}
    for ident,rows in groups.items():
        rule = _rule(rows[0])
        projects = {r["project"] for r in rows}
        tracks = {r["track"] for r in rows}
        # Three independent manuscripts for reusable lessons. A project stays local to itself.
        enough = (rule["scope"]=="project" or
                  (len(projects)>=3 and (rule["scope"]!="universal" or len(tracks)==len(TRACKS))))
        result[ident] = dict(scope=rule["scope"],sources=[r["id"] for r in rows],projects=len(projects),
                             eligible=enough,active=_active(store,ident,rule),rule=rule)
    return result


def _active(store,ident,rule):
    if not store.path("approvals",ident).is_file():
        return False
    actions = store.load("approvals",ident)
    check(actions["rule"]==rule,"Private rule changed after approval")
    return not store.path("approvals","retired-"+ident).exists()


def decide(store,ident,retire=False):
    choice = proposals(store).get(key(ident))
    check(choice and choice["eligible"],"Insufficient independent corrections for this scope")
    if retire:
        check(choice["active"],"No active rule to retire")
    store.save("approvals",("retired-" if retire else "")+ident,choice)
    return dict(active=not retire)


def approved(project,track,article=None,*,store=None):
    key(project)
    check(track in TRACKS,"Unknown track")
    selected = {}
    for ident,proposal in proposals(store or Store()).items():
        rule = proposal["rule"]
        if proposal["active"] and all(rule.get(k,v)==v for k,v in
             (("project",project),("track",track),("article",article))):
            selected[ident]=rule
    return selected


def _violations(rule,text):
    if "avoid" in rule:
        return text.casefold().count(rule["avoid"].casefold())
    if "require" in rule:
        return int(rule["require"].casefold() not in text.casefold())
    return 0


def assess(rules,tex):
    from .revision_text import split
    from .revision_science import clean
    from .embedded import prose
    parts = {k:clean(prose(v)) for k,v in split(tex).items() if not k.startswith("!")}
    result = {}
    for ident,rule in rules.items():
        name = rule.get("section")
        if name and name not in parts:
            continue
        text = parts[name] if name else "\n".join(parts.values())
        result[ident] = dict(violations=_violations(rule,text),manual="advice" in rule)
    return result


def guard(rules,before,after):
    """Never disclose a private correction to an agent, the diff or the scientific archive."""
    prior,current = assess(rules,before),assess(rules,after)
    check(all(v["violations"]<=prior[k]["violations"] for k,v in current.items()),
          "A private editorial check regressed. Inspect the candidate locally with editorial check.")


def _input(path):
    raw = sys.stdin.buffer.read() if path=="-" else Path(path).read_bytes()
    return _decode(raw)


def main(argv):
    from . import editorial_benchmark as bench
    parser = argparse.ArgumentParser(description="Local editorial records. No models or publication.")
    actions = parser.add_subparsers(dest="command",required=True)
    for cmd in ("case","learn","vote"):
        actions.add_parser(cmd).add_argument("file",help="Private JSON file or - for stdin")
    for cmd in ("approve","retire","summary"):
        actions.add_parser(cmd).add_argument("id")
    actions.add_parser("proposals")
    p = actions.add_parser("check")
    p.add_argument("source",type=Path)
    p.add_argument("--project",required=True)
    p.add_argument("--track",choices=TRACKS,required=True)
    p.add_argument("--article")
    p = actions.add_parser("benchmark")
    p.add_argument("id")
    p.add_argument("file")
    p.add_argument("--split",choices=bench.SPLITS,default="development")
    p = actions.add_parser("ballot")
    p.add_argument("id")
    p.add_argument("reader")
    args = parser.parse_args(argv)
    try:
        store = Store()
        if args.command=="learn":
            result = learn(store,_input(args.file))
        elif args.command=="case":
            bench.add(store,_input(args.file))
            result = {"registered":True}
        elif args.command=="benchmark":
            bench.start(store,args.id,_input(args.file),args.split)
            result = bench.summary(store,args.id)
        elif args.command=="ballot":
            ident = bench.ballot(store,args.id,args.reader)
            result = dict(ballot="ballots/"+ident+".json")
        elif args.command=="vote":
            bench.record(store,_input(args.file))
            result = {"recorded":True}
        elif args.command=="summary":
            result = bench.summary(store,args.id)
        elif args.command=="proposals":
            result = {k:{f:v for f,v in p.items() if f!="rule"} for k,p in proposals(store).items()}
        elif args.command=="check":
            rules = approved(args.project,args.track,args.article,store=store)
            result = assess(rules,args.source.read_text(encoding="utf-8-sig"))
        else:
            result = decide(store,args.id,args.command=="retire")
        print(json.dumps(result,indent=2))
    except (OSError,UnicodeError,ValueError,KeyError,TypeError):
        raise Stop("Could not process local editorial data. Check private paths and record format.") from None
    return 0
