"""The complete Phase 5.2 configuration, written to the run manifest (NFR-27, AC-118)."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class FeatureConfig:
    dataset_version: int = 3
    season_id: str = "2026/27"
    include_inactive: bool = True
    # Descriptive minutes levels (approved for 5.2); neither is an FR-28 threshold.
    levels: tuple[int, ...] = (450, 900)
    half_minutes: int = 270
    # Data rule for "rare in this position": share of zero season totals at the level above this.
    # A classification aid for candidate sets, recorded here; not a selection decision.
    rare_zero_share: float = 0.80
    correlation_threshold: float = 0.8
    # Starting exclusions approved for 5.2: ANALYTICAL_FEASIBILITY recommendation 9.4 (a recommendation,
    # not an approved decision). Their inclusion is evaluated as variant B3.
    af_exclusions: tuple[str, ...] = ("bps", "bonus", "influence", "ict_index", "defensive_contribution",
                                      "expected_goal_involvements")
    fpl_indices: tuple[str, ...] = ("threat", "creativity")  # open decision 2: evaluated with and without
    normalisations: tuple[str, ...] = ("zscore", "minmax", "robust", "percentile")
    # Shrinkage (open decision 6): evaluated as an option only. Prior strength in minutes.
    shrinkage_minutes: tuple[int, ...] = (0, 90, 270, 450)
    shrinkage_half_minutes: tuple[int, ...] = (90, 270)
    bootstrap_resamples: int = 1000
    bootstrap_confidence: float = 0.95
    seed: int = 20261217

    def as_dict(self) -> dict:
        return asdict(self)
