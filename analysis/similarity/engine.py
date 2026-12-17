"""Similarity primitives: normalisation, weights, metrics, neighbour lists, overlap.

Ties in a neighbour list are broken by row order (stable sort), so runs are deterministic.
"""

from __future__ import annotations

from itertools import product
from math import comb

import numpy as np
import pandas as pd

from analysis.eda.frames import spearman
from analysis.features.normalisation import transform

# Categories for "equal total weight per category" (ANALYTICAL_FEASIBILITY E5 used the same idea).
CATEGORY = {
    "goals_scored": "attacking", "expected_goals": "attacking", "assists": "attacking",
    "expected_assists": "attacking", "threat": "attacking", "creativity": "attacking",
    "expected_goal_involvements": "attacking",
    "tackles": "defensive", "clearances_blocks_interceptions": "defensive", "recoveries": "defensive",
    "defensive_contribution": "defensive", "saves": "goalkeeping",
    "goals_conceded": "team_defence", "expected_goals_conceded": "team_defence", "clean_sheets": "team_defence",
    "bonus": "fpl_scoring", "bps": "fpl_scoring", "influence": "fpl_scoring", "ict_index": "fpl_scoring"}


def configurations(config) -> list[tuple[str, str, str, str]]:
    return list(product(config.feature_sets, config.normalisations, config.metrics, config.weightings))


def label(c: tuple[str, str, str, str]) -> str:
    return "/".join(c)


def normalise(rates: pd.DataFrame, features: list[str], method: str) -> tuple[pd.DataFrame, list[str]]:
    """Normalise each feature within the pool; features undefined under the method are dropped.

    Missing values must have been handled by the pool's missing-feature policy before this point:
    a NaN here would silently sort the player last, so it is an error (audit finding F6)."""
    if len(features) and rates[features].isna().to_numpy().any():
        raise ValueError("missing values reached normalisation: apply the missing-feature policy first")
    cols, dropped = {}, []
    for f in features:
        t = transform(rates[f], method)
        (dropped.append(f) if t is None else cols.__setitem__(f, t))
    return pd.DataFrame(cols, index=rates.index), dropped


def weights(features: list[str], weighting: str, reliability: dict[str, float] | None = None) -> np.ndarray:
    if weighting == "equal" or not features:
        w = np.ones(len(features))
    elif weighting == "category":
        cats = [CATEGORY[f] for f in features]
        w = np.array([1 / cats.count(c) for c in cats])
    elif weighting == "reliability":
        # max(rho, 0): features with no consistent signal get no weight. If none has any, equal.
        w = np.array([max(reliability.get(f, 0.0), 0.0) if not np.isnan(reliability.get(f, np.nan)) else 0.0
                      for f in features])
        if w.sum() == 0:
            w = np.ones(len(features))
    else:
        raise ValueError(weighting)
    return w / w.mean()


def distances(x: np.ndarray, w: np.ndarray, metric: str) -> np.ndarray:
    if metric == "euclidean":
        d = x[:, None, :] - x[None, :, :]
        return np.sqrt((w * d * d).sum(axis=2))
    if metric == "manhattan":
        return (w * np.abs(x[:, None, :] - x[None, :, :])).sum(axis=2)
    if metric == "cosine":
        xw = x * np.sqrt(w)
        norms = np.linalg.norm(xw, axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            sim = (xw @ xw.T) / np.outer(norms, norms)
        sim = np.where(np.outer(norms, norms) > 0, sim, 0.0)
        return 1 - sim
    raise ValueError(metric)


def neighbours(x: np.ndarray, w: np.ndarray, metric: str, k: int) -> np.ndarray:
    """n × k indices of each row's nearest rows, excluding itself."""
    if np.isnan(x).any():
        raise ValueError("missing values reached the distance computation")
    n = len(x)
    k = min(k, n - 1)
    if metric == "hybrid":
        de, dc = distances(x, w, "euclidean"), distances(x, w, "cosine")
        np.fill_diagonal(de, np.inf)
        np.fill_diagonal(dc, np.inf)
        ranks = (np.argsort(np.argsort(de, axis=1, kind="stable"), axis=1, kind="stable")
                 + np.argsort(np.argsort(dc, axis=1, kind="stable"), axis=1, kind="stable"))
        # Sum of the two ORDINAL ranks (not average ranks): tied distances already receive distinct
        # ranks by row order in each argsort. Ordered by that sum, then Euclidean distance, then row
        # order. Row order is the internal player key, so ties systematically favour lower keys
        # (audit finding F9; tested with seeded random tie-breaking as a post-hoc sensitivity analysis).
        order = np.array([np.lexsort((np.arange(n), de[i], ranks[i])) for i in range(n)])
        return order[:, :k]
    d = distances(x, w, metric)
    np.fill_diagonal(d, np.inf)
    return np.argsort(d, axis=1, kind="stable")[:, :k]


# What each metric's per-feature contribution terms add up to (audit findings F4, F5). Shares are only
# comparable WITHIN a metric: a share of squared distance is not a share of distance.
CONTRIBUTION_BASIS = {
    "euclidean": "share of squared Euclidean distance",
    "manhattan": "share of Manhattan distance",
    "cosine": "share of cosine distance (exact unit-vector decomposition)",
    "hybrid": "none: no additive decomposition",
}


def contribution_terms(a: np.ndarray, b: np.ndarray, w: np.ndarray, metric: str) -> np.ndarray | None:
    """Non-negative per-feature terms of the distance between profiles a and b.

    euclidean: w·(a−b)²                       sums to the SQUARED Euclidean distance
    manhattan: w·|a−b|                        sums to the Manhattan distance
    cosine:    ½·w·(a/‖a‖_w − b/‖b‖_w)²       sums exactly to the cosine distance 1 − cos(a, b), where
               ‖v‖_w = sqrt(Σ w·v²): for unit vectors ‖u − v‖² = 2 − 2·u·v. Includes the normalisation
               and all features (no clipping). Undefined (None) when either profile has zero norm.
    hybrid:    None (rank-based; no additive decomposition)
    """
    if metric == "euclidean":
        return w * (a - b) ** 2
    if metric == "manhattan":
        return w * np.abs(a - b)
    if metric == "cosine":
        na, nb = np.sqrt((w * a * a).sum()), np.sqrt((w * b * b).sum())
        if na == 0 or nb == 0:
            return None
        return 0.5 * w * (a / na - b / nb) ** 2
    return None


def jaccard_rows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per-row Jaccard overlap of two neighbour-index arrays over the same rows."""
    return np.array([len(set(x) & set(y)) / len(set(x) | set(y)) if len(x) else np.nan for x, y in zip(a, b)])


def random_jaccard(n: int, k: int) -> float:
    """Exact expected Jaccard of two independent uniform k-subsets of the n − 1 other players."""
    m = n - 1
    k = min(k, m)
    if k <= 0:
        return float("nan")
    total = comb(m, k)
    return sum(comb(k, j) * comb(m - k, k - j) / total * j / (2 * k - j) for j in range(0, k + 1))


def ict_neighbours(ict: np.ndarray, k: int) -> np.ndarray:
    x = ict.reshape(-1, 1)
    return neighbours(x, np.ones(1), "euclidean", k)


def split_reliability(odd: pd.DataFrame, even: pd.DataFrame, features: list[str]) -> dict[str, float]:
    return {f: spearman(odd[f], even[f]) for f in features}
