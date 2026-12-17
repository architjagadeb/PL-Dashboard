"""Configuration of the post-hoc sensitivity analyses, written to their manifest (NFR-27)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from analysis.similarity.config import SimilarityConfig


@dataclass(frozen=True)
class SensitivityConfig:
    primary: SimilarityConfig = field(default_factory=SimilarityConfig)  # the unchanged primary configuration
    seed: int = 20261217
    # F9: seeded random tie-breaking
    tie_seeds: int = 20
    # F8: a feature "dominates" a robust-scaled set when its variance share exceeds this × the equal share
    dominance_factor: float = 2.0
    # F7: correlated-feature groups (approved list) and where they are ablated
    groups: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("goals_and_xg", ("goals_scored", "expected_goals")),
        ("assists_and_xa", ("assists", "expected_assists")),
        ("tackles_cbi_recoveries", ("tackles", "clearances_blocks_interceptions", "recoveries")),
        ("team_defence", ("clean_sheets", "goals_conceded", "expected_goals_conceded")),
    )
    ablation_sets: tuple[str, ...] = ("B0", "B1", "B2")
    ablation_weighting: str = "equal"
    # F1 (Stage 5): Romano–Wolf step-down max-T
    multiplicity_resamples: int = 10_000
    multiplicity_alpha: float = 0.025   # one-sided: the pre-registered rule's 95%-interval lower bound
    # F2 (Stage 6): subsampling without replacement with re-selection
    subsample_fraction: float = 0.8     # m = ceil(0.8 × n)
    subsample_resamples: int = 2_000
    subsample_chunk: int = 25           # work split only; results do not depend on it
    subsample_workers: int = 8          # work split only; results do not depend on it

    @property
    def dataset_version(self) -> int:
        return self.primary.dataset_version

    @property
    def season_id(self) -> str:
        return self.primary.season_id

    @property
    def include_inactive(self) -> bool:
        return self.primary.include_inactive

    def as_dict(self) -> dict:
        return asdict(self)
