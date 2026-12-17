"""E2 rerun: odd/even split-half reliability (Spearman rho) by position, with a seeded bootstrap CI.

Players with at least `half_minutes` in both the odd and the even gameweeks. Each player's per-90
value in the odd gameweeks is rank-correlated with the even gameweeks. Undefined (NaN) where a half
has no variation, as E2's "—".
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, per90, rate_codes, season_totals, spearman
from analysis.eda.source import Snapshot


def halves(snapshot: Snapshot, config: EdaConfig):
    m = snapshot.matches
    odd = season_totals(snapshot, m[m["gameweek_number"] % 2 == 1])
    even = season_totals(snapshot, m[m["gameweek_number"] % 2 == 0])
    keep = odd.index[(odd["minutes"] >= config.half_minutes) & (even["minutes"] >= config.half_minutes)]
    codes = rate_codes(snapshot)
    return odd.loc[keep], per90(odd.loc[keep], codes), per90(even.loc[keep], codes)


def _bootstrap(x: np.ndarray, y: np.ndarray, rng: np.random.Generator, config: EdaConfig) -> tuple[float, float]:
    n = len(x)
    if n < 3 or np.isnan(spearman(x, y)):
        return float("nan"), float("nan")
    draws = []
    for _ in range(config.bootstrap_resamples):
        idx = rng.integers(0, n, n)
        r = spearman(x[idx], y[idx])
        if not np.isnan(r):
            draws.append(r)
    if not draws:
        return float("nan"), float("nan")
    alpha = (1 - config.bootstrap_confidence) / 2
    return float(np.quantile(draws, alpha)), float(np.quantile(draws, 1 - alpha))


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    info, odd, even = halves(snapshot, config)
    codes = rate_codes(snapshot)
    rows = []
    for p_index, pos in enumerate(POSITIONS):
        ids = info.index[info["position_code"] == pos]
        for s_index, code in enumerate(codes):
            x, y = odd.loc[ids, code].to_numpy(), even.loc[ids, code].to_numpy()
            # one generator per (position, statistic), derived from the recorded seed: order-independent
            rng = np.random.default_rng(np.random.SeedSequence([config.seed, p_index, s_index]))
            low, high = _bootstrap(x, y, rng, config)
            rows.append({"position": pos, "statistic": code, "n_players": len(ids), "rho": spearman(x, y),
                         "ci_low": low, "ci_high": high})
    return {"e2_reliability": pd.DataFrame(rows)}
