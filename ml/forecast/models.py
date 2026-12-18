"""Learned quantile forecasts (ML_ROADMAP Stage 4) and their comparison with the baselines.

Library: scikit-learn (HistGradientBoostingRegressor), approved by the owner on 2026-12-19 in place of
LightGBM, which needs a system-wide OpenMP install on macOS.

For every target (minutes over the next 3 gameweeks, and per-90 output for each statistic) three
gradient-boosted models are fitted: the 10th, 50th and 90th percentiles. The 50th is the point
forecast (it minimises absolute error, the metric we score); the 10th to 90th is the player's own
80% range, so a rotation risk gets a wide range and a nailed-on starter a narrow one.

Time-based evaluation, as for the baselines (baselines.py): for a forecast origin N, the models are
trained on rows (origin o, player) whose whole target window had finished by N (o + HORIZON ≤ N), with
features from gameweeks ≤ o; then they forecast N+1..N+3 from features at N. Test origins start at
FIRST_TEST_ORIGIN, where the baselines' ranges also start, and every comparison is on the same
(origin, player, target) pairs.

"Better" (owner's rule, 2026-12-19): the model's MAE is lower than the better baseline's, with the 95%
interval of the paired difference wholly below zero. The interval is a bootstrap over PLAYERS (each
player's pairs move together), because one player's forecasts at nearby origins are not independent.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ml.forecast import baselines as b
from ml.forecast import features as feat

TARGETS = ["minutes", *b.ALL_STATS]
HEADLINE = ["minutes", "expected_goals", "expected_assists", "clearances_blocks_interceptions", "recoveries",
            "tackles", "saves"]
QUANTILES = (0.1, 0.5, 0.9)
FIRST_TRAIN_ORIGIN = 3
FIRST_TEST_ORIGIN = b.FIRST_ORIGIN + b.HORIZON     # 8: the first origin with baseline ranges
SEED = 20261219
PARAMS = {"max_iter": 300, "learning_rate": 0.03, "max_leaf_nodes": 15, "min_samples_leaf": 20,
          "l2_regularization": 1.0, "early_stopping": False, "random_state": SEED}


class HGBQuantile:
    """scikit-learn's histogram gradient boosting (the LightGBM-style algorithm) with the quantile
    (pinball) loss at one percentile. Missing values are handled natively; position is categorical.
    Chosen over LightGBM because LightGBM needs the OpenMP runtime installed system-wide on macOS
    (owner decision, 2026-12-19); scikit-learn ships its own."""

    def __init__(self, alpha: float):
        from sklearn.ensemble import HistGradientBoostingRegressor
        self.model = HistGradientBoostingRegressor(loss="quantile", quantile=alpha, **PARAMS)

    def fit(self, x: pd.DataFrame, y: pd.Series) -> HGBQuantile:
        self.model.set_params(categorical_features=[c == "position" for c in x.columns])
        self.model.fit(x, y)
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        return self.model.predict(x)

    def importance(self, x: pd.DataFrame, y: pd.Series) -> pd.Series:
        """Permutation importance: how much the mean absolute error on (x, y) grows when one feature's
        values are shuffled across players (5 shuffles, averaged). 0 means the model does not use it."""
        from sklearn.inspection import permutation_importance
        r = permutation_importance(self.model, x, y, scoring="neg_mean_absolute_error", n_repeats=5,
                                   random_state=SEED)
        return pd.Series(r.importances_mean, index=x.columns)


def rows(gw: pd.DataFrame, matches: pd.DataFrame, sched: pd.DataFrame, origin: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Features at ``origin`` and the targets of its window (NaN where a target is undefined or not one of
    the player's position's statistics)."""
    x = feat.build(gw, origin, feat.clubs_at(matches, origin), sched)
    a = b.actual(gw, origin)
    y = a.reindex(x.index)
    pos = b.forecast(gw, origin, "season")["position"].reindex(x.index)
    for s in b.ALL_STATS:
        y[s] = y[s].where(pos.map(lambda p, s=s: s in b.STATS[p]))
    return x, y.assign(position=pos)


def forecast_origin(gw, matches, sched, origin: int, targets=TARGETS, drop: tuple[str, ...] = (),
                    learner=HGBQuantile, importance_on_test: bool = True) -> tuple[pd.DataFrame, dict]:
    """Train on finished windows before ``origin``, forecast ``origin``. Returns long rows and each
    target's median-model permutation importance, measured on this origin's outcomes after the
    forecast is made (reporting only; it never feeds back into a forecast)."""
    train = [rows(gw, matches, sched, o) for o in range(FIRST_TRAIN_ORIGIN, origin - b.HORIZON + 1)]
    xt = pd.concat([x for x, _ in train]).drop(columns=list(drop))
    yt = pd.concat([y for _, y in train])
    x_now, y_now = rows(gw, matches, sched, origin)
    x_now = x_now.drop(columns=list(drop))
    out, importance = [], {}
    for t in targets:
        ok = yt[t].notna()
        if ok.sum() < 50:
            continue
        preds = {}
        for q in QUANTILES:
            m = learner(q).fit(xt[ok], yt.loc[ok, t])
            preds[q] = m.predict(x_now)
            if q == 0.5 and importance_on_test:
                known = y_now[t].notna().to_numpy()
                if known.sum() >= 20:
                    importance[t] = m.importance(x_now[known], y_now.loc[known, t])
        lo, mid, hi = np.sort(np.vstack([preds[q] for q in QUANTILES]), axis=0)   # no crossing quantiles
        eligible = x_now.index
        if t != "minutes":
            eligible = x_now.index[y_now["position"].map(lambda p, t=t: t in b.STATS[p]).to_numpy()]
        frame = pd.DataFrame({"origin": origin, "player_id": x_now.index, "target": t,
                              "forecast": np.maximum(mid, 0), "lo": np.maximum(lo, 0), "hi": np.maximum(hi, 0),
                              "actual": y_now[t].to_numpy(), "position": y_now["position"].to_numpy(),
                              "regular": feat.regular(x_now).to_numpy()})
        out.append(frame[frame["player_id"].isin(eligible)])
    return pd.concat(out, ignore_index=True), importance


def evaluate(gw, matches, sched, drop: tuple[str, ...] = (), learner=HGBQuantile, first: int = FIRST_TEST_ORIGIN,
             importance: bool = True, targets=TARGETS) -> tuple[pd.DataFrame, dict]:
    """Model forecasts for every origin from ``first`` (rows with an actual value only) and importances.
    Each origin's models see only windows finished by it, so earlier origins are honest forecasts too
    (used to calibrate later ranges, calibration.py)."""
    parts, imps = [], {}
    for n in range(first, int(gw["gameweek_number"].max()) - b.HORIZON + 1):
        rows_n, imp = forecast_origin(gw, matches, sched, n, targets=targets, drop=drop, learner=learner,
                                      importance_on_test=importance)
        parts.append(rows_n[rows_n["actual"].notna()])
        for t, s in imp.items():
            imps[t] = imps.get(t, 0) + s
    return pd.concat(parts, ignore_index=True), imps


def baseline_rows(gw: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {k: b.ranges(b.errors(gw, k)) for k in b.KINDS}


@dataclass
class Comparison:
    target: str
    pairs: int
    mae: dict            # method -> MAE on the shared pairs
    better_baseline: str  # the reference with the lower MAE (a baseline, or another model)
    diff: float          # model MAE − that reference's MAE
    ci: tuple[float, float]
    coverage: dict       # method -> (all, regular players)

    @property
    def better(self) -> bool:
        return self.ci[1] < 0


def paired_ci(diff: pd.Series, players: pd.Series, rng: np.random.Generator, reps: int = 2000) -> tuple[float, float]:
    """95% interval of a mean paired difference, resampling players (their pairs move together)."""
    d = diff.groupby(players).agg(["sum", "count"])
    idx = rng.integers(0, len(d), size=(reps, len(d)))
    boot = d["sum"].to_numpy()[idx].sum(axis=1) / d["count"].to_numpy()[idx].sum(axis=1)
    return float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))


def compare(model: pd.DataFrame, base: dict[str, pd.DataFrame], reps: int = 2000) -> list[Comparison]:
    """Model against every reference in ``base`` (by default the two baselines) on the pairs all of them
    forecast; the verdict is against the reference with the lower MAE. ``regular`` is judged at the origin."""
    key = ["origin", "player_id", "target"]
    refs = list(base)
    merged = model[key + ["actual", "forecast", "lo", "hi", "regular"]].rename(
        columns={"forecast": "f_model", "lo": "lo_model", "hi": "hi_model"})
    for k, frame in base.items():
        merged = merged.merge(frame[key + ["actual", "forecast", "lo", "hi"]].rename(
            columns={"forecast": f"f_{k}", "lo": f"lo_{k}", "hi": f"hi_{k}", "actual": f"actual_{k}"}), on=key)
    out = []
    rng = np.random.default_rng(SEED)
    for t, part in merged.groupby("target"):
        err = {m: (part["actual"] - part[f"f_{m}"]).abs() for m in ("model", *refs)}
        mae = {m: float(e.mean()) for m, e in err.items()}
        best = min(refs, key=lambda k: mae[k])
        ci = paired_ci(err["model"] - err[best], part["player_id"], rng, reps)
        cov = {}
        for m in ("model", *refs):
            inside = ((part["actual"] >= part[f"lo_{m}"]) & (part["actual"] <= part[f"hi_{m}"])).where(part[f"lo_{m}"].notna())
            cov[m] = (float(inside.mean()), float(inside[part["regular"].astype(bool)].mean()))
        out.append(Comparison(t, len(part), mae, best, mae["model"] - mae[best], ci, cov))
    return out
