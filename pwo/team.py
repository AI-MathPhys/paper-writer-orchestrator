"""Explicit role contracts for the mixed-model paper workflow."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from itertools import zip_longest

from . import agents, embedded, policy, supervision
from .common import Stop, check, nonempty, read, strings, write
from .decision import ACCEPT, PIVOT, audit, validate_proposal
from .formal import fingerprint

FULL_PANEL = ("astra", "neon", "opus")
DUAL_PANEL = ("astra", "opus")
HISTORICAL_PANELS = (("astra", "neon", "fable"), ("astra", "fable"))
TRIO = FULL_PANEL if agents.GEMINI_FULL else DUAL_PANEL
MILESTONE_PANEL = DUAL_PANEL if agents.GEMINI_PAUSED else FULL_PANEL
# Keep a reviewer outside the drafting team.
WRITERS = ("neon", "astra") if agents.GEMINI_FULL else ("astra",)

_exhausted = ContextVar("exhausted_reviewers", default=None)


@contextmanager
def review_session():
    """Don't retry an exhausted reviewer at every wave. A new run tries again."""
    token = _exhausted.set(set())
    try:
        yield
    finally:
        _exhausted.reset(token)


def quota_failure(model, exc):
    return str(exc)==f"{agents.family(model)} stopped (quota exceeded)"


def independent(models, ask):
    """Omit only explicit quota failures, retaining a two-family quorum and attribution."""
    exhausted = _exhausted.get()
    skipped = {m:"quota" for m in models if exhausted and m in exhausted}
    rows = {}
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        jobs = {m:pool.submit(ask,m) for m in models if m not in skipped}
        for model,job in jobs.items():
            try:
                rows[model] = job.result()
            except Stop as exc:
                if not quota_failure(model,exc):
                    raise
                skipped[model]="quota"
                if exhausted is not None:
                    exhausted.add(model)
    if skipped:
        print("[review] quota exhausted · skipped "+", ".join(skipped),flush=True)
        check(len({agents.family(m) for m in rows})>=2,
              "Insufficient independent reviewers after quota exhaustion")
    return rows, skipped


def matches(models, votes, skipped):
    return (set(votes).isdisjoint(skipped) and set(votes)|set(skipped)==set(models)
            and all(reason=="quota" for reason in skipped.values())
            and (not skipped or len({agents.family(m) for m in votes})>=2))


def recorded_panel(rows):
    """Validate the original panel even when the current provider set differs."""
    for panel in (FULL_PANEL, DUAL_PANEL, *HISTORICAL_PANELS):
        if set(rows) == set(panel):
            return panel
    raise Stop("Incomplete or unknown historical review panel")


CONSULTATIONS = ("engineer", "experiment-plan", "literature", "confirmation-review", *agents.PANEL, "risk", "chair")
ROUTES = dict.fromkeys(CONSULTATIONS, TRIO)
ROUTES.update(dict.fromkeys(agents.MILESTONE_REVIEWS, MILESTONE_PANEL))
ROUTES.update(outline="astra", writer=WRITERS,
              section="opus", storyline="astra", reader="astra", alignment="opus",
              math="astra-math", experimenter=agents.IMPLEMENTER, formalizer="opus",
              explorer="astra", triage="opus", intake="astra", polish=agents.IMPLEMENTER, **{
                  "figure-director": "astra", "figure-maker": "astra-max", "figure-reviewer": "astra",
                  "benchmark-code": agents.IMPLEMENTER, "oral-opportunity": "astra"})


def schedule(reduced=False):
    if not reduced:
        return {k: list(v) if isinstance(v, tuple) else v for k, v in ROUTES.items()}
    # Explicit advisory mode leaves non-substitutable assignments intact.
    return {k: v if k in ("math", "figure-maker", "formalizer", "experimenter", "benchmark-code") else "astra"
            for k, v in ROUTES.items()}


def _union(rows, field):
    return list(dict.fromkeys(item for r in rows for item in r[field]))


def review_panel(mode, review):
    # Mixed consultations already run providers in parallel per discipline.
    if mode == "live":
        return {role: review(role) for role in agents.PANEL}
    with ThreadPoolExecutor(max_workers=3) as group:
        return dict(zip(agents.PANEL, group.map(review, agents.PANEL)))


def _priorities(lists):
    # Give each contributor a first choice before taking second choices.
    return list(dict.fromkeys(t for batch in zip_longest(*lists) for t in batch if t))[:3]


def _chair(rows, models=None):
    models = models or TRIO
    dissent = [r for r in rows if r["verdict"] == PIVOT]
    # Require explicit impact judgments on this manuscript. Never manufacture
    # one from the scores, acceptance votes, or an earlier exploration panel.
    tiers = {m:r["tier"] for m,r in zip(models,rows) if "tier" in r}
    impact = {}
    if tiers:
        impact["tier_votes"] = tiers
        if len(tiers) == len(models) and len(tiers) >= 2:
            ordered = sorted(tiers.values(), key=supervision.TIERS.index)
            impact["tier"] = ordered[(len(ordered)-1)//2]
    resolved = {}
    for key, proof in rows[0]["resolved"].items():
        if all(r["resolved"].get(key, {}).get("path") == proof["path"] for r in rows):
            resolved[key] = dict(path=proof["path"], why=" ".join(dict.fromkeys(
                r["resolved"][key]["why"] for r in rows)))
    return dict(verdict=PIVOT if dissent else ACCEPT, **impact,
                votes={m: r["verdict"] for m, r in zip(models, rows)},
                reason="\n".join(f"{m} · {r['reason']}" for m, r in zip(models, rows)),
                tasks=_priorities([r["tasks"] for r in dissent]), resolved=resolved,
                coherence=dict(takeaway=" ".join(dict.fromkeys(r["coherence"]["takeaway"] for r in rows)),
                               edits=_priorities([r["coherence"]["edits"] for r in rows])))


def _panel(role, rows, models=None):
    models = models or ROUTES[role]
    result = dict(min(rows, key=lambda r: r["score"]))
    result["verdict"] = max((r["verdict"] for r in rows), key=("PASS", "BORDERLINE", "REJECT").index)
    result["votes"] = {m: r["verdict"] for m, r in zip(models, rows)}
    for field in ("blockers", "challenges"):
        result[field] = _union(rows, field)
    result["claims"] = [claim for r in rows for claim in r["claims"]]
    if role == "empirical":
        result["pdf_checked"] = all(r.get("pdf_checked") is True for r in rows)
        result["visual"] = "\n".join(f"{m} · {r['visual']}" for m, r in zip(models, rows))
        result["pages"] = {m: r.get("pages") for m, r in zip(models, rows)}
    else:
        field, good = ("citations", "supported") if role == "novelty" else ("proofs", "valid")
        result[field] = {key: next((r[field][key] for r in rows if r[field][key]["status"] != good),
                                   record) for key, record in result[field].items()}
    return result


def consult(role, snap, context, folder, retry=False, *, refs=None, proofs=None, images=(), resume=False):
    """Each reviewer sees the same original packet independently. Keep dissent visible."""
    check(role in CONSULTATIONS, "Unsupported consultation")

    def validate(row):
        if role in agents.PANEL:
            return audit(role, row, refs, proofs)
        if role == "chair":
            row = validate_proposal(row, context["previous"])
            coherence = row["coherence"]
            check(nonempty(coherence["takeaway"]) and strings(coherence["edits"])
                  and len(coherence["edits"]) <= 3, "Missing coherence check")
        elif role == "confirmation-review":
            check(row.get("verdict") in ("SUPPORT", "REPAIR", "REOPEN")
                  and nonempty(row.get("reason")) and strings(row.get("tasks"))
                  and (row["verdict"] == "SUPPORT" or row["tasks"]), "Invalid confirmation review")
        elif role == "risk":
            row = policy.filter_report(row)
            check(all(strings(row.get(k)) for k in ("desk", "reviewer", "blockers"))
                  and nonempty(row.get("assessment")), "Missing final risk assessment")
        elif role == "literature":
            check(set(row["sources"]) == set(refs) and strings(row["gaps"]), "Source omitted")
        else:
            check(nonempty(row["plan"]) and strings(row["gaps"]), "Invalid planning response")
        return row

    def one(model):
        path = folder / "consultations" / role / (model + ".json")
        stamp = path.with_suffix(".sha256")
        # Callers verify the frozen input snapshot before resuming. Never reuse a
        # legacy single-provider aggregate as an individual vote.
        def key(row):
            return fingerprint([role, agents.MODELS[model], context, row])
        if resume and path.is_file() and stamp.is_file():
            try:
                row = read(path)
                if stamp.read_text(encoding="ascii").strip() == key(row):
                    return validate(row)
            except (Stop, KeyError, TypeError, ValueError):
                pass
        options = {"images": images} if images else {}
        row = validate(agents.ask(role, snap, context, model, retry and len(ROUTES[role])<3, **options))
        write(path, row)
        write(stamp, key(row))
        return row

    ballots, skipped = independent(ROUTES[role],one)
    models,rows = tuple(ballots),list(ballots.values())
    extra = {"skipped":skipped} if skipped else {}
    if role in agents.PANEL:
        return dict(_panel(role, rows, models),**extra)
    if role == "chair":
        return dict(_chair(rows,models),**extra)
    if role == "confirmation-review":
        votes = {m: r["verdict"] for m, r in zip(models, rows)}
        return dict(verdict=max(votes.values(), key=("SUPPORT", "REOPEN", "REPAIR").index),
                    votes=votes, tasks=_union(rows, "tasks"), **extra,
                    reason="\n".join(f"{m} · {r['reason']}" for m, r in zip(models, rows)))
    if role == "risk":
        return dict(assessment="\n".join(dict.fromkeys(r["assessment"] for r in rows)),
                    **{k: _union(rows, k) for k in ("desk", "reviewer", "blockers")})
    gaps = list(dict.fromkeys(g for r in rows for g in r["gaps"]))
    if role == "literature":
        return dict(sources={key: [r["sources"][key] for r in rows] for key in refs}, gaps=gaps)
    plan = dict(plan="\n\n".join(r["plan"] for r in rows), gaps=gaps)
    if "public_catalogue" in context:
        for row in rows:
            if isinstance(row.get("public"), dict) and nonempty(row["public"].get("criterion")):
                plan["public"] = row["public"]
                break
    return plan


def risk(snap, folder, retry=False, resume=False):
    path = folder / "reviews/risk.json"
    article = (snap / "paper/main.tex").read_text(encoding="utf-8")
    context = dict(manuscript=policy.review_text(embedded.prose(article)), layout=read(snap / "paper/layout.json")
                   if (snap / "paper/layout.json").exists() else read(snap / "sources.json")["layout"])
    row = consult("risk", snap, context, folder, retry, resume=resume)
    write(path, row)
    return row


def plan_execution(root, cfg, retry=False, target=None):
    commands = cfg.get("experiment_commands", [])
    check(commands and all(strings(c) and c for c in commands), "Register experiment commands first")
    folder = root / "experiment-work"
    packet = dict(brief=cfg["brief"], limitations=cfg["limitations"], metrics=cfg["metrics"],
                  experiments=list(range(len(commands))), selected_story_test=target)
    plans = consult("experiment-plan", folder, packet, folder, retry)
    # The operator owns every command. Only non-secret descriptions enter the model prompt.
    descriptions = cfg.get("experiment_descriptions", [])
    check(strings(descriptions) and len(descriptions) == len(commands),
          "Supply one non-secret experiment description per registered command")
    row = agents.ask("experimenter", folder, dict(packet, plans=plans, descriptions=descriptions),
                     ROUTES["experimenter"], retry)
    write(folder / "implementation.json", row)
    chosen = row["run"]
    check(isinstance(chosen, list) and chosen and all(type(i) is int and 0 <= i < len(commands)
          for i in chosen) and len(set(chosen)) == len(chosen) and nonempty(row["rationale"])
          and isinstance(row["implementation"], str), "No executable registered experiment selected")
    return dict(cfg, experiment_commands=[commands[i] for i in chosen])
