"""Forecast baselines and their time-based evaluation, on synthetic data only."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.forecast import baselines as b


def frame(players=40, gameweeks=15, seed=0, constant=False):
    """Synthetic player × gameweek rows. Constant mode: every player plays the same minutes and records
    the same totals every week, so both baselines should be exactly right."""
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(1, players + 1):
        pos = ("GKP", "DEF", "MID", "FWD")[p % 4]
        base_min = 90 if constant else rng.choice([0, 30, 60, 90])
        for g in range(1, gameweeks + 1):
            m = base_min if constant else int(rng.choice([0, base_min, 90]))
            row = {"player_id": p, "gameweek_number": g, "position": pos, "fixtures": 1, "minutes": m}
            for s in b.ALL_STATS:
                row[s] = (1.0 if constant else float(rng.poisson(1.5))) if m > 0 else 0.0
            rows.append(row)
    return pd.DataFrame(rows)


def test_constant_players_are_forecast_exactly():
    gw = frame(constant=True)
    for kind in b.KINDS:
        err = b.errors(gw, kind)
        assert err["error"].abs().max() == pytest.approx(0)
        f = b.forecast(gw, 10, kind)
        assert f["minutes"].eq(270).all()
        assert f.loc[f.position == "DEF", "tackles"].eq(1.0).all()        # 1 per 90
        assert f.loc[f.position == "DEF", "saves"].isna().all()           # not a DEF statistic in V1


def test_no_future_gameweek_leaks_into_forecasts_or_ranges():
    gw = frame()
    n = 10
    future = gw["gameweek_number"] > n
    changed = gw.copy()
    changed.loc[future, "minutes"] = 90
    changed.loc[future, b.ALL_STATS] = 99.0
    for kind in b.KINDS:
        pd.testing.assert_frame_equal(b.forecast(gw, n, kind), b.forecast(changed, n, kind))
        r1, r2 = b.ranges(b.errors(gw, kind)), b.ranges(b.errors(changed, kind))
        at = lambda r: r[r.origin == n].set_index(["player_id", "target"])[["forecast", "lo", "hi"]].sort_index()  # noqa: E731
        a1, a2 = at(r1), at(r2)
        # Which pairs are scored depends on the window's outcome (who played 180+); what was forecast,
        # and the range around it, must not.
        common = a1.index.intersection(a2.index)
        assert len(common) > 50 and a1.loc[common, "lo"].notna().any()
        pd.testing.assert_frame_equal(a1.loc[common], a2.loc[common])


def test_history_is_the_only_door_to_the_past():
    gw = frame()
    assert b.history(gw, 7)["gameweek_number"].max() == 7


def test_last5_and_season_use_different_spans():
    gw = frame(players=4, constant=True)
    gw.loc[(gw.player_id == 1) & (gw.gameweek_number <= 5), "minutes"] = 0   # benched early, regular lately
    gw.loc[(gw.player_id == 1) & (gw.gameweek_number <= 5), b.ALL_STATS] = 0.0
    assert b.forecast(gw, 10, "last5").at[1, "minutes"] == 270
    assert b.forecast(gw, 10, "season").at[1, "minutes"] == pytest.approx(90 * 5 / 10 * 3)


def test_last5_falls_back_to_season_rate_when_he_did_not_play_lately():
    gw = frame(players=4, constant=True)
    late = (gw.player_id == 1) & (gw.gameweek_number > 5)
    gw.loc[late, "minutes"], gw.loc[late, b.ALL_STATS] = 0, 0.0
    f = b.forecast(gw, 10, "last5")
    assert f.at[1, "minutes"] == 0 and f.at[1, "tackles"] == pytest.approx(1.0)


def test_window_needs_all_three_gameweeks_and_enough_minutes_for_per90():
    gw = frame(players=4, constant=True)
    gw = gw[~((gw.player_id == 2) & (gw.gameweek_number == 12))]          # left the league mid-window
    gw.loc[(gw.player_id == 3) & (gw.gameweek_number > 10), "minutes"] = 30
    a = b.actual(gw, 10)
    assert 2 not in a.index
    assert a.at[3, "minutes"] == 90 and np.isnan(a.at[3, "tackles"])     # under 180 minutes: no per-90


def test_ranges_need_earlier_finished_windows_and_coverage_is_counted():
    gw = frame(players=80, seed=2)
    r = b.ranges(b.errors(gw, "season"))
    first_with_range = r.loc[r["lo"].notna(), "origin"].min()
    assert first_with_range >= b.FIRST_ORIGIN + b.HORIZON                # origin 5's window ends at 8
    s = b.summarise(r, ["target"])
    assert 0 < s.loc["minutes", "coverage"] <= 1 and s.loc["minutes", "range_pairs"] > 0


def test_mae_known_answer():
    err = pd.DataFrame({"origin": [5, 5], "player_id": [1, 2], "position": ["DEF", "DEF"], "target": ["minutes"] * 2,
                        "forecast": [100.0, 0.0], "actual": [90.0, 30.0]})
    err["error"] = err["actual"] - err["forecast"]
    err["lo"], err["hi"] = [80.0, np.nan], [95.0, np.nan]
    s = b.summarise(err, ["target"]).loc["minutes"]
    assert s.mae == 20 and s.coverage == 1.0 and s.range_pairs == 1
