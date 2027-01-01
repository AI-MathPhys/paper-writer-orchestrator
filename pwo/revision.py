"""Prepare a scoped, non-destructive revision of an approved TeX paper."""
import argparse
import difflib
import json
from pathlib import Path
import shutil
import tempfile

from . import embedded, policies, release, revision_agents, revision_science as science
from . import revision_text as spans, skim, milestones
from .common import check, digest, manifest, read, write, strings, nonempty
from .formal import fingerprint
from .venue import PASS, FAIL, UNKNOWN

MODES = ("polish","targeted","figures","integrate","transitions","finalize")
FIELDS = {"mode","track","request","sections","locked","protected_text","changes","artwork","style",
          "sha256","assets","previous","claims","revised_claims","notes","evidence","dispositions",
          "venue","ml_article","skim","auto_edit","replace_locks","editorial_stage",
          "competition_sections","literature_examples"}


def _persistent(plan):
    """Remember deliberate locks and house style. Never replay a prior edit or evidence upload."""
    locks = {k:{f:spec[f] for f in ("lock","style","vector") if f in spec}
             for k,spec in plan.get("artwork",{}).items()}
    return dict(locked=plan.get("locked",[]),protected_text=plan.get("protected_text",[]),
                artwork=locks,style=plan.get("style",{}),
                **{k:plan[k] for k in ("venue","ml_article") if k in plan})


def _inherit(plan,parent):
    prior = parent.get("preferences",{})
    merged = {**prior,**plan}
    if "replace_locks" in plan:
        check(nonempty(plan["replace_locks"]),"Explain the explicit change of approved locks")
        for key,default in (("locked",[]),("protected_text",[]),("artwork",{})):
            merged[key]=plan.get(key,default)
        return merged
    for key in ("locked","protected_text"):
        merged[key]=list(dict.fromkeys(prior.get(key,[])+plan.get(key,[])))
    art = dict(prior.get("artwork",{}))
    for k,spec in plan.get("artwork",{}).items():
        old = art.get(k,{})
        if old.get("lock") in ("file","appearance"):
            check(spec.get("lock",old["lock"])==old["lock"],"Explicitly replace the previous artwork lock")
        art[k]={**old,**spec}
    merged["artwork"]=art
    return merged


def _source(source):
    path = release.locate(source)
    text = path.read_bytes().decode("utf8")
    files = release._assets(path,text,include_pdf=False)
    return path,text,files,{name:digest(file) for name,file in files.items()}


def inspect(source):
    path, text, files, hashes = _source(source)
    parts = spans.split(text)
    return dict(sha256=hashes[path.name],assets=hashes,
                sections=[k for k in parts if not k.startswith("!")],
                protected=[k for k in parts if k.startswith("!")],
                embedded=["@"+m[1] for m in embedded.ASSET.finditer(text)],
                registry=science.registry(parts,assets=hashes))


def _scope(plan, parts):
    check(isinstance(plan,dict) and not set(plan)-FIELDS,"Use documented revision fields only")
    track,mode = plan.get("track"),plan.get("mode")
    check(track in policies.TRACKS and mode in MODES,"Supply an explicit track and revision mode")
    if track=="mathematical-physics":
        check(plan.get("venue","CMP") in ("CMP","ATMP"),"Unknown mathematical venue")
    check(all(isinstance(plan.get(k,{}),dict) for k in
              ("artwork","style","claims","revised_claims","notes","dispositions")),
          "Use objects for revision records")
    check(strings(plan.get("protected_text",[])),"Protect exact unique quotations")
    check("request" not in plan or nonempty(plan["request"]),"Expected a short request")
    for opt in ("skim","auto_edit"):
        check(type(plan.get(opt,False)) is bool,"Use a boolean for "+opt)
    defaults = ["@main","@supplement"] if mode in ("polish","transitions") else []
    allowed = spans.resolve(parts,plan.get("sections",defaults))
    if "sections" not in plan:
        allowed -= {"abstract","introduction"}
    allowed -= spans.resolve(parts,plan.get("locked",[]))
    if mode in ("targeted","integrate"):
        check(allowed,"Name the sections open for revision")
    if mode=="finalize":
        check(not allowed and not plan.get("changes"),"Finalization cannot edit manuscript text")
    if plan.get("notes"):
        check(mode=="integrate","Use integration for new scientific notes")
        for k,n in plan["notes"].items():
            check(isinstance(n,dict) and nonempty(n.get("text")) and nonempty(n.get("source")),
                  "Supply text and evidence source for "+k)
    check(not plan.get("auto_edit") or mode in ("polish","transitions","targeted","integrate"),
          "Unsupported live edit mode")
    check(mode!="integrate" or not plan.get("auto_edit") or plan.get("notes"),
          "Automatic integration needs supplied research notes")
    check(isinstance(plan.get("changes",[]),list),"Expected changes array")
    return allowed


def _map_check(spec):
    mapping = spec.get("map")
    if mapping is None:
        return
    check(isinstance(mapping,dict) and mapping.get("operation") in ("projection","refit"),
          "Name a frozen projection or a full refit")
    a,b = mapping.get("before"),mapping.get("after")
    check(isinstance(a,dict) and isinstance(b,dict) and a and b and nonempty(mapping.get("method")),
          "Provide both coordinate maps and the method")
    if mapping["operation"]=="projection":
        changed = mapping.get("changed")
        check(strings(changed) and changed and set(changed)<=a.keys()|b.keys(),"Name corrected point IDs")
        check(all(a.get(k)==b.get(k) for k in (a.keys()|b.keys())-set(changed)),
              "An unrelated point or cluster moved in a frozen projection")
    else:
        check(spec.get("lock")!="appearance" and nonempty(mapping.get("reason")),
              "A full refit requires a reason and an unlocked reference layout")


def _graphics(work, plan, files, before, candidate, base, live):
    """Copy only declared inputs. Never copy a previous build's PDF or run a plotting script."""
    from . import revision_visual
    papers, reports = work/"paper",{}
    art = plan.get("artwork",{})
    for name, spec in art.items():
        check(isinstance(spec,dict) and spec.get("lock","file") in ("none","appearance","file"),
              "Choose an artwork lock for "+name)
        check(set(spec)<={"lock","replacement","source","vector","editable_regions","caption","map","style"},
              "Unknown artwork instruction for "+name)
        check("vector" not in spec or type(spec["vector"]) is bool,"Use a boolean vector setting")
        _map_check(spec)
        target = files.get(name)
        original = target
        if name.startswith("@"):
            original = work/"original-art"/(name[1:]+".pdf")
            check(name in ["@"+m[1] for m in embedded.ASSET.finditer(before)],"Unknown embedded graphic")
            embedded.restore(before,name[1:],original)
        check(original and original.suffix.lower() in (".pdf",".png",".jpg",".jpeg"),
              "Choose a referenced figure filename or embedded ID")
        revised = original
        if "replacement" in spec:
            check(plan["mode"] in ("integrate","figures") and spec.get("lock","file")!="file",
                  "Figure file locked or outside revision scope")
            check(nonempty(spec.get("source")) and nonempty(spec.get("replacement")),
                  "Record the source of a replacement graphic")
            revised = (base/spec["replacement"]).resolve()
            check(revised.is_file() and revised.suffix.lower()==original.suffix.lower(),
                  "A replacement must preserve the format")
            if name.startswith("@"):
                asset = embedded.definition(name[1:],revised)
                candidate = embedded.ASSET.sub(lambda m:asset if m[1]==name[1:] else m[0],candidate)
            else:
                shutil.copyfile(revised,papers/name)
                revised = papers/name
        design = dict(style=plan.get("style",{}),caption="",source="")
        design.update(spec)
        design.pop("replacement",None)
        design.pop("map",None)
        record = revision_visual.audit(original,revised,design,live=live and (
            "replacement" in spec or milestones.stage(plan)=="final" or plan["mode"]=="finalize"))
        check(record["status"]!=FAIL, name+": "+record["reason"])
        reports[name]=dict(review=record,original=digest(original),revised=digest(revised),
                           specification={k:v for k,v in spec.items() if k!="replacement"})
    return candidate,reports


def _summary(report):
    status = report["status"]
    delta = report["impact"]
    lines = ["# Manuscript revision","",f"**{status}** · {report['track']} · {report['mode']}","",
             "The original manuscript remains unchanged. The candidate and its dependencies are in paper/.",
             "", "## Scope", ""]
    for key in ("changed","protected"):
        lines.append("- "+key.capitalize()+" sections — "+(", ".join(report[key]) or "none"))
    for key in ("added","changed","relocated","removed","recheck","affected"):
        if delta[key]:
            lines.append("- "+key.capitalize()+" — "+", ".join(delta[key]))
    lines += ["","## Verification",""]
    for key,value in report["checks"].items():
        lines.append("- "+key+" — "+value)
    for item in report["tasks"]+report["unverified"]:
        lines.append("- "+item)
    lines.extend(["","Use the release finalizer for exact-source compilation, page review and venue checks.",
                  "This record alone does not establish scientific validity or publication readiness.",""])
    return "\n".join(lines)


def verify(output):
    root = Path(output)
    record = read(root/"revision.json")
    check(record.get("seal")==fingerprint({k:v for k,v in record.items() if k!="seal"}),
          "Revision record changed")
    release.verify_authors(root,record)
    for name, sha in record["records"].items():
        check(name==Path(name).name and (root/name).resolve().parent==root.resolve(),"Invalid record path")
        check(digest(root/name)==sha,"Changed revision record: "+name)
    check(record["files"]==manifest(root/"paper"),"Revised files changed")
    check(record["source"] in record["files"] and Path(record["source"]).name==record["source"],
          "Invalid manuscript name")
    check(record["sha256"]==digest(root/"paper"/record["source"]),"Revised manuscript changed")
    return record


def revise(source, output, plan, *, candidate=None, live=False, codex_only=False, base=None, personal=None):
    """A fresh private output directory, promoted only after deterministic preservation checks."""
    source, before, files, hashes = _source(source)
    if isinstance(plan,(str,Path)):
        base = Path(plan).resolve().parent
        plan = read(Path(plan))
    base = Path(base or source.parent)
    check(isinstance(plan,dict),"Use a JSON revision plan")
    parts = spans.split(before)
    check(not codex_only or live,"Use --codex-only with --live")
    check(not plan.get("auto_edit") or live,"Automatic text editing needs --live")
    check(not plan.get("notes") or live,"Use --live to assess the supplied research notes")
    check(plan.get("sha256",hashes[source.name])==hashes[source.name] and
          plan.get("assets",hashes)==hashes,"Approved manuscript or dependency changed")
    parent = None
    if plan.get("previous"):
        parent = verify(base/plan["previous"])
        check(parent["files"]==hashes and parent["track"]==plan.get("track"),"Use the exact previous revision")
        plan = _inherit(plan,parent)
    allowed = _scope(plan,parts)
    budget = milestones.plan(plan,allowed)
    mode = "offline" if not live else "codex-only" if codex_only else "mixed"
    check(candidate is None or not (plan.get("changes") or plan.get("notes") or plan.get("auto_edit")),
          "Choose a candidate or planned edits")
    if personal is not None:
        from . import personal_library
        local_rules = personal_library.approved(personal,plan["track"],plan.get("ml_article",{}).get("type"))
    output = Path(output).resolve()
    check(not output.exists(),"Choose a fresh revision output directory")
    check(not any(output.is_relative_to(p) for p in source.parents if p.name=="snapshot"),
          "Keep revisions outside the frozen snapshot")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix=".rev-") as temp:
        work = Path(temp)/"out"
        papers = work/"paper"
        papers.mkdir(parents=True)
        for name,path in files.items():
            if path!=source:
                destination = papers/name
                destination.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,destination)
        changes = list(plan.get("changes",[]))
        classification, tasks, unknown = {},[],[]
        if plan.get("notes"):
            extra, classification, unresolved = revision_agents.integrate(work,plan,parts,allowed)
            changes.extend(extra)
            tasks.extend(unresolved)
        if plan.get("auto_edit") and plan["mode"]!="integrate":
            guide = milestones.brief(base,work,plan,plan["track"],mode,venue=plan.get("venue",""),
                title=next(skim._arguments(before,"title"),""),
                contribution_type=plan.get("ml_article",{}).get("type","")) if budget["calibration"] else ""
            extra, skipped = revision_agents.edit(work,dict(plan,_brief=guide),parts,allowed,
                competitive=budget["competitive"],codex_only=codex_only)
            changes.extend(extra)
            unknown.extend(skipped)
        check(candidate is None or not changes,"Choose candidate or original-span edits")
        text = (Path(candidate).read_bytes().decode("utf8") if candidate is not None
                else spans.apply(parts,changes,allowed))
        changed = spans.guard(before,text,allowed,plan["mode"],plan.get("protected_text",[]))
        if personal is not None:
            personal_library.guard(local_rules,before,text)
        text, artwork = _graphics(work,plan,files,before,text,base,live)
        path = papers/source.name
        path.write_bytes(text.encode("utf8"))
        _,_,_,outputs = _source(path)
        check(set(outputs)==set(hashes),"The revision changed its file inventory")
        check(all(sha==outputs[name] for name,sha in hashes.items()
                  if name!=source.name and name not in artwork),"Unrequested asset change")
        new_parts = spans.split(text)
        facts = plan.get("claims",parent["facts"] if parent else {})
        revised_facts = plan.get("revised_claims",facts)
        old = science.registry(parts,facts,hashes)
        if parent:
            previous = read(base/plan["previous"]/"claims.json")
            for key,item in previous["claims"].items():
                if key in old["claims"]:
                    old["claims"][key]["verification"]=item["verification"]
            check(old==previous,"Prior scientific records differ")
        new = science.registry(new_parts,revised_facts,outputs)
        impact = science.compare(old,new)
        science.validate_delta(impact,old,new,plan.get("dispositions",{}),plan["mode"]=="integrate")
        compare = live and (before!=text or hashes!=outputs or bool(impact["recheck"]) or
                            budget["stage"]!="minor")
        if compare:
            finding = revision_agents.audit(work,plan,before,text,impact,mode)
            tasks.extend(finding["tasks"])
            unknown.extend(finding["unverified"])
            write(work/"semantic-review.json",finding)
        audience_status = "NOT CHECKED"
        if (budget["readers"] or budget["skim"]) and not (tasks or unknown):
            intent = dict(claims=new["claims"],revision_impact=impact)
            tasks.extend(skim.audit(work,work,text,plan["track"],mode,intent))
            if budget["readers"] and not tasks:
                from . import audience
                panel = audience.audit(work,work,text,plan["track"],mode,intent,paper=path)
                audience_status = panel["status"]
                budget["route"] = panel["route"]
                tasks.extend(panel["tasks"])
        write(work/"editorial-schedule.json",dict(budget,manuscript=outputs[source.name],
              comparison=compare,status=audience_status,tasks=tasks))
        for name, row in artwork.items():
            if row["review"]["status"]==UNKNOWN:
                unknown.append(name+" — "+row["review"]["reason"])
        check(hashes==_source(source)[3],"Approved inputs changed during revision")
        write(work/"baseline.json",dict(files=hashes,sections={k:fingerprint(v) for k,v in parts.items()}))
        write(work/"previous-claims.json",old)
        write(work/"claims.json",new)
        write(work/"changes.diff","".join(difflib.unified_diff(before.splitlines(True),text.splitlines(True),
              fromfile="original/"+source.name,tofile="paper/"+source.name)))
        checks = dict(preservation=UNKNOWN if unknown else PASS,scientific_comparison=(
            FAIL if tasks else UNKNOWN if not compare or unknown else PASS),
            audience=audience_status,compilation=UNKNOWN)
        report = dict(version=1,mode=plan["mode"],track=plan["track"],source=source.name,
                      sha256=outputs[source.name],files=outputs,baseline=hashes[source.name],
                      parent=parent["seal"] if parent else None,plan=fingerprint(plan),facts=revised_facts,
                      protected=sorted(set(parts)-allowed),changed=changed,impact=impact,
                      artwork=artwork,preferences=_persistent(plan),notes=classification,schedule=budget,
                      replaced_locks=plan.get("replace_locks",""),
                      dispositions=plan.get("dispositions",{}),checks=checks,tasks=tasks,unverified=unknown,
                      status=FAIL if tasks else UNKNOWN if unknown else PASS)
        write(work/"changes.md",_summary(report))
        authors = release.stage_authors(source,work)
        if authors:
            report["alphaxiv_sha256"] = authors
        report["records"] = {p.name:digest(p) for p in work.iterdir() if p.is_file()}
        write(work/"revision.json",dict(report,seal=fingerprint(report)))
        verify(work)
        work.rename(output)
    return verify(output)


def export_from_draft(draft_dir, output_dir, *, mode="targeted", editorial_stage="minor"):
    """Bridge a finished mathphys draft directory into a ready-to-run pwo revise workspace."""
    check(mode in MODES, f"Unsupported revision mode {mode!r}")
    check(editorial_stage in ("auto", "minor", "major", "final"), f"Invalid editorial_stage {editorial_stage!r}")
    draft_root = Path(draft_dir).resolve()
    check(draft_root.is_dir(), f"Draft directory not found: {draft_root}")
    manuscript_dir = (draft_root / "manuscript" if (draft_root / "manuscript/paper/main.tex").is_file()
                      else draft_root)
    source_tex = manuscript_dir / "paper/main.tex"
    check(source_tex.is_file(), f"Could not locate paper/main.tex under {draft_root}")
    out = Path(output_dir).resolve()
    check(not out.exists(), f"Choose a fresh destination directory: {out}")
    _, _, files, _ = _source(source_tex)
    src_copy = out / "source"
    src_copy.mkdir(parents=True)
    for name, src_path in files.items():
        dest = src_copy / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_path, dest)
    staged_tex = src_copy / source_tex.name
    info = inspect(staged_tex)
    # Detect venue from provenance or parent project config when available.
    venue = "CMP"
    for candidate in (manuscript_dir / "provenance.json", draft_root.parent / "effective-policy.json",
                      draft_root.parent / "config.json"):
        if candidate.is_file():
            meta = read(candidate)
            found = meta.get("venue") or meta.get("profile")
            if found in ("CMP", "ATMP"):
                venue = found
                break
    # Pre-populate the revision claim ledger from graph.json / selected-graph.json.
    reg_claims = info["registry"]["claims"]
    graph_data = {}
    for gpath in (draft_root / "graph.json", draft_root / "selected-graph.json",
                  manuscript_dir.parent / "graph.json", manuscript_dir.parent / "selected-graph.json"):
        if gpath.is_file():
            loaded = read(gpath)
            if isinstance(loaded, dict):
                graph_data = loaded
                break
    claims = {}
    for cid, entry in graph_data.items():
        label = f"cl:{cid}"
        if label not in reg_claims or not isinstance(entry, dict):
            continue
        deps = [f"cl:{d}" for d in entry.get("depends", []) if f"cl:{d}" in reg_claims]
        claims[label] = dict(kind=reg_claims[label]["kind"], depends=deps)
    # Lock all figure assets by default.
    artwork = {}
    for name in sorted(info["assets"]):
        ext = Path(name).suffix.lower()
        if ext in (".pdf", ".png", ".jpg", ".jpeg"):
            artwork[name] = dict(lock="file", vector=(ext == ".pdf"))
    locked = ["abstract"] if "abstract" in info["sections"] else []
    editable = [s for s in info["sections"] if s not in locked]
    plan = dict(
        mode=mode,
        track="mathematical-physics",
        venue=venue,
        editorial_stage=editorial_stage,
        sha256=info["sha256"],
        assets=info["assets"],
        locked=locked,
        sections=[] if mode == "finalize" else editable,
        artwork=artwork,
        claims=claims,
    )
    # Validate the generated plan offline before writing.
    _scope(plan, spans.split(staged_tex.read_text(encoding="utf8")))
    plan_path = out / "plan.json"
    write(plan_path, plan)
    citations = read(manuscript_dir / "paper/citations.json") if (manuscript_dir / "paper/citations.json").is_file() else []
    meta_path = out / "draft-metadata.json"
    write(meta_path, dict(
        source_draft=str(draft_root),
        manuscript=str(manuscript_dir),
        staged_source=str(staged_tex),
        citations=citations,
        sections=info["sections"],
        claims=sorted(claims),
        artwork=sorted(artwork),
    ))
    return dict(source=str(staged_tex), plan=str(plan_path), metadata=str(meta_path),
                sections=info["sections"], claims=len(claims), artwork=sorted(artwork))


def main(argv):
    parser = argparse.ArgumentParser(description="Revise a pinned manuscript in a fresh private directory.")
    parser.add_argument("source",nargs="?",type=Path)
    parser.add_argument("output",nargs="?",type=Path)
    parser.add_argument("--plan",type=Path)
    parser.add_argument("--from-draft",type=Path,help="Export a finished mathphys draft directory into a ready-to-run revise workspace")
    parser.add_argument("--mode",default="targeted",choices=MODES,help="Initial revision mode when using --from-draft")
    parser.add_argument("--stage",default="minor",choices=("auto","minor","major","final"),
                        help="Initial editorial_stage when using --from-draft")
    parser.add_argument("--candidate",type=Path,help="Check a supplied replacement TeX against the same scope")
    parser.add_argument("--inspect",action="store_true",help="List sections, source pins and scientific identities")
    parser.add_argument("--verify",action="store_true",help="Check a previous revision folder offline")
    parser.add_argument("--live",action="store_true",help="Share selected material with configured reviewers")
    parser.add_argument("--codex-only",action="store_true")
    parser.add_argument("--personal",metavar="PROJECT",help="Check approved local preferences privately")
    args = parser.parse_args(argv)
    if args.from_draft:
        dest = args.output or args.source
        check(dest, "Use revise --from-draft DRAFT_DIR OUTPUT_DIR")
        exported = export_from_draft(args.from_draft, dest, mode=args.mode, editorial_stage=args.stage)
        print("Exported revise workspace:", exported["plan"])
        return 0
    check(args.source, "Supply SOURCE manuscript or --from-draft DRAFT_DIR")
    if args.inspect:
        print(json.dumps(inspect(args.source),indent=2,ensure_ascii=False))
        return 0
    if args.verify:
        row = verify(args.source)
    else:
        check(args.output and args.plan,"Use revise SOURCE OUTPUT --plan FILE")
        row = revise(args.source,args.output,args.plan,candidate=args.candidate,live=args.live,
                     codex_only=args.codex_only,personal=args.personal)
    print("Preservation",row["status"],"| scientific comparison",row["checks"]["scientific_comparison"])
    return int(row["status"]==FAIL)
