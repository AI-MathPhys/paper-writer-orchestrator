"""Execute numerical JavaScript in a disposable process and aggregate raw replicates."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from .common import Stop, check, digest

WORKER = Path(__file__).with_name("_isolate.py")


def engine():
    import importlib.metadata
    package = importlib.util.find_spec("py_mini_racer")
    check(package is not None and package.origin, "Install mini-racer and psutil from requirements.txt")
    package_dir = Path(package.origin).resolve().parent
    return package_dir.parent, dict(worker=digest(WORKER), version=importlib.metadata.version("mini-racer"),
                                    aggregation=digest(Path(__file__)))


def _unique(items):
    obj = dict(items)
    check(len(obj) == len(items), "Duplicate output field")
    return obj


def execute(source, n, seed, data=None, seconds=90):
    import psutil
    package, _ = engine()
    job = dict(source=source, job=dict(n=n, seed=seed, data=data), seconds=seconds)
    payload = json.dumps(job, allow_nan=False, separators=(",", ":")).encode()
    with tempfile.TemporaryDirectory(prefix="pwo-isolate-") as tmp:
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        env.update(TMP=tmp, TEMP=tmp, TMPDIR=tmp)
        command = [sys.executable, "-I", "-S", "-B", str(WORKER.resolve()), str(package)]
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              cwd=tmp, env=env) as proc, ThreadPoolExecutor(max_workers=1) as pool:
            # Concurrent I/O prevents deadlocks on large data and on Windows.
            end = time.monotonic() + seconds + 6
            pipes = pool.submit(proc.communicate, payload)
            try:
                while True:
                    try:
                        stdout, stderr = pipes.result(timeout=0.05)
                        break
                    except TimeoutError:
                        check(time.monotonic() < end, "Guest exceeded wall-clock limit")
                        try:
                            rss = psutil.Process(proc.pid).memory_info().rss
                        except psutil.NoSuchProcess:
                            continue
                        check(rss <= 512 * 1024**2, "Guest exceeded process memory limit")
            finally:
                if proc.poll() is None:
                    proc.kill()
    if proc.returncode:
        kind = stderr.decode("ascii", errors="ignore").strip()
        if kind not in ("JSTimeoutException", "JSOOMException", "JSParseException", "JSEvalException", "ValueError"):
            kind = "worker failure"
        raise Stop("Numerical isolate stopped: " + kind)
    try:
        return json.loads(stdout, object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise Stop("Expected JSON rows from guest") from exc


def binomial_upper(hits, n):
    """One-sided 95% Clopper–Pearson limit by inversion, including a zero-event column."""
    if hits == n:
        return 1.0
    if hits == 0:
        return -math.expm1(math.log(.05) / n)
    coeff = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
             for i in range(hits + 1)]
    low, high = hits / n, 1.
    for _ in range(48):
        mid = (low + high) / 2
        lp, lq = math.log(mid), math.log1p(-mid)
        cdf = math.fsum(math.exp(x + i * lp + (n - i) * lq) for i, x in enumerate(coeff))
        if cdf < .05:
            high = mid
        else:
            low = mid
    return high


def draw_summary(rows):
    """Describe validated aggregate replicates without transferring the replicate vector."""
    n = len(rows)
    if n < 100:
        return {}
    result = {}
    for name in rows[0]:
        values = sorted(r[name] for r in rows)
        if values[0] == values[-1]:
            continue

        def quantile(p):
            position = p * (n - 1)
            low = int(position)
            return values[low] + (position - low) * (values[low + 1] - values[low])

        result[name] = dict(p025=quantile(.025), median=quantile(.5), p975=quantile(.975),
                            fraction_positive=sum(x > 0 for x in values) / n)
    return result


def summarize(rows, design, n):
    keys = design["metrics"]
    check(isinstance(rows, list) and len(rows) == n and n >= 2, "Wrong independent replicate count")
    check(all(isinstance(row, dict) and row.keys() == keys.keys() for row in rows),
          "Return one object per replicate with exactly the prespecified columns")
    check(all(type(x) in (int, float) and abs(x) < 1e100 and math.isfinite(x)
              for row in rows for x in row.values()), "Each observation must be finite and numeric")
    means, errors, intervals, binary = {}, {}, {}, {}
    for name in keys:
        values = [r[name] for r in rows]
        mean = math.fsum(values) / n
        se = math.sqrt(math.fsum((x - mean)**2 for x in values) / (n * (n - 1)))
        means[name] = mean
        errors[name] = se
        intervals[name] = [mean - 1.96 * se, mean + 1.96 * se] if se else None
        if set(values) <= {0, 1}:
            binary[name] = binomial_upper(int(sum(values)), n)
    return dict(metrics=means, details=dict(n=n, mc_se=errors, approximate_95=intervals,
                binary_upper_95=binary, binary_scope="Use the one-sided exact binomial upper limits only "
                "for prespecified iid Bernoulli indicators, never for costs or arbitrary constant columns.",
                scope="Marginal Monte Carlo intervals across replicate rows only. Constant columns have no "
                      "interval. Reused data do not yield independent external observations. No simultaneous "
                      "coverage or rare-event guarantee."))
