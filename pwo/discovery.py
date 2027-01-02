"""Bounded, public-query literature discovery. All hits are unverified leads."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.client import HTTPException
import json
import re
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from . import archives, evidence, grand_tensor, provenance
from .common import Stop, check, nonempty, read, write
from .formal import fingerprint

INDEXES = ("Crossref", "arXiv", "HAL", "Zenodo", "alphaXiv")
PROGRAMME = "Grand Tensor Theory"
REGISTRY = "https://raw.githubusercontent.com/AI-MathPhys/grand-tensor-theory/main/registry.json"


def urls(query):
    terms = re.findall(r"[^\W_]+", query.casefold())
    check(terms and len(query) <= 240 and not re.search(r"[\x00-\x1f]|://|@", query),
          "Provide short, public literature keywords without URLs or contact details")
    words = [w for w in terms if w not in {"of","the","and","in","on","a","an","to","for","with"}] or terms
    # Keep query syntax under host control, even for model-generated public search terms.
    topic = " ".join(terms)
    keywords = " AND ".join('"'+w+'"' for w in words[:10])
    return {
        "Crossref": "https://api.crossref.org/works?"+urlencode({"query.title":query, "rows":12,
            "filter":"type:journal-article,type:proceedings-article"}),
        "arXiv": "https://export.arxiv.org/api/query?"+urlencode({
            "search_query":" AND ".join('all:"'+w+'"' for w in words[:10]), "max_results":8}),
        "HAL": archives.HAL_API+"?"+urlencode(dict(q=topic, rows=10, fl=archives.HAL_FIELDS, wt="json")),
        "Zenodo": "https://zenodo.org/api/records?"+urlencode(dict(
            q=f"title:({keywords})^4 OR description:({keywords})",
            type="publication", size=15, sort="bestmatch")),
        "alphaXiv": "https://api.alphaxiv.org/search/v2/paper/discover/keyword?"+urlencode(dict(q=query)),
    }


def _items(index, data):
    if index == "arXiv":
        feed = ET.fromstring(data)
        check(feed.tag.endswith("}feed"), "Missing Atom feed")
        return feed.findall("{*}entry")
    rows = json.loads(data)
    if index == "Crossref":
        rows = rows["message"]["items"]
    elif index == "HAL":
        rows = rows["response"]["docs"]
    elif index == "Zenodo":
        rows = rows["hits"]["hits"]
    check(isinstance(rows, list), "Unexpected search response")
    return rows


def _candidate(index, item):
    if index == "Crossref":
        return evidence.crossref(item)
    if index == "arXiv":
        check(item.findtext("{*}title") != "Error", "arXiv query failed")
        return dict(id="arxiv:"+item.findtext("{*}id").split("/abs/")[-1], title=item.findtext("{*}title"),
                    year=int(item.findtext("{*}published")[:4]), venue="arXiv",
                    authors=[a.text for a in item.findall("{*}author/{*}name")])
    if index == "HAL":
        if item["docType_s"] not in ("ART","COMM","UNDEFINED","REPORT","PREPRINT","OUV","COUV"):
            return None
        ident = ("doi:"+item["doiId_s"].lower() if item.get("doiId_s") else
                 "arxiv:"+item["arxivId_s"] if item.get("arxivId_s") else
                 "hal:"+item["halId_s"]+"v"+str(item["version_i"]))
        return dict(id=ident,title=item["title_s"][0],venue="HAL",authors=item.get("authFullName_s",[]),
                    year=item.get("producedDateY_i"))
    if index == "Zenodo":
        if not archives.zenodo_paper(item):
            return None
        meta = item["metadata"]
        doi = item["doi"].lower()
        check(not doi.startswith("10.5281/zenodo.") or doi == "10.5281/zenodo."+str(item["id"]),
              "Use a record DOI, not the concept DOI")
        return dict(id="doi:"+doi, title=meta["title"], year=int(meta["publication_date"][:4]),
                    authors=[" ".join(reversed(a["name"].split(", ",1))) for a in meta["creators"]],
                    venue="Zenodo "+meta["resource_type"]["subtype"])
    code = item["paperId"]
    prefix = "arxiv:" if re.fullmatch(archives.ARXIV, code) else "alphaxiv:"
    return dict(id=prefix+code, title=item["title"], venue="alphaXiv", authors=[],
                year=int(item["publicationDate"][:4]))


BAD = (Stop, TypeError, ValueError, IndexError, KeyError, AttributeError, OverflowError)


def _read(pair):
    index, url = pair
    try:
        items = _items(index, evidence.fetch(url))
    except (OSError, HTTPException, ET.ParseError, *BAD) as exc:
        return dict(status="unavailable", error=type(exc).__name__), []
    leads, invalid = [], 0
    for item in items:
        try:
            row = _candidate(index, item)
            if row is None:
                continue
            check(nonempty(row["title"]) and len(row["id"]) <= 190 and
                  (re.fullmatch(archives.IDENTIFIER, row["id"])
                   or re.fullmatch("alphaxiv:"+archives.ALPHA, row["id"])), "Invalid lead")
            row["title"] = " ".join(row["title"].split())[:300]
            row["authors"] = [s[:80] for s in row["authors"][:2] if nonempty(s)]
            row["venue"] = row["venue"][:100]
            row["indexes"] = [index]
            leads.append(row)
        except BAD:
            invalid += 1
        if len(leads) == 5 and index != "alphaXiv":
            break
    if index == "alphaXiv":
        # arXiv mirrors can otherwise displace every native deposit in the short list.
        native = [row for row in leads if row["id"].startswith("alphaxiv:")][:2]
        leads = (native + [row for row in leads if row not in native])[:5]
    status = "partial" if invalid else "ok" if leads else "filtered" if items else "empty"
    return dict(status=status, returned=len(items), retained=len(leads), invalid=invalid), leads


def identity(ident):
    ident = ident.casefold().replace("doi:10.48550/arxiv.", "arxiv:")
    return ident if ident.startswith("doi:") else re.sub(r"v\d+$", "", ident)


def _programme_ids(row):
    """Prefer a publication DOI while recognizing other editions of the same work."""
    codes = ["doi:"+str(row.get("doi", "")).lower(), "arxiv:"+str(row.get("arxiv", "")),
             "hal:"+str(row.get("hal", ""))]
    version = str(row.get("version", ""))
    if row.get("alphaxiv") and version.startswith(str(row["alphaxiv"])):
        codes.append(("arxiv:" if re.fullmatch(archives.ARXIV, version) else "alphaxiv:")+version)
    return [code for code in codes if re.fullmatch(archives.IDENTIFIER, code)]


def _programme(data, current):
    # Fetch the same public catalogue for every GTT project. All matching is local.
    try:
        papers = json.loads(evidence.fetch(REGISTRY))["papers"]
        check(isinstance(papers,dict), "Invalid public programme registry")
    except (OSError, HTTPException, *BAD) as exc:
        data["sources"][PROGRAMME] = dict(status="unavailable", error=type(exc).__name__)
        return
    words = set(re.findall(r"\w{4,}", data["query"].casefold()))
    candidates = []
    excluded = set()
    for pid, row in papers.items():
        if not (grand_tensor.ID.fullmatch(pid) and isinstance(row,dict) and row.get("id")==pid):
            continue
        codes = _programme_ids(row)
        aliases = {identity(code) for code in codes}
        if pid == current or row.get("publication_status") in ("withdrawn","retracted"):
            excluded.update(aliases)
            continue
        if not (codes and row.get("publication_status") in grand_tensor.PUBLIC and nonempty(row.get("title"))):
            continue
        title = " ".join(row["title"].split())[:300]
        score = len(words.intersection(re.findall(r"\w{4,}",title.casefold())))
        secondary = row.get("secondary_series")
        related = pid[4:7] == current[4:7] or (isinstance(secondary,list) and current[4:7] in secondary)
        candidates.append((score, related, pid, codes[0], title, aliases))
    leads = [row for row in data["leads"] if identity(row["id"]) not in excluded]
    # Merge known mirrors into a single lead. Never pass private notes or planned titles.
    retained = 0
    for _, _, pid, code, title, aliases in sorted(candidates, reverse=True):
        if aliases & excluded:
            continue
        matches = [row for row in leads if identity(row["id"]) in aliases]
        if retained >= 12 and not matches:
            continue
        indexes = list(dict.fromkeys(index for row in matches for index in row["indexes"] if index != PROGRAMME))
        leads = [row for row in leads if row not in matches]
        leads.append(dict(id=code,title=title,programme_id=pid,indexes=[*indexes,PROGRAMME]))
        retained += 1
    data["leads"] = leads
    data["sources"][PROGRAMME] = dict(status="ok" if retained else "empty",
                                       eligible=len(candidates),retained=retained)


def search(query):
    endpoints = urls(query)
    sources, leads = {}, {}
    # Independent failures cannot suppress successful checks of other indexes.
    with ThreadPoolExecutor(len(endpoints)) as pool:
        for index, (status, rows) in zip(endpoints, pool.map(_read, endpoints.items())):
            sources[index] = status
            for row in rows:
                key = identity(row["id"])
                if key in leads:
                    if index not in leads[key]["indexes"]:
                        leads[key]["indexes"].append(index)
                else:
                    leads[key] = row
    return dict(query=query, checked_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                sources=sources, leads=list(leads.values()))


def cached_search(root, query):
    """Disk-cached topical discovery.search() so mid-draft restarts preserve checked_utc."""
    if not root:
        return search(query)
    endpoints = urls(query)
    key = fingerprint(["supplemental", 1, endpoints])
    file = root / "work/literature/discovery" / (key + ".json")
    if file.is_file():
        record = read(file)
        data = record["search"]
        check(record["digest"] == fingerprint([key, data]) and data["query"] == query,
              "Changed public literature search receipt")
        return data
    data = search(query)
    write(file, dict(search=data, digest=fingerprint([key, data])))
    return data


def public_terms(records):
    """Use only public registry responses. Local titles can include unpublished working notes."""
    skip = set("from with using into that their this these through over under about study analysis method "
               "methods approach based between towards model models theory results".split())
    counts = Counter()
    for row in records:
        words = re.findall(r"[^\W\d_]{4,}",row["title"].casefold())
        counts.update(dict.fromkeys((w for w in words if w not in skip), 1))
    return " ".join(word for word,_ in counts.most_common(3))[:120]


def for_project(root, config, *, live, required=False, outline=None, verified=(), lookup=False):
    """Search only public terms, never a brief, local registry title or manuscript passage."""
    if not live:
        check(not required, "Use --live for external searches")
        return None
    if config.get("public_query") is False:
        check(not required, "Public search is disabled in project.json")
        return None
    query = config.get("public_query") or (outline if required else None)
    if not query and lookup and not verified:
        for row in list(config.get("references",{}).values())[:2]:
            try:
                if re.fullmatch(archives.IDENTIFIER,row["id"]):
                    verified = [evidence.resolve(row["id"])]
                    break
            except (OSError, HTTPException, ET.ParseError, *BAD):
                continue
    if not query and verified:
        query = public_terms(verified)
    pub = config.get("publication", {})
    programme = provenance.grand_tensor(pub)
    if not query and not required and not programme:
        return None
    check(nonempty(query) or (programme and not required and not query),
          "Set an explicitly public literature query in project.json")
    query = (query or "").strip()
    current = str(pub.get("manuscript_id",""))
    if programme and not grand_tensor.ID.fullmatch(current):
        for key in ("paper_folder_url","project_url"):
            match = re.search(r"/([A-Z]{3}-\d{3,})(?:-|/|$)", str(pub.get(key,"")))
            if match:
                current = "GTT-"+match[1]
                break
    endpoints = urls(query) if query else {}
    key = fingerprint([1, endpoints, REGISTRY, current] if programme else [1, endpoints])
    file = root/"work/literature/discovery"/(key+".json")
    if file.is_file():
        record = read(file)
        data = record["search"]
        check(record["digest"] == fingerprint([key,data]) and data["query"] == query,
              "Changed public literature search receipt")
        age = (datetime.now(timezone.utc)-datetime.fromisoformat(data["checked_utc"])).total_seconds()
        incomplete = any(r["status"] in ("unavailable","partial") for r in data["sources"].values())
        if 0 <= age < (900 if incomplete else 86400):
            return data
    data = search(query) if query else dict(query="",checked_utc=datetime.now(timezone.utc).isoformat(
        timespec="seconds"),sources={},leads=[])
    if programme:
        _programme(data, current)
    write(file, dict(search=data,digest=fingerprint([key,data])))
    return data
