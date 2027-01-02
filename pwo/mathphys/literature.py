"""Read public papers for supervised journal reviews. Never search with project text."""
from concurrent.futures import ThreadPoolExecutor
import copy
from difflib import SequenceMatcher
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
from urllib.parse import quote

from .. import agents, archives
from ..archives import fetch
from ..common import Stop, check, clean_env, digest, nonempty, read, slug, write
from ..formal import fingerprint
from ..publications import ARXIV, edition as public_edition

LIMIT = 25_000_000


def locate(identifier):
    if identifier.startswith("arxiv:"):
        return identifier[6:]
    check(re.fullmatch(r"doi:10\.\d{4,9}/[-A-Za-z0-9._;()/:%+]+", identifier), "Unsupported DOI")
    doi = quote(identifier[4:], safe="")
    try:
        data = json.loads(fetch("https://api.openalex.org/works/https://doi.org/"+doi, 2_000_000))
        for location in data.get("locations", []):
            for field in ("landing_page_url","pdf_url"):
                found = re.fullmatch(r"https?://(?:www\.)?arxiv\.org/(?:abs|pdf)/("+ARXIV+r")(?:\.pdf)?",
                                     location.get(field) or "")
                if found:
                    return found[1]
    except (OSError, ValueError, TypeError, AttributeError, Stop):
        pass
    result = json.loads(fetch("https://api.semanticscholar.org/graph/v1/paper/DOI:"+doi+
                              "?fields=externalIds", 500_000))
    return result.get("externalIds",{}).get("ArXiv")


def normalized(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).casefold())


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name","").startswith("citation_") and attrs.get("content"):
            self.values.setdefault(attrs["name"],[]).append(attrs["content"])


def scout_id(row, search):
    check(isinstance(row,dict) and nonempty(row.get("title")), "Supply an exact public paper title")
    if "id" in row:
        check(nonempty(row["id"]) and "arxiv" not in row
              and any(candidate["id"] == row["id"] for candidate in (search or {}).get("leads", [])),
              "Choose an identifier from the supplied literature search")
        return row["id"]
    check(nonempty(row.get("arxiv")) and re.fullmatch(ARXIV,row["arxiv"]), "Invalid arXiv candidate")
    return "arxiv:"+row["arxiv"]


def resolve_candidate(row, search=None):
    identifier = scout_id(row, search)
    if not identifier.startswith("arxiv:"):
        from .. import evidence
        ref = evidence.resolve(identifier)
        if identifier.startswith("doi:"):
            check(ref["id"].casefold() == identifier.casefold(), "Mismatched DOI")
        check(SequenceMatcher(None,normalized(ref["title"]),normalized(row["title"])).ratio()>=.93,
              "Proposed title differs from the public record")
        return ref
    code = identifier[6:]
    check(re.fullmatch(ARXIV,code) and len(code)<=40, "Invalid public identifier")
    metadata = Metadata()
    metadata.feed(fetch("https://arxiv.org/abs/"+code, 2_000_000).decode("utf8"))
    m = metadata.values
    check(m["citation_arxiv_id"][0]==re.sub(r"v\d+$","",code),"Mismatched arXiv ID")
    title = " ".join(m["citation_title"][0].split())
    check(SequenceMatcher(None,normalized(title),normalized(row["title"])).ratio()>=.93,
          "Proposed title differs from arXiv")
    authors = [" ".join(reversed(name.split(", ",1))) for name in m["citation_author"]]
    return dict(id="arxiv:"+code,title=title,authors=authors,
                year=int(m["citation_date"][0][:4]),venue="arXiv")


def identify(ref, front):
    """Allow OCR damage and subtitle reordering. Reject unrelated documents."""
    words = re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", front[:5000]).casefold())
    title = [w for w in re.findall(r"[a-z0-9]+", ref["title"].casefold()) if len(w) >= 4]
    surnames = [normalized(name.split()[-1]) for name in ref["authors"] if name.split()]
    def matches(token):
        return any(token == w or (len(token)>=5 and SequenceMatcher(None,token,w).ratio() >= .80)
                   for w in words)
    # PDF text extraction can join a superscript affiliation number to a short surname.
    byline = {re.sub(r"(?<=[a-z])\d{1,2}$", "", w) for w in words}
    check(title and sum(map(matches,title)) >= .8*len(title)
          and any(name in byline or matches(name) for name in surnames),
          "Title or author not matched on opening pages")


def pages_of(pdf, ref):
    check(pdf.stat().st_size <= LIMIT, "PDF too large")
    with pdf.open("rb") as stream:
        check(stream.read(5)==b"%PDF-", "Expected PDF")
    proc = subprocess.run(["pdftotext","-f","1","-l","300","-enc","UTF-8",str(pdf),"-"],
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=75,env=clean_env())
    check(proc.returncode == 0 and 600 < len(proc.stdout) <= 4_000_000, "Unreadable PDF text")
    raw = proc.stdout.decode("utf8").split("\f")
    pages = {str(i):" ".join(text.split()) for i,text in enumerate(raw,1) if text.strip()}
    identify(ref, " ".join(list(pages.values())[:2]))
    return pages


def acquire(base, ref, pin):
    check(isinstance(pin,dict), "Invalid public source pin")
    key = fingerprint([ref, pin])
    folder = base/"cache"/key
    folder.mkdir(parents=True,exist_ok=True)
    pdf, receipt = folder/"public.pdf", folder/"receipt.json"
    if receipt.is_file():
        record = read(receipt)
        check(record["reference"]==ref and record["sha256"]==digest(pdf), "Changed public source")
    else:
        if "file" in pin:
            name = pin["file"]
            check(isinstance(name,str) and re.fullmatch(r"[a-zA-Z0-9_-]+\.pdf",name),
                  "Use a plain PDF filename")
            file = base/name
            check(file.resolve().parent==base.resolve() and not file.is_symlink()
                  and file.stat().st_size<=LIMIT and digest(file)==pin["sha256"], "Invalid pinned PDF")
            url = pin["url"]
            check(url.startswith("https://") and nonempty(pin["edition"]), "Label public source and edition")
            data, edition = file.read_bytes(), pin["edition"]
        elif "archive" in pin or re.fullmatch(archives.ARCHIVE, ref["id"]):
            check(pin == public_edition(ref)[0], "Archive pin does not match registry")
            metadata, url = archives.resolve(ref["id"], fetch)
            check(all(metadata[k] == ref[k] for k in ("id","title","authors","year","venue")),
                  "Archive metadata differs from registry")
            check(url, "No unambiguous public PDF. Pin the correct public edition for inspection")
            data, edition = fetch(url,LIMIT), metadata["venue"]+" "+metadata["id"]
        elif "public_pdf" in pin:
            approved, url = public_edition(ref)
            check(pin == approved, "Public edition does not match registry")
            data, edition = fetch(url,LIMIT), "Public scholarly PDF"
        else:
            code = pin.get("arxiv") or locate(ref["id"])
            check(isinstance(code,str) and re.fullmatch(ARXIV,code), "No public arXiv copy located")
            if ref["id"].startswith("arxiv:"):
                check(code==ref["id"][6:], "Unexpected arXiv version")
            url = "https://arxiv.org/pdf/"+code
            data = fetch(url,LIMIT)
            edition = "arXiv "+code+(" (preprint of registered DOI)" if ref["id"].startswith("doi:") else "")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            part = Path(tmp)/"download.pdf"
            part.write_bytes(data)
            pages = pages_of(part,ref)
            part.replace(pdf)
        record = dict(reference=ref,sha256=digest(pdf),url=url,edition=edition)
        write(receipt, record)
        return record,pages
    return record,pages_of(pdf,ref)


def chunks(pages):
    batch, size = {}, 0
    for n, text in pages.items():
        count = len(json.dumps(text,ensure_ascii=False).encode())
        check(count<=145000,"Oversize PDF page")
        if size+count>145000:
            yield batch
            batch, size = {}, 0
        batch[n] = text
        size += count
    if batch:
        yield batch


def validate(task, answer):
    rows = answer.get("results")
    check(isinstance(rows,list) and len(rows)<=4 and nonempty(answer.get("limits")),
          "Return up to four supported results and limits")
    check(len(json.dumps(answer,ensure_ascii=False).encode())<=4500, "Shorten source report to 4500 bytes")
    for r in rows:
        check(isinstance(r,dict) and all(nonempty(r.get(k)) for k in
              ("locator","anchor","hypotheses","conclusion","comparison")), "Incomplete source report")
        page = task["pages"].get(str(r["page"]), "")
        anchor = " ".join(r["anchor"].split())
        check(3 <= len(anchor.split()) <= 12 and anchor in page, "Use a verbatim short anchor on that PDF page")
    check(sum(len(r["anchor"].split()) for r in rows)<=24, "Use at most 24 anchor words per batch")


def collect(session, packet, feedback, *, keys=None):
    base = session.root/"work/literature"
    pins = read(base/"links.json") if (base/"links.json").is_file() else {}
    reader = copy.copy(session)
    reader.work = base/"readers"
    reader.contributions = []
    original = packet["references"]
    refs = dict(original)
    # Reuse a stable first reading across paraphrases of the intake question.
    question = packet.get("question") or session.cfg.get("brief", "")
    request = base/("scope-"+fingerprint([original,packet.get("documents",{})])+".json")
    if not request.exists():
        write(request,dict(question=question,objections=feedback[:24]))
    scope = read(request)
    search = packet.get("literature_search")
    if pins.get("_discover", bool(search and search["leads"])) is True and keys is None:
        from ..discovery import identity
        leads = reader.ask("source-scout", dict(scope, references=original,
                           literature_search=search,current_gaps=feedback[:24]),model="astra")
        rejected = []
        for row in leads["papers"]:
            try:
                ref = resolve_candidate(row, search)
                if any(identity(r["id"]) == identity(ref["id"]) or
                       normalized(r["title"])==normalized(ref["title"]) for r in refs.values()):
                    continue
                refs["lit"+fingerprint(ref)[:10]] = ref
            except (OSError, Stop, KeyError, TypeError, ValueError, IndexError) as exc:
                rejected.append(dict(candidate=row,error=type(exc).__name__))
        write(base/"unresolved.json",rejected)
    mentioned = list(dict.fromkeys(re.findall(r"\[@([a-z0-9_-]+)\]", " ".join(feedback))))
    order = list(dict.fromkeys([*(k for k in mentioned if k in refs), *refs]))
    reports = {}
    acquired = []
    for k in (order if keys is None else keys):
        slug(k)
        ref = refs[k]
        try:
            pin = pins[k] if k in pins else public_edition(ref)[0]
            record, pages = acquire(base, ref, pin)
        except (OSError, Stop, KeyError, TypeError, ValueError, AttributeError, subprocess.TimeoutExpired) as exc:
            reports[k] = dict(status="unavailable", reason=str(exc)[:140] if isinstance(exc,Stop) else type(exc).__name__)
            continue
        acquired.append((k, ref, record, pages))

    reader_model = ("neon" if getattr(session, "mode", None) == "mixed"
                    and agents.routing_profile(getattr(session, "cfg", None)) == "lean-external"
                    else "astra")

    def read_one(item):
        k, ref, record, pages = item
        worker = copy.copy(reader)
        worker.contributions = []
        report = dict(status="read", edition=record["edition"], url=record["url"],
                      sha256=record["sha256"], pages_extracted=len(pages), readings=[])
        for batch in list(chunks(pages))[:4]:
            task = dict(lens="source "+k, question=scope["question"], citation=k,
                        objections=[s[:750] for s in scope["objections"] if "[@"+k+"]" in s][:3],
                        source=record, pages=batch)
            answer = worker.ask("source-reader",task,model=reader_model)
            validate(task,answer)
            report["readings"].append(dict(first=min(map(int,batch)), last=max(map(int,batch)),
                                            results=answer["results"], limits=answer["limits"]))
        if report["readings"][-1]["last"] < max(map(int,pages)) or max(map(int,pages)) >= 300:
            report["status"]="partial"
        return k, ref, report, worker.contributions

    if acquired:
        workers = min(4, len(acquired))
        if workers == 1:
            results = [read_one(acquired[0])]
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(read_one, acquired))
        for k, ref, report, contribs in results:
            reports[k] = report
            if k not in original and any(r["results"] for r in report["readings"]):
                packet["references"] = dict(packet["references"], **{k:ref})
            write(base/"reports"/(k+".json"), report)
            reader.contributions.extend(contribs)
    if hasattr(session,"contributions"):
        session.contributions.extend(reader.contributions)
    return reports


def attach(session, packet, feedback, snapshot):
    if not getattr(session,"tracker",None) or session.mode=="example" or not (
            packet.get("references") or packet.get("literature_search")):
        return
    # A new live project opts in. Reviewed projects can pin other public editions.
    if not session.cfg.get("public_literature") and not (session.root/"work/literature/links.json").is_file():
        return
    reports = collect(session, packet, feedback)
    write(snapshot/"source-reviews.json", reports)
    # Reserve space for every source before expanding the most relevant entries.
    selected = {k:dict(status=v["status"], condensed=True) for k,v in reports.items()}
    check(len(json.dumps(selected).encode()) <= 49000, "Split the literature packet into smaller topics")
    for k, v in reports.items():
        if len(json.dumps(dict(selected,**{k:v}),ensure_ascii=False).encode()) <= 49000:
            selected[k] = v
    packet["source_reviews"] = selected
    session.tracker.event("literature",read=[k for k,v in selected.items() if v["status"]=="read"],
                          unavailable=[k for k,v in reports.items() if v["status"]=="unavailable"],
                          condensed=[k for k,v in selected.items() if v.get("condensed")])


_REQUESTED_ID = re.compile(
    r"\b(?:arXiv\s*[: ]+\s*(" + ARXIV + r")"
    r"|doi\s*:\s*(10\.\d{4,9}/[^\s,;<>\"'()\[\]{}]+)"
    r"|hal\s*:\s*(" + archives.HAL + r"(?:" + archives.VERSION + r")?)"
    r"|alphaxiv\s*:\s*(" + archives.ALPHA + r"(?:" + archives.VERSION + r")?))",
    re.I,
)


def extract_requested_identifiers(texts, existing_refs=None, *, limit=6):
    """Extract explicit public scholarly identifiers mentioned in referee objections."""
    from ..discovery import identity
    existing = {identity(r["id"]) for r in (existing_refs or {}).values() if isinstance(r, dict) and r.get("id")}
    found, seen = [], set()
    for text in texts or ():
        if not isinstance(text, str):
            continue
        for match in _REQUESTED_ID.finditer(text):
            arxiv_code, doi_code, hal_code, alpha_code = match.groups()
            if arxiv_code:
                ident = "arxiv:" + arxiv_code
            elif doi_code:
                ident = "doi:" + doi_code.rstrip(".,;:)]}").lower()
            elif hal_code:
                ident = "hal:" + hal_code
            else:
                ident = "alphaxiv:" + alpha_code
            if not (re.fullmatch(archives.IDENTIFIER, ident) or re.fullmatch(archives.ARCHIVE, ident)):
                continue
            key = identity(ident)
            if key in existing or key in seen:
                continue
            seen.add(key)
            found.append(ident)
            if len(found) >= limit:
                return found
    return found


_SEARCH_REQUEST = re.compile(
    r"\b(?:literature\s+search\w*|public\s+(?:index\w*|literature)\s+search\w*|"
    r"search\w*\s+(?:across\s+)?(?:external\s+|public\s+)?(?:literature|indexes?|crossref|arxiv|hal|zenodo|alphaxiv|prior\s+(?:work|art))|"
    r"(?:crossref|arxiv|hal|zenodo|alphaxiv|public\s+index\w*)\s+.*?\b(?:search|query|check|verif\w*|coverage|prior)|"
    r"(?:targeted|external|systematic|public)\s+(?:literature|prior[- ]?(?:art|work))\s+(?:search\w*|check\w*|survey|verification)|"
    r"unsearched\s+(?:external\s+|public\s+)?index\w*|"
    r"(?:query|check)\s+(?:crossref|arxiv|hal|zenodo|alphaxiv))\b",
    re.I,
)
_SEARCH_TOPIC = re.compile(
    r"\b(?:for|on|about|covering|regarding|concerning)\s+([^.;:\n]+)",
    re.I,
)
_SEARCH_STOP = frozenset(
    "a an the and or of in on to for with by from as at is are was were be been being that this these those "
    "it its into over under across about regarding concerning covering between through without within "
    "run perform conduct execute carry out do make check checks checked verify verify-ing verification confirm "
    "targeted public external systematic literature prior art work search searches searching query queries "
    "index indexes crossref arxiv hal zenodo alphaxiv mathscinet zbmath scholar semantic google "
    "novelty paper papers article articles result results theorem theorems published existing missing "
    "unsearched explicit citation citations compare comparison comparisons against leave leaves remain remains "
    "uncertain uncertainty open establish establishing provide evidence coverage".split()
)
_LATEX_CMD = re.compile(r"\\(?:mathcal|mathbf|mathrm|mathsf|mathit|mathscr|mathfrak|operatorname|text|textrm|emph|textbf|widehat|widetilde|hat|tilde|bar|vec|overline|underline)\b|\\[a-zA-Z]+")
_TRAILING_CLAUSE = re.compile(r"\b(?:to\s+(?:verify|confirm|check|establish|compare|assess)|and\s+(?:compare|verify|confirm|check|cite|integrate)|before\s+(?:claiming|finalizing))\b.*$", re.I)
MAX_SEARCH_QUERIES = 2
MAX_SEARCH_ADDED = 3


def _clean_query_phrase(phrase):
    text = re.sub(r"https?://\S+|\S+@\S+|\[@[^]]+\]|\[\[[^]]+\]\]|\{\{[^}]+\}\}", " ", phrase)
    text = _TRAILING_CLAUSE.sub("", text)
    # Turn $L^2$-cutoff into "L2 cutoff" while stripping LaTeX formatting commands.
    text = _LATEX_CMD.sub(" ", text)
    text = re.sub(r"([A-Za-z])\^\{?(\d+)\}?", r"\1\2", text)
    text = re.sub(r"[\$\^\{\}_/\\–—-]+", " ", text)
    tokens, seen = [], set()
    for tok in re.findall(r"[A-Za-z0-9]{2,}", text):
        low = tok.casefold()
        if low in _SEARCH_STOP or low in seen or tok.isdigit():
            continue
        seen.add(low)
        tokens.append(tok)
        if len(tokens) >= 8:
            break
    if len(tokens) < 2:
        return ""
    return " ".join(tokens)[:120].strip()


def extract_search_queries(texts, *, existing_search=None, limit=MAX_SEARCH_QUERIES):
    """Extract bounded, clean public keyword queries from explicit literature-search requests."""
    prior = set()
    if isinstance(existing_search, dict):
        if isinstance(existing_search.get("query"), str) and existing_search["query"].strip():
            prior.add(" ".join(existing_search["query"].casefold().split()))
        for entry in existing_search.get("supplemental_queries", ()) or ():
            if isinstance(entry, dict) and isinstance(entry.get("query"), str):
                prior.add(" ".join(entry["query"].casefold().split()))
    queries, seen = [], set()
    for text in texts or ():
        if not isinstance(text, str):
            continue
        match = _SEARCH_REQUEST.search(text)
        if not match:
            continue
        tail = text[match.start():]
        topic = _SEARCH_TOPIC.search(tail)
        candidate = _clean_query_phrase(topic.group(1)) if topic else ""
        if not candidate:
            candidate = _clean_query_phrase(text)
        if not candidate:
            continue
        key = " ".join(candidate.casefold().split())
        if key in prior or key in seen:
            continue
        seen.add(key)
        queries.append(candidate)
        if len(queries) >= limit:
            break
    return queries


def merge_literature_search(existing, result):
    """Merge a bounded topical discovery.search() result into packet['literature_search']."""
    from ..discovery import identity
    entry = dict(query=result.get("query", ""), checked_utc=result.get("checked_utc"),
                 sources=result.get("sources", {}), leads_count=len(result.get("leads", [])))
    if not isinstance(existing, dict) or not existing.get("sources"):
        return dict(result, supplemental_queries=[entry])
    merged = dict(existing)
    sources = dict(merged.get("sources", {}))
    for idx, status in result.get("sources", {}).items():
        if idx not in sources or sources[idx].get("status") != "ok":
            sources[idx] = status
    merged["sources"] = sources
    leads = [dict(row) for row in merged.get("leads", []) if isinstance(row, dict) and row.get("id")]
    by_id = {identity(row["id"]): row for row in leads}
    added_leads = 0
    for row in result.get("leads", []):
        if not isinstance(row, dict) or not row.get("id"):
            continue
        key = identity(row["id"])
        if key in by_id:
            for idx in row.get("indexes", []):
                if idx not in by_id[key].setdefault("indexes", []):
                    by_id[key]["indexes"].append(idx)
        elif added_leads < 15:
            copy_row = dict(row, indexes=list(row.get("indexes", [])))
            leads.append(copy_row)
            by_id[key] = copy_row
            added_leads += 1
    merged["leads"] = leads
    supp = list(merged.get("supplemental_queries", []))
    supp.append(entry)
    merged["supplemental_queries"] = supp
    return merged


def _oa_priority(lead):
    ident = str(lead.get("id", "")).lower()
    if ident.startswith(("arxiv:", "hal:", "alphaxiv:", "doi:10.5281/zenodo.")):
        return 0
    indexes = set(lead.get("indexes") or ())
    if indexes & {"arXiv", "HAL", "Zenodo", "alphaXiv"}:
        return 1
    return 2


def _merge_source_reviews(packet, reports):
    if not reports:
        return
    reviews = dict(packet.get("source_reviews", {}))
    for k, v in reports.items():
        if len(json.dumps(dict(reviews, **{k: v}), ensure_ascii=False).encode()) <= 49000:
            reviews[k] = v
        else:
            reviews[k] = dict(status=v["status"], condensed=True)
    packet["source_reviews"] = reviews


def fetch_requested(session, packet, texts, *, cache_path=None):
    """Resolve explicit referee-requested IDs, with bounded topical public-search fallback."""
    if session.mode in ("example", "fixture"):
        return [], []
    candidates = extract_requested_identifiers(texts, packet.get("references", {}))
    queries = ([] if session.cfg.get("public_query") is False
               else extract_search_queries(texts, existing_search=packet.get("literature_search"),
                                           limit=MAX_SEARCH_QUERIES))
    if not candidates and not queries:
        return [], []
    dest = Path(cache_path) if cache_path is not None else (session.work / "fetched-citations.json")
    if dest.is_file():
        cached = read(dest)
        if isinstance(cached, dict):
            saved_req = cached.get("requested")
            saved_in_q = cached.get("input_queries")
            saved_q = ([q.get("query") for q in cached.get("queries", []) if isinstance(q, dict) and q.get("query")]
                       if saved_in_q is None else saved_in_q)
            if saved_req == candidates and (saved_q == queries or (not saved_q and len(cached.get("added") or {}) >= 2)):
                added_map = cached.get("added") or {}
                if added_map:
                    refs = dict(packet.get("references", {}))
                    refs.update(added_map)
                    packet["references"] = refs
                if cached.get("literature_search") is not None:
                    packet["literature_search"] = cached["literature_search"]
                _merge_source_reviews(packet, cached.get("reports"))
                return list(added_map), list(cached.get("failed", []))
    from .. import discovery, evidence
    from ..discovery import identity
    refs = dict(packet.get("references", {}))
    existing_ids = {identity(r["id"]) for r in refs.values() if isinstance(r, dict) and r.get("id")}
    existing_titles = {normalized(r["title"]) for r in refs.values() if isinstance(r, dict) and r.get("title")}
    added, failed, search_records = {}, [], []

    def try_add(ident, *, record_failure=True):
        try:
            ref = evidence.resolve(ident)
            public_edition(ref)
            if identity(ref["id"]) in existing_ids or normalized(ref["title"]) in existing_titles:
                return None
            key = "lit" + fingerprint(ref)[:10]
            while key in refs or key in added:
                key = "lit" + fingerprint([ref, key])[:10]
            added[key] = ref
            existing_ids.add(identity(ref["id"]))
            existing_titles.add(normalized(ref["title"]))
            return key
        except (OSError, Stop, KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            if record_failure:
                failed.append(dict(identifier=ident, error=str(exc)[:140] if isinstance(exc, Stop) else type(exc).__name__))
            return None

    for ident in candidates:
        try_add(ident, record_failure=True)

    # Fallback: when novelty asks for an external search without enough resolved IDs, run bounded topical discovery.
    if queries and len(added) < 2:
        search_added = 0
        for q in queries:
            try:
                res = discovery.cached_search(getattr(session, "root", None), q)
            except (OSError, Stop, KeyError, TypeError, ValueError) as exc:
                search_records.append(dict(query=q, error=str(exc)[:140] if isinstance(exc, Stop) else type(exc).__name__, added=[]))
                continue
            packet["literature_search"] = merge_literature_search(packet.get("literature_search"), res)
            q_added = []
            for lead in sorted(res.get("leads", []), key=_oa_priority):
                if search_added >= MAX_SEARCH_ADDED:
                    break
                ident = lead.get("id")
                if not isinstance(ident, str) or identity(ident) in existing_ids:
                    continue
                if isinstance(lead.get("title"), str) and normalized(lead["title"]) in existing_titles:
                    continue
                key = try_add(ident, record_failure=False)
                if key:
                    q_added.append(key)
                    search_added += 1
            search_records.append(dict(query=q, checked_utc=res.get("checked_utc"),
                                       sources=res.get("sources", {}), leads_count=len(res.get("leads", [])),
                                       added=q_added))

    if added:
        refs.update(added)
        packet["references"] = refs
    reports = {}
    allow_read = (session.cfg.get("public_literature")
                  or (session.root/"work/literature/links.json").is_file()
                  or (bool(search_records) and session.cfg.get("public_literature") is not False))
    if added and allow_read:
        reports = collect(session, packet, list(texts), keys=list(added))
        _merge_source_reviews(packet, reports)
    write(dest,
          dict(requested=candidates, input_queries=queries, queries=search_records, added=added, failed=failed,
               reports=reports, literature_search=packet.get("literature_search")))
    if getattr(session, "tracker", None):
        session.tracker.event("citation-fetch", added=list(added), failed=[f["identifier"] for f in failed],
                              queries=[q["query"] for q in search_records])
    return list(added), failed
