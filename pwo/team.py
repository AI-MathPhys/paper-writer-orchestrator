"""Explicit role contracts for the mixed-model paper workflow."""
from concurrent.futures import ThreadPoolExecutor

from . import agents, embedded, policy
from .common import check, nonempty, read, strings, write
from .decision import audit

TRIO = ("astra", "neon", "fable")
ROUTES = dict(engineer="astra", outline="astra", literature="astra", writer="neon",
              novelty="fable", theory="fable", empirical="fable", chair="fable",
              section="fable", storyline="astra", reader="astra", alignment="fable",
              math="astra-math", experimenter="neon", formalizer="fable", risk="fable",
              explorer="astra", triage="fable", revision="astra", intake="astra", polish="neon", **{
                  "figure-director": "astra", "figure-maker": "astra-max", "figure-reviewer": "astra",
                  "benchmark-code": "neon", "confirmation-review": "fable"})


def schedule(reduced=False):
    if not reduced:
        return ROUTES.copy()
    # Explicit advisory mode leaves the four non-substitutable assignments intact.
    return {k: v if k in ("math", "figure-maker", "formalizer", "experimenter", "benchmark-code") else "astra"
            for k, v in ROUTES.items()}


def consult(role, snap, context, folder, retry=False, *, refs=None, proofs=None):
    """All three see the same original packet independently. Keep dissent visible."""
    check(role in ("engineer", "experiment-plan", "literature", "novelty"), "Unsupported consultation")

    def one(model):
        row = agents.ask(role, snap, context, model, retry)
        if role == "novelty":
            row = audit(role, row, refs, proofs)
        elif role == "literature":
            check(set(row["sources"]) == set(refs) and strings(row["gaps"]), "Source omitted")
        else:
            check(nonempty(row["plan"]) and strings(row["gaps"]), "Invalid planning response")
        write(folder / "consultations" / role / (model + ".json"), row)
        return row

    with ThreadPoolExecutor(max_workers=3) as group:
        rows = list(group.map(one, TRIO))
    if role == "novelty":
        # One conservative vote in the original three-discipline panel.
        result = dict(min(rows, key=lambda r: r["score"]))
        result["verdict"] = max((r["verdict"] for r in rows),
                                key=("PASS", "BORDERLINE", "REJECT").index)
        for field in ("blockers", "challenges"):
            result[field] = list(dict.fromkeys(item for r in rows for item in r[field]))
        result["citations"] = {key: next((r["citations"][key] for r in rows
                               if r["citations"][key]["status"] != "supported"),
                               result["citations"][key]) for key in refs}
        result["claims"] = [claim for r in rows for claim in r["claims"]]
        return result
    gaps = list(dict.fromkeys(g for r in rows for g in r["gaps"]))
    if role == "literature":
        return dict(sources={key: [r["sources"][key] for r in rows] for key in refs}, gaps=gaps)
    return dict(plan="\n\n".join(r["plan"] for r in rows), gaps=gaps)


def risk(snap, folder, retry=False, resume=False):
    path = folder / "reviews/risk.json"
    if resume and path.exists():
        row = read(path)
    else:
        article = (snap / "paper/main.tex").read_text(encoding="utf-8")
        context = dict(manuscript=policy.review_text(embedded.prose(article)), layout=read(snap / "paper/layout.json")
                       if (snap / "paper/layout.json").exists() else read(snap / "sources.json")["layout"])
        row = agents.ask("risk", snap, context, ROUTES["risk"], retry)
    row = policy.filter_report(row)
    check(all(strings(row.get(k)) for k in ("desk", "reviewer", "blockers"))
          and nonempty(row.get("assessment")), "Missing final risk assessment")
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
