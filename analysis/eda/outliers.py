"""Outliers in per-90 values, by position. FLAGGED ONLY: nothing is removed or altered.

Two descriptive flags per value, within a position and descriptive minutes band:
- robust z = 0.6745 (x − median) / MAD, flagged when |z| > robust_z_flag (Iglewicz–Hoaglin). When the
  MAD is 0 (many zeros), the mean absolute deviation × 1.2533 is used instead; if that is 0 too, no flag;
- Tukey far-out: outside [Q1 − k·IQR, Q3 + k·IQR], only when IQR > 0.
Individual rows use internal player IDs (P<id>); EDA_REPORT.md reports only population-level counts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, per90, rate_codes, season_totals
from analysis.eda.source import Snapshot


def robust_z(values: pd.Series) -> pd.Series:
    median = values.median()
    mad = (values - median).abs().median()
    if mad > 0:
        return 0.6745 * (values - median) / mad
    mean_ad = (values - values.mean()).abs().mean()
    if mean_ad > 0:
        return (values - median) / (1.2533 * mean_ad)
    return pd.Series(np.zeros(len(values)), index=values.index)


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    codes = rate_codes(snapshot)
    rates = per90(totals, codes)
    summary, flags = [], []
    for pos in POSITIONS:
        for band in (config.minutes_bands[1], config.comparison_minutes):  # 90+ for contrast, and 450+
            ids = totals.index[(totals["position_code"] == pos) & (totals["minutes"] >= band)]
            minutes = totals.loc[ids, "minutes"]
            for code in codes:
                v = rates.loc[ids, code]
                z = robust_z(v)
                q1, q3 = v.quantile(0.25), v.quantile(0.75)
                iqr = q3 - q1
                far = ((v < q1 - config.iqr_fence_k * iqr) | (v > q3 + config.iqr_fence_k * iqr)) if iqr > 0 \
                    else pd.Series(False, index=v.index)
                flagged = z.abs() > config.robust_z_flag
                summary.append({
                    "position": pos, "min_minutes": band, "statistic": code, "n": len(v),
                    "flag_robust_z": int(flagged.sum()), "flag_iqr_far": int(far.sum()),
                    "share_flagged": float(flagged.mean()) if len(v) else float("nan"),
                    "median_minutes_flagged": float(minutes[flagged].median()) if flagged.any() else float("nan"),
                    "median_minutes_unflagged": float(minutes[~flagged].median()) if (~flagged).any() else float("nan")})
                for pid in v.index[flagged | far]:
                    flags.append({"player_ref": f"P{pid}", "position": pos, "min_minutes": band, "statistic": code,
                                  "per90": v[pid], "robust_z": z[pid], "robust_flag": bool(flagged[pid]),
                                  "iqr_far_flag": bool(far[pid]), "minutes": minutes[pid]})
    flag_table = pd.DataFrame(flags, columns=["player_ref", "position", "min_minutes", "statistic", "per90",
                                              "robust_z", "robust_flag", "iqr_far_flag", "minutes"])
    at = flag_table[(flag_table["min_minutes"] == config.comparison_minutes) & flag_table["robust_flag"]]
    per_player = at.groupby(["position", "player_ref"]).size().rename("statistics_flagged").reset_index()
    multi = per_player.groupby(["position", "statistics_flagged"]).size().rename("players").reset_index()
    return {"outlier_summary": pd.DataFrame(summary), "outlier_flags": flag_table,
            "outlier_multi_statistic": multi}
