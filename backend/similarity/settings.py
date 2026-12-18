"""The provisional similarity configuration. EXPERIMENTAL: not formally approved.

Chosen with the owner on 2026-12-18 from the Phase 5.3–5.5 evidence (MODEL_DECISION v0.1, option B):
- feature set B0, the design-recommended set (FEATURE_ENGINEERING 5). B2 and B3 scored slightly,
  not significantly, higher in the Phase 5.4 review, and B3 contains ICT and FPL scoring composites;
- z-score, Euclidean, equal weights: the only combination reviewed in 5.4, and the one whose
  per-feature explanation adds up exactly (share of squared distance);
- 900+ minutes and K of 10 (DEF, MID) or 5 (GKP, FWD): the reviewed setting (FR-67 top-K).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

STATUS = "EXPERIMENTAL: provisional configuration, not formally approved"

# B0 per position at 900+, as built by analysis.features.candidates (Phase 5.2 rules) on dataset 3 and
# frozen for the Phase 5.4 review. Pinned here so a query does not re-run the research pipeline.
B0 = {
    "GKP": ("saves", "clearances_blocks_interceptions", "recoveries", "tackles", "expected_assists"),
    "DEF": ("goals_scored", "assists", "clearances_blocks_interceptions", "recoveries", "tackles",
            "expected_goals", "expected_assists"),
    "MID": ("goals_scored", "assists", "clearances_blocks_interceptions", "recoveries", "tackles",
            "expected_goals", "expected_assists"),
    "FWD": ("goals_scored", "assists", "clearances_blocks_interceptions", "recoveries", "tackles",
            "expected_goals", "expected_assists"),
}


@dataclass(frozen=True)
class SimilaritySettings:
    name: str = "experimental-b0-v1"
    status: str = STATUS
    feature_set: str = "B0"
    features: dict = field(default_factory=lambda: dict(B0))
    normalisation: str = "zscore"
    metric: str = "euclidean"
    weighting: str = "equal"
    min_minutes: int = 900               # threshold in use; can be lowered, not below floor_min_minutes
    validated_min_minutes: int = 900     # the only threshold reviewed (Phase 5.4); lower gives LOW confidence
    floor_min_minutes: int = 450         # players under this are never compared (owner decision, 2026-12-18)
    small_pool_share: float = 1 / 3      # LOW confidence when the list covers more of the pool (uncalibrated)
    top_k: dict = field(default_factory=lambda: {"GKP": 5, "DEF": 10, "MID": 10, "FWD": 5})
    # As in the Phase 5.4 review: players who have left the league stay in the pool (marked in results).
    include_inactive: bool = True
    # No configuration beat both baselines for these positions after adjustment (SIMILARITY_MODEL 5.4).
    low_confidence_positions: tuple = ("GKP", "FWD")

    def as_dict(self) -> dict:
        return asdict(self)
