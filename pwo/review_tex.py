"""Read-only review of an existing paper. All generated files live in a separate directory."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import agents, discovery, editorial, formal, manuscript, narrative, opportunity, policy, team
from .common import check, clean_env, digest, manifest, read, schema, write
from .decision import PIVOT, audit, decide
from .cycle import exclusive, report


def freeze(config, root):
    layout = manuscript.prepare(config, root)
    snap = root / "snapshot"
    # The panel gets actual main pages. Only the detached first figure goes to the reader.
    pdf = (config.parent / read(config)["pdf"]).resolve()
    pages = snap / "pages"
    pages.mkdir()
    subprocess.run(["pdftoppm", "-png", "-scale-to", "1220", "-l", str(layout["main_pages"]),
                    str(pdf), str(pages / "page")], check=True, timeout=150,
                   capture_output=True, env=clean_env())
    check(len(list(pages.glob("page-*.png"))) == layout["main_pages"], "PDF coverage mismatch")
    write(root / "inputs.json", {"config": digest(config), "snapshot": manifest(snap)})
    return layout


def verify(config, root, *, historical=False):
    hashes = read(root / "inputs.json")
    check(digest(config) == hashes["config"], "Configuration changed. Use a new review directory.")
    snap = root / "snapshot"
    current = manifest(snap)
    current.pop("narrative/storyline.json", None)
    check(current == hashes["snapshot"], "Review inputs changed")
    # The historical record stays frozen even when its source TeX/PDF is revised.
    cfg = read(config) if historical else {}
    versions = {(config.parent/cfg[k]).resolve() for k in ("tex","pdf") if k in cfg}
    for filename, expected in read(snap / "sources.json")["sha256"].items():
        if Path(filename) in versions:
            continue
        check(digest(Path(filename)) == expected, "Source changed. Start a new review.")


def _binding(config, root):
    return dict(config=str(config), files={name: digest(root / name) for name in
                ("decision.json", "inputs.json", "review-mode.json", "story-hash.json")},
                reviews=manifest(root / "reviews"))


def imported_parent(work):
    """Rebuild the scientific decision, including legacy imports without a research link."""
    root = work.parent
    binding = read(work / "import.json")
    config = Path(binding["config"])
    verify(config, root, historical=True)
    check(_binding(config, root) == binding, "Imported review changed")
    snap = root / "snapshot"
    check(digest(snap / "narrative/storyline.json") == read(root / "story-hash.json")["sha256"],
          "Storyline changed")
    original = read(root / "decision.json")
    mode = read(root / "review-mode.json")["mode"]
    reports = root / "reviews"
    rebuilt = decide({r: read(reports / (r + ".json")) for r in agents.PANEL},
                     read(reports / "chair.json"), {}, manifest(snap), "import", mode, {},
                     prospect=read(reports / "oral-opportunity.json"))
    check(all(original[k] == rebuilt[k] for k in
              ("cycle", "mode", "verdict", "hashes", "open", "tasks", "votes", "opportunity")),
          "Imported decision differs from the saved reviews")
    return policy.previous_work(original)


def continue_research(config, root, *, local_runners, rounds, codex_only, allow_agy, registered_only=False):
    from . import automatic, python_research, research
    work = root / "research-workspace"
    check(work.resolve() == work, "Expected a separate local research workspace")
    with exclusive(root):
        work.mkdir(exist_ok=True)
        pin = work / "import.json"
        if not pin.exists():
            write(pin, _binding(config, root))
        check(read(pin)["config"] == str(config), "Resume with the original configuration")
        parent = imported_parent(work)
        check(research._imported(work) and parent["mode"] == ("codex-only" if codex_only else "live"),
              "Resume with the original review profile and a dedicated research directory")
        settings = read(config)
        project = dict(brief=settings.get("author_intent") or settings.get("scope") or
                       "Test the scientific objections in the manuscript review.",
                       metrics=read(root / "snapshot/evidence/metrics.json"))
        if (work / "project.json").exists():
            check(read(work / "project.json") == project, "Unexpected research project configuration")
        else:
            write(work / "project.json", project)
        print("Reopening exploration from the verified manuscript review", flush=True)
        opts = dict(live=True, rounds=rounds, codex_only=codex_only, allow_agy=allow_agy)
        record = root / "continuation.json"
        link = dict(parent=digest(root / "decision.json"),
                    backend="registered" if local_runners else "automatic")
        write(record, dict(link, verdict="EXPLORING"))
        try:
            if local_runners:
                status = research.iterate(work, local_runners=True, registered_only=registered_only, **opts)
            elif (work / python_research.CONFIG).exists():
                status = python_research.iterate(work, **opts)
            else:
                status = automatic.iterate(work, **opts)
        except (Exception, KeyboardInterrupt):
            write(record, dict(link, verdict="INTERRUPTED", reason="Resume the verified research run."))
            raise
        link["backend"] = status["tag"]
        folder = work / "research"
        if status["tag"] in ("python", "automatic"):
            folder /= status["tag"]
        path = folder / "report.md"
        write(record, dict(link, verdict=status["verdict"], reason=status["reason"],
                           campaign=status.get("campaign"), report=path.relative_to(root).as_posix()))
        print(status["verdict"], status["reason"], path, flush=True)
        return status


def run(config, root, *, live=False, resume=False, story_only=False, codex_only=False, allow_agy=False,
        local_runners=False, rounds=None, stop_after_review=False, registered_only=False, publication=None):
    config, root = config.resolve(), root.resolve()
    check(resume or not root.exists(), "Use a new output directory or --resume")
    if not resume:
        root.mkdir(parents=True)
        freeze(config, root)
    verify(config, root)
    snap = root / "snapshot"
    layout = read(snap / "sources.json")["layout"]
    print(layout, flush=True)
    if not live:
        if (root / "decision.json").exists():
            print("Verified review inputs.", read(root / "decision.json")["verdict"])
            if (root / "continuation.json").exists():
                status = read(root / "continuation.json")
                check(status["parent"] == digest(root / "decision.json"), "Imported decision changed")
                print("Research", status["verdict"], status.get("report", ""))
        else:
            print("Prepared inputs only. Inspect the opening and evidence before --resume --live.")
        return
    follow = not (story_only or stop_after_review) and (local_runners or not codex_only)
    if (root / "decision.json").exists():
        check(resume and follow and (agents.GEMINI_PAUSED or allow_agy or codex_only)
              and read(root / "decision.json")["verdict"] == PIVOT, "This review is complete")
    else:
        with exclusive(root):
            _live(config, root, snap, resume, story_only, codex_only, allow_agy, publication)
    if follow and read(root / "decision.json")["verdict"] == PIVOT:
        if not read(root / "decision.json")["open"]:
            print("No scientific objection to test. Resolve the review guards.")
            return
        return continue_research(config, root, local_runners=local_runners, rounds=rounds,
                                 codex_only=codex_only, allow_agy=allow_agy, registered_only=registered_only)


def _live(config, root, snap, resume, story_only, codex_only, allow_agy, publication=None):
    check(not (root / "decision.json").exists(), "This review is complete")
    routes = team.schedule(codex_only)
    mode = "codex-only" if codex_only else "live"
    profile = root / "review-mode.json"
    if profile.exists():
        check(read(profile)["mode"] == mode, "Resume with the original review profile")
    elif (root / "story-hash.json").exists():
        check(codex_only, "Older reviews require explicit --codex-only")
    if codex_only:
        agents.auth("astra")
    elif story_only:
        agents.auth("astra")
        agents.auth("opus")
    else:
        check(agents.GEMINI_PAUSED or allow_agy, "Mixed review sends evidence to three providers. Include --allow-agy or --codex-only")
        for model in team.MILESTONE_PANEL:
            agents.auth(model)
    write(profile, dict(mode=mode, routes=routes))
    if not (root/"effective-policy.json").is_file():
        from . import policies
        policies.freeze(root, {"ml_article":read(config).get("ml_article",{})}, mode, routes)
    review(config, root, snap, resume, story_only, routes, mode, publication)


def review(config, root, snap, resume, story_only, routes, mode, publication=None):
    article = read(snap / "manuscript.json")
    anchors = list(read(snap / "evidence/metrics.json"))
    story_path = snap / "narrative/storyline.json"
    if not story_path.exists():
        print("storyline", flush=True)
        context = {"available_anchors": anchors, "body": "\n".join(article["blocks"][1:]),
                   "brief": read(config).get("author_intent") or
                   "Infer the best supported argument from the body and selected evidence. "
                   "Do not assume the strongest claim in the paper is valid."}
        story = agents.ask("storyline", snap, context, routes["storyline"])
        write(story_path, narrative.validate("storyline", story, anchors=anchors))
        write(root / "story-hash.json", {"sha256": digest(story_path)})
    check(read(root / "story-hash.json")["sha256"] == digest(story_path), "Storyline changed")
    story = narrative.validate("storyline", read(story_path), anchors=anchors)
    comparison = narrative.compare(root, mode, routes,
                                   resume=resume)
    if story_only:
        verify(config, root)
        print("Communication check", comparison["verdict"], flush=True)
        return
    items, images = manuscript.tasks(snap, story)
    sections = editorial.review_all(root, mode, routes["section"], False, resume,
                                    items=items, images=images)
    refs = read(snap / "evidence/references.json")
    proofs = read(snap / "paper/obligations.json")
    # The imported snapshot may already have been frozen offline. Keep it byte-identical.
    receipt = root/"reviews/literature-search.json"
    settings = read(config)
    if publication is not None:
        settings["publication"] = publication
    search = (read(receipt) if receipt.is_file() else
              discovery.for_project(root, settings, live=True))
    if search and not receipt.is_file():
        write(receipt, search)

    def panel(role):
        path = root / "reviews" / (role + ".json")
        if resume and mode != "live" and path.exists():
            return audit(role, read(path), refs, proofs)
        print(role, flush=True)
        pages = sorted((snap / "pages").glob("page-*.png")) if role == "empirical" else ()
        def vote(source):
            return (team.consult(role, source, None, root, refs=refs, proofs=proofs, images=pages, resume=resume)
                    if mode == "live" else agents.ask(role, source, None, routes[role], images=pages))
        if search and role == "novelty":
            with tempfile.TemporaryDirectory() as tmp:
                for part in ("evidence","paper"):
                    shutil.copytree(snap/part, Path(tmp)/part)
                write(Path(tmp)/"evidence/literature-search.json", search)
                row = vote(Path(tmp))
        else:
            row = vote(snap)
        checked = audit(role, row, refs, proofs)
        write(path, checked)
        return checked

    reviews = team.review_panel(mode, panel)
    print("chair", flush=True)
    # Full challenges, citation rows and proof traces stay in the individual reports.
    # Send the chair the claim traces and all blockers without repeating the same evidence.
    context = {"reports": {k: {f: row[f] for f in ("verdict", "score", "claims", "blockers")}
                           for k, row in reviews.items()},
               "alignment": comparison, "previous": {"open": {}},
               "review_warning": editorial.review_warning(sections),
               "sha256": read(root / "inputs.json")["snapshot"],
               "editorial": {key: {"verdict": row["verdict"], "takeaway": row["takeaway"]}
                             for key, row in sections.items()}}
    if mode == "live":
        context["risk"] = team.risk(snap, root, resume=resume)
    context["opportunity"] = opportunity.manuscript(root, snap, mode)
    proposal = (team.consult("chair", snap, context, root, resume=resume) if mode == "live"
                else agents.ask("chair", snap, context, routes["chair"]))
    write(root / "reviews/chair.json", proposal)
    edits = editorial.summarize(root, sections, proposal["coherence"], mode)
    sources = read(snap/"sources.json")
    if schema(sources) >= 2:
        from . import manuscript_review
        # Keep release edits outside the immutable input manifest. Missing edition
        # metadata becomes an explicit outstanding task, never a citation pass.
        out = root/"checks"
        write(out/"paper/main.tex",(snap/"paper/main.tex").read_bytes().decode("utf8"))
        registry = sources["config"].get("public_references",{})
        check(isinstance(registry,dict), "Expected public_references keyed by citation")
        tasks = manuscript_review.gate(root,out,None,"machine-learning",mode,references=registry,
            literature_search=search,
            settings=read(config), paper=snap/"paper/main.tex",blocked=bool(edits or comparison["edits"]))
        if tasks:
            edits["coverage"] = tasks
    if context.get("risk", {}).get("blockers"):
        edits["risk"] = context["risk"]["blockers"]
    if comparison["edits"]:
        edits["alignment"] = comparison["edits"]
    verify(config, root)
    check(digest(story_path) == read(root / "story-hash.json")["sha256"], "Storyline changed")
    layout = read(snap / "sources.json")["layout"]
    policy.apply_layout_edits(edits, layout)
    decision = decide(reviews, proposal, {}, manifest(snap), "import", mode, {},
                      verified=False, editorial=edits, prospect=context["opportunity"])
    if (snap / "formal/coverage.json").exists():
        formal.guard(decision, read(snap / "formal/coverage.json"))
    decision["guards"] = ["Imported citations require independent verification"
                          if g.startswith("Run with --refresh") else g for g in decision["guards"]]
    if editorial.review_warning(sections):
        decision["guards"].append(editorial.review_warning(sections))
    write(root / "decision.md", report(decision) + "\n[Story and first reading](narrative/index.md)"
          + " · [Section reviews](editorial/index.md)\n")
    write(root / "decision.json", decision)
    print(decision["verdict"], flush=True)
