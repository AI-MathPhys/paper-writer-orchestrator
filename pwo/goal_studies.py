"""Evidence checks for imported manuscripts. Only schemas and aggregate results enter prompts."""
import math
import re

from .common import Stop, check, digest, nonempty, read, write
from .mathphys.research import numerical


def load(path):
    if path is None:
        return {}, {}
    check(path.is_file() and path.stat().st_size <= 12_000_000, "Supply a small local numeric JSON study")
    spec = read(path)
    check(isinstance(spec, dict) and 0 < len(spec) <= 16, "Expected named study tables")
    data, schema = {}, {}
    for name, table in spec.items():
        check(re.fullmatch("[a-z][a-z0-9_]{0,63}", name) and isinstance(table, dict), "Invalid table")
        rows, description = table.get("rows"), table.get("description")
        check(nonempty(description) and len(description) <= 2400 and isinstance(rows, list) and rows
              and isinstance(rows[0], dict) and rows[0], "Missing study rows or description")
        columns = list(rows[0])
        check(all(re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,79}", c) for c in columns)
              and all(isinstance(r, dict) and r.keys() == rows[0].keys()
                      and all(x is None or (type(x) in (int, float) and abs(x) < 1e100 and math.isfinite(x))
                              for x in r.values()) for r in rows), "Use rectangular numeric rows with nulls")
        schema[name] = dict(description=description, columns=columns, count=len(rows))
        data[name] = rows
    return data, dict(tables=schema, sha256=digest(path))


DESIGN = """
Execute only the selected test. Return JSON {method:"numerical",n:integer from 2 to 512,
metrics:{lowercase_key:"meaning and units"},source:"JavaScript function run({n,seed,rng,normal,data}) {...}",
design:"estimand, split, baseline, assumptions, units and uncertainty"}.
Use 1 to 12 metrics. Return exactly n objects with exactly those numeric finite keys. The deterministic
V8 guest has no libraries, files, network or Math.random. rng() is uniform. normal() is Gaussian.
data is an object of arrays of row objects keyed by table name. Check null explicitly.
Only compute aggregate scientific estimates. Never emit row values, IDs, payloads or individual results.
Preserve held-out splits. Do not tune or invent proxies silently. No test-set fitting. For deterministic
statistics return the same aggregate in each row. Report uncertainty at the independent sampling unit,
never treat repeated calculations as observations. For bootstrap inference return one aggregate per
resampled dataset and a separate constant original estimate. For n >= 100 the reviewer receives
the 2.5th, 50th and 97.5th percentiles and fraction positive for each varying metric.
If impossible return {method:"blocked",reason:"..."}.
"""


def investigate(ask, packet, plan, folder, data, critic, track):
    case = dict(packet, test=plan)
    if plan["method"] == "analysis":
        author = "astra-math" if track == "mathematical-physics" else "astra"
        work = ask(author, "investigator", """Resolve the stated question on the available evidence.
Give a complete derivation or explicit counterexample with assumptions and falsification conditions.
Do not simulate missing observations or promote a proposal to evidence. Return JSON
{argument:"detailed derivation or evidence audit",limitations:"...",conclusion:"..."}.""", case)
        check(all(nonempty(work.get(k)) for k in ("argument", "limitations", "conclusion")), "Incomplete analysis")
        write(folder/"theory.json", work)
    else:
        fix = {}
        for attempt in range(2):
            job = ask("astra", "study-code", DESIGN, dict(case, **fix))
            if job.get("method") == "blocked":
                check(nonempty(job.get("reason")), "Missing study blocker")
                return dict(status="BLOCKED", finding=job["reason"])
            try:
                check(job.get("method") == "numerical" and nonempty(job.get("design"))
                      and all(k in job for k in ("metrics", "source", "n")), "Missing numerical design")
                obs = numerical(job, folder/f"attempt-{attempt+1}", data=data or None)
                work = dict(design=job, aggregates=obs)
                break
            except Stop as exc:
                fix = dict(previous=job, error=str(exc))
        else:
            return dict(status="BLOCKED", finding="Both isolated executions failed. " + fix["error"])
    audit = ask(critic, "study-audit", """Independently check the actual work against the frozen criterion.
Audit code, uncertainty, inference units, leakage and unsupported assumptions or reconstruct the proof.
Use draw_summary only for the matching design. Distinguish empirical bootstrap percentiles from
Monte Carlo uncertainty of the mean. Report the original estimate separately from bootstrap draws.
State exactly what was learned, with effect sizes or counterexample and limitations. Preserve adverse results.
Use SUPPORTED, REFUTED, INCONCLUSIVE or INVALID. A simulation cannot verify a theorem or empirical transfer.
Give a feasible next action or explain the constraint. Return JSON {status:"...",finding:"...",next:"..."}.""",
                dict(case, work=work))
    check(audit.get("status") in ("SUPPORTED", "REFUTED", "INCONCLUSIVE", "INVALID")
          and nonempty(audit.get("finding")) and nonempty(audit.get("next")), "Invalid independent study audit")
    write(folder/"review.json", audit)
    return audit
