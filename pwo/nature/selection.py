"""Persistent scientific ambition and independent journal-fit decisions."""
from .. import agents
from ..common import check, nonempty, strings, write
from ..formal import fingerprint
from ..mathphys.engine import parallel

FLAGSHIP = "Nature"
FLOOR = "Nature Communications"
QUANTUM = "npj Quantum Information"
SPECIALTIES = {
    "Nature Computational Science": "A computational advance changes a scientific investigation.",
    "Nature Machine Intelligence": "A general advance in learning, AI, robotics or intelligent systems.",
    "Nature Physics": "A physical mechanism, law, phase or observable with significance for physicists.",
    "Nature Methods": "A broadly useful research technique for the life sciences.",
    "Nature Materials": "New material behaviour or design principles.",
    "Nature Electronics": "Device or electronic system advances.",
    "Nature Photonics": "Light, optical systems and photonic technologies.",
    "Nature Nanotechnology": "A nanoscale mechanism or technology.",
    "Nature Astronomy": "A discovery or capability for astronomy and astrophysics.",
    "Nature Energy": "A substantive advance for energy production, storage or use.",
    "Nature Climate Change": "A new understanding of climate change, impacts or responses.",
    "Nature Sustainability": "Consequential science of sustainable systems.",
    "Nature Chemistry": "A chemical principle, transformation or capability.",
    "Nature Neuroscience": "An advance in understanding nervous systems.",
    "Nature Biotechnology": "A major biotechnology advance.",
    "Nature Biomedical Engineering": "A consequential biomedical engineering advance.",
    "Nature Geoscience": "An advance in Earth sciences.",
}
VENUES = {FLAGSHIP:"Cross-disciplinary discovery that changes understanding beyond its home field.",
          **SPECIALTIES, FLOOR:"Important advance of broad interest within a specialist field.",
          QUANTUM:"Quantum information, algorithms, foundations, devices or quantum protocols at the core."}


def level(venue):
    check(venue in VENUES, "Outside the approved Nature Portfolio shortlist")
    return 3 if venue == FLAGSHIP else 1 if venue == FLOOR else 2


def validate(vote, anchors):
    for field in ("fit", "potential"):
        level(vote[field])
    check(type(vote["quantum_heavy"]) is bool and type(vote["ready"]) is bool and
          all(nonempty(vote[k]) for k in ("why", "advance", "test", "falsifier", "scope")),
          "Explain the venue, ambitious claim, test and boundary")
    if vote["quantum_heavy"]:
        check(vote["fit"] == vote["potential"] == QUANTUM, "Use the dedicated quantum route")
    else:
        check(QUANTUM not in (vote["fit"], vote["potential"]) and level(vote["potential"]) >= level(vote["fit"]),
              "The achievable target cannot be lower than current fit")
    check(vote["limit"] in ("OPEN", "FALSIFIED", "SCOPE_BOUNDARY") and strings(vote["anchors"])
          and set(vote["anchors"]) <= anchors.keys(), "Unverified reason for changing scientific scope")
    return vote


def decide(votes, previous, anchors, *, independent=True):
    """Compare against the highest live opportunity. Time, cost and effort have no vote."""
    check(set(votes) == {"editor", "challenger", "specialist"}, "Need all three venue assessments")
    rows = [validate(votes[k], anchors) for k in ("editor", "challenger", "specialist")]
    old = previous.get("target")
    signatures = {k:fingerprint(v) for k,v in anchors.items()}
    guard = []
    quantum = sum(v["quantum_heavy"] for v in rows)
    if quantum in (1, 2):
        guard.append("Resolve whether the principal contribution is quantum information.")
    pool = [v for v in rows if v["quantum_heavy"] == (quantum == 3)] or rows
    candidates = [v["potential"] for v in pool]
    proposed = max(candidates, key=lambda j: (level(j), candidates.count(j), j == old))
    target = proposed
    justification = "Highest plausible target, with specialist ties resolved by fit votes."
    if old and old != proposed:
        if proposed == QUANTUM or (old == QUANTUM and level(proposed) >= level(old)):
            if quantum in (1, 2):
                target = old
            else:
                justification = "Unanimous reassessment of the central quantum contribution."
        elif level(proposed) < level(old):
            common = set.intersection(*(set(v["anchors"]) for v in rows))
            known = set(previous.get("evidence", {}).values())
            fresh = sorted(k for k in common if signatures[k] not in known)
            if (independent and not quantum and len(set(candidates)) == 1 and fresh and
                    all(v["limit"] in ("FALSIFIED", "SCOPE_BOUNDARY") for v in rows)):
                justification = "Independent scientific reassessment based on " + ", ".join(fresh)
            else:
                target = old
                guard.append("Preserve the higher target until new evidence rules out its scientific premise.")
        elif level(proposed) == level(old) and candidates.count(proposed) < 2:
            target = old
    if any(not v["ready"] or v["fit"] != target or v["potential"] != target for v in rows):
        guard.append("The reviewers have not all established the scientific case for this target.")
    if not anchors or not all(v["anchors"] for v in rows):
        guard.append("Collect evidence before advancing to a manuscript.")
    return dict(target=target, previous=old, proposed=proposed, justification=justification, guards=guard,
                opportunity=votes if target != old else previous.get("opportunity",votes),
                ready=not guard, evidence=signatures if target != old else previous.get("evidence", signatures),
                votes=votes, next_tests=list(dict.fromkeys(v["test"] for v in rows)))


def evaluate(session, packet, previous, anchors, folder):
    models = {"editor":"astra", "challenger":"fable", "specialist":agents.IMPLEMENTER}
    if session.mode == "codex-only":
        models = dict.fromkeys(models, "astra")
    def assess(lens):
        provider = models[lens]
        data = dict(packet, lens=lens, journals=VENUES, current_target=previous.get("target"),
                    original_case=previous.get("opportunity"),
                    eligible_anchors=sorted(anchors))
        return session.ask("selection", data, model=provider)
    # Two perspectives from one provider cannot authorize lowering the target.
    independent = len({agents.family(m) for m in models.values()}) == len(models)
    decision = decide(parallel(models, assess), previous, anchors,
                      independent=session.mode == "example" or independent)
    if session.mode != "example":
        decision["review_models"] = models
    old, target = previous.get("target"), decision["target"]
    if target != QUANTUM and (target == FLOOR or (old and level(target)<level(old))) and not any(
            v["quantum_heavy"] for v in decision["votes"].values()):
        review = session.ask("ceiling",dict(packet, original_case=previous.get("opportunity"),
                             proposed_decision=decision, journals={k:v for k,v in VENUES.items() if k!=QUANTUM}),
                             model="astra")
        higher = review["target"]
        check(higher != QUANTUM and level(higher)>=level(target) and nonempty(review["why"])
              and nonempty(review["test"]), "Invalid scientific ceiling review")
        decision["ceiling"] = review
        if higher != target:
            keep_old = old and level(old)>=level(higher)
            decision.update(target=old if keep_old else higher, ready=False, justification=review["why"],
                            opportunity=previous["opportunity"] if keep_old else review,
                            evidence=previous["evidence"] if keep_old else decision["evidence"])
            decision["guards"].append("Resolve the higher-impact opportunity before drafting.")
            decision["next_tests"].insert(0,review["test"])
    write(folder / "selection.json", decision)
    lines = ["# " + decision["target"], "", decision["justification"], "",
             *["- " + g for g in decision["guards"]], ""]
    if "review_models" in decision:
        lines.extend(["Review assignments · " + ", ".join(f"{k} ({v})" for k,v in models.items()), ""])
    if "ceiling" in decision:
        lines.extend(["## Scientific ceiling", "", review["why"], "", review["test"], ""])
    for lens, row in decision["votes"].items():
        lines.extend(["## " + lens.title(), "", f"Current fit · {row['fit']}  ",
                      f"Potential · {row['potential']}", "", row["why"], "", row["advance"], "",
                      "**Next test**  " + row["test"], "", "**Falsifier**  " + row["falsifier"],
                      "", row["scope"], ""])
    write(folder / "selection.md", "\n".join(lines))
    return decision
