"""Frozen matched comparisons, with explicit replication units and no optional stopping."""
from itertools import product
from math import comb, floor, isfinite, log10
from statistics import mean, stdev

from .common import check, nonempty, slug, strings

FIELDS = ("task", "dataset", "source", "metric", "direction", "target", "margin")


def methods(plan):
    return [plan["method"], *plan["baselines"], *plan["ablations"]]


COMPARISON_FIELDS = ("inputs", "supervision", "training_pool", "pretraining", "fine_tuning",
                     "budget", "split_unit", "leakage", "metric", "source", "basis", "rationale")


def comparison_records(records, plan=None):
    """Bind comparability to each benchmark, including the proposed method and each ablation."""
    check(isinstance(records,dict) and records, "Supply comparison records by benchmark")
    if plan:
        check(records.keys()==plan["benchmarks"].keys(), "Cover every benchmark in comparisons")
    for key, rows in records.items():
        slug(key)
        check(isinstance(rows,dict) and len(rows)>=2, "Include the proposed method and comparators")
        if plan:
            check(set(rows)==set(methods(plan)), "Record every method, baseline and ablation")
        for name, row in rows.items():
            slug(name)
            check(isinstance(row,dict) and set(row)==set(COMPARISON_FIELDS)
                  and all(nonempty(row[f]) for f in COMPARISON_FIELDS)
                  and row["basis"] in ("proposed","matched","context"),
                  f"Explain inputs, training stages, budgets, split, leakage, source and comparison basis for {name}")
        ref = [m for m, row in rows.items() if row["basis"]=="proposed"]
        check(len(ref)==1 and (not plan or ref==[plan["method"]]), "Identify the proposed method once")
        primary = rows[ref[0]]
        if plan:
            task = plan["benchmarks"][key]
            check(all(row["metric"]==task["metric"] for row in rows.values()),
                  "Use the registered metric for every score in a benchmark")
            check(not task["target"] or rows[task["target"]]["basis"]=="matched",
                  "A context-only method cannot be the primary comparator")
        for name, row in rows.items():
            if row["basis"]=="matched":
                check(all(row[k]==primary[k] for k in ("metric","split_unit","inputs","budget","training_pool","supervision")),
                      f"{name} uses different inputs, budget, training pool, supervision, split units or metric. Mark as context only.")
    return records


def matched(plan, key, name):
    return ("comparisons" not in plan or plan["comparisons"][key][name]["basis"]=="matched")


def validate(plan):
    check(isinstance(plan, dict) and set(plan)-{"comparisons"} == {
        "method", "baselines", "ablations", "ablation_reason", "benchmarks", "seeds", "splits",
        "unit", "inference", "rationale", "controls"}, "Incomplete benchmark protocol")
    check(strings(plan["baselines"]) and plan["baselines"] and strings(plan["ablations"]) and
          isinstance(plan["ablation_reason"], str) and (plan["ablations"] or nonempty(plan["ablation_reason"])),
          "Register baselines and ablations or explain why an ablation does not apply")
    names = [slug(name) for name in methods(plan)]
    check(len(names) == len(set(names)), "Method names must be distinct")
    seeds, splits = plan["seeds"], plan["splits"]
    check(isinstance(seeds, list) and seeds and all(type(s) is int and s >= 0 for s in seeds)
          and strings(splits) and splits and len(set(seeds)) == len(seeds) and len(set(splits)) == len(splits),
          "Use distinct seeds and split IDs")
    for split in splits:
        slug(split)
    check(plan["unit"] in ("seed", "split") and plan["inference"] in ("descriptive", "paired-sign")
          and nonempty(plan["rationale"]) and nonempty(plan["controls"]),
          "Define replication units, independence assumptions and matching controls")
    units = len(seeds if plan["unit"] == "seed" else splits)
    check(plan["inference"] == "descriptive" or units >= 2,
          "Paired inference requires repeated independent units")
    benchmarks = plan["benchmarks"]
    check(isinstance(benchmarks, dict) and benchmarks, "Register at least one benchmark")
    targets = []
    for name, spec in benchmarks.items():
        slug(name)
        check(isinstance(spec, dict) and set(spec) == set(FIELDS)
              and all(nonempty(spec[k]) for k in ("task", "dataset", "source", "metric"))
              and spec["direction"] in ("higher", "lower")
              and spec["target"] in ["", *names[1:]]
              and type(spec["margin"]) in (int, float) and isfinite(spec["margin"]) and spec["margin"] >= 0,
              "Specify a valid benchmark, metric, target method and practical margin")
        if spec["target"]:
            targets.append(name)
    check(targets, "Prespecify a primary comparison for at least one benchmark")
    if "comparisons" in plan:
        comparison_records(plan["comparisons"],plan)
    return plan


def grid(plan):
    for index, (name, split, seed) in enumerate(product(sorted(plan["benchmarks"]), plan["splits"], plan["seeds"])):
        yield dict(id=f"job-{index:05d}", benchmark=name, split=split, seed=seed)


def attainable(plan):
    """Even unanimous signs must be able to clear the first Holm cutoff."""
    units = len(plan["seeds"] if plan["unit"] == "seed" else plan["splits"])
    family = sum(matched(plan,key,name) for key in plan["benchmarks"] for name in methods(plan)[1:])
    return plan["inference"] == "descriptive" or 40 * family <= 2 ** units


def validate_result(row, job, plan):
    check(isinstance(row, dict) and row.get("job") == job and set(row) == {"job", "scores"}
          and type(row["job"]["seed"]) is int, "Wrong benchmark, split or seed")
    scores = row["scores"]
    check(isinstance(scores, dict) and set(scores) == set(methods(plan))
          and all(type(n) in (int, float) and isfinite(n) for n in scores.values()),
          "Every matched job needs a finite score for every method, baseline and ablation")


def _sign(differences):
    wins = sum(d > 0 for d in differences)
    losses = sum(d < 0 for d in differences)
    n = wins + losses
    tail = sum(comb(n, k) for k in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / (1 << n))


def analyze(plan, records):
    validate(plan)
    jobs = list(grid(plan))
    check(len(records) == len(jobs), "Incomplete benchmark matrix")
    grouped = {name: {} for name in plan["benchmarks"]}
    for job, row in zip(jobs, records):
        validate_result(row, job, plan)
        grouped[job["benchmark"]].setdefault(job[plan["unit"]], []).append(row["scores"])
    summary, tests = {}, []
    for key, spec in plan["benchmarks"].items():
        units = list(grouped[key].values())
        values = {name: [mean(r[name] for r in group) for group in units] for name in methods(plan)}
        comparisons = {}
        for name in methods(plan)[1:]:
            if not matched(plan, key, name):
                continue
            polarity = 1 if spec["direction"] == "higher" else -1
            diffs = [polarity * (x - y) for x, y in zip(values[plan["method"]], values[name])]
            contrast = dict(gain=mean(diffs), sd=stdev(diffs) if len(diffs) > 1 else None,
                            wins=sum(x > 0 for x in diffs), losses=sum(x < 0 for x in diffs),
                            ties=diffs.count(0))
            if plan["inference"] == "paired-sign":
                contrast["p"] = _sign(diffs)
                tests.append(contrast)
            comparisons[name] = contrast
        summary[key] = dict(units=len(units), means={k: mean(v) for k, v in values.items()},
                            comparisons=comparisons)
    # One Holm family spans every benchmark and every comparator, including ablations.
    adjusted = 0.0
    for i, contrast in enumerate(sorted(tests, key=lambda c: c["p"])):
        adjusted = max(adjusted, min(1.0, (len(tests) - i) * contrast["p"]))
        contrast["holm"] = adjusted
    issues = []
    for name, spec in plan["benchmarks"].items():
        if spec["target"]:
            comparison = summary[name]["comparisons"][spec["target"]]
            if comparison["gain"] <= spec["margin"]:
                issues.append(f"{name} did not exceed the prespecified practical margin.")
            elif "holm" in comparison and (comparison["holm"] > 0.05 or
                                          comparison["wins"] <= comparison["losses"]):
                issues.append(f"{name} lacks consistent directional evidence after Holm adjustment.")
    return dict(benchmarks=summary, issues=issues, jobs=len(jobs))


def measures(plan, summary):
    """Return ledger-ready numbers and labels, without copying research plans into the paper."""
    numbers, specs, keys = {}, {}, {}

    def bind(key, value, label):
        slug(key)
        numbers[key] = value
        digits = max(4, 2 - floor(log10(abs(value)))) if value else 4
        specs[key] = dict(file="confirmation.json", pointer="/" + key,
                          digits=0 if type(value) is int else min(12, digits), label=label)

    for i, (benchmark, result) in enumerate(sorted(summary["benchmarks"].items())):
        spec = plan["benchmarks"][benchmark]
        title = f"{benchmark} {spec['metric']}"
        prefix = f"confirm_{i}"
        keys[benchmark] = {}
        bind(prefix + "_units", result["units"], f"{title} paired units ({plan['unit']})")
        for j, (method, value) in enumerate(result["means"].items()):
            key = f"{prefix}_{j}"
            keys[benchmark][method] = key
            bind(key, value, f"{title} mean for {method}")
            if j and matched(plan,benchmark,method):
                names = dict(gain="mean gain", sd="paired gain SD", p="two-sided sign test p",
                             holm="Holm adjusted p", wins="wins", losses="losses", ties="ties")
                for stat, number in result["comparisons"][method].items():
                    if number is not None:
                        bind(f"{key}_{stat}", number,
                             f"{title} {plan['method']} vs {method} {names[stat]}")
    return numbers, specs, keys


def tables(plan, summary):
    """Generate narrow appendix tables while retaining all secondary comparisons."""
    _, specs, ids = measures(plan, summary)
    out = []
    for i, name in enumerate(sorted(ids)):
        info = plan["benchmarks"][name]
        method = plan["method"].replace("_", " ")
        title = f"{info['task']} ({info['dataset']})."
        means, tests = {}, {}
        infer = plan["inference"] == "paired-sign"
        for m, k in ids[name].items():
            label = m.replace("_", " ")
            means[label] = [k, *(f"{k}_{stat}" if f"{k}_{stat}" in specs else None for stat in ("gain", "sd")),
                            f"confirm_{i}_units"]
            if m != plan["method"] and not matched(plan,name,m):
                means[label+" (context only)"] = means.pop(label)
            elif m != plan["method"]:
                tests[label] = [dict(counts=[f"{k}_{stat}" for stat in ("wins", "losses", "ties")])]
                if infer:
                    tests[label] += [k + "_p", k + "_holm"]
        caption = (f"{title} Mean {info['metric']} by method. Positive gains favor {method}. "
                   f"SD describes the paired gains across units grouped by {plan['unit']}.")
        if any(not matched(plan,name,m) for m in methods(plan)[1:]):
            caption += " Context-only scores are descriptive and excluded from matched contrasts."
        qualifier = "matched " if "comparisons" in plan else ""
        comparison = f"{title} Wins, losses and ties for {method} against each {qualifier}alternative."
        if infer:
            family = "matched comparisons" if "comparisons" in plan else "full suite"
            comparison += f" Two-sided sign tests omit ties. Holm adjustment covers the {family}."
        groups = [(["Method", "Mean", "Gain", "SD", "Units"], means, caption),
                  (["Comparator", "W/L/T"] + (["Raw p", "Holm p"] if infer else []), tests, comparison)]
        for columns, rows, text in groups:
            for start in range(0, len(rows), 12):
                out.append(dict(columns=columns, rows=dict(list(rows.items())[start:start + 12]), caption=text))
    return out
