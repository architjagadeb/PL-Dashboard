"""Conformal range calibration (ML_ROADMAP Stage 4), NumPy only.

The quantile models' 10th–90th percentile ranges came out miscalibrated (too wide for minutes, too
narrow for xA, CBI and recoveries). Conformalized quantile regression (Romano, Patterson and Candès,
2019) fixes the coverage with one number per target and origin:

1. For every earlier forecast whose window had FINISHED by the current origin N (o + HORIZON ≤ N), its
   conformity score is how far the actual value fell outside its range:
       E = max(lo − actual, actual − hi)
   (negative when it fell inside, by the distance to the nearer edge).
2. The margin Q is the k-th smallest of those n scores, k = ⌈(n + 1) · 0.8⌉ (the finite-sample
   correction: slightly above the plain 80th percentile).
3. The calibrated range at N is [lo − Q, hi + Q], clipped at 0. Q > 0 widens every player's range by the
   same amount; Q < 0 narrows it. Each player keeps his own width relative to others.

The window being scored never enters: its actual values are not known at N. With fewer than
MIN_SCORES finished forecasts, no calibrated range is given.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ml.forecast import baselines as b

TARGET_COVERAGE = 0.80
MIN_SCORES = 30


def margin(lo: np.ndarray, hi: np.ndarray, actual: np.ndarray, coverage: float = TARGET_COVERAGE) -> float | None:
    scores = np.maximum(np.asarray(lo) - actual, np.asarray(actual) - hi)
    n = len(scores)
    if n < MIN_SCORES:
        return None
    k = min(n, math.ceil((n + 1) * coverage))           # the k-th smallest score
    return float(np.sort(scores)[k - 1])


def calibrate(rows: pd.DataFrame, by: tuple[str, ...] = ()) -> pd.DataFrame:
    """``rows``: model forecasts (origin, player_id, target, lo, hi, actual, ...), one origin per forecast.
    Adds lo_cal, hi_cal and margin, using for origin N only rows with origin + HORIZON ≤ N.

    ``by``: columns known at the origin (such as ``regular``) that get their own margin ("group-wise" or
    Mondrian conformal calibration): each group then covers 80% on its own, not just on average."""
    out = rows.copy()
    out["lo_cal"], out["hi_cal"], out["margin"] = np.nan, np.nan, np.nan
    for _, part in out.groupby(["target", *by]):
        for n in sorted(part["origin"].unique()):
            past = part[(part["origin"] + b.HORIZON <= n) & part["actual"].notna()]
            q = margin(past["lo"].to_numpy(), past["hi"].to_numpy(), past["actual"].to_numpy())
            if q is None:
                continue
            idx = part.index[part["origin"] == n]
            out.loc[idx, "margin"] = q
            out.loc[idx, "lo_cal"] = np.maximum(out.loc[idx, "lo"] - q, 0)
            out.loc[idx, "hi_cal"] = np.maximum(out.loc[idx, "hi"] + q, 0)
    return out


def coverage(rows: pd.DataFrame, lo: str, hi: str) -> float:
    inside = (rows["actual"] >= rows[lo]) & (rows["actual"] <= rows[hi])
    return float(inside.mean()) if len(rows) else float("nan")
