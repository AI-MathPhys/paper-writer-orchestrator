"""Screen the research question before spending a writing or review cycle."""
import hashlib
import json

from . import agents, evidence
from .common import check, manifest, nonempty, read, strings, write


def fingerprint(root, config, mode, prior):
    data = [config, manifest(root / "inputs"), mode, prior,
            *(manifest(agents.SKILLS / ("paper-" + r)) for r in ("explorer", "triage"))]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def fixture(role, packet):
    if role == "explorer":
        new = packet["new"]
        return dict(question="How costly is certification at depth ten?",
                    claim="Both leading policies certify every campaign at different mean costs.",
                    insight="Count and evaluation cost answer different questions.",
                    rival="Graph structure alone might explain the cost gap.",
                    adverse="This excerpt cannot isolate that effect.",
                    update="A third policy rarely certifies." if new else "Compare policy means.",
                    anchors=["joint", "leaf", "completed_joint", "completed_leaf"] + ([new] if new else []))
    return dict(verdict="ADVANCE" if packet["new"] else "EXPLORE",
                reason="An attributed descriptive example is feasible.",
                challenge="Do the other policies also certify every run?",
                next_test="Compare campaigns with matched structure.",
                reversal="A tie in cost would remove the contrast.",
                lead="" if packet["new"] else "marginal")


def validate(row, keys, extra, limit):
    check(isinstance(row, dict) and set(row) == set(keys) | set(extra) and
          all(nonempty(row[k]) for k in keys) and
          sum(len(row[k].split()) for k in keys) <= limit, "Invalid or overlong exploration reply")


def screen(root, config, mode, providers, prior, rounds=3, retry=False):
    check(1 <= rounds <= 8, "Choose 1 to 8 exploration rounds")
    cfg = config.get("exploration", {})
    head = cfg.get("headline", list(config["metrics"]))
    leads = cfg.get("leads", {})
    check(strings(head) and head and set(head) <= config["metrics"].keys()
          and not set(leads).intersection(config["metrics"]), "Invalid exploration measurements")
    folder = root / "exploration"
    key = fingerprint(root, config, mode, prior)
    path = folder / key / "rounds.json"
    history = read(path) if path.exists() else []
    specs = {k: config["metrics"][k] for k in head}
    for entry in history:
        if entry["new"]:
            specs[entry["new"]] = leads[entry["new"]]
    for _ in range(rounds):
        previous = history[-1] if history else {}
        if previous and previous["verdict"] != "EXPLORE":
            break
        new = previous["review"]["lead"] if previous else ""
        if new:
            specs[new] = leads[new]
        metrics = evidence.extract(root / "inputs", specs)
        selectors = {json.dumps({k: row.get(k) for k in ("file", "where", "column", "pointer")},
                                sort_keys=True) for row in metrics.values()}
        check(len(selectors) == len(metrics), "Repeated evidence selector")
        packet = dict(brief=config["brief"], limitations=config["limitations"], prior=prior,
                      context=cfg.get("context", ""),
                      references={k: v["title"] for k, v in config["references"].items()},
                      results={k: [row["label"], row["raw"]] for k, row in metrics.items()},
                      new=new, available={k: v["label"] for k, v in leads.items() if k not in specs},
                      previous={k: previous[k] for k in ("brief", "review") if previous})

        def ask(role):
            print(f"[{root.name}/explore {len(history)+1}] {role}", flush=True)
            if mode == "fixture":
                return fixture(role, packet)
            return agents.ask(role, folder, packet, providers[role], retry)

        brief = ask("explorer")
        validate(brief, ("question", "claim", "insight", "rival", "adverse", "update"), ["anchors"], 180)
        anchors = brief["anchors"]
        check(strings(anchors) and anchors and set(anchors) <= metrics.keys()
              and (not new or new in anchors), "Ungrounded exploration")
        packet["brief_to_challenge"] = brief
        review = ask("triage")
        validate(review, ("reason", "challenge", "next_test", "reversal"), ["verdict", "lead"], 130)
        verdict, lead = review["verdict"], review["lead"]
        check(verdict in {"ADVANCE", "EXPLORE", "PIVOT", "NEEDS_EVIDENCE"}
              and isinstance(lead, str) and (lead == "" or lead in packet["available"]),
              "Invalid verdict or repeated lead")
        if verdict == "ADVANCE" and not history and packet["available"]:
            verdict = "EXPLORE"
        if verdict == "EXPLORE" and not lead:
            verdict = "NEEDS_EVIDENCE"
        if verdict == "ADVANCE" and mode != "fixture" and prior.get("unchanged"):
            verdict = "NEEDS_EVIDENCE"
            review = dict(review, reason="The last scientific panel still has open blockers and "
                          "none of its registered evidence files changed. " + review["reason"])
        check(key == fingerprint(root, config, mode, prior), "Exploration inputs changed")
        history.append(dict(brief=brief, review=review, verdict=verdict, new=new, results=metrics))
        write(path, history)
    last = history[-1]
    verdict = last["verdict"]
    result = dict(mode=mode, verdict=verdict, tag="exploration", rounds=len(history),
                  fingerprint=key, brief=last["brief"], review=last["review"],
                  results={k: [v["label"], v["raw"]] for k, v in last["results"].items()})
    write(folder / "latest.json", result)
    lines = [f"# {verdict} · {mode}", "", f"[Evidence and decisions]({key}/rounds.json)"]
    for i, row in enumerate(history, 1):
        b, r = row["brief"], row["review"]
        lines.extend(["", f"## Round {i} · {row['verdict']}", "", b["question"], "", b["claim"],
                      b["insight"], "", "**Competing explanation**  ", b["rival"], b["adverse"],
                      "", b["update"], "", "**Decision**  ", r["reason"], r["challenge"],
                      "", "**Decisive test**  ", r["next_test"], r["reversal"], "",
                      "Evidence · " + ", ".join(f"{k} = {row['results'][k]['display']}" for k in b["anchors"])])
    write(folder / "brief.md", "\n".join(lines) + "\n")
    return result
