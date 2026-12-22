"""Player types: a Gaussian mixture per position on V1's statistics (ML_ROADMAP Stage 3 step 4).

A mixture always returns groups, whether or not there are any. So a position's types are offered only when
they pass every check below, repeated on each build; otherwise the build stores the reason instead:

1. at least MIN_PLAYERS players in the pool;
2. BIC prefers two or more types to a single group;
3. refitting on random 80% samples gives nearly the same types (median adjusted Rand index >= MIN_REFIT);
4. a player's type from odd gameweeks agrees with his type from even ones (>= MIN_HALVES).

On dataset 8 (gameweek 15) only midfielders pass. Defenders pass 1 to 3 and fail 4 (0.05): their groups mostly
record who happened to score. MIN_REFIT was fixed before looking at results; MIN_HALVES was added after
seeing them, because the roadmap asks for the check, so it is a judgement and not a calibrated threshold.

Types are lettered and described by their mean per-90 statistics. They are not roles, grades or a ranking.
Memberships are the mixture's probabilities, which a small pool makes look more certain than they are.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import adjusted_rand_score
from sklearn.mixture import GaussianMixture

from backend.similarity.settings import B0

MAX_TYPES = 3
MIN_PLAYERS = 40
MIN_REFIT = 0.6
MIN_HALVES = 0.4
REFITS = 20
HALF_SHARE = 0.4          # minutes a player needs in each half, as a share of the pool's threshold
REG = 0.05                # added to every variance (of z-scores), so a statistic of mostly zeros cannot collapse one


def _fit(x: np.ndarray, k: int, seed: int = 0) -> GaussianMixture:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        return GaussianMixture(k, covariance_type="diag", reg_covar=REG, n_init=5, random_state=seed).fit(x)


def position_types(rates: pd.DataFrame, odd: pd.DataFrame, even: pd.DataFrame, position: str, min_minutes: int) -> dict:
    """The types of one position, or why there are none. Frames are per-90 rates (ml.data.frames.per90)."""
    pool = rates[(rates["position"] == position) & (rates["minutes"] >= min_minutes)]
    stats = [s for s in B0[position] if s in pool.columns and pool[s].notna().any()]
    pool = pool.dropna(subset=stats)
    raw = pool[stats].to_numpy(float)
    stats = [s for s, sd in zip(stats, raw.std(axis=0) if len(raw) else []) if sd > 0]
    out = {"pool_size": len(pool), "statistics": stats, "status": "not_offered", "checks": None, "types": [], "members": {}}
    if len(pool) < MIN_PLAYERS or not stats:
        return {**out, "reason": f"Only {len(pool)} players have enough minutes; at least {MIN_PLAYERS} are needed."}

    raw = pool[stats].to_numpy(float)
    mean, sd = raw.mean(axis=0), raw.std(axis=0)
    x = (raw - mean) / sd
    fits = {k: _fit(x, k) for k in range(1, MAX_TYPES + 1)}
    best = min(fits, key=lambda k: fits[k].bic(x))
    if best == 1:
        return {**out, "reason": "One group describes these players better than several."}

    model = fits[best]
    base = model.predict(x)
    rng = np.random.default_rng(0)
    refits = []
    for seed in range(REFITS):
        take = rng.choice(len(x), int(0.8 * len(x)), replace=False)
        refits.append(adjusted_rand_score(base, _fit(x[take], best, seed).predict(x)))
    refit = float(np.median(refits))

    need = HALF_SHARE * min_minutes
    both = [i for i in pool.index if all(i in h.index and h.at[i, "minutes"] >= need and h.loc[i, stats].notna().all()
                                         for h in (odd, even))]
    halves = 0.0
    if len(both) >= MIN_PLAYERS // 2:
        halves = float(adjusted_rand_score(*(model.predict((h.loc[both, stats].to_numpy(float) - mean) / sd)
                                             for h in (odd, even))))
    out["checks"] = {"refit": round(refit, 2), "halves": round(halves, 2), "halves_players": len(both),
                     "min_refit": MIN_REFIT, "min_halves": MIN_HALVES}
    if refit < MIN_REFIT:
        return {**out, "reason": "The groups change too much when some of the players are left out."}
    if halves < MIN_HALVES:
        return {**out, "reason": "Players do not keep the same group from one half of the gameweeks to the other."}

    # Lettered by size, largest first, so the letters do not depend on the fit's internal order.
    order = sorted(range(best), key=lambda k: (-int((base == k).sum()), k))
    share = model.predict_proba(x)[:, order]
    types = []
    for letter, k in zip("ABC", order):
        z = x[base == k].mean(axis=0)
        types.append({"id": letter, "players": int((base == k).sum()),
                      "per_90": {s: round(float(v), 4) for s, v in zip(stats, raw[base == k].mean(axis=0))},
                      "difference": {s: round(float(v), 2) for s, v in zip(stats, z)}})
    return {**out, "status": "ok", "reason": None, "types": types,
            "pool_per_90": {s: round(float(v), 4) for s, v in zip(stats, mean)},
            "members": {str(i): [round(float(v), 3) for v in row] for i, row in zip(pool.index, share)}}
