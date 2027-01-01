"""Stable scientific objects, their support, and the consequences of a revision."""
from collections import defaultdict
import re

from .common import Stop, check, digest, nonempty, strings, read, write
from .formal import fingerprint
from .scientific_inventory import LABEL, REFERENCE
from . import embedded

# Explanatory prose is a source of scientific claims too. Mechanical checks are
# deliberately conservative on a polish pass. Only an evidence edit can relax them.
SCOPE = (
    r"some|certain|at least one|there exists?",
    r"every|all|any|each|universally|for arbitrary",
    r"never|cannot|no|not|without|neither|nor|fails? to",
    r"necessary|necessity|required|requires?",
    r"sufficient|suffices?|sufficiency",
    r"uniform(?:ly)?", r"unique(?:ly|ness)?", r"exact(?:ly)?", r"approximately|approximate",
    r"if and only if|iff|equivalent|equivalence", r"conditional(?:ly)?|assuming|provided that",
    r"finite|finite-dimensional|finite-size", r"asymptotic(?:ally)?|continuum|infinite",
    r"may|might|could|possibly", r"must|always", r"only", r"at most|at least",
    r"causal(?:ly)?|causes?|causation", r"correlat\w*|associat\w*",
    r"simulat\w*|synthetic", r"observational|retrospective", r"prospective(?:ly)?",
    r"guarantee\w*|prove[nds]?|proved|proof", r"conjectur\w*|hypothe[st]\w*",
    r"verified|certified|validated", r"significan\w*", r"pooled|weighted|unweighted",
    r"independent(?:ly)?", r"pretrain\w*|pre-train\w*", r"fine[- ]?tun\w*",
)
SCOPE_PATTERNS = [re.compile(r"\b(?:"+s+r")\b",re.I) for s in SCOPE]
NUMBERS = re.compile(r"(?<!\w)[<>≤≥≈~]?[−+-]?(?:\d+(?:[.,]\d+)?|\.\d+)(?:[eE][+-]?\d+)?(?:\\?%)?")
ENV = re.compile(r"\\begin\{(theorem|lemma|proposition|corollary|rankcorollary|definition|assumption|"
                 r"conjecture|heuristic|example|remark|equation|align|table|figure|proof)(\*?)\}(.*?)"
                 r"\\end\{\1\2\}", re.S)
MATH = {"theorem","lemma","proposition","corollary","rankcorollary"}
INLINE_PROOF = re.compile(r"\\textit\{Proof\.\}\s*(.*?)(?:\\par\b|(?=\r?\n\s*\r?\n|\\(?:sub)*section\b|\Z))",re.S)
INLINE_ART = re.compile(r"\\pwoGraphic\{(opening|figure-[1-4])\}")
GRAPHIC = re.compile(r"\\includegraphics\*?\s*(?:\[[^]]*\]\s*)?\{([^{}]+)\}")
NOTE_KINDS = {"already-established","strengthening","alternative-proof","prerequisite",
              "consequence","companion","conjecture","experiment","correction"}


def assert_preserved(before, after):
    """Reject common silent changes even when every mathematical token survived."""
    check(NUMBERS.findall(before)==NUMBERS.findall(after), "Changed numerical content in prose")
    for pattern in SCOPE_PATTERNS:
        def signals(text):
            return [m[0].casefold() for m in pattern.finditer(text)]
        check(signals(before)==signals(after),
              "Scientific scope changed near "+str(signals(before) or signals(after))+
              ". Use an evidence-backed integration or retain the original wording.")


def refs(text):
    return sorted({k.strip() for group in REFERENCE.findall(text) for k in group.split(",") if k.strip()})


def clean(s):
    return re.sub(r"\\iffalse\b.*?\\fi\b", "", re.sub(r"(?<!\\)%[^\n]*", "", s), flags=re.S)


def registry(parts, facts=None, assets=None):
    """Use an author label or an explicit study ID, never an ordinal as identity."""
    assets = assets or {}
    items, labels, uses = {}, {}, defaultdict(list)
    artwork = {m[1]:fingerprint(m[0]) for value in parts.values() for m in embedded.ASSET.finditer(value)}
    for name, source in parts.items():
        text = clean(embedded.prose(source))
        text = INLINE_PROOF.sub(lambda m:r"\begin{proof}"+m[1]+r"\end{proof}",text)
        for lab in LABEL.findall(text):
            check(lab not in labels, "Duplicate label "+lab)
            labels[lab] = name
        for lab in refs(text):
            uses[lab].append(name)
        objects = list(ENV.finditer(text))
        for i, match in enumerate(objects):
            kind, _, body = match.groups()
            if kind == "proof" and i and objects[i-1][1] in MATH:
                continue
            statement = " ".join(body.split())
            names = LABEL.findall(body)
            identity = (GRAPHIC.findall(body) + INLINE_ART.findall(body)) if kind=="figure" else []
            key = names[0] if names else kind+"-"+fingerprint(identity or statement)[:20]
            proof = ""
            if kind in MATH and i+1<len(objects) and objects[i+1][1]=="proof":
                proof = objects[i+1][3].strip()
            support = body+"\n"+proof
            obj = dict(kind=kind, statement=statement, proof=proof, location=name, labels=names,
                       references=refs(support), assumptions="", limits="", evidence=[],
                       verification="NOT CHECKED", depends=[])
            if key in items and not names:
                # Equal anonymous material may be legitimate repetition. Keep multiplicity.
                key += "-copy-"+str(i)+"-"+fingerprint(name)[:8]
            check(key not in items, "Duplicate scientific ID "+key)
            if kind=="figure":
                for graphic in INLINE_ART.findall(body):
                    if graphic in artwork:
                        obj["evidence"].append(dict(file="@"+graphic,sha256=artwork[graphic]))
                for file in GRAPHIC.findall(body):
                    obj["evidence"] += [dict(file=k, sha256=v) for k,v in assets.items()
                                        if k==file or k.rsplit(".",1)[0]==file]
            items[key] = obj
        if "opening" in artwork and r"\pwoGraphic{opening}" in text:
            items["@opening"] = dict(kind="figure",statement="Graphical abstract",location=name,
                assumptions="",limits="",verification="NOT CHECKED",proof="",depends=[],references=[],
                evidence=[dict(file="@opening",sha256=artwork["opening"])],labels=[])
    for key, details in (facts or {}).items():
        check(isinstance(details,dict) and nonempty(key), "Supply keyed scientific records")
        if key in items:
            check(details.get("kind",items[key]["kind"])==items[key]["kind"],
                  "Do not change the type of a recognized result")
        if key not in items:
            quote = details.get("quote")
            check(nonempty(quote), "A new claim needs a verbatim quote: "+key)
            found = [name for name, text in parts.items() if quote in clean(text)]
            check(len(found)==1, "Expected a unique claim location for "+key)
            items[key] = dict(kind="finding", statement=quote, proof="", location=found[0], labels=[],
                              references=refs(quote), verification="NOT CHECKED", assumptions="", limits="",
                              evidence=[],depends=[])
        obj = items[key]
        check(set(details)<= {"quote","assumptions","limits","evidence","depends","mentions","kind"},
              "Unknown claim field for "+key)
        for field in ("assumptions","limits","kind"):
            if field in details:
                check(nonempty(details[field]),"Empty "+field)
                obj[field] = details[field]
        if "quote" in details:
            check(details["quote"] in obj["statement"],"Claim statement changed for "+key)
        for field in ("depends","mentions","evidence"):
            check(strings(details.get(field,[])),"Use an array of "+field)
        obj["depends"] = details.get("depends",[])
        obj["evidence"].extend(details.get("evidence",[]))
        for quote in details.get("mentions",[]):
            found = [name for name, text in parts.items() if quote in clean(text)]
            check(found,"Missing dependent passage for "+key)
            uses[key].extend(found)
    for key, row in items.items():
        row["uses"] = sorted(set(uses[key]))
        row["depends"] = sorted(set(row["depends"]) |
                                {r for r in row["references"] if r in items and r!=key})
        check(set(row["depends"])<=items.keys(), "Unknown dependency of "+key)
        row["revision"] = fingerprint([row[f] for f in (
            "kind","statement","proof","assumptions","limits","evidence","depends")])
    return dict(claims=items, labels=labels, references=dict(uses),
                dangling=sorted(set(uses)-labels.keys()-items.keys()))


def compare(old, new):
    a, b = old["claims"], new["claims"]
    added, lost = b.keys()-a.keys(), a.keys()-b.keys()
    changed = {k for k in a.keys() & b.keys() if a[k]["revision"]!=b[k]["revision"]}
    moved = {k for k in a.keys() & b.keys() if a[k]["location"]!=b[k]["location"]}
    impacted = changed | added | lost
    # A cross-reference need not be an implication. Flag it for review, do not
    # infer a mathematical proof from a citation or reject legitimate mutual links.
    while True:
        parents = {k for source in (a,b) for k,r in source.items() if impacted.intersection(r["depends"])}
        if parents <= impacted:
            break
        impacted.update(parents)
    locations = {s for source in (a,b) for k,r in source.items() if k in impacted
                 for s in [r["location"], *r["uses"]]}
    for k in impacted & b.keys():
        b[k]["verification"] = "RECHECK"
    for k in (b.keys() & a.keys())-impacted:
        b[k]["verification"] = a[k]["verification"]
    return dict(added=sorted(added), removed=sorted(lost), changed=sorted(changed),
                relocated=sorted(moved), recheck=sorted(impacted), affected=sorted(locations),
                missing_references=sorted(set(new["dangling"])-set(old["dangling"])))


def validate_delta(delta, old, new, decisions, integration):
    check(not delta["missing_references"],"New unresolved references: "+str(delta["missing_references"]))
    before, after = old["claims"],new["claims"]
    for key in delta["removed"]:
        choice = decisions.get(key,{})
        check(integration and isinstance(choice,dict) and nonempty(choice.get("reason")) and
              choice.get("action") in ("merge","supersede","archive","companion","withdraw"),
              "Lost result or proof without a disposition: "+key)
        if choice["action"] in ("merge","supersede"):
            check(choice.get("into") in after,"Missing successor to "+key)
    for key in delta["changed"]+delta["added"]:
        row = after[key]
        if row["kind"] in MATH:
            check(integration,"Use scientific integration for a changed theorem: "+key)
            if not row["proof"]:
                check(row["evidence"] and (key not in before or not before[key]["proof"]),
                      "Provide the full proof or its explicit support for "+key)
        if key in before and before[key]["proof"]:
            check(row["proof"],"Removed proof for "+key)


def snapshot(root, output, tex, track):
    """Bind evidence to every new native draft without migrating previous snapshots."""
    from . import release, revision_text
    source = output/"paper/main.tex"
    record = dict(manuscript=digest(source),track=track,status="NOT CHECKED",tasks=[])
    try:
        parts = revision_text.split(tex)
        assets = {k:digest(p) for k,p in release._assets(source.resolve(),tex,include_pdf=False).items()}
        graph = registry(parts,assets=assets)
    except Stop as error:
        # An imported review may include only excerpts or a detached TeX file.
        # Never claim a complete source history from partial inputs.
        record["reason"] = str(error)
    else:
        record.update(registry=graph,assets=assets,status="INVENTORIED")
        state = root/"state.json"
        if state.is_file():
            last = read(state).get("last") or {}
            cycle = last.get("cycle") if isinstance(last,dict) else None
            if isinstance(cycle,str) and cycle.isdecimal():
                directory = root/"cycles"/cycle
                try:
                    prior = release.locate(directory/"snapshot")
                    index = prior.parent.parent/"revision-index.json"
                    if index.is_file():
                        saved = read(index)
                        if (saved.get("track")==track and saved.get("registry") and
                                saved.get("manuscript")==digest(prior)):
                            record.update(previous=saved["manuscript"],
                                          impact=compare(saved["registry"],graph))
                except Stop:
                    record["previous_unavailable"] = "No single comparable prior snapshot"
    write(output/"revision-index.json",record)
    return record
