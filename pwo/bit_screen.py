"""Exploratory fixed-question comparison on a development and a held-out batch."""
from .common import Stop, check


GUARD = .01
TOL = 1e-7
NAMES = ("A", "AR", "J")


def _validate(splits, budget, np):
    check(type(budget) in (int, float) and 0 <= budget <= 1, "Invalid purchase budget")
    check(isinstance(splits, (list, tuple)) and len(splits) == 2
          and all(isinstance(s, list) and s for s in splits)
          and sum(map(len, splits)) <= 250_000, "Need two bounded, nonempty splits")
    check(isinstance(splits[0][0], (list, tuple)), "Invalid observation")
    width = len(splits[0][0])
    check(7 <= width <= 13, "Supply two to eight binary questions")
    check(all(isinstance(row, (list, tuple)) and len(row) == width
              and all(type(x) is int and 0 <= x < 2**63 for x in row)
              for s in splits for row in s), "Expected rectangular nonnegative integer rows")
    dev, test = (np.asarray(s, dtype=np.int64) for s in splits)
    k = int(dev[:, 2].max()) + 1
    check(2 <= k <= 6, "Require two to six classes")
    raw_by_state = {}
    for rows in (dev, test):
        check(np.all(rows[:, 0] == 0) and np.all(rows[:, 3] < 32)
              and np.all(rows[:, 4] < k) and np.all(rows[:, 5:] <= 1)
              and np.array_equal(np.unique(rows[:, 2]), np.arange(k)),
              "Invalid group, state, action, binary question or missing class")
        for m, raw in np.unique(rows[:, 3:5], axis=0):
            check(raw_by_state.setdefault(m, raw) == raw, "Raw action must depend only on m")
    check(not np.intersect1d(dev[:, 1], test[:, 1]).size, "Overlapping split blocks")
    return dev, test, k


def _fit(dev, k, bit, budget, constant, np, linprog):
    """Joint masses for (skip, buy and see 0, buy and see 1) and decoded action."""
    y, raw, b = dev[:, 2], dev[:, 4], dev[:, 5 + bit]
    states, m, counts = np.unique(dev[:, 3], return_inverse=True, return_counts=True)
    n = len(states)
    # Both paid outcomes have the same mass, so purchase cannot anticipate the bit.
    # One additional variable t upper-bounds the class errors.
    size = 3 * n * k + 1
    col = np.arange(size - 1).reshape(n, 3, k)
    correct = np.zeros((k, size))
    np.add.at(correct, (y, col[m, 0, y]), 1)
    np.add.at(correct, (y, col[m, 1 + b, y]), 1)
    overall = correct.sum(axis=0) / len(y)
    correct /= np.bincount(y)[:, None]
    guard = np.mean(y != raw) + GUARD
    inequalities = -np.vstack((correct, overall))
    inequalities[:k, -1] = -1
    limits = np.r_[-np.ones(k), guard - 1]
    eq = np.zeros((2 * n + (n if constant else 1), size))
    idx = np.arange(n)[:, None]
    for obs in range(2):
        eq[idx + obs * n, col[:, 0]] = 1
        eq[idx + obs * n, col[:, obs + 1]] = 1
    if constant:
        eq[2 * n + idx, col[:, 1]] = 1
    else:
        eq[-1, col[:, 1]] = (counts / len(y))[:, None]
    rhs = np.r_[np.ones(2 * n), np.full(len(eq) - 2 * n, budget)]

    def solve(cost, cap):
        solution = linprog(cost, A_ub=inequalities, b_ub=limits, A_eq=eq, b_eq=rhs,
                           bounds=[(0, 1)] * (size - 1) + [(0, cap)], method="highs",
                           options={"primal_feasibility_tolerance": 1e-9,
                                    "dual_feasibility_tolerance": 1e-9})
        check(solution.success, f"One-bit fit failed: {solution.message}")
        x = solution.x
        check(np.isfinite(x).all() and np.min(x) >= -TOL and np.max(x) <= 1 + TOL
              and np.max(np.abs(eq @ x - rhs)) <= TOL
              and np.max(inequalities @ x - limits) <= TOL, "Invalid LP solution")
        return x

    objective = np.zeros(size)
    objective[-1] = 1
    optimum = float(solve(objective, 1)[-1])
    x = solve(-overall, min(1., optimum + 1e-9))
    check(abs(1 - (correct @ x).min() - optimum) <= TOL
          and 1 - overall @ x <= guard + TOL, "Development risk or guard violation")
    masses = np.clip(x[col], 0., 1.)
    totals = masses.sum(axis=2)
    q = np.full(32, float(budget))
    q[states] = np.clip(totals[:, 1], 0., 1.)
    check(abs(q[dev[:, 3]].mean() - budget) <= TOL
          and (not constant or np.max(abs(q - budget)) <= TOL), "Wrong development budget")
    # Missing states, unobserved outcomes and unused decoder arms fall back to raw.
    observed = np.zeros_like(totals, dtype=bool)
    observed[:, 0] = True
    observed[m, b + 1] = True
    decoder = np.zeros((32, 3, k))
    decoder[states] = np.divide(masses, totals[:, :, None], out=np.zeros_like(masses),
                                where=(observed & (totals > 1e-10))[:, :, None])
    return dict(bit=bit, worst=optimum, mean=float(1 - overall @ x), q=q, decoder=decoder)


def _ties(fits):
    best = min(f["worst"] for f in fits)
    return [f for f in fits if f["worst"] <= best + TOL]


def _select(fits):
    tied = _ties(fits)
    mean = min(f["mean"] for f in tied)
    return min((f for f in tied if f["mean"] <= mean + TOL), key=lambda f: f["bit"])


def _summaries(test, k, policies, np):
    """Sufficient statistics by block and class, integrating over all policy coins."""
    _, blocks = np.unique(test[:, 1], return_inverse=True)
    n = int(blocks.max()) + 1
    y, m, raw = test[:, 2], test[:, 3], test[:, 4]
    raw_loss = (raw != y).astype(float)
    fields = [np.ones(len(y)), raw_loss]
    for policy in policies:
        q, decoder = policy["q"][m], policy["decoder"]
        missing = decoder.sum(axis=2) == 0

        def loss(arm):
            return np.where(missing[m, arm], raw_loss, 1 - decoder[m, arm, y])

        free = loss(0)
        diff = loss(1 + test[:, 5 + policy["bit"]]) - free
        fields.extend((q, free, diff, q * diff))
    cell = blocks * k + y
    return np.stack([np.bincount(cell, weights=f, minlength=n * k) for f in fields],
                    axis=1).reshape(n, k, -1)


def _score(stats, budget, np):
    counts, raw = stats[:, :, 0], stats[:, :, 1]
    total = counts.sum(axis=1)
    raw_mean = raw.sum(axis=1) / total
    scores = {}
    for j, name in enumerate(NAMES):
        q, free, diff, qdiff = stats[:, :, 2 + 4 * j:6 + 4 * j].transpose(2, 0, 1)
        # Thin purchases or fill skipped slots with equal probability. Only the
        # batch's unlabeled free-state frequencies enter this affine adjustment.
        rate = np.clip(q.sum(axis=1) / total, 0, 1)
        slope = np.ones_like(rate)
        np.divide(budget, rate, out=slope, where=rate > budget)
        np.divide(1 - budget, 1 - rate, out=slope, where=rate < budget)
        offset = budget - slope * rate
        achieved = (offset[:, None] * counts + slope[:, None] * q).sum(axis=1) / total
        loss = free + offset[:, None] * diff + slope[:, None] * qdiff
        errors = loss / counts
        check(np.max(abs(achieved - budget)) <= TOL and np.min(offset) >= -TOL
              and np.max(offset + slope) <= 1 + TOL and np.min(errors) >= -TOL
              and np.max(errors) <= 1 + TOL, "Held-out budget or loss violation")
        scores[name] = dict(worst=errors.max(axis=1), mean=loss.sum(axis=1) / total,
                            initial_rate=rate, rate=achieved)
    a = scores["A"]
    metrics = dict(gain_ar=scores["AR"]["worst"] - a["worst"],
                   gain_j=scores["J"]["worst"] - a["worst"],
                   mean_delta=a["mean"] - raw_mean, worst_a=a["worst"])
    return metrics, scores, raw_mean


def _sensitivity(blocks, budget, np):
    rng = np.random.default_rng(1719)
    n = len(blocks)
    # Bound work even when every observation occupies its own block.
    draws = min(500, max(100, 16_000_000 // n)) if n > 1 else 0
    chunk = max(1, 500_000 // n)
    results = []
    for start in range(0, draws, chunk):
        weights = rng.multinomial(n, np.full(n, 1 / n), size=min(draws - start, chunk))
        totals = np.einsum("db,bcf->dcf", weights.astype(float), blocks)
        valid = totals[(totals[:, :, 0] > 0).all(axis=1)]
        if len(valid):
            results.append(_score(valid, budget, np)[0])
    kept = sum(len(r["worst_a"]) for r in results)
    ranges = {}
    if kept >= 100:
        ranges = {key: np.percentile(np.concatenate([r[key] for r in results]), [2.5, 97.5]).tolist()
                  for key in results[0]}
    return dict(blocks=n, draws=draws, valid_all_classes=kept, seed=1719, p025_p975=ranges,
                method="Paired block resampling with fixed fits and batch rebalancing. "
                       "Ranges omitted below 100 complete draws. Descriptive sensitivity only.")


def screen(splits, budget):
    """Compare A, full-purchase-selected AR and constant-rate J without test tuning."""
    try:
        import numpy as np
        from scipy.optimize import linprog
    except ImportError as exc:
        raise Stop("The one-bit screen requires NumPy and SciPy in the host environment") from exc

    dev, test, k = _validate(splits, budget, np)
    bits = range(dev.shape[1] - 5)
    adaptive = [_fit(dev, k, j, budget, False, np, linprog) for j in bits]
    constant = (adaptive if budget in (0, 1) else
                [_fit(dev, k, j, budget, True, np, linprog) for j in bits])
    full = (adaptive if budget == 1 else
            [_fit(dev, k, j, 1., True, np, linprog) for j in bits])
    full_bits = [f["bit"] for f in _ties(full)]
    ar = [adaptive[j] for j in full_bits]
    candidates = (adaptive, ar, constant)
    policies = [_select(pool) for pool in candidates]
    check(all(a["worst"] <= c["worst"] + TOL and f["worst"] <= a["worst"] + TOL
              for a, c, f in zip(adaptive, constant, full)), "Development nesting violation")
    blocks = _summaries(test, k, policies, np)
    values, scores, raw = _score(blocks.sum(axis=0, keepdims=True), budget, np)
    metrics = {key: float(x[0]) for key, x in values.items()}
    evaluation = {}
    for name, policy in zip(NAMES, policies):
        row = {key: float(x[0]) for key, x in scores[name].items()}
        row["guard_pass"] = row["mean"] <= float(raw[0]) + GUARD + TOL
        row["bit"] = policy["bit"]
        evaluation[name] = row
    details = dict(
        scope="Early descriptive screen on one holdout. Positive gains favor A on worst-class "
              "error. Positive mean_delta increases error versus raw. No generalization claim.",
        design="A optimizes one question and state-dependent rate. AR refits adaptively over "
               "all full-purchase minimizers. J optimizes one question at a constant rate. "
               "All fit randomized decoders. Natural row weights. Missing arms use raw.",
        budget=budget, guard_margin=GUARD, raw_mean=float(raw[0]), evaluation=evaluation,
        heldout_guard_pass=evaluation["A"]["guard_pass"],
        guard_rule="Mean error at most raw + 0.01. Keep failures visible without reselection.",
        development_n=len(dev), evaluation_n=len(test), classes=k,
        development_worst={label: [f["worst"] for f in fits] for label, fits in
                           (("full", full), ("adaptive", adaptive), ("constant", constant))},
        ties=dict(tolerance=TOL, full=full_bits,
                  development={name: [f["bit"] for f in _ties(pool)]
                               for name, pool in zip(NAMES, candidates)},
                  rule="Zero-based bits. Break worst-error ties by mean error then index.",
                  heldout_ar=abs(metrics["gain_ar"]) <= TOL, heldout_j=abs(metrics["gain_j"]) <= TOL),
        sensitivity=_sensitivity(blocks, budget, np))
    return dict(metrics=metrics, details=details)
