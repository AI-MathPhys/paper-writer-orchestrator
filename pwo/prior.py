"""Index background documents locally and distinguish inherited results from new work."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess

from . import agents, ingest
from .common import Stop, check, digest, nonempty, read, strings, write

MONOGRAPH = re.compile(r"(?:Renewal_)?Grand_Tensor_Monograph_V(\d+)\.tex", re.I)
RENEWAL = re.compile(r"\b(?:renewal[\s_-]+geometry|gran[d]?[\s_-]+tensor)\b", re.I)
STORE = ".pwo-notes"
CATEGORIES = ("inherited", "consolidate", "explore")
STOPWORDS = set("the this with and all are our that have using from for not what can how was may paper project "
                "study show prove existing approach these new grand gran tensor renewal geometry which each "
                "about given will than where how also into any their through".split())


def options(args):
    sources = list(args.notes)
    explicit = args.grand_tensor
    inferred = bool(RENEWAL.search(args.idea+" "+args.instructions))
    supplied = next((x for x in sources if MONOGRAPH.fullmatch(x.name)),None)
    if explicit or args.renewal_geometry or inferred:
        selected = explicit or supplied
        if not selected:
            default = Path.home()/"Documents/GitHub/renewal-geometry-private/manuscripts/summarized_notes"
            selected = Path(os.environ.get("PWO_GRAND_TENSOR") or default)
        if selected.is_dir():
            files = [(int(m[1]), f) for f in selected.iterdir()
                     if (m := MONOGRAPH.fullmatch(f.name)) and f.is_file() and not f.is_symlink()]
            check(files, "No Grand Tensor monograph found. Supply --grand-tensor FILE.")
            selected = max(files, key=lambda item: item[0])[1]
        check(selected.is_file(), "Renewal geometry requires --grand-tensor FILE or PWO_GRAND_TENSOR")
        sources = [selected, *sources]
    elif args.notes_query:
        check(sources,"--notes-query requires --notes or a monograph")
    if not (sources or args.instructions):
        return {}
    check(not args.example and not args.root.exists(), "Provide instructions and notes on a new non-example intake")
    check(args.idea or args.source or args.instructions,"Supply an idea, instructions or primary source with notes")
    return dict(paths=sources, instructions=args.instructions, queries=args.notes_query,
                renewal=bool(explicit or args.renewal_geometry or inferred),
                automatic=bool(inferred and not (explicit or args.renewal_geometry or supplied)))


def _files(paths):
    seen = set()
    for entry in paths:
        base = Path(entry).expanduser().resolve(strict=True)
        if base.is_dir():
            files = ingest._directory(base)[1]
            names = [(base/name, base.name+"/"+name) for name in sorted(files)
                     if ingest._allowed(name) and Path(name).suffix.lower() in ingest.DOCUMENTS]
            check(names, f"No supported research notes in {base.name}")
        else:
            check(base.suffix.lower() in ingest.DOCUMENTS and ingest._allowed(base.name),
                  f"Unsupported research note {base.name}")
            names = [(base,base.name)]
        for path, name in names:
            if path not in seen:
                seen.add(path)
                yield path, name


def _chunks(text):
    # Keep whole theorem statements and adjoining qualifications in overlapping windows.
    lines = text.split("\n")
    parts = [(i, line[j:j+1500]) for i,line in enumerate(lines,1)
             for j in range(0,max(1,len(line)),1500)]
    start = 0
    while start < len(parts):
        end, size = start, 0
        while end < len(parts) and size+len(parts[end][1]) <= 3200:
            size += len(parts[end][1])+1
            end += 1
        body = "\n".join(line for _,line in parts[start:end])
        if body.strip():
            yield parts[start][0], parts[end-1][0], body
        if end == len(parts):
            break
        start = max(start+1,end-min(12,(end-start)//3))


def _index(stage, paths):
    folder = stage/STORE
    folder.mkdir()
    db = folder/"index.sqlite"
    conn = sqlite3.connect(db)
    records, skipped, hashes = {}, [], set()
    try:
        conn.execute("CREATE VIRTUAL TABLE passages USING fts5(doc UNINDEXED, lo UNINDEXED, hi UNINDEXED, "
                     "title, body, tokenize='porter unicode61')")
        for path,name in _files(paths):
            ext = path.suffix.lower()
            try:
                if ext in (".pdf",".docx",".doc"):
                    check(path.stat().st_size <= ingest.LIMIT,"Document exceeds extraction size limit")
                data = path.read_bytes()
                sha = hashlib.sha256(data).hexdigest()
                if sha in hashes:
                    continue
                if ext in (".pdf",".docx",".doc"):
                    text = ingest.document(data,ext)[0]
                else:
                    text = data.decode("utf-8-sig").replace("\r\n","\n").replace("\r","\n")
                    check(nonempty(text) and "\0" not in text,"Empty or binary document")
            except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as exc:
                if path == Path(paths[0]).expanduser().resolve() and MONOGRAPH.fullmatch(path.name):
                    raise
                skipped.append(dict(file=name,reason=str(exc)[:160]))
                continue
            hashes.add(sha)
            key = "d"+str(len(records)+1)
            conn.executemany("INSERT INTO passages VALUES (?,?,?,?,?)",
                             ((key,lo,hi,name,body) for lo,hi,body in _chunks(text)))
            records[key] = dict(name=name,sha256=sha,lines=text.count("\n")+1)
        check(records,"No readable notes. Supply text or OCR for scanned documents.")
        conn.commit()
    except sqlite3.Error as exc:
        raise Stop(f"Research notes require SQLite with FTS5 support: {exc}") from exc
    finally:
        conn.close()
    write(folder/"documents.json",dict(files=records,skipped=skipped))
    return dict(documents=len(records), skipped=len(skipped), database=digest(db),
                manifest=digest(folder/"documents.json"))


def _terms(text):
    words = re.findall(r"[^\W_]{3,}",text.lower())
    return [w for w,_ in Counter(w for w in words if w not in STOPWORDS).most_common(32)]


def _search(db, queries, renewal):
    hits = {}
    conn = sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        lists = []
        for query in queries:
            terms = _terms(query)
            if not terms:
                continue
            expr = " OR ".join('"'+w+'"' for w in terms)
            for scope in (["d1",None] if renewal else [None]):
                sql = ("SELECT rowid,doc,lo,hi,body FROM passages WHERE passages MATCH ? "
                       + ("AND doc=? " if scope else "")+"ORDER BY bm25(passages,0,0,0,0.15,1),rowid LIMIT 60")
                lists.append(conn.execute(sql,(expr,scope) if scope else (expr,)).fetchall())
        # Keep the immediate context of the best match. Qualifications often follow the proof.
        best = next((group[0] for group in lists if group),None)
        if best:
            row,doc,*_ = best
            neighbors = conn.execute("SELECT rowid,doc,lo,hi,body FROM passages WHERE "
                                     "rowid BETWEEN ? AND ? AND doc=? ORDER BY rowid",
                                     (row-1,row+3,doc))
            for rid,d,lo,hi,body in neighbors:
                hits["p"+str(rid)] = dict(doc=d,first=lo,last=hi,text=body)
        # Interleave searches so that a single wording cannot exhaust the context.
        for rank in range(60):
            for group in lists:
                if rank>=len(group):
                    continue
                row,doc,lo,hi,body = group[rank]
                if any(doc==v["doc"] and lo!=hi and min(hi,v["last"])-max(lo,v["first"]) >
                       .55*(hi-lo) for v in hits.values()):
                    continue
                hits["p"+str(row)] = dict(doc=doc, first=lo, last=hi, text=body)
                if len(hits)>=12:
                    return hits
        return hits
    finally:
        conn.close()


def attach(stage, index, setup, idea):
    if not setup:
        return
    if setup["instructions"]:
        index["author_instructions"] = setup["instructions"]
    if not setup["paths"]:
        return
    chosen = setup["paths"]
    meta = _index(stage,chosen)
    folder = stage/STORE
    if setup["renewal"]:
        check(read(folder/"documents.json")["files"]["d1"]["sha256"]==digest(chosen[0]),
              "Unable to index the selected Grand Tensor monograph")
    queries = list(setup["queries"])
    if idea:
        queries.append(idea)
    if setup["instructions"] and not idea:
        queries.append(setup["instructions"])
    for item in index["artifacts"].values():
        if item["kind"]=="document" and not item.get("brief") and not item.get("inventory"):
            queries.append((stage/"inputs"/item["file"]).read_text(encoding="utf8")[:4000])
            break
    hits = _search(folder/"index.sqlite", queries, setup["renewal"])
    write(folder/"matches.json",hits)
    meta.update(matches=digest(folder/"matches.json"),renewal=setup["renewal"],
                automatic=setup["automatic"],passages=len(hits))
    index["notes"] = meta
    index["notices"].append(f"Indexed {meta['documents']} prior documents, skipped {meta['skipped']}. "
                            f"Review {len(hits)} passages in {STORE}/matches.json and coverage in {STORE}/documents.json.")
    print(index["notices"][-1])


def verify(root, meta):
    folder = root/STORE
    for field, name in (("database","index.sqlite"),("manifest","documents.json"),("matches","matches.json")):
        file = folder/name
        check(file.is_file() and digest(file)==meta[field], "Missing or changed prior research index. Rebuild intake.")
    return folder


def search(root,query):
    meta = read(root/"intake/sources.json").get("notes")
    check(meta,"No background notes in this workspace")
    folder = verify(root,meta)
    hits = _search(folder/"index.sqlite",[query],meta["renewal"])
    files = read(folder/"documents.json")["files"]
    for key,item in hits.items():
        print(key,files[item["doc"]]["name"],item["first"],item["last"],"\n",item["text"])
    if not hits:
        print("No lexical matches. Try synonyms or a theorem label.")


def validate(answer,hits):
    check(isinstance(answer,dict) and set(answer)==set(CATEGORIES),"Expected a research inventory")
    for key in CATEGORIES:
        check(isinstance(answer[key],list) and len(answer[key])<=10,"Invalid prior research list")
        for row in answer[key]:
            check(isinstance(row,dict) and set(row)=={"claim","evidence","action"} and
                  all(nonempty(row.get(k)) and len(row[k])<=700 for k in ("claim","action"))
                  and strings(row.get("evidence")) and set(row["evidence"])<=hits.keys()
                  and (row["evidence"] or key=="explore"), "Prior research claims need matching passage IDs")
    check(any(answer.values()),"Provide at least one concrete next step")
    return answer


def context(root,index,live,brief,*,share=False):
    result = {}
    if index.get("author_instructions"):
        result["author_instructions"] = index["author_instructions"]
    meta = index.get("notes")
    if not meta:
        return result
    folder = verify(root,meta)
    hits = read(folder/"matches.json")
    result["notes_coverage"] = {k:meta[k] for k in ("documents","skipped","passages","renewal")}
    if not live:
        return result
    check(not meta["automatic"] or share or (folder/"authorized").exists(),
          "An automatically located private monograph needs explicit selection. Use intake --share-notes.")
    if share:
        write(folder/"authorized","Allow retrieved passages in live prior-work review.")
    packet = dict(brief=brief,**result,passages=hits)
    skill = agents.SKILLS/"paper-prior-work/SKILL.md"
    identity = hashlib.sha256(json.dumps([packet,meta,digest(skill),agents.MODELS["astra"]],
                                       sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    saved = folder/"assessment.json"
    prev = read(saved) if saved.exists() else {}
    cached = prev.get("identity")==identity
    if not cached:
        agents.auth("astra")
    first = prev["answer"] if cached else agents.ask("prior-work",folder,packet,"astra")
    check(isinstance(first,dict),"Expected a prior research review")
    queries = prev.get("queries",[]) if cached else first.pop("searches",[])
    check(strings(queries) and len(queries)<=3 and all(len(q)<=240 for q in queries),
          "Use at most three short prior research searches")
    if queries:
        hits.update(_search(folder/"index.sqlite",queries,meta["renewal"]))
        if not cached:
            first = agents.ask("prior-work",folder,dict(packet,passages=hits,final_review=True),"astra")
            check(not first.pop("searches",[]),"Final prior-work review must resolve or flag remaining gaps")
    answer = validate(first,hits)
    if not cached:
        write(saved,dict(identity=identity,queries=queries,answer=answer))
    write(folder/"reviewed-passages.json",hits)
    files = read(folder/"documents.json")["files"]
    lines = ["# Prior research", "",
             f"Reviewed {len(hits)} retrieved passages across an index of {meta['documents']} documents. "
             f"Skipped {meta['skipped']} documents. A search can miss related results.", ""]
    for category in CATEGORIES:
        lines += ["## "+category.capitalize(), ""]
        for row in answer[category]:
            lines += ["- "+row["claim"]+" "+row["action"]]
            for key in row["evidence"]:
                hit = hits[key]
                lines.append(f"  - {key} · {files[hit['doc']]['name']} · lines {hit['first']}–{hit['last']}")
        lines.append("")
    write(folder/"report.md","\n".join(lines))
    result["notes_coverage"]["passages"] = len(hits)
    result["prior_work"] = answer
    return result
