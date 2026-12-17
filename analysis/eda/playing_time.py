"""How playing time shapes the data.

- Share of available minutes: minutes ÷ (match rows × 90), by position.
- Starts versus substitute appearances, by position.
- Per-90 spread by minutes interval (the low-minutes "funnel"), by position and statistic.
- Pooled per-90 rates in matches started versus matches as a substitute, by position.
- Association between minutes and per-90 rates at the comparison threshold (Spearman), by position.
Intervals are descriptive strata, not an FR-28 threshold.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, per90, rate_codes, season_totals, spearman
from analysis.eda.source import Snapshot


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    codes = rate_codes(snapshot)
    rates = per90(totals, codes)
    rows_share, rows_role, rows_funnel, rows_rate, rows_assoc = [], [], [], [], []

    m = snapshot.matches.merge(snapshot.players[["player_id", "position_code"]], on="player_id")
    played = m[m["minutes"] > 0]
    edges = [*config.minutes_bands, np.inf]
    for pos in POSITIONS:
        t = totals[(totals["position_code"] == pos) & (totals["match_rows"] > 0)]
        share = t["minutes"] / (t["match_rows"] * 90)
        rows_share.append({"position": pos, "players": len(t), **{f"q{int(q*100):02d}": share.quantile(q)
                                                                   for q in config.quantiles},
                           "share_zero": float((share == 0).mean())})

        p = played[played["position_code"] == pos]
        starts, subs = p[p["starts"] == 1], p[p["starts"] == 0]
        rows_role.append({"position": pos, "appearances": len(p), "starts": len(starts), "sub_appearances": len(subs),
                          "share_sub": len(subs) / len(p) if len(p) else float("nan"),
                          "mean_minutes_start": starts["minutes"].mean(), "mean_minutes_sub": subs["minutes"].mean()})
        for code in codes:
            if code == "starts":
                continue
            rate_start = starts[code].sum() / starts["minutes"].sum() * 90 if len(starts) else float("nan")
            rate_sub = subs[code].sum() / subs["minutes"].sum() * 90 if len(subs) else float("nan")
            rows_rate.append({"position": pos, "statistic": code, "per90_started": rate_start, "per90_sub": rate_sub})

        in_pos = totals["position_code"] == pos
        for low, high in zip(edges[:-1], edges[1:]):
            ids = totals.index[in_pos & (totals["minutes"] >= low) & (totals["minutes"] < high)]
            for code in codes:
                v = rates.loc[ids, code]
                rows_funnel.append({"position": pos, "minutes_from": low,
                                    "minutes_below": None if np.isinf(high) else int(high), "statistic": code,
                                    "n": len(v), "sd": v.std(ddof=1), "iqr": v.quantile(0.75) - v.quantile(0.25),
                                    "q95": v.quantile(0.95), "max": v.max()})

        ids = totals.index[in_pos & (totals["minutes"] >= config.comparison_minutes)]
        for code in codes:
            rows_assoc.append({"position": pos, "statistic": code, "n": len(ids),
                               "spearman_minutes_vs_per90": spearman(totals.loc[ids, "minutes"], rates.loc[ids, code])})
    return {"playing_time_share": pd.DataFrame(rows_share), "playing_time_roles": pd.DataFrame(rows_role),
            "playing_time_funnel": pd.DataFrame(rows_funnel), "playing_time_start_vs_sub": pd.DataFrame(rows_rate),
            "playing_time_minutes_association": pd.DataFrame(rows_assoc)}
