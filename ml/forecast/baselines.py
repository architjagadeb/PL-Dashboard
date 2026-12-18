"""Forecasting groundwork (ML_ROADMAP Stage 4): baselines and a rolling, time-based evaluation. NumPy and
pandas only; no learned model yet.

Target, for every player still in the league at forecast origin N (he has a row in gameweek N):
- minutes: his total minutes over the next HORIZON gameweeks, N+1 to N+3;
- per-90 output for each of V1's statistics for his position (B0: 7, or 5 for goalkeepers) over the
  same gameweeks: window total ÷ window minutes × 90. Scored only when he plays PER90_MIN_MINUTES+
  in the window, because a per-90 from a few minutes is mostly noise.

Baselines, each using only gameweeks ≤ N (``history`` is the only door to the data):
- "last5":  his last RECENT gameweeks (N−4..N). Minutes per gameweek × HORIZON. Per-90 = the 5
            gameweeks' total ÷ their minutes × 90; if he played no minutes in them, his season rate.
- "season": every gameweek ≤ N, in the same way.
Minutes per gameweek counts every gameweek he has a row in (0 when he did not play). Double and blank
gameweeks are not modelled: none have occurred this season (ML_DATA), and a known fixture count could
scale the forecast later.

Uncertainty range, nominal 80%: forecast + the 10th and 90th percentiles of the same baseline's past
errors (actual − forecast) for the same target and position, taken ONLY from earlier origins whose whole
window had finished by gameweek N (origin + HORIZON ≤ N). Fewer than MIN_RESIDUALS past errors: no
range. Clipped at 0, since minutes and per-90 values cannot be negative.

Metrics, over every (origin, player) pair: mean absolute error (MAE) per target, and coverage: how often
the actual value falls inside the range. A well-calibrated 80% range covers about 80%.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.similarity.settings import SimilaritySettings

HORIZON = 3
RECENT = 5
FIRST_ORIGIN = 5
PER90_MIN_MINUTES = 180
MIN_RESIDUALS = 30
LOWER, UPPER = 0.10, 0.90
KINDS = ("last5", "season")
STATS = {pos: list(feats) for pos, feats in SimilaritySettings().features.items()}
ALL_STATS = sorted({s for feats in STATS.values() for s in feats})


def history(gw: pd.DataFrame, origin: int) -> pd.DataFrame:
    """Everything known at forecast origin N: gameweeks ≤ N only."""
    return gw[gw["gameweek_number"] <= origin]


def _rates(h: pd.DataFrame) -> pd.DataFrame:
    g = h.groupby("player_id")
    minutes = g["minutes"].sum()
    out = pd.DataFrame({"minutes_per_gw": minutes / g.size()})
    for s in ALL_STATS:
        out[s] = (g[s].sum(min_count=1) / minutes * 90).where(minutes > 0)
    return out


def forecast(gw: pd.DataFrame, origin: int, kind: str) -> pd.DataFrame:
    """One row per player with a row in gameweek ``origin``: position, minutes (window total) and the
    per-90 forecasts for his position's statistics (NaN elsewhere)."""
    h = history(gw, origin)
    current = h[h["gameweek_number"] == origin].set_index("player_id")["position"]
    season = _rates(h)
    rates = season if kind == "season" else _rates(h[h["gameweek_number"] > origin - RECENT])
    rates = rates.reindex(current.index)
    if kind == "last5":
        rates[ALL_STATS] = rates[ALL_STATS].fillna(season.reindex(current.index)[ALL_STATS])
    out = pd.DataFrame({"position": current, "minutes": rates["minutes_per_gw"] * HORIZON})
    for s in ALL_STATS:
        out[s] = rates[s].where(current.map(lambda p, s=s: s in STATS[p]))
    return out


def actual(gw: pd.DataFrame, origin: int) -> pd.DataFrame:
    """What happened in N+1..N+HORIZON, for players present in all of those gameweeks."""
    w = gw[(gw["gameweek_number"] > origin) & (gw["gameweek_number"] <= origin + HORIZON)]
    g = w.groupby("player_id")
    full = g.size() == HORIZON
    minutes = g["minutes"].sum()
    out = pd.DataFrame({"minutes": minutes})
    for s in ALL_STATS:
        out[s] = (g[s].sum(min_count=1) / minutes * 90).where(minutes >= PER90_MIN_MINUTES)
    return out[full]


def origins(gw: pd.DataFrame) -> list[int]:
    last = int(gw["gameweek_number"].max())
    return list(range(FIRST_ORIGIN, last - HORIZON + 1))


def errors(gw: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Long table: origin, player, position, target, forecast, actual, error (actual − forecast)."""
    rows = []
    for n in origins(gw):
        f, a = forecast(gw, n, kind), actual(gw, n)
        both = f.index.intersection(a.index)
        for t in ["minutes", *ALL_STATS]:
            fc, ac = f.loc[both, t], a.loc[both, t]
            ok = fc.notna() & ac.notna()
            rows.append(pd.DataFrame({"origin": n, "player_id": both[ok], "position": f.loc[both[ok], "position"].to_numpy(),
                                      "target": t, "forecast": fc[ok].to_numpy(), "actual": ac[ok].to_numpy()}))
    out = pd.concat(rows, ignore_index=True)
    out["error"] = out["actual"] - out["forecast"]
    return out


def ranges(err: pd.DataFrame) -> pd.DataFrame:
    """Adds lo/hi: each row's range from errors of EARLIER origins whose window ended by this origin."""
    err = err.copy()
    err["lo"], err["hi"] = np.nan, np.nan
    for (t, pos), part in err.groupby(["target", "position"]):
        for n in sorted(part["origin"].unique()):
            past = part.loc[part["origin"] + HORIZON <= n, "error"].to_numpy()
            if len(past) < MIN_RESIDUALS:
                continue
            idx = part.index[part["origin"] == n]
            lo, hi = np.quantile(past, [LOWER, UPPER])
            err.loc[idx, "lo"] = np.maximum(err.loc[idx, "forecast"] + lo, 0)
            err.loc[idx, "hi"] = np.maximum(err.loc[idx, "forecast"] + hi, 0)
    return err


def summarise(err: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    e = err.assign(abs_error=err["error"].abs(),
                   inside=((err["actual"] >= err["lo"]) & (err["actual"] <= err["hi"])).where(err["lo"].notna()))
    g = e.groupby(by)
    return pd.DataFrame({"pairs": g.size(), "mae": g["abs_error"].mean(), "mean_actual": g["actual"].mean(),
                         "range_pairs": g["inside"].count(), "coverage": g["inside"].mean()})
