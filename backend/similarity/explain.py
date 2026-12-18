"""Plain-language explanations of one match (FR-26, NFR-28).

Built on engine.contribution_terms: for Euclidean distance, w·(a−b)² per feature, which sums exactly
to the squared distance. "Matches on" lists the features where the two players are closest; "differs
on" lists the features that make up most of the distance. Both are in z-score units of the position
pool, shown with the real per-90 values.
"""

from __future__ import annotations

import numpy as np

MATCH_LIMIT = 1.0     # a feature counts as a match only within 1 SD of the pool
DIFFER_LIMIT = 0.5    # a feature counts as a difference only beyond 0.5 SD
TOP = 2


def _closeness(gap: float) -> str:
    return "almost identical" if gap < 0.25 else "very close" if gap < 0.5 else "close"


def _direction(diff: float) -> str:
    size = "much " if abs(diff) >= 1.5 else "" if abs(diff) >= 0.75 else "slightly "
    return size + ("higher" if diff > 0 else "lower")


def explain(terms: np.ndarray, features: list[str], z_ref: np.ndarray, z_cand: np.ndarray, ref, cand,
            labels: dict) -> tuple[list[str], list[str], dict[str, float]]:
    total = float(terms.sum())
    shares = {f: (float(t) / total if total > 0 else 0.0) for f, t in zip(features, terms)}
    gaps = np.abs(z_cand - z_ref)

    def values(i: int) -> str:
        f = features[i]
        return f"{labels.get(f, f)} per 90: {ref[f]:.2f} vs {cand[f]:.2f}"

    # A shared zero (neither player records the statistic) says little, so it is shown only as a last resort.
    both_zero = np.array([ref[f] == 0 and cand[f] == 0 for f in features])
    order = np.lexsort((np.arange(len(features)), gaps, both_zero))
    matches = [f"{values(i)} ({_closeness(gaps[i])}{', both zero' if both_zero[i] else ''})" for i in order[:TOP]
               if gaps[i] < MATCH_LIMIT]
    differs = [f"{values(i)} (candidate {_direction(z_cand[i] - z_ref[i])}; {shares[features[i]]:.0%} of the difference)"
               for i in np.argsort(-terms, kind="stable")[:TOP] if gaps[i] >= DIFFER_LIMIT]
    return matches, differs, shares
