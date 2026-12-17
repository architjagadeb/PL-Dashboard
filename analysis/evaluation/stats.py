"""Small-sample statistics for the Phase 5.4 review (NumPy only: no SciPy, as for Phase 5).

- sign_flip_p: exact paired sign-flip randomisation test over all 2^n sign assignments. Exact under
  its null (the two lists are exchangeable within each query, so each paired difference is symmetric
  about 0). The observed assignment is included, so p >= 2^-n.
- holm: Holm step-down adjustment within one family; untestable hypotheses (NaN p) are excluded from
  the family size and never rejected.
- stratified_bootstrap_ci: percentile interval of a mean, resampling within strata (positions).
  Descriptive only: with few units per stratum it is coarse and tends to be too narrow.
- weighted_kappa: quadratic-weighted Cohen's kappa between two ratings of the same items.
"""

from __future__ import annotations

import numpy as np

_CHUNK = 1 << 16


def sign_flip_p(d, alternative: str = "greater", max_n: int = 20) -> float:
    d = np.asarray(d, dtype=float)
    if np.isnan(d).any():
        raise ValueError("drop undefined differences before testing")
    n = len(d)
    if n == 0:
        return float("nan")
    if n > max_n:
        raise ValueError(f"exact enumeration limited to n <= {max_n} (n = {n})")
    if alternative not in ("greater", "two-sided"):
        raise ValueError(alternative)
    observed = d.mean()
    tol = 1e-12 * max(1.0, float(np.abs(d).max()))
    bits = np.arange(n)
    hits = 0
    total = 1 << n
    for start in range(0, total, _CHUNK):
        idx = np.arange(start, min(start + _CHUNK, total))[:, None]
        signs = 1 - 2 * ((idx >> bits) & 1)
        means = (signs * d).mean(axis=1)
        hits += int((means >= observed - tol).sum() if alternative == "greater"
                    else (np.abs(means) >= abs(observed) - tol).sum())
    return hits / total


def holm(p, alpha: float) -> tuple[np.ndarray, np.ndarray]:
    """Adjusted p-values (min(1, (m-j+1) p_(j)), made monotone) and rejections (adjusted <= alpha)."""
    p = np.asarray(p, dtype=float)
    adjusted = np.full(len(p), np.nan)
    valid = np.flatnonzero(~np.isnan(p))
    m = len(valid)
    if m:
        order = valid[np.argsort(p[valid], kind="stable")]
        steps = np.minimum(1.0, (m - np.arange(m)) * p[order])
        adjusted[order] = np.maximum.accumulate(steps)
    reject = np.nan_to_num(adjusted, nan=1.0) <= alpha
    return adjusted, reject


def stratified_bootstrap_ci(d, strata, resamples: int, rng: np.random.Generator,
                            confidence: float = 0.95) -> tuple[float, float]:
    d, strata = np.asarray(d, dtype=float), np.asarray(strata)
    if len(d) == 0:
        return float("nan"), float("nan")
    total = np.zeros(resamples)
    for s in sorted(set(strata.tolist())):
        values = d[strata == s]
        idx = rng.integers(0, len(values), (resamples, len(values)))
        total += values[idx].sum(axis=1)
    means = total / len(d)
    a = (1 - confidence) / 2
    return float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


def weighted_kappa(a, b, categories: int) -> float:
    a, b = np.asarray(a, dtype=int), np.asarray(b, dtype=int)
    if len(a) == 0 or len(a) != len(b):
        return float("nan")
    observed = np.zeros((categories, categories))
    np.add.at(observed, (a, b), 1)
    observed /= observed.sum()
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0))
    i, j = np.indices((categories, categories))
    w = (i - j) ** 2 / (categories - 1) ** 2
    denominator = (w * expected).sum()
    return float("nan") if denominator == 0 else float(1 - (w * observed).sum() / denominator)
