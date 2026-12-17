"""Phase 5.4 evaluation settings (working design: revised Phase 5.4 proposal, not yet frozen)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from analysis.similarity.config import SimilarityConfig

CONTROLS = ("ICT", "RANDOM")


@dataclass(frozen=True)
class EvaluationConfig:
    primary: SimilarityConfig = field(default_factory=SimilarityConfig)  # dataset, season, K (FR-67)
    sets: tuple[str, ...] = ("B0", "B1", "B2", "B3")
    normalisation: str = "zscore"          # held fixed: the reference configuration
    metric: str = "euclidean"
    weighting: str = "equal"               # reliability weights excluded (circular, 5.3 section 3.2)
    level: int = 900                       # provisional evaluation pool; not a decision on FR-28
    queries_per_stratum: int = 2           # 2 below + 2 above median minutes = 4 per position
    repeat_queries: int = 2                # consistency diagnostic, from different positions
    max_nominations: int = 5
    ratings: tuple[int, ...] = (0, 1, 2, 3)
    alpha: float = 0.025                   # one-sided, per family (two-sided tests use 2 × alpha)
    bootstrap_resamples: int = 10_000      # descriptive intervals only
    bootstrap_confidence: float = 0.95
    max_sign_flip_n: int = 20              # exact enumeration of 2^n sign assignments
    seed: int = 20261217

    @property
    def dataset_version(self) -> int:
        return self.primary.dataset_version

    @property
    def season_id(self) -> str:
        return self.primary.season_id

    @property
    def include_inactive(self) -> bool:
        return self.primary.include_inactive

    @property
    def lists(self) -> tuple[str, ...]:
        return self.sets + CONTROLS

    def k(self, position: str) -> int:
        return self.primary.k(position)

    def as_dict(self) -> dict:
        return {**{k: v for k, v in asdict(self).items() if k != "primary"}, "primary": self.primary.as_dict()}
