"""Learned forecasts: features, time-based training, leakage and the comparison, on synthetic data.

The plumbing is tested with a NumPy stand-in learner (a constant at the training percentile); one test
fits the real scikit-learn models."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.forecast import baselines as b
from ml.forecast import features as feat
from ml.forecast import models as m

from .test_baselines import frame


class Constant:
    """Predicts the training percentile for everyone. Records what it was trained on."""
    seen: list = []

    def __init__(self, alpha):
        self.alpha = alpha

    def fit(self, x, y):
        Constant.seen.append(len(x))
        self.value = float(np.quantile(y, self.alpha))
        return self

    def predict(self, x):
        return np.full(len(x), self.value)

    def importance(self, x, y):
        return pd.Series(1.0, index=x.columns)


def world(players=40, gameweeks=15, seed=0):
    gw = frame(players, gameweeks, seed)
    gw["starts"] = (gw["minutes"] >= 60).astype(float)
    matches = gw.assign(fixture_id=gw["gameweek_number"] * 100 + gw["player_id"] % 2,
                        club_id=gw["player_id"] % 2 + 1)
    sched = pd.DataFrame([{"club_id": c, "fixture_id": g * 100 + c - 1, "gameweek_number": g, "home": (g + c) % 2,
                           "difficulty": float(2 + (g + c) % 3)} for g in range(1, 39) for c in (1, 2)])
    sched = sched[~((sched.club_id == 1) & (sched.gameweek_number == 12))]          # a blank gameweek for club 1
    return gw, matches, sched


def test_features_use_only_gameweeks_up_to_the_origin():
    gw, matches, sched = world()
    changed = gw.copy()
    changed.loc[changed.gameweek_number > 9, ["minutes", "starts", *b.ALL_STATS]] = 999
    x1 = feat.build(gw, 9, feat.clubs_at(matches, 9), sched)
    x2 = feat.build(changed, 9, feat.clubs_at(matches, 9), sched)
    pd.testing.assert_frame_equal(x1, x2)


def test_window_features_come_from_the_schedule():
    gw, matches, sched = world()
    x = feat.build(gw, 10, feat.clubs_at(matches, 10), sched)
    club1 = x.index[x.index % 2 == 0]                     # player_id % 2 + 1 == 1
    assert (x.loc[club1, "window_fixtures"] == 2).all()   # gameweeks 11 and 13; 12 is blank
    assert (x.loc[x.index.difference(club1), "window_fixtures"] == 3).all()


def test_training_uses_only_finished_windows():
    gw, matches, sched = world()
    Constant.seen = []
    m.forecast_origin(gw, matches, sched, 10, targets=["minutes"], learner=Constant)
    rows_per_origin = gw.groupby("gameweek_number").size()
    assert Constant.seen[0] == rows_per_origin.loc[m.FIRST_TRAIN_ORIGIN:10 - b.HORIZON].sum()   # origins 3..7


def test_no_future_gameweek_leaks_into_model_forecasts():
    gw, matches, sched = world()
    changed = gw.copy()
    changed.loc[changed.gameweek_number > 10, ["minutes", "starts", *b.ALL_STATS]] = 999
    f1, _ = m.forecast_origin(gw, matches, sched, 10, learner=Constant)
    f2, _ = m.forecast_origin(changed, matches, sched, 10, learner=Constant)
    cols = ["player_id", "target", "forecast", "lo", "hi", "regular"]
    pd.testing.assert_frame_equal(f1[cols], f2[cols])


def test_ranges_never_cross_and_per90_only_for_the_positions_statistics():
    gw, matches, sched = world(players=200)       # enough goalkeepers to train a saves model
    f, _ = m.forecast_origin(gw, matches, sched, 10, learner=Constant)
    assert (f.lo <= f.forecast).all() and (f.forecast <= f.hi).all()
    saves = f[f.target == "saves"]
    assert set(saves.position) == {"GKP"}


def test_comparison_needs_the_interval_below_zero():
    pairs = pd.DataFrame({"origin": 8, "player_id": np.repeat(np.arange(60), 2), "target": "minutes",
                          "actual": 100.0, "position": "DEF", "regular": True})
    pairs["origin"] = np.tile([8, 9], 60)
    model = pairs.assign(forecast=100.0, lo=90.0, hi=110.0)                # exact
    base = {k: pairs.assign(forecast=130.0, lo=120.0, hi=140.0) for k in b.KINDS}   # 30 off, never covers
    c = m.compare(model, base)[0]
    assert c.better and c.diff == pytest.approx(-30) and c.coverage["model"] == (1.0, 1.0)
    assert c.coverage["season"] == (0.0, 0.0)
    same = m.compare(model, {k: model.copy() for k in b.KINDS})[0]
    assert not same.better                                                  # a tie is not "better"


def test_gradient_boosting_fits_and_reports_importance():
    """Known answer: minutes next window = minutes this season (the synthetic players keep their role),
    so the model should beat a constant and lean on the minutes features."""
    gw, matches, sched = world(players=120)
    f, imp = m.forecast_origin(gw, matches, sched, 10, targets=["minutes"])
    err = (f.actual - f.forecast).abs().mean()
    const = (f.actual - f.actual.median()).abs().mean()
    assert err < const
    top = imp["minutes"].sort_values(ascending=False).index[:3]
    assert any(c.startswith(("minutes", "played", "full", "starts")) for c in top)
