"""Public archive identifiers, metadata and bounded, fixed-host edition retrieval."""
import json
import re
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .common import check, nonempty, strings

ARXIV = r"(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?"
DOI = r"doi:10\.\d{4,9}/[-A-Za-z0-9._;()/:%+]+"
ZENODO = r"doi:10\.5281/zenodo\.([1-9]\d{0,15})"
# Numeric alphaXiv mirrors use arXiv identifiers. Native papers need their own version.
ALPHA = r"\d{4}\.(?!\d+(?:v\d+)?$)[a-z0-9][a-z0-9-]{0,150}"
HAL = r"[a-z][a-z0-9-]{0,36}-\d{6,10}"
VERSION = r"v[1-9]\d{0,4}"
IDENTIFIER = rf"(?:arxiv:{ARXIV}|{DOI}|alphaxiv:{ALPHA}{VERSION}|hal:{HAL}{VERSION})"
ARCHIVE = rf"(?:{ZENODO}|alphaxiv:{ALPHA}(?:{VERSION})?|hal:{HAL}(?:{VERSION})?)"
PAPERS = {"article", "preprint", "conferencepaper", "workingpaper", "report", "technicalnote"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit):
    req = Request(url, headers={"User-Agent":"paper-writer-orchestrator/1.0"})
    with build_opener(NoRedirect).open(req, timeout=25) as response:
        data = response.read(limit+1)
    check(len(data) <= limit, "Public record exceeds download limit")
    return data


def landing(identifier):
    match = re.fullmatch(ZENODO, identifier)
    if match:
        return "https://zenodo.org/records/"+match[1]
    if identifier.startswith("alphaxiv:"):
        return "https://www.alphaxiv.org/abs/"+identifier[9:]
    return "https://hal.science/"+identifier[4:]


def zenodo_paper(item):
    kind = item["metadata"]["resource_type"]
    return kind["type"] == "publication" and kind.get("subtype") in PAPERS


def _zenodo(record, get):
    item = json.loads(get("https://zenodo.org/api/records/"+record, 3_000_000))
    meta = item["metadata"]
    check(str(item["id"]) == record and item["doi"].lower() == "10.5281/zenodo."+record
          and zenodo_paper(item), "Require an exact Zenodo paper version DOI")
    authors = [" ".join(reversed(a["name"].split(", ", 1))) for a in meta["creators"]]
    ref = dict(id="doi:"+item["doi"].lower(), title=meta["title"], authors=authors,
               year=int(meta["publication_date"][:4]), venue="Zenodo "+meta["resource_type"]["subtype"])
    pdfs = [f["key"] for f in item.get("files", []) if f["key"].lower().endswith(".pdf")]
    # Never guess between a main paper and a supplement, or trust a response's download URL.
    pdf = None
    if len(pdfs) == 1 and re.fullmatch(r"[^/\\\x00-\x1f]{1,230}\.[pP][dD][fF]", pdfs[0]):
        pdf = "https://zenodo.org/api/records/"+record+"/files/"+quote(pdfs[0], safe="")+"/content"
    return ref, pdf


def _alpha(code, get):
    item = json.loads(get("https://api.alphaxiv.org/papers/v3/"+code, 2_000_000))
    full = item["sourceId"]+item["versionLabel"]
    check(item["type"] == "public" and item["sourceName"].startswith("alphaXiv")
          and re.fullmatch(ALPHA, item["sourceId"]) and re.fullmatch(VERSION, item["versionLabel"])
          and (code == full or (code == item["sourceId"] and item["isCurrent"])),
          "Mismatched alphaXiv paper or version")
    bib = item["citationBibtex"]
    author = re.search(r"(?im)^\s*author\s*=\s*\{(.+)\}\s*,?\s*$", bib)
    year = re.search(r"(?i)\byear\s*=\s*\{?(\d{4})\b", bib)
    check(author and year, "Incomplete alphaXiv citation metadata")
    ref = dict(id="alphaxiv:"+full, title=item["title"], year=int(year[1]),
               authors=[s.strip(" {}") for s in author[1].split(" and ")], venue=item["sourceName"])
    return ref, landing(ref["id"])+".pdf"


HAL_API = "https://api.archives-ouvertes.fr/search/"
HAL_FIELDS = "title_s,halId_s,version_i,doiId_s,arxivId_s,authFullName_s,producedDateY_i,docType_s"


def _hal(code, get):
    base = re.sub(VERSION+"$", "", code)
    item = json.loads(get(HAL_API+"?q=halId_s:"+base+"&fl="+HAL_FIELDS+"&wt=json", 1_000_000))
    doc, = item["response"]["docs"]
    full = doc["halId_s"]+"v"+str(doc["version_i"])
    check(doc["halId_s"] == base and code in (base, full), "Mismatched HAL edition")
    ref = dict(id="hal:"+full, title=doc["title_s"][0], authors=doc["authFullName_s"],
               year=int(doc["producedDateY_i"]), venue="HAL")
    return ref, landing(ref["id"])+"/document"


def resolve(identifier, get=fetch):
    """An unversioned lead is resolved once. Only pinned records enter a bibliography."""
    check(re.fullmatch(ARCHIVE, identifier), "Invalid archive identifier")
    match = re.fullmatch(ZENODO, identifier)
    if match:
        ref, pdf = _zenodo(match[1], get)
    elif identifier.startswith("alphaxiv:"):
        ref, pdf = _alpha(identifier[9:], get)
    else:
        ref, pdf = _hal(identifier[4:], get)
    check(re.fullmatch(IDENTIFIER, ref["id"]) and nonempty(ref["title"])
          and strings(ref["authors"]) and ref["authors"] and all(map(nonempty, ref["authors"])),
          "Incomplete archive metadata")
    return ref, pdf
