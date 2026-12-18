"""Two-part minutes model (ML_ROADMAP Stage 4): does he play, and if so for how long.

For a forecast origin N and each gameweek g = N+1, N+2, N+3 of the window ("step" 1, 2, 3):

- Part 1, a classifier: the probability p_g that he plays at all in g (any minutes).
- Part 2, a regressor trained ONLY on appearances (rows with minutes > 0): his expected minutes m_g
  if he plays.

Both use the features at N (features.py) plus the step and his club's fixtures in g (number, home,
FPL difficulty). The step lets the model learn that g = N+3 is less certain than N+1.

Combining over the window:
- expected minutes  = Σ_g p_g · m_g (the mean of the total);
- the distribution of the total by simulation (SIMULATIONS draws per player): in each g he plays with
  probability p_g, and then plays m_g plus an error drawn from part 2's training residuals, kept
  between 1 and 90 × fixtures in g. Its median is a second point forecast (absolute error is
  minimised by a median, and a zero-heavy total's median can sit well below its mean); its 10th and
  90th percentiles are the range.

Two assumptions, stated: the three gameweeks are simulated independently (an injured player is
likelier to miss all three, so the ranges will be too narrow; calibration.py can correct the width),
and part 2's residuals are in-sample (also too narrow for the same reason).

Training is time-based as everywhere: for origin N, rows from origins o with o + HORIZON ≤ N only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.forecast import baselines as b
from ml.forecast import features as feat
from ml.forecast import models as m

SIMULATIONS = 2000
PROBABILITY_BINS = np.linspace(0, 1, 11)


def _classifier():
    from sklearn.ensemble import HistGradientBoostingClassifier
    params = {k: v for k, v in m.PARAMS.items()}
    return HistGradientBoostingClassifier(**params)


def _regressor():
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(loss="squared_error", **m.PARAMS)


def step_rows(gw: pd.DataFrame, matches: pd.DataFrame, sched: pd.DataFrame, origin: int) -> pd.DataFrame:
    """One row per (player at ``origin``, step 1..HORIZON): the features at the origin, the gameweek's
    fixtures for his club, and his minutes in that gameweek (NaN if he has no row in it)."""
    x = feat.build(gw, origin, feat.clubs_at(matches, origin), sched)
    clubs = feat.clubs_at(matches, origin).reindex(x.index)
    per_gw = sched.groupby(["club_id", "gameweek_number"]).agg(
        gw_fixtures=("fixture_id", "size"), gw_home=("home", "sum"), gw_difficulty=("difficulty", "mean"))
    parts = []
    for k in range(1, b.HORIZON + 1):
        g = origin + k
        fx = per_gw.reindex(pd.MultiIndex.from_arrays([clubs.to_numpy(), np.full(len(clubs), g)]))
        mins = gw[gw["gameweek_number"] == g].set_index("player_id")["minutes"].reindex(x.index)
        parts.append(x.assign(step=k, gw_fixtures=fx["gw_fixtures"].fillna(0).to_numpy(),
                              gw_home=fx["gw_home"].fillna(0).to_numpy(), gw_difficulty=fx["gw_difficulty"].to_numpy(),
                              minutes_gw=mins.to_numpy(), player_id=x.index))
    return pd.concat(parts, ignore_index=True)


FEATURE_DROP = ["minutes_gw", "player_id"]


def forecast_origin(gw, matches, sched, origin: int, classifier=_classifier, regressor=_regressor,
                    seed: int = m.SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Two-part forecasts for ``origin``: per player (expected, median, lo, hi, actual 3-gameweek
    minutes, regular) and per player-step (probability of playing, whether he played)."""
    train = pd.concat([step_rows(gw, matches, sched, o) for o in range(m.FIRST_TRAIN_ORIGIN, origin - b.HORIZON + 1)])
    train = train[train["minutes_gw"].notna()]
    xt = train.drop(columns=FEATURE_DROP)
    cat = [c == "position" for c in xt.columns]
    clf = classifier().set_params(categorical_features=cat).fit(xt, train["minutes_gw"] > 0)
    apps = train["minutes_gw"] > 0
    reg = regressor().set_params(categorical_features=cat).fit(xt[apps], train.loc[apps, "minutes_gw"])
    residuals = (train.loc[apps, "minutes_gw"] - reg.predict(xt[apps])).to_numpy()

    now = step_rows(gw, matches, sched, origin)
    xn = now.drop(columns=FEATURE_DROP)
    p = clf.predict_proba(xn)[:, 1] * (now["gw_fixtures"] > 0)            # no fixture, no minutes
    mins = reg.predict(xn)
    now = now.assign(p_play=p, m_if_plays=mins)

    players = now["player_id"].unique()
    shape = (len(players), b.HORIZON)
    order = now.sort_values(["player_id", "step"])
    P = order["p_play"].to_numpy().reshape(shape)
    M = order["m_if_plays"].to_numpy().reshape(shape)
    cap = np.maximum(order["gw_fixtures"].to_numpy().reshape(shape), 1) * 90
    rng = np.random.default_rng(seed + origin)
    plays = rng.random((SIMULATIONS, *shape)) < P
    noise = residuals[rng.integers(0, len(residuals), size=(SIMULATIONS, *shape))]
    total = (plays * np.clip(M + noise, 1, cap)).sum(axis=2)
    lo, med, hi = np.quantile(total, [m.QUANTILES[0], 0.5, m.QUANTILES[2]], axis=0)

    x_origin, y_origin = m.rows(gw, matches, sched, origin)
    sorted_players = np.sort(players)
    out = pd.DataFrame({"origin": origin, "player_id": sorted_players, "target": "minutes",
                        "expected": (P * np.clip(M, 0, cap)).sum(axis=1), "median": med, "lo": lo, "hi": hi,
                        "actual": y_origin["minutes"].reindex(sorted_players).to_numpy(),
                        "regular": feat.regular(x_origin).reindex(sorted_players).to_numpy()})
    steps = now[["player_id", "step", "p_play", "minutes_gw", "played_share_last5"]].assign(origin=origin)
    return out, steps


def evaluate(gw, matches, sched, first: int = m.FIRST_TEST_ORIGIN, **kw) -> tuple[pd.DataFrame, pd.DataFrame]:
    outs, steps = [], []
    for n in range(first, int(gw["gameweek_number"].max()) - b.HORIZON + 1):
        o, s = forecast_origin(gw, matches, sched, n, **kw)
        outs.append(o[o["actual"].notna()])
        steps.append(s[s["minutes_gw"].notna()])
    return pd.concat(outs, ignore_index=True), pd.concat(steps, ignore_index=True)


def reliability(p: np.ndarray, played: np.ndarray) -> pd.DataFrame:
    """Forecast probability against how often it happened, in 10-point bins."""
    bins = np.clip(np.digitize(p, PROBABILITY_BINS[1:-1]), 0, len(PROBABILITY_BINS) - 2)
    df = pd.DataFrame({"bin": bins, "p": p, "played": played.astype(float)})
    g = df.groupby("bin").agg(rows=("p", "size"), forecast=("p", "mean"), happened=("played", "mean"))
    g.index = [f"{PROBABILITY_BINS[i]:.0%}–{PROBABILITY_BINS[i + 1]:.0%}" for i in g.index]
    return g


def brier(p: np.ndarray, played: np.ndarray) -> float:
    """Mean squared gap between the probability and what happened (0 perfect; lower is better)."""
    return float(np.mean((p - played.astype(float)) ** 2))


def calibration_error(p: np.ndarray, played: np.ndarray) -> float:
    """Average gap between forecast and observed share across bins, weighted by rows."""
    r = reliability(p, played)
    return float((r["rows"] * (r["forecast"] - r["happened"]).abs()).sum() / r["rows"].sum())
