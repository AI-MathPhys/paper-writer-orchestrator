"""Read-only review of an existing paper. All generated files live in a separate directory."""
from pathlib import Path
import subprocess

from . import agents, editorial, formal, manuscript, narrative, opportunity, policy, team
from .common import check, clean_env, digest, manifest, read, write
from .decision import audit, decide
from .cycle import report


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


def verify(config, root):
    hashes = read(root / "inputs.json")
    check(digest(config) == hashes["config"], "Configuration changed. Use a new review directory.")
    snap = root / "snapshot"
    current = manifest(snap)
    current.pop("narrative/storyline.json", None)
    check(current == hashes["snapshot"], "Review inputs changed")
    for filename, expected in read(snap / "sources.json")["sha256"].items():
        check(digest(Path(filename)) == expected, "Source changed. Start a new review.")


def run(config, root, *, live=False, resume=False, story_only=False, codex_only=False, allow_agy=False):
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
        else:
            print("Prepared inputs only. Inspect the opening and evidence before --resume --live.")
        return
    check(not (root / "decision.json").exists(), "This review is complete")
    lock = root / ".running"
    lock.touch(exist_ok=False)
    try:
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
            agents.auth("fable")
        else:
            check(allow_agy, "Mixed review sends evidence to three providers. Include --allow-agy or --codex-only")
            for model in team.TRIO:
                agents.auth(model)
        write(profile, dict(mode=mode, routes=routes))
        review(config, root, snap, resume, story_only, routes, mode)
    finally:
        lock.unlink(missing_ok=True)


def review(config, root, snap, resume, story_only, routes, mode):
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

    def panel(role):
        path = root / "reviews" / (role + ".json")
        if resume and mode != "live" and path.exists():
            return audit(role, read(path), refs, proofs)
        print(role, flush=True)
        pages = sorted((snap / "pages").glob("page-*.png")) if role == "empirical" else ()
        row = (team.consult(role, snap, None, root, refs=refs, proofs=proofs, images=pages, resume=resume)
               if mode == "live"
               else agents.ask(role, snap, None, routes[role], images=pages))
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
