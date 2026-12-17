"""The complete Phase 5.3 configuration, written to the run manifest (NFR-27, AC-118).

The decision rule is fixed here before any result is seen (pre-registration):
1. A configuration passes the baseline test for a position when the paired bootstrap 95% interval of
   (its mean Jaccard − the ICT-per-90 baseline's) lies above 0 and the interval of its mean Jaccard
   lies above the exact random expectation (AC-121, FR-67), at the primary half threshold.
2. Among passing configurations, the one with the highest mean Jaccard is the reference. Every passing
   configuration whose paired interval of (its mean − the reference's) includes 0 is not distinguished
   from it. (An interval containing 0 is not evidence of equivalence. The output columns keep their
   v0.1 names, `indistinguishable_from_reference` and `indistinguishable`, so the primary tables stay
   verifiable by hash; they mean "not distinguished".)
3. Outcome per position: "shortlist" when that not-distinguished group has at most `shortlist_max`
   configurations; "inconclusive" when it has more; "none beats baselines" when no configuration passes.
   No winner is named from point estimates alone.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SimilarityConfig:
    dataset_version: int = 3
    season_id: str = "2026/27"
    include_inactive: bool = True
    feature_sets: tuple[str, ...] = ("B0", "B1", "B2", "B3")     # Phase 5.2 candidate sets
    set_level: int = 450              # the 5.2 level whose sets are used in split-half tests
    normalisations: tuple[str, ...] = ("zscore", "minmax", "robust", "percentile")
    metrics: tuple[str, ...] = ("euclidean", "manhattan", "cosine", "hybrid")
    weightings: tuple[str, ...] = ("equal", "category", "reliability")
    # FR-67 top-K
    top_k: tuple[tuple[str, int], ...] = (("GKP", 5), ("DEF", 10), ("MID", 10), ("FWD", 5))
    primary_half_minutes: int = 270   # FR-67 minimum per half used in ANALYTICAL_FEASIBILITY E4/E5
    half_minutes: tuple[int, ...] = (270, 360, 450)   # small-sample evaluation
    levels: tuple[int, ...] = (450, 900)              # descriptive full-season levels (not FR-28)
    shortlist_max: int = 3
    bootstrap_resamples: int = 1000
    bootstrap_confidence: float = 0.95
    seed: int = 20261217

    def k(self, position: str) -> int:
        return dict(self.top_k)[position]

    def as_dict(self) -> dict:
        return asdict(self)
