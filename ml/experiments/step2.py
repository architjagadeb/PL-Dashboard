"""Stage 3, step 2: Mahalanobis distance and the Euclidean plus cosine hybrid, NumPy only, V1's 7 statistics.

Mahalanobis. V1's Euclidean distance treats every statistic as independent, so two statistics that
move together (xG and goals, CBI and recoveries) count the same information twice. Mahalanobis
distance divides that out:
    d(x, y)² = (x − y)ᵀ Σ⁻¹ (x − y)
where Σ is the covariance of the z-scored statistics in the position pool, estimated on TRAINING
players' rows only (both halves, or both seasons). It is computed as Euclidean distance after
"whitening": x ↦ W x with W = Σ^(−1/2) (eigen-decomposition, W symmetric), so the harness's learned
path (fit on training rows, embed everyone) applies unchanged. A tiny ridge (RIDGE × I) keeps Σ
invertible when a statistic barely varies. With shrinkage it is the inner method of a ShrinkMethod.

Hybrid. Euclidean distance compares the SIZE of two profiles (how much a player does); cosine compares
their SHAPE (the mix of what he does). The hybrid blends them:
    d = α · d_euclidean / m_E + (1 − α) · d_cosine / m_C
m_E and m_C are the median distances among training players, so both parts are on the same footing
before blending. α (0 = pure cosine, 1 = pure Euclidean) is chosen from ALPHA_GRID by the exam's own
retrieval among training players, fold by fold, split by player. Ties go to the larger α (closer to V1).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from analysis.similarity import engine
from ml.eval.methods import Method
from ml.experiments.shrinkage import ShrinkMethod

RIDGE = 1e-6
ALPHA_GRID = tuple(round(x, 1) for x in np.linspace(0, 1, 11))


@dataclass
class MahalanobisMethod(Method):
    learned: bool = True
    whitener: np.ndarray | None = None
    fit_rows: list = field(default_factory=list, repr=False)   # rows per fit (leakage spy)

    def fit(self, train: np.ndarray) -> None:
        self.fit_rows.append(len(train))
        cov = np.cov(train, rowvar=False, ddof=0) + RIDGE * np.eye(train.shape[1])
        vals, vecs = np.linalg.eigh(cov)
        self.whitener = vecs @ np.diag(1 / np.sqrt(vals)) @ vecs.T

    def embed(self, x: np.ndarray) -> np.ndarray:
        return x @ self.whitener


def _dist(xa: np.ndarray, xb: np.ndarray, metric: str) -> np.ndarray:
    n = len(xa)
    return engine.distances(np.vstack([xa, xb]), np.ones(xa.shape[1]), metric)[:n, n:]


@dataclass
class HybridMethod(Method):
    """Blend of Euclidean and cosine distance; the blend weight is tuned on training players."""
    learned: bool = True
    tunes_distance: bool = True
    alpha: float = 1.0
    scale: tuple[float, float] = (1.0, 1.0)
    chosen: list = field(default_factory=list, repr=False)
    tune_calls: list = field(default_factory=list, repr=False)   # training rows per tuning (leakage spy)

    def cross(self, xa: np.ndarray, xb: np.ndarray) -> np.ndarray:
        e, c = _dist(xa, xb, "euclidean"), _dist(xa, xb, "cosine")
        return self.alpha * e / self.scale[0] + (1 - self.alpha) * c / self.scale[1]

    def _set_scale(self, xq: np.ndarray, xc: np.ndarray) -> None:
        e, c = _dist(xq, xc, "euclidean"), _dist(xq, xc, "cosine")
        self.scale = (float(np.median(e)) or 1.0, float(np.median(c)) or 1.0)

    def tune(self, xq: np.ndarray, xc: np.ndarray, truth: np.ndarray) -> float:
        """Pick α on training rows only: queries ``xq`` whose true match in ``xc`` is ``truth``."""
        from ml.eval.crossseason import ranks_of_truth
        self.tune_calls.append((len(xq), len(xc)))
        self._set_scale(xq, xc)
        e, c = _dist(xq, xc, "euclidean") / self.scale[0], _dist(xq, xc, "cosine") / self.scale[1]
        best, best_score = 1.0, -1.0
        for a in sorted(ALPHA_GRID, reverse=True):
            score = float(np.mean(1 / ranks_of_truth(a * e + (1 - a) * c, truth)))
            if score > best_score + 1e-12:
                best, best_score = a, score
        self.alpha = best
        return best

    def tune_halves(self, xa: np.ndarray, xb: np.ndarray) -> float:
        """Halves exam: pick α on training players' two halves, both directions counted, as in scoring."""
        from ml.eval.crossseason import ranks_of_truth
        n = len(xa)
        self.tune_calls.append((n, n))
        self._set_scale(xa, xb)
        e, c = _dist(xa, xb, "euclidean") / self.scale[0], _dist(xa, xb, "cosine") / self.scale[1]
        idx = np.arange(n)
        best, best_score = 1.0, -1.0
        for a in sorted(ALPHA_GRID, reverse=True):
            d = a * e + (1 - a) * c
            score = float(np.mean(np.concatenate([1 / ranks_of_truth(d, idx), 1 / ranks_of_truth(d.T, idx)])))
            if score > best_score + 1e-12:
                best, best_score = a, score
        self.alpha = best
        return best


def top_k(d: np.ndarray, k: int, exclude_self: bool = True) -> np.ndarray:
    """Indices of the k nearest per row (stable order), excluding the row itself."""
    d = d.copy()
    if exclude_self:
        np.fill_diagonal(d, np.inf)
    return np.argsort(d, axis=1, kind="stable")[:, :k]


def step2_methods() -> list[Method]:
    def maha():
        return MahalanobisMethod("mahalanobis_b0", "Mahalanobis distance on V1's statistics (covariance from "
                                 "training players)", features="B0")
    return [
        maha(),
        ShrinkMethod("mahalanobis_b0_shrunk", "Mahalanobis on V1's statistics after per-statistic shrinkage",
                     inner=maha(), mode="per_stat"),
        HybridMethod("hybrid_b0", "Blend of Euclidean and cosine on V1's statistics, blend tuned on training "
                     "players", features="B0"),
    ]
