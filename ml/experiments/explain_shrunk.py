"""Explanations for a match made on shrunk profiles, using V1's own explanation code unchanged.

V1's ``backend.similarity.explain.explain`` takes the two players' z-scores, the per-feature terms of
the distance, and the per-90 values to show. With shrinkage:
- the z-scores are the SHRUNK values on V1's scale (the observed pool's mean and SD,
  ``shrinkage.standardise``), so "within 1 SD" and "beyond 0.5 SD" mean what they mean in V1;
- the terms are ``engine.contribution_terms`` on those z-scores, so each statistic's share of the
  distance still sums to 100% and the terms still sum to the squared distance;
- the values shown are the shrunk ("estimated") per-90 values, because they are what the match used,
  and each line adds the observed per-90 values, so nothing is hidden from the scout.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.similarity import engine
from backend.similarity.explain import explain
from ml.experiments.shrinkage import standardise


def explain_pair(query: int, candidate: int, observed: pd.DataFrame, shrunk: pd.DataFrame, features: list[str],
                 labels: dict[str, str] | None = None) -> dict:
    """``observed`` and ``shrunk``: the same position pool (index player_id), before and after shrinkage."""
    labels = labels or {}
    z = pd.DataFrame(standardise(shrunk, observed, features), index=shrunk.index, columns=features)
    zq, zc = z.loc[query].to_numpy(float), z.loc[candidate].to_numpy(float)
    terms = engine.contribution_terms(zq, zc, np.ones(len(features)), "euclidean")
    shown = {f: f"{labels.get(f, f)} (estimated)" for f in features}
    matches, differs, shares = explain(terms, features, zq, zc, shrunk.loc[query, features],
                                       shrunk.loc[candidate, features], shown)

    def with_observed(line: str) -> str:
        f = next(f for f in features if line.startswith(shown[f] + " per 90"))
        return f"{line}; observed {observed.loc[query, f]:.2f} vs {observed.loc[candidate, f]:.2f}"
    return {"distance": float(np.sqrt(terms.sum())), "terms": terms, "shares": shares,
            "matches_on": [with_observed(x) for x in matches], "differs_on": [with_observed(x) for x in differs]}
