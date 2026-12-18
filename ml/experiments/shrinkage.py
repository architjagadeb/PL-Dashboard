"""Stage 3, step 1: minutes-based shrinkage of per-90 profiles (empirical Bayes), NumPy only.

The problem. A per-90 rate from 300 minutes is far noisier than one from 1,500: one lucky goal moves it
a lot. Before scaling, V1 treats both as equally certain.

The model, per statistic j and player i, with m_i minutes:
    observed rate  x_ij = true rate θ_ij + noise,   noise variance  s_j² · 90 / m_i
    true rates     θ_ij spread around the position average μ_j with variance τ_j²
The best estimate of θ_ij given x_ij (the posterior mean) is
    x̃_ij = w_ij · x_ij + (1 − w_ij) · μ_j,   w_ij = m_i / (m_i + k_j),   k_j = 90 · s_j² / τ_j²
so k_j, the STRENGTH, is in "pseudo-minutes": a player with k_j minutes is pulled halfway to the
average; one with 10 · k_j minutes moves about 9%. Few minutes: strong pull. Many: almost none.

Estimating the pieces, from TRAINING players only (never a scored player):
- s_j² (noise per 90-minute unit): a player's two halves share θ, so x_a − x_b is pure noise, with
  variance s_j² · (90/m_a + 90/m_b). Hence s_j² = mean over players of (x_a − x_b)² / (90/m_a + 90/m_b).
- τ_j² (real spread): the observed spread minus the noise part, var(x) − s_j² · mean(90/m), floored
  at a small positive value (then k_j is large: the statistic is mostly noise in that pool).
- μ_j: the minutes-weighted average of the training players in the same pool (same half or season).

Two ways to set the strength, both TUNED on training players only:
- "shared":   one k for every statistic, picked from SHARED_GRID;
- "per_stat": k_j = c · k̂_j, the empirical-Bayes estimates above times one multiplier c from
              MULTIPLIER_GRID (c = 1 is pure empirical Bayes).
Both grids contain 0, so tuning can switch shrinkage off. The tuning score is the exam's own retrieval
(MRR) among the training players. Ties go to the weaker pull.

Scaling after shrinkage. The shrunk values are z-scored with the OBSERVED pool's mean and standard
deviation (V1's own scaling parameters, population SD), not their own. Re-standardising by the shrunk
values' spread would undo the pull for any statistic where every player is pulled alike, and a
statistic that is mostly noise would get its full weight back. Keeping V1's scale also keeps "1 SD"
meaning the same thing in the explanations ("Matches on", "Differs on").

Leakage rule. The harness splits players into folds; for each fold, everything above (s², τ², μ,
the chosen strength, and PCA when it is the inner method) is fitted on the other folds' players, and
only the held-out fold is scored. ``ShrinkMethod.fit_calls`` records which players each fit saw.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ml.eval.methods import Method, PCAMethod

SHARED_GRID = (0.0, 45.0, 90.0, 180.0, 360.0, 720.0, 1440.0)      # pseudo-minutes
MULTIPLIER_GRID = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)
MAX_STRENGTH = 90.0 * 38 * 4    # cap: four seasons of pseudo-minutes (a statistic that is all noise)
TAU_FLOOR = 1e-9


def noise_variance(a: pd.DataFrame, b: pd.DataFrame, features: list[str]) -> pd.Series:
    """s_j² from players' two halves (rows: the same players, in the same order)."""
    inv = 90.0 / a["minutes"].to_numpy(float) + 90.0 / b["minutes"].to_numpy(float)
    diff = a[features].to_numpy(float) - b[features].to_numpy(float)
    return pd.Series((diff ** 2 / inv[:, None]).mean(axis=0), index=features)


def prior(frame: pd.DataFrame, features: list[str], s2: pd.Series) -> tuple[pd.Series, pd.Series]:
    """μ_j (minutes-weighted mean) and τ_j² (observed spread minus noise) of one pool."""
    m = frame["minutes"].to_numpy(float)
    x = frame[features].to_numpy(float)
    mu = (x * m[:, None]).sum(axis=0) / m.sum()
    tau2 = x.var(axis=0) - s2[features].to_numpy() * np.mean(90.0 / m)
    return pd.Series(mu, index=features), pd.Series(np.maximum(tau2, TAU_FLOOR), index=features)


def eb_strength(s2: pd.Series, tau2: pd.Series) -> pd.Series:
    return np.minimum(90.0 * s2 / tau2, MAX_STRENGTH)


def standardise(shrunk: pd.DataFrame, observed: pd.DataFrame, features: list[str]) -> np.ndarray:
    """z-score shrunk values with the observed pool's mean and SD (ddof 0, as V1)."""
    x = observed[features].to_numpy(float)
    mean, sd = x.mean(axis=0), x.std(axis=0)
    return (shrunk[features].to_numpy(float) - mean) / np.where(sd > 0, sd, 1.0)


def shrink(frame: pd.DataFrame, features: list[str], mu: pd.Series, k: pd.Series) -> pd.DataFrame:
    """x̃ = w·x + (1 − w)·μ with w = m / (m + k), per statistic. Other columns are kept."""
    out = frame.copy()
    m = frame["minutes"].to_numpy(float)[:, None]
    kk = k[features].to_numpy(float)[None, :]
    w = np.where(kk > 0, m / (m + kk), 1.0)
    out[features] = w * frame[features].to_numpy(float) + (1 - w) * mu[features].to_numpy(float)[None, :]
    return out


@dataclass
class Fitted:
    """What one fold learned: per-statistic noise, the chosen setting and the resulting strengths."""
    s2: pd.Series
    setting: float                 # k (shared) or c (per_stat)
    strength: dict = field(default_factory=dict)   # pool name -> pd.Series of k_j


@dataclass
class ShrinkMethod(Method):
    """Shrink, then the inner method (V1's Euclidean, cosine, or PCA then Euclidean) on the result."""
    inner: Method | None = None
    mode: str = "per_stat"         # "shared" | "per_stat"
    learned: bool = True
    shrinks: bool = True
    fit_calls: list = field(default_factory=list, repr=False)   # training player ids per fit (leakage spy)
    chosen: list = field(default_factory=list, repr=False)      # the setting each fold picked (reported)
    last: Fitted | None = None

    def __post_init__(self):
        self.features, self.scaling, self.metric = self.inner.features, "position", self.inner.metric

    def feature_list(self, position: str, usable: list[str]) -> list[str]:
        return self.inner.feature_list(position, usable)

    def fit(self, train: np.ndarray) -> None:
        self.inner.fit(train)

    def embed(self, x: np.ndarray) -> np.ndarray:
        return self.inner.embed(x)

    @staticmethod
    def standardise(shrunk: pd.DataFrame, observed: pd.DataFrame, features: list[str]) -> np.ndarray:
        return standardise(shrunk, observed, features)

    # --- strengths -------------------------------------------------------------------------------
    def strengths(self, s2: pd.Series, tau2: pd.Series, setting: float) -> pd.Series:
        if self.mode == "shared":
            return pd.Series(setting, index=s2.index)
        return eb_strength(s2, tau2) * setting

    def grid(self) -> tuple[float, ...]:
        return SHARED_GRID if self.mode == "shared" else MULTIPLIER_GRID

    def apply(self, pools: dict[str, pd.DataFrame], train: dict[str, pd.Index], features: list[str],
              s2: pd.Series, setting: float) -> tuple[dict[str, pd.DataFrame], dict[str, pd.Series]]:
        """Shrink every row of each pool, with μ and τ² from that pool's training rows only."""
        out, ks = {}, {}
        for name, frame in pools.items():
            mu, tau2 = prior(frame.loc[train[name]], features, s2)
            ks[name] = self.strengths(s2, tau2, setting)
            out[name] = shrink(frame, features, mu, ks[name])
        return out, ks

    # --- the two exams ---------------------------------------------------------------------------
    def fit_halves(self, a: pd.DataFrame, b: pd.DataFrame, features: list[str], train: pd.Index) -> Fitted:
        """Halves exam: estimate s² and tune the strength on the training players' own halves."""
        self.fit_calls.append(tuple(sorted(train)))
        s2 = noise_variance(a.loc[train], b.loc[train], features)
        best, best_score = 0.0, -1.0
        for setting in self.grid():
            pools, _ = self.apply({"a": a.loc[train], "b": b.loc[train]}, {"a": train, "b": train}, features, s2, setting)
            score = _halves_mrr(self, pools["a"], pools["b"], a.loc[train], b.loc[train], features)
            if score > best_score + 1e-12:
                best, best_score = setting, score
        self.last = Fitted(s2, best)
        return self.last

    def fit_cross(self, past: pd.DataFrame, this: pd.DataFrame, halves: tuple[pd.DataFrame, pd.DataFrame],
                  features: list[str], queries: pd.Index, held_out: pd.Index) -> Fitted:
        """Cross-season exam. ``past``: last season's position pool; ``this``: this season's candidates.
        Held-out players are removed from every pool before anything is estimated: s² comes from this
        season's halves of the remaining players, and the strength is tuned on the remaining queries
        (last season → this season)."""
        past_train, this_train = past.index.difference(held_out), this.index.difference(held_out)
        train_queries = queries.difference(held_out)
        self.fit_calls.append(tuple(sorted(set(past_train) | set(this_train))))
        a, b = halves
        both = this_train.intersection(a.index).intersection(b.index)
        ok = ((a.loc[both, "minutes"] > 0).to_numpy() & (b.loc[both, "minutes"] > 0).to_numpy()
              & a.loc[both, features].notna().all(axis=1).to_numpy() & b.loc[both, features].notna().all(axis=1).to_numpy())
        s2 = noise_variance(a.loc[both[ok]], b.loc[both[ok]], features)
        best, best_score = 0.0, -1.0
        for setting in self.grid():
            pools, _ = self.apply({"past": past.loc[past_train], "this": this.loc[this_train]},
                                  {"past": past_train, "this": this_train}, features, s2, setting)
            score = _cross_mrr(self, pools["past"], pools["this"], past.loc[past_train], this.loc[this_train],
                               features, train_queries)
            if score > best_score + 1e-12:
                best, best_score = setting, score
        self.last = Fitted(s2, best)
        return self.last


def _embed_pair(method: ShrinkMethod, xa: np.ndarray, xb: np.ndarray) -> tuple[np.ndarray, np.ndarray, str]:
    if method.inner.learned:
        method.inner.fit(np.vstack([xa, xb]))
        return method.inner.embed(xa), method.inner.embed(xb), "euclidean"
    return method.inner.embed(xa), method.inner.embed(xb), method.inner.metric


def _halves_mrr(method: ShrinkMethod, a: pd.DataFrame, b: pd.DataFrame, obs_a: pd.DataFrame, obs_b: pd.DataFrame,
                features: list[str]) -> float:
    """Tuning score: self-retrieval MRR among the given (training) players, both directions."""
    from ml.eval import harness
    ea, eb, metric = _embed_pair(method, standardise(a, obs_a, features), standardise(b, obs_b, features))
    r = np.concatenate([harness.ranks_of_self(harness._cross(ea, eb, metric)),
                        harness.ranks_of_self(harness._cross(eb, ea, metric))])
    return float(np.mean(1 / r))


def _cross_mrr(method: ShrinkMethod, past: pd.DataFrame, this: pd.DataFrame, obs_past: pd.DataFrame,
               obs_this: pd.DataFrame, features: list[str], queries: pd.Index) -> float:
    from ml.eval import harness
    from ml.eval.crossseason import ranks_of_truth
    queries = queries.intersection(this.index).intersection(past.index)
    if len(queries) < 2:
        return 0.0
    zp = pd.DataFrame(standardise(past, obs_past, features), index=past.index)
    zt = pd.DataFrame(standardise(this, obs_this, features), index=this.index)
    xq, xc = zp.loc[queries].to_numpy(float), zt.to_numpy(float)
    eq, ec, metric = _embed_pair(method, xq, xc)
    truth = np.array([zt.index.get_loc(q) for q in queries])
    return float(np.mean(1 / ranks_of_truth(harness._cross_rect(eq, ec, metric), truth)))


def stage3_methods() -> list[Method]:
    """Step 1 of Stage 3, all on V1's 7 statistics (B0). Shrunk cosine and PCA use the per-statistic
    (empirical Bayes) strength, chosen before any result was seen."""
    def cos():
        return Method("cosine_b0", "Cosine distance on V1's statistics, z-scored in the position",
                      features="B0", metric="cosine")

    def pca():
        return PCAMethod("pca_b0", "PCA (90% of training variance) then Euclidean, on V1's statistics",
                         features="B0")

    def v1():
        return Method("v1_exact", "Frozen V1", features="B0")
    return [
        v1(), cos(), pca(),
        ShrinkMethod("v1_shrunk_shared", "V1 after shrinkage, one strength for all statistics",
                     inner=v1(), mode="shared"),
        ShrinkMethod("v1_shrunk_per_stat", "V1 after shrinkage, one strength per statistic (empirical Bayes)",
                     inner=v1(), mode="per_stat"),
        ShrinkMethod("cosine_b0_shrunk", "Cosine on V1's statistics after per-statistic shrinkage",
                     inner=cos(), mode="per_stat"),
        ShrinkMethod("pca_b0_shrunk", "PCA then Euclidean on V1's statistics after per-statistic shrinkage",
                     inner=pca(), mode="per_stat"),
    ]
