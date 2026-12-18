"""Range calibration and the two-part minutes model, on synthetic data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.forecast import baselines as b
from ml.forecast import calibration as cal
from ml.forecast import twopart as tp

from .test_models import world


def forecasts(origins=range(6, 13), n=200, half_width=0.1, seed=0):
    """Ranges much too narrow for outcomes 10 + N(0, 1) (kept positive: calibrated ranges stop at 0)."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame([{"origin": o, "player_id": i, "target": "x", "lo": 10 - half_width, "hi": 10 + half_width,
                          "actual": 10 + rng.normal(), "regular": i % 2 == 0} for o in origins for i in range(n)])


def test_margin_is_the_corrected_quantile_of_the_scores():
    actual = np.arange(1, 101, dtype=float)                 # scores = actual - 0 with lo = hi = 0
    q = cal.margin(np.zeros(100), np.zeros(100), actual)
    assert q == 81.0                                         # ⌈101 × 0.8⌉ = 81st smallest
    assert cal.margin(np.zeros(10), np.zeros(10), actual[:10]) is None   # too few


def test_calibration_widens_narrow_ranges_to_about_80_percent():
    c = cal.calibrate(forecasts())
    late = c[c.origin == 12]
    assert cal.coverage(late, "lo", "hi") < 0.15
    assert cal.coverage(late, "lo_cal", "hi_cal") == pytest.approx(0.8, abs=0.07)
    narrow = cal.calibrate(forecasts(half_width=5))            # far too wide: the margin is negative
    assert (narrow.dropna(subset=["margin"]).margin < 0).all()


def test_calibration_at_n_uses_only_windows_finished_by_n():
    f = forecasts()
    n = 11
    changed = f.copy()
    changed.loc[changed.origin > n - b.HORIZON, "actual"] = 1e6      # origins 9, 10, 11, 12: not finished by 11
    m1 = cal.calibrate(f).query("origin == @n").margin.iloc[0]
    m2 = cal.calibrate(changed).query("origin == @n").margin.iloc[0]
    assert m1 == m2
    finished = f.copy()
    finished.loc[finished.origin == n - b.HORIZON, "actual"] = 1e6   # origin 8: finished by 11
    assert cal.calibrate(finished).query("origin == @n").margin.iloc[0] != m1
    assert cal.calibrate(f).query("origin <= 8").margin.isna().all()  # nothing finished yet before 9


def test_groups_get_their_own_margin():
    f = forecasts()
    f.loc[f.regular, "actual"] = 10 + (f.loc[f.regular, "actual"] - 10) * 5   # regulars much more spread out
    c = cal.calibrate(f, by=("regular",)).query("origin == 12")
    assert c[c.regular].margin.iloc[0] > 3 * c[~c.regular].margin.iloc[0]


class FixedClassifier:
    def __init__(self, p=0.5):
        self.p = p

    def set_params(self, **_):
        return self

    def fit(self, x, y):
        return self

    def predict_proba(self, x):
        return np.column_stack([np.full(len(x), 1 - self.p), np.full(len(x), self.p)])


class SpyRegressor:
    trained_on: list = []

    def set_params(self, **_):
        return self

    def fit(self, x, y):
        SpyRegressor.trained_on.append(np.asarray(y))
        return self

    def predict(self, x):
        return np.full(len(x), 60.0)


def test_part_two_is_trained_only_on_appearances_and_expected_is_p_times_m():
    gw, matches, sched = world(players=60)
    SpyRegressor.trained_on = []
    out, steps = tp.forecast_origin(gw, matches, sched, 10, classifier=FixedClassifier, regressor=SpyRegressor)
    assert (SpyRegressor.trained_on[0] > 0).all()
    club1 = out.player_id % 2 == 0                           # club 1 has no fixture in gameweek 12
    assert out.loc[club1, "expected"].to_numpy() == pytest.approx(2 * 0.5 * 60)
    assert out.loc[~club1, "expected"].to_numpy() == pytest.approx(3 * 0.5 * 60)
    assert (steps.query("player_id % 2 == 0 and step == 2").p_play == 0).all()
    assert (out.lo <= out["median"]).all() and (out["median"] <= out.hi).all()


def test_no_future_gameweek_leaks_into_two_part_forecasts():
    gw, matches, sched = world(players=80)
    changed = gw.copy()
    changed.loc[changed.gameweek_number > 10, ["minutes", "starts", *b.ALL_STATS]] = 999
    o1, s1 = tp.forecast_origin(gw, matches, sched, 10)
    o2, s2 = tp.forecast_origin(changed, matches, sched, 10)
    cols = ["player_id", "expected", "median", "lo", "hi", "regular"]
    pd.testing.assert_frame_equal(o1[cols], o2[cols])
    np.testing.assert_array_equal(s1.p_play, s2.p_play)


def test_reliability_and_brier():
    p = np.array([0.05, 0.05, 0.95, 0.95])
    played = np.array([False, False, True, True])
    r = tp.reliability(p, played)
    assert list(r["happened"]) == [0.0, 1.0] and tp.brier(p, played) == pytest.approx(0.0025)
    assert tp.calibration_error(p, played) == pytest.approx(0.05)
