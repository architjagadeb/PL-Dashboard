"""The complete EDA configuration. It is written to the run manifest (NFR-27, AC-118)."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class EdaConfig:
    # Dataset: only the current dataset can be read; this must match it (source.DatasetMismatch).
    dataset_version: int = 3
    season_id: str = "2026/27"
    # Population: every player with a season row, active or not, as in ANALYTICAL_FEASIBILITY E1.
    include_inactive: bool = True
    # Minutes bands: DESCRIPTIVE strata only (E1's bands plus 270). Not an FR-28 threshold.
    minutes_bands: tuple[int, ...] = (1, 90, 270, 450, 900)
    # The threshold E2 and E3 were published at, used here only to compare with them.
    comparison_minutes: int = 450
    # E2 split-half: at least this many minutes in BOTH the odd and the even gameweeks.
    half_minutes: int = 270
    # E3: report pairs with |r| above this.
    correlation_threshold: float = 0.8
    # Outlier FLAGS (never removal): robust z (Iglewicz–Hoaglin) and Tukey's far-out fence.
    robust_z_flag: float = 3.5
    iqr_fence_k: float = 3.0
    quantiles: tuple[float, ...] = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
    # Bootstrap of the split-half rho: player resampling with a recorded seed.
    bootstrap_resamples: int = 1000
    bootstrap_confidence: float = 0.95
    seed: int = 20261217

    def as_dict(self) -> dict:
        return asdict(self)
