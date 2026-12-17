"""Per-statistic distributions by position (extends E2's zero share and spread).

For every position, descriptive minutes band and statistic: count, share of zero season totals,
mean, sd, quantiles, skewness and maximum of the per-90 value. Also the minutes distribution itself.
"""

from __future__ import annotations

import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, per90, rate_codes, season_totals
from analysis.eda.source import Snapshot


def _describe(values: pd.Series, totals: pd.Series, quantiles) -> dict:
    d = {"n": int(values.size), "share_zero_total": float((totals == 0).mean()) if totals.size else float("nan"),
         "mean": values.mean(), "sd": values.std(ddof=1), "skew": values.skew(), "max": values.max()}
    for q in quantiles:
        d[f"q{int(round(q * 100)):02d}"] = values.quantile(q)
    return d


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    codes = rate_codes(snapshot)
    rates = per90(totals, codes)
    rows, minute_rows = [], []
    for pos in POSITIONS:
        in_pos = totals["position_code"] == pos
        for band in config.minutes_bands:
            ids = totals.index[in_pos & (totals["minutes"] >= band)]
            for code in codes:
                rows.append({"position": pos, "min_minutes": band, "statistic": code,
                             **_describe(rates.loc[ids, code], totals.loc[ids, code], config.quantiles)})
        played = totals.loc[in_pos & (totals["minutes"] > 0), "minutes"]
        minute_rows.append({"position": pos, **_describe(played, played, config.quantiles)})
    minutes = pd.DataFrame(minute_rows).drop(columns="share_zero_total")
    return {"distributions_per90": pd.DataFrame(rows), "distributions_minutes": minutes}
