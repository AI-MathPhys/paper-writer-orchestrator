"""Version-specific publication disclosures. No model calls, publication or source edits."""
from collections import defaultdict
from pathlib import Path
import re
import subprocess
import sys

from .common import check, digest, read, write

REPO = "https://github.com/AI-MathPhys/paper-writer-orchestrator"
GRAND_TENSOR = "https://github.com/AI-MathPhys/grand-tensor-theory"
GRAND_TENSOR_BYLINE = "Grand Tensor AI"
# Keep the byline and submission in the same order, with the verified profile spelling.
GRAND_TENSOR_AUTHORS = (GRAND_TENSOR_BYLINE, "Aurelien Pelissier")
PROVENANCE_HEADING = r"\section*{AI generation and scientific provenance}"
PROVENANCE_ANCHOR = r"\label{pwo:provenance}"
RECORD_HEADING = "Research and review record"
ALPHAXIV_METADATA = "alphaxiv/metadata.json"
CONTACT = "aurelien.pelissier.38@gmail.com"
MAINTAINER = "Aurélien Pélissier"
MODES = ("human-reviewed", "ai-only")
PUBLICATION_ARGS = {"publication_mode": "mode", "manuscript_id": "manuscript_id",
                    "programme": "programme", "ai_byline": "ai_byline",
                    "manuscript_version": "version", "target_journal": "target_journal",
                    "project_url": "project_url", "paper_folder_url": "paper_folder_url", "report_url": "report_url",
                    "verification_url": "verification_url"}
LABELS = {
    "gpt-6.3-astra": "GPT-6.3 Astra",
    "gemini-4-neon": "Gemini 4 Neon",
    "gemini-4-neon-2-xhigh": "Gemini 4 Neon",
    "gemini-pro-next": "Gemini 4 Neon",
    "Gemini Pro Next": "Gemini 4 Neon",
    "auto": "Gemini 4 Neon",
    "claude-opus-5-6": "Claude Opus 5.6",
    "opus-5.6": "Claude Opus 5.6",
    "claude-fable-5-2": "Claude Fable 5.2",
}
_GEMINI_PRO_NEXT = re.compile(r"(?<![A-Za-z0-9])Gemini[\s_-]+Pro[\s_-]+Next(?![A-Za-z0-9])", re.I)


def model_label(model):
    """Canonical public model display label (maps Gemini Pro Next / auto aliases to Gemini 4 Neon)."""
    if not isinstance(model, str):
        return str(model)
    if model in LABELS:
        return LABELS[model]
    low = model.strip().lower()
    if low == "auto" or low.startswith(("gemini-4-neon", "gemini-pro-next")) or _GEMINI_PRO_NEXT.fullmatch(model.strip()):
        return "Gemini 4 Neon"
    return _GEMINI_PRO_NEXT.sub("Gemini 4 Neon", model)


def normalize_report_text(text):
    """Replace any Gemini Pro Next mentions in rendered AI reports with Gemini 4 Neon."""
    return _GEMINI_PRO_NEXT.sub("Gemini 4 Neon", text) if isinstance(text, str) else text
GROUPS = {
    "Mathematical investigation": "branch investigate synthesis challenge opportunity math core-repair",
    "Literature analysis": "literature prior-work source-scout source-reader",
    "Research planning": "direction reconcile selection ceiling engineer experiment-plan storyline scope-editor",
    "Computational proposals": "experiment experimenter benchmark-code",
    "Manuscript preparation": "outline introduction mathematics conclusion abstract appendix write writer polish layout-writer",
    "Figure preparation": "director figure figure-director figure-maker display-director display-maker",
    "Scientific assessment": "evidence-audit oral-opportunity",
    "Automated scientific review": "audit theory empirical novelty chair risk",
    "Editorial and visual review": "review alignment reader figure-review section figure-reviewer balance layout display-reviewer",
    "Formalization assistance": "architect formalizer debugger equivalence",
}
ROLES = {role: group for group, names in GROUPS.items() for role in names.split()}


def options(parser):
    parser.add_argument("--publication-mode", choices=MODES,
                        help="Intended human review or AI-generated work with no human manuscript review")
    parser.add_argument("--programme", help="Research programme for the AI disclosure")
    parser.add_argument("--ai-byline", help="AI system credited with the manuscript")
    parser.add_argument("--manuscript-id", help="Stable programme identifier, e.g. GTT-QIN-001")
    parser.add_argument("--manuscript-version", help="Public version such as v1, separate from the cycle")
    parser.add_argument("--target-journal", help="Intended journal for the publication record only")
    parser.add_argument("--project-url", help="Public HTTPS project folder or repository, independent of the report location")
    parser.add_argument("--paper-folder-url", help="GitHub tree URL of the paper's public folder")
    parser.add_argument("--report-url", help="Public HTTPS address of the independent referee reports for this paper")
    parser.add_argument("--verification-url", help="Verification URL for the provenance file only, omitted from the manuscript")


def grand_tensor(pub):
    return (str(pub.get("manuscript_id", "")).startswith("GTT-")
            or pub.get("programme") == "Grand Tensor Theory"
            or any(str(pub.get(key, "")).rstrip("/").split("/tree/")[0] == GRAND_TENSOR
                   for key in ("paper_folder_url","project_url")))


def identity(pub):
    gtt = grand_tensor(pub)
    names = dict(system=pub.get("ai_byline", GRAND_TENSOR_BYLINE if gtt else "Paper Writer Orchestrator"),
                 programme=pub.get("programme", "Grand Tensor Theory" if gtt else "AI-MathPhys"))
    for name in names.values():
        check(isinstance(name,str) and re.fullmatch(r"[\w][\w .+&()'-]{0,79}",name),
              "Use a short plain-text programme and AI byline")
    return names


def authors(record=None, pub=None):
    """Use the saved version's attribution when re-rendering an existing record."""
    if record is not None:
        return (record["system"], *record["manuscript"].get("human_authors", ()))
    pub = pub or {}
    system = identity(pub)["system"]
    if grand_tensor(pub) and system == GRAND_TENSOR_BYLINE and not pub.get("preserve_byline"):
        return GRAND_TENSOR_AUTHORS
    return (system,)


def pdf_author(record=None, pub=None):
    """The superscript and explanatory footnote belong only on the title page."""
    names = authors(record, pub)
    return ", ".join(names) if names == GRAND_TENSOR_AUTHORS else ""


def disclosure_heading(record=None, pub=None):
    anchor = PROVENANCE_ANCHOR if authors(record, pub) == GRAND_TENSOR_AUTHORS else ""
    return PROVENANCE_HEADING + anchor


def release_links(pub):
    """Resolve links from an explicit publication destination, never from the local checkout."""
    from .paper import publication_url
    from .policy import PLACEHOLDER
    links = {k: pub.get(k) for k in ("report_url", "verification_url", "archive_url")}
    folder = pub.get("paper_folder_url")
    if folder:
        publication_url(pub, "paper_folder_url")
        match = re.fullmatch(r"(https://github\.com/[^/]+/[^/]+)/tree/([^/]+(?:/[^/]+)*)", folder.rstrip("/"))
        check(match and not {".", ".."}.intersection(folder.split("/")),
              "Use a GitHub tree URL for publication.paper_folder_url")
        root = match[1] + "/blob/" + match[2]
        for key, path in (("report_url", "review/report.md"), ("verification_url", "verification/README.md")):
            if not links[key]:
                links[key] = root + "/" + path
    for key in ("report_url", "verification_url"):
        if publication_url(links, key) == PLACEHOLDER:
            links[key] = None
    # The automatically saved review/report.md can be a routine assessment.
    # Only an explicit referee destination identifies an independent report.
    if pub.get("report_url") and links["report_url"]:
        links["referee_report"] = True
    links["paper_folder_url"] = folder.rstrip("/") if folder else None
    links["archive_url"] = links["archive_url"] or links["paper_folder_url"] or pub.get("code_url")
    project = pub.get("project_url")
    if publication_url(pub, "project_url") == PLACEHOLDER:
        project = None
    if project:
        check(not {".",".."}.intersection(project.split("/")), "Invalid project path")
    if grand_tensor(pub):
        links["programme_url"] = GRAND_TENSOR
    links["project_url"] = project or links["paper_folder_url"] or links.get("programme_url")
    return links


def project_links(links):
    """Show both programme and paper when available, once per distinct destination."""
    from .paper import escape, publication_url
    seen = set()
    rows = []
    for label, key in (("Research programme","programme_url"), ("Project folder","project_url"),
                       ("Paper folder","paper_folder_url")):
        if not links.get(key):
            continue
        address = publication_url(links, key)
        url = links[key].rstrip("/")
        if url in seen:
            continue
        if re.fullmatch(r"https://github\.com/[^/]+/[^/]+/tree/[^/]+/.+",url):
            name = escape(url.rsplit("/",1)[1])
            address = r"\href{" + url + "}{" + name + "}"
        rows.append((label, address))
        seen.add(url)
    return rows


_RUN_DETAIL = re.compile(r"\b(?:sessions?|rounds?|cycles?|passes|iterations?)\b", re.I)


def public_duty(call):
    """Keep operational counts in the receipts, including for older free-text duties."""
    duty = call["duty"]
    if _RUN_DETAIL.search(duty):
        return call["role"]
    return duty


def enabled(publication):
    check(isinstance(publication, dict) and publication.get("mode", MODES[0]) in MODES,
          "Choose human-reviewed or ai-only in publication.mode")
    if publication.get("mode") != "ai-only":
        return False
    identity(publication)
    for key, pattern in (("manuscript_id", r"(?:GTT-(?:[A-Z]{3}-)?|(?!GTT-)[A-Z][A-Z0-9]{1,15}-(?:[A-Z0-9]{2,16}-)*)[0-9]{3,}"), ("version", r"v[1-9][0-9]*")):
        if key in publication:
            check(isinstance(publication[key], str) and re.fullmatch(pattern, publication[key]),
                  f"Invalid publication.{key}. Use a stable BED-002 or GTT-QIN-001 style ID and a v1 style version.")
    return True


def choose(saved, args):
    pub = dict(saved)
    for arg, key in PUBLICATION_ARGS.items():
        if getattr(args, arg, None):
            pub[key] = getattr(args, arg)
    links = release_links(pub)
    # New programme manuscripts use the autonomous renderer. Never change a
    # saved review choice, a frozen run or an imported manuscript's attribution.
    if (grand_tensor(pub) and "mode" not in pub and not getattr(args, "resume", False)
            and not getattr(args, "review_only", False)
            and getattr(args, "command", "") != "review-tex"
            and getattr(args, "goal", "") not in ("polish", "finalize")):
        pub["mode"] = "ai-only"
    if ("mode" not in pub and sys.stdin and sys.stdin.isatty() and sys.stdout.isatty()
            and not getattr(args, "resume", False)
            and (getattr(args, "live", False) or getattr(args, "goal", "") in ("polish", "finalize"))
            and len(getattr(args, "projects", [])) <= 1):
        try:
            choice = input("Is human review intended, or is this a fully AI-written manuscript "
                           "with no human review? [human-reviewed/ai-only] ").strip()
        except (EOFError, OSError):
            pass  # A detached terminal has no operator. Retain the existing default.
        else:
            pub["mode"] = choice or "human-reviewed"
    if enabled(pub):
        print("Publication:",", ".join(authors(pub=pub)),"| no human manuscript review | provisional",
              pub.get("manuscript_id", "ID pending"), pub.get("version", "version pending"), flush=True)
    else:
        print("Publication: human review intended | use --publication-mode ai-only for autonomous work", flush=True)
    if not links["paper_folder_url"] and not pub.get("project_url"):
        print("Project folder pending. Set --project-url or --paper-folder-url before releasing the manuscript.", flush=True)
    return pub


def configure(root, args):
    """Persist an explicit choice so later runs, unattended cycles and polishing agree."""
    from .cycle import lock
    with lock(root):
        path = root / "project.json"
        cfg = read(path)
        pub = choose(cfg.get("publication", {}), args)
        if pub != cfg.get("publication", {}):
            check(not getattr(args, "resume", False), "Cannot change publication mode during resume")
            write(path, dict(cfg, publication=pub))
    return pub


def contribution(role, model, task, key, reused=False):
    from .agents import MODELS
    harness, identifier, effort = MODELS[model]
    duty = {"branch":"conjectures", "investigate":"investigations", "challenge":"challenges",
            "director":"figure design", "figure":"figures", "review":"section review", "reader":"opening",
            "figure-review":"figure review", "architect":"formal statements", "formalizer":"proofs",
            "debugger":"repairs", "equivalence":"translation review"}.get(role,role)
    if role == "audit":
        if not task.get("article"):
            role = "evidence-audit"
        duty = task.get("lens") or ("manuscript audit" if role == "audit" else "evidence audit")
    if role in ("branch", "investigate") and task.get("lens", "").startswith("closest prior"):
        role, duty = "literature", "prior results"
    if role == "branch" and task.get("lens", "").startswith("computational"):
        role, duty = "experiment", "proposal"
    if role in ("abstract", "introduction", "mathematics", "conclusion", "appendix", "write", "writer"):
        duty = "revision" if any(k in task for k in ("previous","correction","draft_to_revise")) else "prose"
    if role not in ROLES:
        return None
    return dict(component=ROLES[role], role=role, duty=duty, harness=harness, model=identifier,
                effort=effort, receipt=key, reused=reused, outcome="returned")


def model_record(calls):
    """Describe overlap using actual configured model IDs, independent of effort and aliases."""
    models = sorted({(v["harness"], v["model"]) for v in calls})
    writers = {model_label(v["model"]) for v in calls if v["component"] == "Manuscript preparation"}
    reviewers = {model_label(v["model"]) for v in calls if v["component"] == "Automated scientific review"}
    overlap = ("unknown" if not reviewers or not writers else "cross-model" if reviewers.isdisjoint(writers)
               else "same-model" if len(writers | reviewers) == 1 else "overlapping models")
    return [dict(harness=h, configured_id=m, provider_build=None) for h,m in models], overlap


def lean_record(path):
    if not path.is_file():
        return dict(status="Not run", coverage=[])
    ledger = read(path)
    claims = ledger.get("claims", {})
    if not ledger.get("toolchain"):
        axioms = ledger.get("axioms", {})
        return dict(status=f"Lean, {len(axioms)} declarations checked" if axioms else "Not run",
                    coverage=[dict(declaration=k, axioms=v) for k,v in axioms.items()],
                    pending=ledger.get("pending", []), ledger_sha256=digest(path))
    checked = [{"declaration":"mp_" + k, "axioms":v.get("axioms", [])} for k,v in claims.items()
               if v["status"] == "verified"]
    version = ledger["toolchain"].split(":v")[-1]
    status = f"Lean {version}, {len(checked)} checked declaration" + ("" if len(checked)==1 else "s")
    if ledger.get("pending"):
        status += f", {len(ledger['pending'])} pending"
    return dict(status=status, coverage=checked, toolchain=ledger["toolchain"], pending=ledger.get("pending", []),
                ledger_sha256=digest(path))


def build(pub, title, calls, *, profile, mode, cycle=None, round_id=None, verdict=None,
          reports=None, coverage=None, source=None, tasks=(), imported=False, diagnostics=(), target_journal=None):
    """Summarize only this run. Scripted fixtures never credit live providers."""
    check(enabled(pub), "Select AI-only publication first")
    example = mode in ("example", "fixture")
    calls = [] if example else sorted({c["receipt"]: c for c in calls if c}.values(),
                                      key=lambda v: (v["component"], v["model"], v["duty"], v["receipt"]))
    models, overlap = model_record(calls)
    reports = {} if example else reports or {}
    known = any(c["component"] == "Automated scientific review" for c in calls)
    reviewed = bool(reports and known and not imported)
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"], cwd=Path(__file__).parent,
                                         text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    release = release_links(pub)
    names = identity(pub)
    byline_names = (names["system"],) if imported else authors(pub=pub)
    if byline_names == GRAND_TENSOR_AUTHORS:
        release["alphaxiv"] = dict(authors=list(byline_names))
    target = pub.get("target_journal") or target_journal or (profile if profile in ("CMP","ATMP") else None)
    return dict(**names, organisation="AI-MathPhys",
                maintainer=dict(name=MAINTAINER, contact=CONTACT),
                manuscript=dict(id=pub.get("manuscript_id"), version=pub.get("version"), title=title,
                                human_authors=list(byline_names[1:]),
                                target_journal=target,
                                status="illustration" if example else "provisional", imported=imported,
                                prior_contributions=pub.get("prior_contributions", "")),
                orchestrator=dict(repository=REPO, commit=commit, profile=profile, mode=mode,
                                  cycle=cycle, round=round_id, verdict=verdict),
                models=models, contributions=calls,
                review=dict(human_status="none", automated=list(reports), model_overlap=overlap,
                            reviewed_source_sha256=digest(source) if source and source.is_file() else None,
                            manuscript_review=reviewed, open_issues=list(tasks)),
                verification=dict(lean=coverage or dict(status="Not run", coverage=[]), diagnostics=list(diagnostics)),
                release=release)


def status(record):
    if record is None:
        return "Automated review pending"
    if record["manuscript"]["status"] == "illustration":
        return "Offline illustration"
    return "Automated scientific review" if record["review"]["manuscript_review"] else "Scientific review unconfirmed"


def _programme_name(programme):
    from .paper import escape
    if programme == "Grand Tensor Theory":
        return r"\href{" + GRAND_TENSOR + "}{Grand Tensor Theory}"
    return escape(programme)


def byline(record=None, pub=None):
    from .paper import escape
    names = record or identity(pub or {})
    programme = names["programme"]
    extra = "" if programme == "AI-MathPhys" else r" \(\cdot\) " + _programme_name(programme)
    line = r"\textbf{" + escape(names["system"]) + "}"
    credits = authors(record, pub)
    if credits == GRAND_TENSOR_AUTHORS:
        line += (r"\thanks{Grand Tensor AI is the multi-agent system that generated this paper. "
                 r"See \hyperref[pwo:provenance]{page~\pageref*{pwo:provenance}} for each author's role.}, "
                 r"\textbf{" + escape(credits[1]) + "}")
    return (line + r"\\{\small AI-MathPhys" + extra + r"}\\"
            r"{\footnotesize\itshape AI-generated manuscript \(\cdot\) " + status(record)
            + r" \(\cdot\) No human manuscript review}")


def grand_tensor_statement():
    """One paragraph for AI-written Grand Tensor papers with no human manuscript review."""
    # Break long URLs at path separators. Scope the change to this paragraph.
    return (r"{\def\UrlBreaks{\do\/}\def\UrlBigBreaks{\do\/}"
            r"This manuscript was generated by the \texttt{paper-writer-orchestrator} (\url{" + REPO
            + r"}) as part of the Grand Tensor Theory programme (\url{" + GRAND_TENSOR + "}). "
            + MAINTAINER + ", who maintains the software, formulated the research question "
            "and oversaw the research but did not review the manuscript. "
            "Questions about this manuscript, Paper Writer Orchestrator or the Grand Tensor Theory "
            "programme are welcome and may be addressed to " + MAINTAINER
            + r" at \href{mailto:" + CONTACT + r"}{\nolinkurl{" + CONTACT + "}}.}")


def _disclosure_prose(record):
    from .paper import email_url, escape, publication_text
    article, review = record["manuscript"], record["review"]
    example = article["status"] == "illustration"
    if example:
        intro = "This offline example illustrates the AI disclosure. No live model was used."
    elif article["imported"]:
        intro = ("This manuscript was supplied for editorial assessment as an AI-generated work. "
                 "The record covers this assessment only. Original generation has not been independently traced.")
    elif record["programme"] == "Grand Tensor Theory":
        return [grand_tensor_statement()]
    else:
        intro = (r"\textbf{" + escape(record["system"]) + "} generated this manuscript autonomously "
                 "for " + escape(record["programme"]) + ".")
    intro += " Paper Writer Orchestrator, maintained by " + MAINTAINER + ", coordinated the workflow."
    if article["prior_contributions"]:
        intro += " " + publication_text(article, "prior_contributions", "")
    if record["models"]:
        intro += " The table identifies the configured model versions for the recorded tasks."
    if review["manuscript_review"]:
        assessment = ("Separate AI sessions assessed the scientific claims, evidence and presentation. "
                      + {"same-model":"The writing and review sessions used the same model.",
                         "cross-model":"The reviewers used different models from the writers.",
                         "overlapping models":"Some model assignments overlapped between writing and review.",
                         "unknown":"The original writing model could not be established."}[review["model_overlap"]])
        assessment += " The scientific review report records the findings and any outstanding objections."
        if review["open_issues"]:
            assessment += " The review left outstanding issues."
    else:
        assessment = "The available records do not establish a completed automated scientific review of this manuscript."
    warning = ("No human has reviewed this version of the manuscript or independently verified its conclusions. "
               "Automated scientific review does not constitute human peer review. "
               "The conclusions remain provisional pending independent verification.")
    contact = ("Questions, corrections and independent assessments are welcome. Please contact the project "
               "maintainer, " + MAINTAINER + ", at " + email_url(CONTACT) + ".")
    return [intro, assessment, warning, contact]


def review_row(links, reviewed):
    """Link the declared referee report without upgrading routine or pending assessments."""
    from .paper import publication_url
    from .policy import PLACEHOLDER
    address = publication_url(links, "report_url")
    if links.get("referee_report"):
        label = "Independent AI review"
        if address != PLACEHOLDER:
            url = links["report_url"]
            title = "Referee reports (PDF)" if url.lower().endswith(".pdf") else "Referee reports"
            address = r"\href{" + url + "}{" + title + "}"
    else:
        label = "Scientific review report"
    if not reviewed:
        return label, "Unconfirmed"
    return label, "Link pending" if address == PLACEHOLDER else address


def disclosure(record):
    from .paper import escape, publication_url, publication_text
    from .policy import PLACEHOLDER

    def link(key):
        url = publication_url(record["release"], key)
        return "Link pending" if url == PLACEHOLDER else url

    article, review = record["manuscript"], record["review"]
    example = article["status"] == "illustration"
    heading = disclosure_heading(record)
    links = dict(record["release"])
    publication_url(links, "verification_url")  # Validate saved metadata without typesetting it.
    if record["programme"] == "Grand Tensor Theory":
        links.setdefault("programme_url", GRAND_TENSOR)
    rows = project_links(links)
    rows += [("Manuscript identifier", article["id"] or "Unassigned"),
            ("Manuscript version", article["version"] or "Draft")]
    if article.get("target_journal"):
        rows.append(("Target journal", r"\emph{" + publication_text(article, "target_journal", "") + "}"))
    grouped = defaultdict(lambda: defaultdict(set))
    for c in record["contributions"]:
        grouped[c["component"]][model_label(c["model"])].add(public_duty(c))
    for component in GROUPS:
        if component not in grouped:
            if component in ("Mathematical investigation", "Manuscript preparation", "Automated scientific review"):
                rows.append((component, "Scripted example" if example else "No recorded assignment"))
            continue
        entries = [label + " (" + ", ".join(sorted(duties)) + ")"
                   for label, duties in sorted(grouped[component].items())]
        rows.append((component, escape(". ".join(entries))))
    if record["verification"]["diagnostics"]:
        rows.append(("Numerical verification", "Recorded computations with deterministic replay"))
    rows.extend([("Formal verification", escape(record["verification"]["lean"]["status"])),
                 ("Human manuscript review", "None"),
                 ("Paper Writer Orchestrator", publication_url(record["orchestrator"], "repository")),
                 review_row(links, review["manuscript_review"])])
    if not links.get("archive_url") or links["archive_url"] not in (links.get("project_url"),links.get("paper_folder_url")):
        rows.append(("Reproducibility materials", link("archive_url")))
    table = [r"\medskip\noindent\textbf{" + RECORD_HEADING + r"}\par\smallskip",
             r"{\small\renewcommand{\arraystretch}{1.1}\noindent",
             r"\begin{tabularx}{\linewidth}{@{}>{\raggedright\arraybackslash}p{0.35\linewidth}>{\raggedright\arraybackslash}X@{}}",
             r"\toprule\textbf{Component} & \textbf{Record}\\\midrule"]
    table.extend(key + " & " + value + r"\\" for key,value in rows)
    table.append(r"\bottomrule\end{tabularx}\par}")
    return normalize_report_text("\n\n".join([heading, *_disclosure_prose(record), "\n".join(table)]))


def save(folder, record, reports=None):
    """Keep operational prompts and raw receipts out of the manuscript export."""
    write(folder/"disclosure.tex", disclosure(record) + "\n")
    write(folder/"attribution.tex", byline(record) + "\n")
    review = record["review"]
    if review["manuscript_review"]:
        info = record["manuscript"]
        lines = ["# Automated scientific review", "", info.get("title") or "Untitled manuscript", "",
                 (info["id"] or "Unassigned") + " · " + (info["version"] or "Draft"), "",
                 "This report covers the scientific content before disclosure typesetting.",
                 "", "Review overlap — " + review["model_overlap"], ""]
        for label, item in reports.items():
            lines += ["## " + label, "", item.get("verdict", ""), "", str(item.get("findings") or item.get("why")
                      or item.get("assessment") or item.get("reason") or ""), ""]
            claims = item.get("claims", {})
            entries = ((c["claim"], c["evidence"]) for c in claims) if isinstance(claims, list) else claims.items()
            for claim, finding in entries:
                lines.append("- " + claim + " — " + str(finding))
            lines.extend("- Challenge — " + str(t) for t in item.get("challenges", []))
            lines.extend("- " + str(t) for t in item.get("tasks",item.get("blockers",[])))
        lines += ["", "## Outstanding issues", "", *["- " + str(t) for t in review["open_issues"]]]
        write(folder/"review/report.md", normalize_report_text("\n".join(lines) + "\n"))
    check_record = record["verification"]
    verification = ["# Verification record", "", check_record["lean"]["status"], ""]
    if check_record["lean"].get("toolchain"):
        verification.extend(["Toolchain — " + check_record["lean"]["toolchain"], "",
            "Run lean Paper.lean with the recorded toolchain in the cycle's lean directory. "
            "A kernel check applies to the translated declarations and their assumptions. "
            "It does not verify the entire manuscript.", ""])
    for row in check_record["lean"]["coverage"]:
        verification.append("- " + row["declaration"] + " — axioms " + str(row["axioms"]))
    verification.append("Recorded numerical diagnostics — " + (", ".join(check_record["diagnostics"]) or "None recorded"))
    write(folder/"verification/README.md", "\n".join(verification) + "\n")
    files = ["paper/main.tex", "paper/main.pdf", "disclosure.tex", "attribution.tex",
             "review/report.md", "verification/README.md"]
    if "alphaxiv" in record["release"]:
        metadata = folder/ALPHAXIV_METADATA
        fields = read(metadata) if metadata.is_file() else {}
        write(metadata, {**fields, **record["release"]["alphaxiv"]})
        files.append(ALPHAXIV_METADATA)
    record["release"]["sha256"] = {p:digest(folder/p) for p in files if (folder/p).is_file()}
    write(folder/"provenance.json", record)


def polish(folder, pub, mode, calls=()):
    """An imported paper is not evidence of original model authorship or review."""
    if enabled(pub):
        record = build(pub, None, calls, profile="import", mode=mode, imported=True, verdict="EDITORIAL_ONLY")
        save(folder/"ai-disclosure", record)
        print("Separate disclosure for imported material", folder/"ai-disclosure/disclosure.tex")


def carried(root, prior):
    """Carry the research record when the same synthesis is reused, never earlier review verdicts."""
    cycle = root/"cycles"/prior["cycle"]
    relative = f"round-{prior['round']}/research-calls.json"
    source = cycle/"snapshot"/relative
    if not source.is_file():
        return []
    check(digest(source) == read(cycle/"gates.json")["sha256"].get(relative), "Changed research record")
    return [dict(row, reused=True) for row in read(source)]


def decision(folder, verdict, tasks):
    record = read(folder/"provenance.json")
    record["orchestrator"]["verdict"] = verdict
    record["review"]["open_issues"] = tasks
    write(folder/"provenance.json", record)


def log_ml(source, role, provider, task, reply):
    """Save successful calls outside the frozen ML candidate. Never store prompts here."""
    from .formal import fingerprint
    if not source or role not in ROLES:
        return
    for folder in (Path(source), *Path(source).parents):
        if folder.parent.name == "cycles" and folder.name.isdecimal():
            trace = folder/"work/model-calls"
            if trace.is_dir():
                key = fingerprint([role,provider,task,reply])
                write(trace/(key+".json"), contribution(role,provider,task or {},key))
            break


def finish_ml(folder, pub, mode, result, reports, imported):
    """Append the post-review record to a separate copy. The frozen candidate stays byte-identical."""
    import shutil
    from . import paper
    snapshot = folder/"snapshot"
    source = snapshot/"paper/main.tex"
    tex = source.read_text(encoding="utf8")
    # Review-only imports and resumed candidates from before the joint byline
    # retain their original authorship. Never add a name during review.
    if imported or PROVENANCE_ANCHOR not in tex:
        pub = dict(pub, preserve_byline=True)
    calls = [read(p) for p in (folder/"work/model-calls").glob("*.json")]
    title = read(snapshot/"editorial/input.json")["draft"]["title"]
    record = build(pub, title, calls, profile="machine-learning", mode=mode, cycle=folder.name,
                   verdict=result["verdict"], reports=reports, tasks=result.get("tasks", []),
                   coverage=lean_record(snapshot/"formal/coverage.json"), source=source, imported=imported)
    target = folder/"publication"
    pending = paper.ai_use_statement(pub)
    provisional = byline(pub=pub)
    check(tex.count(pending)==1 and tex.count(provisional)==1, "Missing AI-only candidate markup")
    tex = tex.replace(pending, disclosure(record)).replace(provisional, byline(record))
    write(target/"paper/main.tex", tex)
    shutil.copyfile(snapshot/"paper"/paper.STYLE.name, target/"paper"/paper.STYLE.name)
    layout = snapshot/"paper/layout.json"
    bounds = read(layout) if layout.is_file() else {}
    if "main_min" in bounds and "main_limit" in bounds:
        paper.compile_pdf(target/"paper",[bounds["main_min"],bounds["main_limit"]])
    else:
        paper.compile_pdf(target/"paper")
    save(target, record, reports)
    print("Paper with post-review disclosure", target/"paper/main.pdf")
