"""Shared helpers: paired odd/even arrays, neighbour-list variants, and the UNCHANGED pre-registered rule
re-applied to alternative Jaccard matrices (for comparison only; the rule itself is not modified)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.similarity import engine
from analysis.similarity.stability import _boot_counts


def half_arrays(data, position: str, half_minutes: int, cfg: tuple, drop: tuple[str, ...] = ()):
    """Odd and even arrays for one configuration on the common pool, dropping (as the primary run does)
    any feature undefined in either half, plus `drop`."""
    odd, even = data.halves(position, half_minutes)
    _, _, _, d_o = data.prepared(odd, cfg, position, drop=drop)
    _, _, _, d_e = data.prepared(even, cfg, position, drop=drop)
    all_drop = tuple(sorted(set(d_o) | set(d_e) | set(drop)))
    xo, wo, used, _ = data.prepared(odd, cfg, position, drop=all_drop)
    xe, we, _, _ = data.prepared(even, cfg, position, drop=all_drop)
    return xo, wo, xe, we, used, [f for f in all_drop if f not in drop]


def _masked(d: np.ndarray) -> np.ndarray:
    d = d.copy()
    np.fill_diagonal(d, np.inf)
    return d


def neighbours_random_ties(x, w, metric: str, k: int, rng: np.random.Generator) -> np.ndarray:
    """As engine.neighbours, but every tie is broken by a seeded random key instead of row order."""
    n = len(x)
    k = min(k, n - 1)
    if metric == "hybrid":
        de, dc = _masked(engine.distances(x, w, "euclidean")), _masked(engine.distances(x, w, "cosine"))
        ranks = (np.argsort(np.lexsort((rng.random((n, n)), de), axis=1), axis=1)
                 + np.argsort(np.lexsort((rng.random((n, n)), dc), axis=1), axis=1))
        return np.lexsort((rng.random((n, n)), de, ranks), axis=1)[:, :k]
    d = _masked(engine.distances(x, w, metric))
    return np.lexsort((rng.random((n, n)), d), axis=1)[:, :k]


def neighbours_average_rank_hybrid(x, w, k: int) -> np.ndarray:
    """Hybrid variant: AVERAGE ranks of Euclidean and cosine distance (ties share a rank), summed; then
    Euclidean distance, then row order (deterministic, as the primary hybrid)."""
    n = len(x)
    k = min(k, n - 1)
    de, dc = _masked(engine.distances(x, w, "euclidean")), _masked(engine.distances(x, w, "cosine"))
    ranks = (pd.DataFrame(de).rank(axis=1, method="average").to_numpy()
             + pd.DataFrame(dc).rank(axis=1, method="average").to_numpy())
    return np.lexsort((np.tile(np.arange(n), (n, 1)), de, ranks), axis=1)[:, :k]


def boundary_ties(x, w, metric: str, k: int) -> int:
    """Queries whose K-th and (K+1)-th candidates are exactly tied (distance metrics), or tied in rank sum
    and Euclidean distance (hybrid); there row order decides membership of the top K."""
    n = len(x)
    k = min(k, n - 1)
    if k >= n - 1:
        return 0
    if metric == "hybrid":
        de, dc = _masked(engine.distances(x, w, "euclidean")), _masked(engine.distances(x, w, "cosine"))
        # the hybrid's ordinal ranks embed row order wherever either distance is tied at the boundary
        sd, sc = np.sort(de, axis=1), np.sort(dc, axis=1)
        return int(((sd[:, k - 1] == sd[:, k]) | (sc[:, k - 1] == sc[:, k])).sum())
    s = np.sort(_masked(engine.distances(x, w, metric)), axis=1)
    return int((s[:, k - 1] == s[:, k]).sum())


def ict_jaccard(data, position: str, half_minutes: int, k: int) -> np.ndarray:
    odd, even = data.halves(position, half_minutes)
    return engine.jaccard_rows(engine.ict_neighbours(odd["ict_index"].to_numpy(), k),
                               engine.ict_neighbours(even["ict_index"].to_numpy(), k))


def boot_weights(config, p_index: int, half_minutes: int, n: int) -> np.ndarray:
    """The primary run's exact bootstrap weights (same seed key), so re-applied rules are paired with it."""
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, 53, p_index, half_minutes]))
    return _boot_counts(n, rng, config.bootstrap_resamples)


def apply_rule(j: np.ndarray, ict: np.ndarray, rand: float, w: np.ndarray, config, labels: list[str]) -> dict:
    """The pre-registered rule of analysis/similarity/config.py, unchanged, applied to a Jaccard matrix
    (configurations × players). Returns passes, reference, the not-distinguished group and the outcome."""
    alpha = (1 - config.bootstrap_confidence) / 2
    means, ict_means = j @ w.T, ict @ w.T
    lo = np.quantile(means - ict_means, alpha, axis=1)
    passes = (lo > 0) & (np.quantile(means, alpha, axis=1) > rand)
    mean_j = j.mean(axis=1)
    if not passes.any():
        return {"passing": 0, "reference": "", "reference_mean": np.nan, "not_distinguished": 0,
                "outcome": "none beats baselines", "group": []}
    ref = int(np.argmax(np.where(passes, mean_j, -np.inf)))
    d = means - means[ref]
    dl, dh = np.quantile(d, alpha, axis=1), np.quantile(d, 1 - alpha, axis=1)
    group = [labels[i] for i in range(len(labels)) if passes[i] and dl[i] <= 0 <= dh[i]]
    return {"passing": int(passes.sum()), "reference": labels[ref], "reference_mean": float(mean_j[ref]),
            "not_distinguished": len(group),
            "outcome": "shortlist" if len(group) <= config.shortlist_max else "inconclusive", "group": group}
