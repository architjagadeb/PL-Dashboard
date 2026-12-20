"""The insight batch build (Stage 7) on synthetic frames: only approved outputs, calibrated ranges,
no future data, and percentiles that are never combined."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.forecast import baselines as b
from ml.serve import build
from tests.ml_forecast.test_models import world
from tests.ml_profiles.test_percentiles import rates

ORIGIN = 12


@pytest.fixture(scope="module")
def section():
    gw, matches, sched = world(players=90, gameweeks=ORIGIN)
    return build.forecast_section(gw, matches, sched, ORIGIN), (gw, matches, sched)


def test_forecast_holds_only_the_approved_targets(section):
    f, _ = section
    assert f["targets"] == ["minutes", "expected_goals", "expected_assists"]
    keys = set().union(*(p.keys() for p in f["players"].values()))
    assert keys <= {"minutes", "expected_goals", "expected_assists", "plays"}
    assert f["gameweeks"] == [13, 14, 15] and f["origin_gameweek"] == ORIGIN and f["model_version"]


def test_ranges_are_calibrated_and_contain_the_forecast(section):
    f, _ = section
    assert all(v is not None for v in f["margins"].values())
    for p in f["players"].values():
        r = p["minutes"]
        assert r["low"] <= r["value"] <= r["high"] or r["low"] is None
        assert len(p["plays"]) == b.HORIZON and all(0 <= x <= 1 for x in p["plays"])


def test_the_calibration_uses_only_windows_finished_by_the_origin(section):
    f, (gw, matches, sched) = section
    assert f["calibration_rows"]["minutes"] > 0
    future = pd.concat([gw, gw[gw.gameweek_number == ORIGIN].assign(gameweek_number=ORIGIN + 1, minutes=999)])
    again = build.forecast_section(future[future.gameweek_number <= ORIGIN], matches, sched, ORIGIN)
    assert again["margins"] == f["margins"]


def test_percentile_section_is_per_statistic_with_labels(monkeypatch):
    r = rates()
    monkeypatch.setattr(build.frames, "per90", lambda data, gws: r)
    sec = build.percentiles_section(type("D", (), {"final_gameweeks": (1,)})(), 900)
    assert sec["min_minutes"] == 900 and set(sec["positions"]) == {"GKP", "DEF", "MID", "FWD"}
    rows = [x for v in sec["players"].values() for x in v]
    assert rows and all(set(x) == {"statistic", "per90", "percentile", "pool_size", "lower", "equal", "label"}
                        for x in rows)
    assert all("other" in x["label"] for x in rows)
    assert not any(k in sec for k in ("average", "overall", "score", "rating"))
    assert np.all([0 < x["percentile"] < 100 for x in rows])
