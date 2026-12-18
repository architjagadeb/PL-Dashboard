"""Similarity methods scored by the harness. Each turns two halves' per-90 profiles into vectors, and
the harness compares every half-A vector with every half-B vector in the same position.

A method says which features it uses and how it scales them:
- ``features``: "B0" (V1's configured set for the position), "all" (every usable per-90 statistic) or
  "football" (all, minus FPL scoring composites and team-level statistics; see FPL_COMPOSITES, TEAM_LEVEL);
- ``scaling``: "position" (z-score within each half's position pool, as V1) or "league" (z-score
  within each half over all qualified players of every position);
- ``metric``: "euclidean" or "cosine", computed by V1's engine (analysis.similarity.engine);
- ``learned``: a method with ``fit`` is fitted on training players only (harness, leakage rule).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from backend.similarity.settings import SimilaritySettings

# FPL's scoring composites: BPS and bonus (FPL's points formula) and ICT and its three parts (FPL's
# index). They mix many actions with FPL's own weights, so they say "how FPL scores him", not one action.
FPL_COMPOSITES = frozenset({"bps", "bonus", "ict_index", "influence", "creativity", "threat"})
# Team-level: values every player on the pitch shares with his team-mates for the time he plays.
TEAM_LEVEL = frozenset({"clean_sheets", "goals_conceded", "expected_goals_conceded"})


@dataclass
class Method:
    name: str
    description: str
    features: str = "all"          # "B0" | "all"
    scaling: str = "position"      # "position" | "league"
    metric: str = "euclidean"      # "euclidean" | "cosine"
    learned: bool = False

    def feature_list(self, position: str, usable: list[str]) -> list[str]:
        if self.features == "B0":
            return [f for f in SimilaritySettings().features[position] if f in usable]
        if self.features == "football":
            return [f for f in usable if f not in FPL_COMPOSITES | TEAM_LEVEL]
        return list(usable)

    def fit(self, train: np.ndarray) -> None:  # rows: training players' scaled vectors, both halves
        pass

    def embed(self, x: np.ndarray) -> np.ndarray:
        return x


@dataclass
class PCAMethod(Method):
    """z-score, then the principal components that explain ``variance`` of the TRAINING players'
    variance (NumPy SVD, no library), then Euclidean distance on the components."""
    variance: float = 0.90
    learned: bool = True
    components: np.ndarray | None = None
    mean: np.ndarray | None = None
    kept: int = 0

    def fit(self, train: np.ndarray) -> None:
        self.mean = train.mean(axis=0)
        _, s, vt = np.linalg.svd(train - self.mean, full_matrices=False)
        share = np.cumsum(s ** 2) / np.sum(s ** 2)
        self.kept = int(np.searchsorted(share, self.variance) + 1)
        self.components = vt[: self.kept]

    def embed(self, x: np.ndarray) -> np.ndarray:
        return (x - self.mean) @ self.components.T


def baselines() -> list[Method]:
    return [
        Method("v1_exact", "Frozen V1 exactly: B0 features, z-score in the position pool, Euclidean, "
                           "equal weights (V1's engine)", features="B0"),
        Method("v1_all_features", "V1's method on every usable per-90 statistic instead of B0's 5 or 7",
               features="all"),
        Method("v1_football", "V1's method on every usable per-90 statistic except FPL's scoring composites "
                              "(BPS, bonus, ICT, influence, creativity, threat) and team-level statistics "
                              "(clean sheets, goals conceded, xGC)", features="football"),
        Method("euclidean_league_scaled", "Euclidean on all per-90 statistics, standardised over the whole "
                                          "league rather than within the position", scaling="league"),
        Method("cosine", "Cosine distance on all per-90 statistics, z-scored within the position: compares "
                         "the shape of a profile, not its size", metric="cosine"),
        PCAMethod("pca_euclidean", "z-score within the position, principal components explaining 90% of the "
                                   "training players' variance, then Euclidean"),
    ]
