"""Audit finding F6 (approved Stage 2): missing values are kept distinct from recorded zeros and are
never silently imputed as 0 or left to sort last. Synthetic data only."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from analysis.eda.frames import season_totals
from analysis.eda.source import read_snapshot
from analysis.similarity import engine, stability
from analysis.similarity.pools import Data
from tests.similarity.test_similarity import CONFIG, db  # noqa: F401  (module-scoped fixture)


@pytest.fixture
def snap(db):  # noqa: F811
    return read_snapshot(db, CONFIG)


def _mids(snapshot, n):
    p = snapshot.players
    return list(p.loc[p["position_code"] == "MID", "player_id"].sort_values())[-n:]


def _null(snapshot, players, stats, gameweeks=(1, 2)):
    m = snapshot.matches.copy()
    rows = m["player_id"].isin(players) & m["gameweek_number"].isin(gameweeks)
    m[stats] = m[stats].astype(float)
    m.loc[rows, stats] = np.nan
    return replace(snapshot, matches=m)


def _log(data, kind, position):
    log = data.missing_log()
    return log[(log["pool"] == kind) & (log["position"] == position)]


# --- recorded zero versus missing (NULL) -----------------------------------------------------------

def test_null_total_is_missing_recorded_zero_stays_zero(snap):
    p_null, p_zero = _mids(snap, 2)
    s = _null(snap, [p_null], ["tackles"])
    m = s.matches.copy()
    m.loc[m["player_id"] == p_zero, "tackles"] = 0.0
    s = replace(s, matches=m)
    totals = season_totals(s)
    assert np.isnan(totals.loc[p_null, "tackles"])          # all-NULL → missing, not 0
    assert totals.loc[p_zero, "tackles"] == 0                # recorded zero → 0
    assert totals.loc[p_null, "minutes"] > 0                 # other statistics unaffected
    without = season_totals(s, s.matches[s.matches["player_id"] != p_null])
    assert without.loc[p_null, "tackles"] == 0 and without.loc[p_null, "minutes"] == 0  # no rows: zeros, as before


def _set(snapshot, player, stat, gameweek, value):
    m = snapshot.matches.copy()
    m[stat] = m[stat].astype(float)
    m.loc[(m["player_id"] == player) & (m["gameweek_number"] == gameweek), stat] = value
    return replace(snapshot, matches=m)


def test_partial_null_in_a_played_row_makes_the_total_missing(snap):
    (p,) = _mids(snap, 1)
    s = _set(snap, p, "tackles", 1, np.nan)                 # NULL in GW1, recorded value in GW2
    assert s.matches.loc[(s.matches["player_id"] == p) & (s.matches["gameweek_number"] == 2), "tackles"].notna().all()
    totals = season_totals(s)
    assert np.isnan(totals.loc[p, "tackles"])                # mixed NULL / non-NULL → missing, not partial
    assert totals.loc[p, "recoveries"] == season_totals(snap).loc[p, "recoveries"]  # other statistics unaffected
    data = Data(s, CONFIG)
    assert p not in data.season("MID", 90).index             # and the player leaves the full-season pool


def test_null_in_a_zero_minute_row_does_not_make_the_total_missing(snap):
    (p,) = _mids(snap, 1)
    s = _set(_set(snap, p, "minutes", 1, 0), p, "tackles", 1, np.nan)
    totals = season_totals(s)
    gw2 = s.matches.loc[(s.matches["player_id"] == p) & (s.matches["gameweek_number"] == 2), "tackles"].sum()
    assert totals.loc[p, "tackles"] == gw2                   # only the played row counts


def test_null_minutes_row_counts_as_possibly_played(snap):
    (p,) = _mids(snap, 1)
    s = _set(_set(snap, p, "minutes", 1, np.nan), p, "tackles", 1, np.nan)
    totals = season_totals(s)
    assert np.isnan(totals.loc[p, "tackles"]) and np.isnan(totals.loc[p, "minutes"])


# --- the four agreed cases ------------------------------------------------------------------------

def test_one_missing_feature_excludes_the_player_and_records_it(snap):
    (p,) = _mids(snap, 1)
    data = Data(_null(snap, [p], ["tackles"]), CONFIG)
    odd, even = data.halves("MID", 60)
    season = data.season("MID", 90)
    assert p not in odd.index and p not in even.index and p not in season.index
    assert list(odd.index) == list(even.index)               # common pool for both halves
    row = _log(data, "halves", "MID").iloc[0]
    assert row["players_excluded"] == 1 and "tackles:1" in row["missing_by_feature"]
    assert "excluded" in row["reason"]
    data.halves("DEF", 60)
    assert _log(data, "halves", "DEF").iloc[0]["players_excluded"] == 0


def test_multiple_missing_features_and_players(snap):
    p1, p2 = _mids(snap, 2)
    s = _null(_null(snap, [p1], ["tackles", "recoveries"]), [p2], ["expected_goals"])
    data = Data(s, CONFIG)
    odd, _ = data.halves("MID", 60)
    assert not {p1, p2} & set(odd.index)
    row = _log(data, "halves", "MID").iloc[0]
    assert row["players_excluded"] == 2
    assert {"tackles:1", "recoveries:1", "expected_goals:1"} <= set(row["missing_by_feature"].split())


def test_feature_missing_for_whole_group_is_dropped_not_used_to_exclude(snap):
    mids = list(snap.players.loc[snap.players["position_code"] == "MID", "player_id"])
    data = Data(_null(snap, mids, ["recoveries"]), CONFIG)
    odd, even = data.halves("MID", 60)
    row = _log(data, "halves", "MID").iloc[0]
    assert row["players_excluded"] == 0 and row["features_dropped_whole_pool"] == "recoveries"
    assert "recoveries" in data.features("B0", "MID")        # it was a candidate feature ...
    _, _, used, dropped = data.prepared(odd, ("B0", "zscore", "euclidean", "equal"), "MID")
    assert "recoveries" not in used and "recoveries" in dropped  # ... and is dropped, recorded
    data.halves("DEF", 60)
    assert _log(data, "halves", "DEF").iloc[0]["features_dropped_whole_pool"] == ""


# --- never silently ranked last -------------------------------------------------------------------

def test_missing_values_cannot_reach_distances():
    rates = pd.DataFrame({"a": [1.0, np.nan, 3.0], "b": [0.0, 1.0, 2.0]})
    with pytest.raises(ValueError):
        engine.normalise(rates, ["a", "b"], "zscore")
    with pytest.raises(ValueError):
        engine.neighbours(np.array([[0.0, 1.0], [np.nan, 1.0], [2.0, 2.0]]), np.ones(2), "euclidean", 1)


def test_stability_runs_on_the_common_pool_with_exclusions(snap):
    (p,) = _mids(snap, 1)
    data = Data(_null(snap, [p], ["expected_assists"]), CONFIG)
    full = Data(snap, CONFIG)
    out = stability.run(data, CONFIG)["stability"]
    ref = stability.run(full, CONFIG)["stability"]
    n = out.loc[(out["position"] == "MID"), "n_players"].unique()
    assert len(n) == 1                                       # one pool for every configuration
    assert n[0] == ref.loc[ref["position"] == "MID", "n_players"].iloc[0] - 1
    assert out["mean_jaccard"].notna().all()
