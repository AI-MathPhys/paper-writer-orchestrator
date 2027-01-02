"""Local, exact-source manuscript finalization with independently recorded checks."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from . import displays, hygiene, layout, lengths, policy, release, venue as constraints
from .common import Stop, check, clean_env, digest, manifest, read, write
from .formal import fingerprint
from .venue import FAIL, PASS, UNKNOWN, overall, result

ENGINES = ("pdflatex", "xelatex", "lualatex")
LOG_ERROR = re.compile(r"undefined (?:references|citations)|(?:Reference|Citation).*undefined|"
                       r"multiply defined|Missing character:|Rerun to get|Please \(re\)run|"
                       r"Label\(s\) may have changed|^! ", re.I)


def _object(value):
    if value is None:
        return None
    data = read(Path(value)) if isinstance(value, (str, Path)) else value
    check(isinstance(data,dict), "Expected a JSON object")
    return data


def _inputs(source):
    tex = source.read_bytes().decode("utf-8")
    assets = release._assets(source,tex,include_pdf=False)
    return tex, assets, {name:digest(path) for name,path in assets.items()}


def _run(folder, command):
    env = clean_env()
    for name in ("TEXINPUTS","BIBINPUTS","BSTINPUTS","TEXMFCNF","TEXMFOUTPUT","BIBER_CONF"):
        env.pop(name,None)
    env.update(openin_any="p",openout_any="p",MIKTEX_ENABLEINSTALLER="0")
    executable = shutil.which(command[0])
    check(executable, "Missing local tool "+command[0])
    # Run only fixed tools on a private copy of explicitly trusted source.
    proc = subprocess.run([str(Path(executable).absolute()),*command[1:]],cwd=folder,
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=180,env=env)
    output = (proc.stdout+proc.stderr).decode("utf8","replace")
    if proc.returncode:
        message = next((s for s in output.splitlines() if s.startswith("!")), "")
        raise Stop(f"{command[0]} failed with exit code {proc.returncode}. "+message[:200])
    return output


def _compile(folder, source, tex, hashes, engine):
    check(engine in ENGINES and re.fullmatch(r"[\w][\w. -]*\.tex",source.name),
          "Use a supported TeX engine and a simple source filename")
    active = re.sub(r"(?m)(?<!\\)%.*$", "",tex)
    check(not re.search(r"\\(?:input|include|subfile)\b(?!\s*\{structure\.tex\})",active),
          "Flatten external chapters before finalization")
    latex = [engine, "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", source.name]
    stem = source.stem
    runs = []
    for iteration in range(5):
        _run(folder,latex)
        runs.append(engine)
        log = (folder/(stem+".log")).read_text(encoding="utf8",errors="replace")
        errors = [s[:240] for s in log.splitlines() if LOG_ERROR.search(s)]
        if not iteration and any(f.endswith(".bib") for f in hashes):
            bib = "biber" if (folder/(stem+".bcf")).is_file() else "bibtex"
            _run(folder,[bib,stem])
            runs.append(bib)
        if iteration>=2 and not errors:
            break
    check(all((folder/f).is_file() and digest(folder/f)==v for f,v in hashes.items()),
          "Compilation changed a source file")
    pdf = folder/(stem+".pdf")
    check(pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-"), "Build produced no PDF")
    markers = lengths.pages(log)
    count = re.findall(r"^PWO-MAIN-PAGES:(\d+)\s*$",log,re.M)
    main_pages = int(count[0]) if len(count)==1 else markers.get("body-end")
    warnings = [s[:240] for s in log.splitlines() if s.startswith("Overfull")]
    return dict(engine=engine, runs=runs, pdf=pdf.name, pdf_sha256=digest(pdf),
                input_sha256=fingerprint(hashes), log_sha256=digest(folder/(stem+".log")),
                main_pages=main_pages, sections=markers, displays=displays.pages(log),
                errors=errors, overflow=warnings, oversized=displays.oversized(log))


def _render(folder, build):
    pdf = build["pdf"]
    info = _run(folder,["pdfinfo",pdf])
    count = re.search(r"^Pages:\s+(\d+)\s*$",info,re.M)
    check(count and int(count[1])>0, "Cannot determine the PDF page count")
    _run(folder,["pdftoppm","-png","-scale-to","1150",pdf,"page"])
    images = {int(p.stem.split("-")[-1]):p for p in folder.glob("page-*.png")
              if re.fullmatch(r"page-\d+",p.stem)}
    n = int(count[1])
    check(set(images)==set(range(1,n+1)), "Incomplete PDF rendering")
    check(all(1<=p<=n for p in build["displays"].values()), "Display printed outside the document")
    build.update(page_count=n,page_sha256={str(i):digest(images[i]) for i in range(1,n+1)})
    return images


def _inspect(images, build, rules):
    """Only the opt-in visual reviewer receives images. No replication credit."""
    from . import agents
    agents.auth("astra")
    review = dict(page_count=build["page_count"],page_sha256=build["page_sha256"],reviewed_pages=[],
                  issues=[],errors=[],model=list(agents.MODELS["astra"]))
    for start in range(1,len(images)+1,layout.BATCH):
        pages = list(range(start, min(start+layout.BATCH,len(images)+1)))
        task = dict(pages={p:["article"] for p in pages}, budget={"venue":(rules or {}).get("venue")},
                    displays={k:dict(page=n,kind="table" if k.startswith("table") else "figure")
                              for k,n in build["displays"].items() if n in pages},
                    warnings=build["overflow"][:8],errors=build["errors"][:8])
        row = agents.ask("layout",images[start].parent,task,"astra",images=tuple(images[i] for i in pages))
        review["issues"].extend(layout.validate(row,task))
        review["reviewed_pages"].extend(pages)
    return review


def _visual_checks(checks, visual, build, approved=None):
    check("visual" not in checks, "Repeated visual assessment")
    checks["visual"] = result(UNKNOWN, "The final pages have no matching visual assessment.")
    visual = visual or {}
    locked = visual.get("locked_pages",[])
    if "passes" in visual:
        index = visual.get("selected")
        check(type(index) is int and 0<=index<len(visual["passes"]), "Invalid layout review")
        visual = visual["passes"][index]
    hashes = {str(k):v for k,v in visual.get("page_sha256",{}).items()}
    current = build.get("page_sha256",{})
    if approved is None:
        locked = locked or visual.get("locked_pages",[])
        accepted = hashes
    else:
        check(not locked and not visual.get("locked_pages") and approved.get("locked_pages"),
              "Supply a single list of approved locked pages")
        locked = approved["locked_pages"]
        accepted = {str(k):v for k,v in approved.get("page_sha256",{}).items()}
    pages = visual.get("reviewed_pages",[])
    check(all(isinstance(group,list) and all(type(i) is int and i>0 for i in group)
              for group in (locked,pages)), "Expected page numbers")
    if locked:
        check(all(str(n) in accepted for n in locked), "Missing approved page fingerprints")
        diffs = [i for i in locked if accepted[str(i)]!=current.get(str(i))]
        checks["locked_pages"] = (result(UNKNOWN, "The revised PDF was not rendered.") if not current else
             result(FAIL, "Changed approved pages "+str(diffs)) if diffs else
             result(PASS, "Unchanged approved page images "+str(locked)))
    if not pages or not current:
        return
    check(isinstance(visual.get("issues"),list) and isinstance(visual.get("errors"),list),
          "Provide visual findings and errors, including empty lists")
    matched = sorted({p for p in pages if hashes.get(str(p)) and hashes[str(p)]==current.get(str(p))})
    if visual["issues"] or visual["errors"]:
        checks["visual"] = result(FAIL, "The supplied visual assessment has unresolved issues.")
    elif visual.get("page_count")==len(current)==len(matched):
        checks["visual"] = result(PASS, f"Visual assessment covers all {len(matched)} exact page images.")
    else:
        checks["visual"] = result(UNKNOWN,f"Visual assessment covers {len(matched)} of {len(current)} current images.")


def _bound(data, inputs, source, subject):
    if data is None:
        return result(UNKNOWN, f"No {subject} record supplied.")
    if "seal" in data or subject=="preservation" and any(k in data for k in ("version","baseline","records")):
        if data.get("seal")!=fingerprint({k:v for k,v in data.items() if k!="seal"}) or "files" not in data:
            return result(FAIL, f"Invalid {subject} seal or missing file manifest.")
    if data.get("sha256")!=inputs[source] or data.get("source",source)!=source:
        return result(FAIL, f"The {subject} record is for a different source.")
    if "files" in data and data["files"]!=inputs:
        return result(FAIL, f"The {subject} record does not match the approved files.")
    if data.get("tasks") or data.get("status") in ("FAIL","REVISE","STALE"):
        return result(FAIL, f"The {subject} record has outstanding findings.")
    if data.get("status")!=PASS:
        return result(UNKNOWN, f"The {subject} record reports no completed check.")
    if len(inputs)>1 and "files" not in data:
        return result(UNKNOWN,f"The {subject} record omits the article dependencies.")
    if subject=="scientific evidence" and data.get("checks",{}).get("scientific_comparison",PASS)!=PASS:
        return result(UNKNOWN,"The scientific comparison is incomplete.")
    return result(PASS, f"The supplied {subject} record passed for this source.")


def _displays(tex, build):
    body = tex.partition(r"\begin{document}")[2]
    body = re.sub(r"(?m)(?<!\\)%.*$", "",body)
    items = re.findall(r"\\begin\{(figure\*?|table\*?)\}(.*?)\\end\{\1\}",body,re.S)
    refs = {k.strip() for group in re.findall(r"\\(?:[Cc]ref|autoref|ref)\*?\{([^{}]*)\}",body)
            for k in group.split(",")}
    issues = []
    for i,(kind,fragment) in enumerate(items,1):
        labels = re.findall(r"\\label\{([^{}]*)\}",fragment)
        if not re.search(r"\\caption\b",fragment):
            issues.append(f"{kind} {i} has no caption")
        if not refs.intersection(labels):
            issues.append(f"{kind} {i} has no linked callout")
    if issues:
        return result(FAIL, ". ".join(issues))
    if not build:
        return result(UNKNOWN, "Display references need a compiled PDF.")
    if build.get("oversized") or build.get("overflow"):
        return result(FAIL, "Inspect oversized displays and TeX overflow in the build record.")
    return result(PASS, f"Checked {len(items)} numbered display captions and callouts, plus overflow diagnostics.")


def _summarize(record):
    lines = ["# Manuscript handoff", "", f"Overall status **{record['status']}**.", "",
             "The checks apply to the supplied inputs and declared requirements. "
             "This record does not certify scientific correctness or authorize submission.", ""]
    for name,row in record["checks"].items():
        lines.append(f"- **{name.replace('_',' ')} · {row['status']}** — {row['reason']}")
    lines += ["", "The local [submission bundle](submission.zip) contains only article files. "
              "Inspect the verification record before distribution.", ""]
    return "\n".join(lines)


def finalize(source, output, *, trusted=False, venue=None, revision=None, visual=None,
             scientific=None, engine="pdflatex", visual_live=False, page_locks=None):
    """Package a fresh local copy. Only explicit trust permits execution of reviewed TeX."""
    check(not visual_live or (trusted and not visual), "Live page inspection needs a trusted build and no prior visual review")
    source, output = release.locate(source),Path(output).resolve()
    check(not output.exists(), "Use a new finalization directory")
    check(not any(output.is_relative_to(p) for p in source.parents if p.name=="snapshot"),
          "Keep finalization outside the frozen snapshot")
    tex, assets, inputs = _inputs(source)
    rules = _object(venue)
    revision, visual, scientific = map(_object,(revision,visual,scientific))
    approved = _object(page_locks)
    checks = dict(scientific=_bound(scientific,inputs,source.name,"scientific evidence"),
                  preservation=_bound(revision,inputs,source.name,"preservation"),
                  compilation=result(UNKNOWN, "Source package only. Compilation requires explicit trust."),
                  references=result(UNKNOWN,"No final build log."),
                  rendering=result(UNKNOWN,"No pages were rendered."))
    pending = any(t in tex for t in (policy.AI_USE,policy.PLACEHOLDER,"Link pending"))
    checks["declarations"] = (result(FAIL,"Replace the pending publication declarations or links.") if pending else
                              result(PASS,"No built-in pending declarations found. Verify factual accuracy separately."))
    hygiene_report = hygiene.audit(tex, abstract=constraints.extract_abstract(tex))
    checks["hygiene"] = (result(FAIL, " ".join(hygiene_report["blockers"])[:320]) if hygiene_report["blockers"] else
                         result(PASS, "No leaked internal artifacts, workflow labels, or inline URLs detected."))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        working = Path(tmp)
        stage = working/"handoff"
        paper = stage/"paper"
        for name,path in assets.items():
            destination = paper/name
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,destination)
        check(manifest(paper)==inputs, "Source changed during staging")
        build = {}
        if trusted:
            folder = working/"build"
            shutil.copytree(paper,folder)
            try:
                build = _compile(folder,source,tex,inputs,engine)
            except (Stop, OSError, subprocess.TimeoutExpired) as error:
                checks["compilation"] = result(FAIL,str(error))
            if build:
                checks["compilation"] = result(PASS,"Compiled the exact staged article and assets in a clean directory.")
                checks["references"] = (result(FAIL,"See unresolved citations, labels or glyphs in the build record.")
                                        if build["errors"] else result(PASS,"No unresolved references or missing glyphs reported."))
                shutil.copyfile(folder/build["pdf"],paper/build["pdf"])
                check(digest(paper/build["pdf"])==build["pdf_sha256"],"Compiled PDF changed")
                try:
                    images = _render(folder,build)
                except (Stop,OSError,subprocess.TimeoutExpired) as error:
                    checks["rendering"] = result(FAIL,str(error))
                else:
                    checks["rendering"] = result(PASS,f"Rendered {len(images)} pages from the packaged PDF.")
                    if visual_live:
                        visual = _inspect(images,build,rules)
        _visual_checks(checks,visual,build,approved)
        checks["figures_and_tables"] = _displays(tex,build)
        checks["venue"] = constraints.evaluate(rules,tex,build)
        files = manifest(paper)
        with ZipFile(stage/"submission.zip","w",compression=ZIP_DEFLATED) as bundle:
            for name in files:
                bundle.write(paper/name,name)
        checks["delivery"] = result(PASS, f"Packaged {len(files)} files and verified their contents.")
        _check_zip(stage,files)
        record = dict(schema=1,source=source.name,inputs=inputs,files=files,build=build,checks=checks,
                      status=overall(checks),visual=visual,page_locks=approved,
                      records={k:fingerprint(v) for k,v in (("revision",revision),("scientific",scientific))
                               if v is not None})
        write(stage/"checks.md",_summarize(record))
        release.stage_authors(source,stage)
        record["artifacts"] = manifest(stage)
        check(inputs==_inputs(source)[2], "Release inputs changed during finalization")
        write(stage/"finalization.json",dict(record,checksum=fingerprint(record)))
        stage.rename(output)
    return record


def _check_zip(folder,files):
    import hashlib
    with ZipFile(folder/"submission.zip") as archive:
        check(sorted(archive.namelist())==sorted(files) and
              all(hashlib.sha256(archive.read(k)).hexdigest()==v for k,v in files.items()),
              "Missing or changed submission files")


def verify(source,output):
    """Offline integrity check of this handoff, including all staged and archived bytes."""
    source,output = release.locate(source),Path(output)
    record = read(output/"finalization.json")
    checksum = record.pop("checksum",None)
    check(record.get("schema")==1 and checksum==fingerprint(record),"Changed finalization record")
    check(record["inputs"]==_inputs(source)[2] and record["source"]==source.name,
          "Stale finalization. The manuscript or assets changed.")
    check(all(release._regular(p) for p in output.rglob("*")), "Linked handoff file")
    files = manifest(output)
    files.pop("finalization.json")
    check(files==record["artifacts"] and manifest(output/"paper")==record["files"],"Changed deliverables")
    _check_zip(output,record["files"])
    return record
