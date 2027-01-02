"""Freeze one paper, collect independent reports and check the release without a model."""
import argparse
import hashlib
from pathlib import Path
import json
import re
import shutil
import tempfile

from . import agents, provenance, referees, supervision
from .common import Stop, check, digest, nonempty, read, write
from .formal import fingerprint

VERSION = 1
REPORTS = ("report.md", "report.tex", "referees.json", "overview.md")
AUDITS = ("coverage.json", "scientific-inventory.json", "literature-audit.json",
          "literature-framing.json", "prose-review.json", "skim-review.json", "revision-index.json",
          "audience-review.json", "editorial-schedule.json", "literature-brief.json")
GRAPHIC = re.compile(r"\\includegraphics\*?\s*(?:\[[^]]*\]\s*)?\{([^{}]+)\}")
TEXT = {".md", ".txt", ".tex", ".csv", ".json", ".jsonl", ".lean", ".tsv"}


def _regular(path):
    return not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()


def stage_authors(source, stage):
    """Carry the registered author override, never an earlier abstract or disclosure."""
    if source.name != "main.tex" or source.parent.name != "paper":
        return None
    folder = source.parent.parent
    path = folder/provenance.ALPHAXIV_METADATA
    if not path.is_file() or not _regular(path.parent) or not _regular(path):
        return None
    # Only follow a sidecar next to a generated Grand Tensor manuscript.
    tex = (stage/"paper"/source.name).read_text(encoding="utf8")
    if provenance.PROVENANCE_ANCHOR not in tex:
        return None
    authors = list(provenance.GRAND_TENSOR_AUTHORS)
    check(read(path).get("authors") == authors and "pdfauthor={"+", ".join(authors)+"}" in tex,
          "Grand Tensor author metadata differs from the manuscript")
    target = stage/provenance.ALPHAXIV_METADATA
    write(target, dict(authors=authors))
    return digest(target)


def verify_authors(folder, record):
    if "alphaxiv_sha256" in record:
        path = folder/provenance.ALPHAXIV_METADATA
        check(_regular(path.parent) and _regular(path) and path.is_file()
              and digest(path)==record["alphaxiv_sha256"], "Changed alphaXiv author metadata")


def locate(source):
    """A .tex file, article, round, frozen snapshot or numbered cycle. Never guess a round."""
    path = Path(source)
    check(_regular(path), "Use an explicit manuscript path")
    if path.is_dir():
        if (path/"snapshot").is_dir():
            # finish_ml exports a separate, disclosed copy after freezing the candidate.
            path = path/("publication" if (path/"publication/paper/main.tex").is_file() else "snapshot")
        if (path/"decision.json").is_file() and not (path/"paper/main.tex").is_file():
            number = read(path/"decision.json").get("round")
            if type(number) is int and number >= 1:
                path = path/f"round-{number}"
        matches = [path/f for f in ("main.tex", "paper/main.tex", "manuscript/paper/main.tex")
                   if (path/f).is_file()]
        check(len(matches)==1, "Specify the exact reviewed .tex file")
        path = matches[0]
    check(path.suffix == ".tex" and _regular(path) and path.is_file(), "Missing manuscript .tex file")
    return path.resolve()


def _assets(source, tex, *, include_pdf=True):
    """Bind referenced local files. Never follow a manuscript path outside the article."""
    files = {source.name:source}
    pdf = source.with_suffix(".pdf")
    if include_pdf and pdf.exists():
        files[pdf.name] = pdf
    active = re.sub(r"(?m)(?<!\\)%.*$", "", tex)

    def local(name):
        check(re.fullmatch(r"[\w./ -]+", name) and not name.startswith("/") and
              all(p and not p.startswith(".") and not p.endswith((" ", ".")) for p in name.split("/")),
              "Use local static filenames")
        path = source.parent/name
        check(path.resolve()==path and _regular(path), "Use unlinked local files")
        return path

    inputs = re.findall(r"\\(?:input|include|subfile)\s*\{([^}]*)\}", active)
    check(all(name == "structure.tex" for name in inputs), "Use one manuscript file, flatten external chapters")
    if inputs:
        structure = files["structure.tex"] = local("structure.tex")
        check(structure.is_file() and structure!=source, "Missing or recursive structure.tex")
        active += "\n" + re.sub(r"(?m)(?<!\\)%.*$", "", structure.read_text(encoding="utf8"))
    for command, suffix in (("documentclass",".cls"), ("usepackage",".sty"), ("RequirePackage",".sty"),
                            ("bibliographystyle",".bst"), ("bibliography",".bib"), ("addbibresource",".bib")):
        for names in re.findall(r"\\" + command + r"\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}",active):
            for name in names.split(","):
                name = name.strip()
                filename = name if name.endswith(suffix) else name+suffix
                asset = local(filename)
                # System styles and classes need no local file. Data sources always do.
                if suffix==".bib" or asset.is_file():
                    files[filename] = asset
    graphics = GRAPHIC.findall(active)
    check(len(graphics)==len(re.findall(r"\\includegraphics\b",active)),
          "Use explicit local filenames for all external figures")
    for name in graphics:
        local(name)
        options = [""] if Path(name).suffix else [".pdf",".png",".jpg",".jpeg"]
        match = [name+ext for ext in options if (source.parent/(name+ext)).is_file()]
        check(len(match)==1 and Path(match[0]).suffix.lower() in {".pdf",".png",".jpg",".jpeg"},
              "Missing, unsupported or ambiguous figure "+name)
        check(match[0].casefold()!=pdf.name.casefold(), "A manuscript cannot use its output PDF as a figure")
        files[match[0]] = source.parent/match[0]
    for name,path in files.items():
        check(path.is_file() and path.resolve().is_relative_to(source.parent)
              and path.resolve()==path and _regular(path), "Missing or linked paper asset "+name)
    return files


def _evidence(path):
    check(_regular(path) and path.exists(), "Missing or linked evidence input")
    if path.is_file():
        return digest(path)
    check(path.is_dir(), "Use regular evidence files or directories")
    items = {}
    for item in sorted(path.rglob("*")):
        check(_regular(item), "Linked evidence input")
        if item.is_file():
            items[item.relative_to(path).as_posix()] = digest(item)
    check(items, "No files in evidence directory")
    return fingerprint(items)


def _decision(source, path):
    """Only display a supervision assessment when its snapshot binds the reviewed files."""
    decision = read(path)
    record = decision.get("result", decision)
    storage = path.parent/"snapshot"
    hashes = record.get("hashes", {})
    journal = path if path.parent.name=="snapshot" else None
    if "result" in decision:  # Compact mathematical-physics consolidation.
        storage = source.parent.parent
        if not hashes:  # A fit-only assessment reuses the selected journal round.
            check(storage.parent.parent.name=="snapshot" and nonempty(record.get("path"))
                  and Path(record["path"]).resolve()==storage, "Different journal assessment manuscript")
            journal = storage.parent.parent/"decision.json"
    if journal is not None:
        storage = journal.parent
        hashes = read(storage.parent/"gates.json")["sha256"]
        check(hashes.get("decision.json")==digest(journal), "Changed supervisor decision")
        selected = read(journal)
        check(source.is_relative_to(storage/f"round-{selected.get('round')}"), "Wrong supervisor round")
        if journal!=path:
            check(selected.get("verdict")==record.get("verdict"), "Different journal verdict")
    check(source.is_relative_to(storage) and hashes.get(source.relative_to(storage).as_posix())==digest(source),
          "Supervisor decision is for a different manuscript")
    check(all(not Path(k).is_absolute() and ".." not in Path(k).parts
              and (storage/k).resolve().is_relative_to(storage) and (storage/k).is_file()
              and digest(storage/k)==v for k,v in hashes.items()), "Changed supervised snapshot")
    summary = record.get("supervision")
    check(isinstance(summary, dict) and all(nonempty(summary.get(k)) for k in ("validity","readiness","ambition")),
          "No supervision assessment in this decision")
    return {k:summary[k] for k in ("validity","readiness","ambition","target","action","tier","recommended")
            if k in summary}


def freeze(source, *, evidence=(), include=(), decision=None):
    source = locate(source)
    tex = source.read_bytes().decode("utf-8")
    files = {k:digest(path) for k,path in _assets(source,tex).items()}
    checks, archives = {}, {}
    assessment = None
    reviewed = source
    if source.parent.name=="paper":
        folder = source.parent.parent
        if folder.name=="publication" and (folder.parent/"snapshot").is_dir():
            provenance = folder/"provenance.json"
            check(provenance.is_file(),"Missing ML publication provenance")
            record = read(provenance)
            pins = record.get("release",{}).get("sha256",{})
            check(all(name in files and files[name]==pins.get("paper/"+name)
                      for name in ("main.tex","main.pdf")), "Changed ML publication")
            folder = folder.parent/"snapshot"
            reviewed = folder/"paper/main.tex"
            check(reviewed.is_file() and digest(reviewed)==record.get("review",{}).get("reviewed_source_sha256"),
                  "Changed ML review candidate")
            check(referees.scientific_text(reviewed.read_text(encoding="utf8"))==
                  referees.scientific_text(source.read_text(encoding="utf8")),
                  "ML publication differs from reviewed science")
            archives["publication-provenance"] = digest(provenance)
        audited = reviewed.read_bytes().decode("utf-8")
        identifiers = (fingerprint(audited),digest(reviewed))
        for name in AUDITS:
            item = folder/name
            if item.is_file():
                report = read(item)
                sha = report.get("manuscript", report.get("sha256"))
                status = report.get("status","RECORDED")
                if sha and sha not in identifiers:
                    status = "STALE"
                elif report.get("tasks"):
                    status = "REVISE"
                checks[name] = dict(sha256=digest(item), status=status)
        for name in ("evidence","proofs","formal"):
            path = folder/name
            if path.is_dir() and any(path.iterdir()):
                archives[name] = _evidence(path)
        snapshot = folder if folder.name=="snapshot" else folder.parent.parent
        if snapshot.name=="snapshot":
            policy = snapshot/"effective-policy.json"
            if policy.is_file():
                archives["effective-policy"] = digest(policy)
            prior = (snapshot.parent if snapshot==folder else snapshot)/"decision.json"
            if not decision and prior.is_file() and read(prior).get("supervision"):
                try:
                    assessment = _decision(reviewed,prior)
                    archives["decision"] = digest(prior)
                except (Stop,KeyError,OSError):
                    # A past decision can never confer readiness on a revised manuscript.
                    checks["decision.json"] = dict(sha256=digest(prior),status="STALE")
    for i,path in enumerate(evidence,1):
        archives[f"evidence-{i}"] = _evidence(Path(path))
    for i,path in enumerate(include,1):
        path = Path(path)
        check(path.is_file() and path.suffix.lower() in TEXT, "Only explicitly selected scientific text is shared")
        archives[f"shared-{i}"] = _evidence(path)
    if decision:
        path = Path(decision).resolve()
        assessment = _decision(reviewed, path)
        archives["decision"] = digest(path)
    return dict(source=source.name, files=files, evidence=archives, checks=checks,
                supervision=assessment, scientific_text=hashlib.sha256(
                    referees.scientific_text(tex).encode()).hexdigest())


def _outcome(panel, frozen):
    check(panel.get("binding")==fingerprint(frozen) and
          panel.get("manuscript_sha256")==frozen["scientific_text"], "Review of a different manuscript")
    active = panel["reviewers"]
    pending = [m for m in referees.PANEL if m not in active]
    check(pending==panel["pending"] and len(pending)<=1 and set(active)<=set(referees.PANEL),
          "Incomplete or inconsistent panel")
    decisions = {}
    for model,row in active.items():
        referees.validate(row["report"])
        check(row["output"]==fingerprint(row["report"]) and row["model"]==list(agents.MODELS[model]),
              "Reviewer or report changed")
        decisions[model] = row["report"]["recommendation"]
    unresolved = [k for k,v in frozen["checks"].items() if v["status"] in ("STALE","REVISE","FAIL")]
    prior = frozen["supervision"] or {}
    action = "AUTHOR_REVIEW"
    if (unresolved or any(v!="Accept" for v in decisions.values()) or
            prior.get("validity")=="OPEN_ISSUES" or
            prior.get("readiness") in ("RESEARCH","REVISIONS_REQUIRED","ON_HOLD")):
        action = "ADDRESS_FINDINGS"
    if pending:
        action = "COMPLETE_PANEL"
    return dict(panel="INTERIM" if pending else "COMPLETE", pending=pending, decisions=decisions,
                unresolved_checks=unresolved, action=action, prior_assessment=prior)


def _overview(title, version, journal, outcome, frozen):
    lines = ["# Scientific review", "", title, "", f"{version} · {journal}", "",
             f"Panel status is **{outcome['panel']}**. Next step is **{outcome['action'].replace('_',' ').lower()}**.",
             "", "See the [independent reports](report.md) for the recommendations and their reasoning.",
             "A completed automated review does not establish scientific validity or authorize submission.", ""]
    if outcome["prior_assessment"]:
        lines += supervision.lines(outcome["prior_assessment"])
    lines += ["## Evidence and verification", "",
              "The release record binds the listed files as supplied. It does not certify that a PDF "
              "was compiled from this source or that an experiment was reproduced.", ""]
    lines += [f"- {k} · {v['status']}" for k,v in frozen["checks"].items()]
    if not frozen["checks"]:
        lines.append("No prior manuscript checks accompanied the supplied source.")
    shared = sum(k.startswith("shared-") for k in frozen["evidence"])
    lines += ["",f"Additional scientific text files shared with each referee · {shared}",
              "Other evidence files were fingerprinted locally only.",""]
    return provenance.normalize_report_text("\n".join(lines))


def build(source, output, *, title, version, journal, allow_partial=False,
          evidence=(), include=(), decision=None, bundle=False):
    """Live, opt-in panel. Cache only matching reads, with one fresh verdict per revision."""
    check(all(nonempty(x) for x in (title,version,journal)), "Supply title, version and target journal")
    source, output = locate(source), Path(output).resolve()
    check(not output.exists() or output.is_dir() and not any(output.iterdir()), "Use a new report directory")
    inputs = dict(evidence=tuple(evidence),include=tuple(include),decision=decision)
    check(not any(output.is_relative_to(Path(p).resolve()) for p in inputs["evidence"]),
          "Keep reports outside evidence")
    check(not any(output.is_relative_to(p) for p in source.parents if p.name=="snapshot"),
          "Keep the release outside the frozen snapshot")
    frozen = freeze(source,**inputs)
    def bound_text(path, expected):
        data = path.read_bytes()
        check(hashlib.sha256(data).hexdigest()==expected, "Inputs changed while preparing the panel")
        return data.decode("utf-8")

    tex = bound_text(source,frozen["files"][source.name])
    material = [bound_text(Path(p),frozen["evidence"][f"shared-{i}"])
                for i,p in enumerate(inputs["include"],1)]
    panel = referees.review(tex,journal,output.parent/".referee-receipts",allow_partial=allow_partial,
                            binding=fingerprint(frozen),material=material)
    outcome = _outcome(panel,frozen)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        referees.render(panel,title,version,stage)
        write(stage/"overview.md",_overview(title,version,journal,outcome,frozen))
        if bundle:
            for name,path in _assets(source,tex).items():
                copy = stage/"paper"/name
                copy.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,copy)
                check(digest(copy)==frozen["files"][name], "Paper changed while packaging")
        check(frozen==freeze(source,**inputs), "Manuscript or evidence changed during review")
        record = dict(schema=VERSION,title=title,version=version,target_journal=journal,
                      frozen=frozen,outcome=outcome,bundled=bundle,
                      reports={name:digest(stage/name) for name in REPORTS})
        authors = stage_authors(source,stage) if bundle else None
        if authors:
            record["alphaxiv_sha256"] = authors
        write(stage/"release.json",dict(record,checksum=fingerprint(record)))
        output.mkdir(parents=True,exist_ok=True)
        check(not any(output.iterdir()), "Report directory changed")
        for item in [*REPORTS,*(["paper"] if bundle else []),*(["alphaxiv"] if authors else []),"release.json"]:
            (stage/item).rename(output/item)
    return record


def verify(source, output, *, evidence=(), include=(), decision=None, allow_partial=False):
    """Offline change detection. This is an integrity record, not an authorship signature."""
    output = Path(output)
    check((output/"release.json").is_file(), "No release record for this review")
    record = read(output/"release.json")
    check(isinstance(record,dict) and record.get("schema")==VERSION, "Invalid release record")
    checksum = record.pop("checksum",None)
    check(checksum==fingerprint(record), "Changed release record")
    verify_authors(output,record)
    current = freeze(source,evidence=evidence,include=include,decision=decision)
    changed = []
    for name, value in current.items():
        previous = record["frozen"].get(name)
        if value != previous:
            if name in ("files","evidence","checks") and isinstance(previous,dict):
                changed.extend(f"{name}/{k}" for k in sorted(value.keys() | previous.keys())
                               if value.get(k)!=previous.get(k))
            else:
                changed.append(name)
    check(not changed, "Stale review. Changed "+", ".join(changed)+". Rerun with a new output directory.")
    check(all((output/k).is_file() and digest(output/k)==record["reports"][k] for k in REPORTS),
          "Missing or modified report")
    if record["bundled"]:
        check(all((output/"paper"/name).is_file() and digest(output/"paper"/name)==value
                  for name,value in current["files"].items()), "Stale bundled paper")
    panel = read(output/"referees.json")
    check(panel["target_journal"]==record["target_journal"] and _outcome(panel,current)==record["outcome"],
          "Inconsistent final review")
    check(allow_partial or not panel["pending"], "Interim panel. A referee is still missing.")
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript",type=Path)
    parser.add_argument("output",type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live",action="store_true",help="Send scientific text to three signed-in providers")
    mode.add_argument("--verify",action="store_true",help="Check existing release without any model calls")
    mode.add_argument("--finalize",action="store_true",help="Prepare a local package and check the final manuscript")
    parser.add_argument("--trust-source",action="store_true",
                        help="Compile only if you trust the manuscript and all its dependencies")
    parser.add_argument("--engine",choices=("pdflatex","lualatex","xelatex"))
    parser.add_argument("--venue-rules",type=Path,help="Dated, article-specific constraints in JSON")
    parser.add_argument("--revision-record",type=Path,help="Source-bound preservation assessment")
    parser.add_argument("--scientific-record",type=Path,help="Source-bound scientific evidence assessment")
    parser.add_argument("--visual-review",type=Path,help="Local layout-review.json or page assessment")
    parser.add_argument("--page-locks",type=Path,help="Approved page hashes to preserve, including during live review")
    parser.add_argument("--visual-live",action="store_true",help="Send rendered pages to signed-in Codex for inspection")
    parser.add_argument("--title")
    parser.add_argument("--version")
    parser.add_argument("--target-journal")
    parser.add_argument("--allow-partial",action="store_true",help="Allow an explicitly interim two-report panel")
    parser.add_argument("--evidence",type=Path,action="append",default=[],help="Hash a local file or directory only")
    parser.add_argument("--include",type=Path,action="append",default=[],help="Share this scientific text with each referee")
    parser.add_argument("--decision",type=Path,help="Bind the matching supervisor decision locally")
    parser.add_argument("--bundle",action="store_true",help="Copy manuscript and local article assets into the report folder")
    args = parser.parse_args(argv)
    handoff = args.finalize or args.verify and (args.output/"finalization.json").is_file()
    if not args.finalize:
        check(not any((args.trust_source,args.engine,args.venue_rules,args.revision_record,args.scientific_record,
                       args.visual_review,args.visual_live,args.page_locks)),"These build options require --finalize")
    if handoff:
        from . import finalization
        check(not any((args.title,args.version,args.target_journal,args.allow_partial,args.bundle,args.decision,
                       args.include,args.evidence)), "Referee options do not apply to local finalization")
        if args.finalize:
            record = finalization.finalize(args.manuscript,args.output,trusted=args.trust_source,
                      engine=args.engine or "pdflatex", venue=args.venue_rules, revision=args.revision_record,
                      visual=args.visual_review, visual_live=args.visual_live, scientific=args.scientific_record,
                      page_locks=args.page_locks)
        else:
            record = finalization.verify(args.manuscript,args.output)
        print(json.dumps(dict(status=record["status"],checks=record["checks"]),indent=2))
        return 1 if args.finalize and record["status"]=="FAIL" else 0
    opts = dict(allow_partial=args.allow_partial,evidence=args.evidence,include=args.include,decision=args.decision)
    if args.live:
        record = build(args.manuscript,args.output,title=args.title,version=args.version,
                       journal=args.target_journal,bundle=args.bundle,**opts)
    else:
        record = verify(args.manuscript,args.output,**opts)
        for k in ("title","version","target_journal"):
            check(getattr(args,k) in (None,record[k]), "Different "+k)
        check(not args.bundle or record["bundled"], "No bundled paper in this release")
    print(json.dumps(record["outcome"], indent=2))


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Stop as exc:
        raise SystemExit(str(exc)) from None
