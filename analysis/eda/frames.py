"""Shared derived frames: season totals and per-90 values (AC-027: statistic ÷ minutes × 90)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.source import Snapshot

POSITIONS = ("GKP", "DEF", "MID", "FWD")
NOT_FEATURES = ("minutes",)  # the per-90 denominator, never a rate itself


def rate_codes(snapshot: Snapshot) -> list[str]:
    return [c for c in snapshot.stat_codes if c not in NOT_FEATURES]


def season_totals(snapshot: Snapshot, matches: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per player in the population. Players without match rows get zero minutes."""
    m = snapshot.matches if matches is None else matches
    codes = snapshot.stat_codes
    sums = m.groupby("player_id")[codes].sum()
    sums["match_rows"] = m.groupby("player_id").size()
    sums["appearances"] = m.assign(played=m["minutes"] > 0).groupby("player_id")["played"].sum()
    out = snapshot.players.set_index("player_id").join(sums, how="left")
    for c in [*codes, "match_rows", "appearances"]:
        out[c] = out[c].fillna(0)
    return out.sort_index()


def per90(totals: pd.DataFrame, codes: list[str]) -> pd.DataFrame:
    """Per-90 values for players with minutes > 0; others are undefined (NaN), never zero."""
    played = totals[totals["minutes"] > 0]
    return played[codes].div(played["minutes"], axis=0) * 90


def spearman(x, y) -> float:
    """Spearman rho as Pearson correlation of average ranks (no SciPy). NaN if undefined."""
    x, y = pd.Series(np.asarray(x, float)), pd.Series(np.asarray(y, float))
    if len(x) < 3 or x.nunique() < 2 or y.nunique() < 2:
        return float("nan")
    return float(np.corrcoef(x.rank(method="average"), y.rank(method="average"))[0, 1])


def pearson(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])
