"""Missing values and low minutes.

- Eligibility by position and level: players with a per-90 profile, and those without (no minutes or
  below the level). Below-level players are still in the directory (FR-29); this is descriptive.
- Shrinkage (open decision 6), evaluated as an OPTION, not applied: a player's per-90 rate pulled
  toward the position's pooled rate with a prior of k minutes,
      shrunk = (total + rate_pos × k / 90) / (minutes + k) × 90.
  Compared on split-half reliability (with a lower and the usual half threshold) and on how much it
  reorders players at each level.
"""

from __future__ import annotations

import pandas as pd

from analysis.eda.frames import POSITIONS, season_totals, spearman
from analysis.eda.source import Snapshot
from analysis.features.common import split_half
from analysis.features.config import FeatureConfig


def shrink(totals: pd.DataFrame, codes: list[str], k: int, prior: pd.Series) -> pd.DataFrame:
    return (totals[codes].add(prior[codes] * k / 90, axis=1)).div(totals["minutes"] + k, axis=0) * 90


def pooled_rate(totals: pd.DataFrame, codes: list[str]) -> pd.Series:
    played = totals[totals["minutes"] > 0]
    return played[codes].sum() / played["minutes"].sum() * 90


def run(snapshot: Snapshot, config: FeatureConfig, sets: dict) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    elig = []
    for pos in POSITIONS:
        t = totals[totals["position_code"] == pos]
        for level in config.levels:
            elig.append({"position": pos, "level": level, "players": len(t), "no_minutes": int((t["minutes"] == 0).sum()),
                         "below_level_with_minutes": int(((t["minutes"] > 0) & (t["minutes"] < level)).sum()),
                         "profile_at_level": int((t["minutes"] >= level).sum())})
    rel_rows, order_rows = [], []
    m = snapshot.matches
    for pos in POSITIONS:
        features = list(dict.fromkeys(s for k, v in sets.items() if k[1] == pos and k[0] in ("B0", "B1") for s in v))
        if not features:
            continue
        in_pos = totals[totals["position_code"] == pos]
        for half in config.shrinkage_half_minutes:
            odd_t, even_t, _, _ = split_half(snapshot, features, pos, half)
            odd_all = season_totals(snapshot, m[m["gameweek_number"] % 2 == 1])
            even_all = season_totals(snapshot, m[m["gameweek_number"] % 2 == 0])
            prior_odd = pooled_rate(odd_all[odd_all["position_code"] == pos], features)
            prior_even = pooled_rate(even_all[even_all["position_code"] == pos], features)
            for k in config.shrinkage_minutes:
                a, b = shrink(odd_t, features, k, prior_odd), shrink(even_t, features, k, prior_even)
                for f in features:
                    rel_rows.append({"position": pos, "half_minutes": half, "k_minutes": k, "statistic": f,
                                     "n_players": len(odd_t), "rho": spearman(a[f], b[f])})
        prior = pooled_rate(in_pos, features)
        for level in config.levels:
            t = in_pos[in_pos["minutes"] >= level]
            raw = shrink(t, features, 0, prior)
            for k in config.shrinkage_minutes[1:]:
                s = shrink(t, features, k, prior)
                for f in features:
                    order_rows.append({"position": pos, "level": level, "k_minutes": k, "statistic": f,
                                       "spearman_raw_vs_shrunk": spearman(raw[f], s[f])})
    return {"missing_eligibility": pd.DataFrame(elig), "shrinkage_reliability": pd.DataFrame(rel_rows),
            "shrinkage_reordering": pd.DataFrame(order_rows)}
