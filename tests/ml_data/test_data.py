"""ML data layer and validation checks, on a synthetic database with a double and a blank gameweek."""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from backend.similarity import read_model
from ml.data import frames, validate
from tests.ingestion.archive_builder import base_data, stats, write_run

RUN = "20261216T154842Z"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("ml")
    data = base_data()
    data["teams"].append({"id": 3, "code": 13, "name": "Gamma", "short_name": "GAM"})   # no fixtures: blank
    data["fixtures"].insert(2, {"id": 4, "code": 104, "event": 2, "kickoff_time": "2026-08-31T19:00:00Z",
                                "team_h": 1, "team_a": 2, "team_h_score": 0, "team_a_score": 2})  # double GW2
    data["history"][1].append((4, stats(minutes=60, assists=1, expected_assists=0.40, starts=1)))
    data["history"][2].append((4, stats(minutes=90, tackles=4, starts=1)))
    data["history"][3].append((4, stats(minutes=20)))
    archive, db = tmp / "archive", tmp / "store.sqlite"
    write_run(archive, RUN, data, version=2)
    c = connect(db)
    migrate(c)
    c.close()
    assert ingest(archive, db, RUN).outcome == "succeeded"
    return frames.load(db), db, archive


def test_matches_keep_one_row_per_player_and_fixture(built):
    data, _, _ = built
    assert len(data.matches) == 9
    assert not data.matches.duplicated(["player_id", "fixture_id"]).any()
    assert set(data.matches.columns) >= {"gameweek_number", "venue", "club_id", "opponent_club_id", "position",
                                         "kickoff_utc", *data.stat_codes}


def test_double_gameweek_is_summed_in_the_gameweek_view(built):
    data, _, _ = built
    gw = data.gameweeks.set_index(["player_id", "gameweek_number"])
    assert gw.loc[(1, 2), "fixtures"] == 2
    assert gw.loc[(1, 2), "minutes"] == 75 + 60
    assert gw.loc[(1, 2), "assists"] == 2
    assert gw.loc[(2, 1), "fixtures"] == 1
    assert len(data.gameweeks) == 6


def test_blank_gameweeks_are_listed(built):
    data, _, _ = built
    assert set(map(tuple, data.blank_gameweeks.to_numpy())) == {(3, 1), (3, 2)}


def test_per90_matches_v1_exactly(built):
    data, db, _ = built
    v1 = read_model.load(db).players
    window = frames.per90(data, data.final_gameweeks)
    for code in data.rate_codes:
        np.testing.assert_allclose(window[code], v1.loc[window.index, code], equal_nan=True)


def test_per90_over_a_window(built):
    data, _, _ = built
    first = frames.per90(data, [1])
    assert first.loc[1, "minutes"] == 90 and first.loc[1, "goals_scored"] == pytest.approx(1.0)
    assert 3 not in first.index  # 0 minutes in gameweek 1: no rate, never a zero rate


def test_null_in_a_played_match_makes_the_gameweek_missing():
    m = pd.DataFrame({"player_id": [1, 1], "gameweek_number": [5, 5], "position": ["MID", "MID"],
                      "minutes": [90, 30], "tackles": [2, np.nan]})
    assert np.isnan(frames.gameweek_frame(m, ["minutes", "tackles"]).loc[0, "tackles"])


def test_every_check_passes_on_clean_data(built):
    data, db, archive = built
    checks = validate.run_all(data, db, archive)
    assert [c.name for c in checks if not c.passed] == []
    assert "compared" in checks[-1].detail


def _with(data, matches):
    return dataclasses.replace(data, matches=matches)


def test_checks_catch_bad_rows(built):
    data, db, archive = built
    m = data.matches
    dup = pd.concat([m, m.iloc[[0]]], ignore_index=True)
    assert not validate.unique_player_fixture(_with(data, dup)).passed
    neg = m.copy()
    neg.loc[0, "minutes"] = -5
    assert not validate.minutes_range(_with(data, neg)).passed
    over = m.copy()
    over.loc[0, "minutes"] = 95
    assert not validate.minutes_range(_with(data, over)).passed
    ghost = m.copy()
    ghost.loc[0, "player_id"] = 999
    assert not validate.known_ids(_with(data, ghost), db).passed
    extra_goal = m.copy()
    extra_goal.loc[extra_goal["player_id"] == 2, "goals_scored"] += 1
    assert not validate.totals_match_source(_with(data, extra_goal), db, archive).passed
    one_side = m[~((m["fixture_id"] == 1) & (m["venue"] == "away"))]
    assert not validate.rows_per_gameweek(_with(data, one_side)).passed


def test_totals_check_is_skipped_without_an_archive(built):
    data, db, _ = built
    check = validate.totals_match_source(data, db, None)
    assert check.passed and check.detail.startswith("skipped")


def test_cli_reports_counts_and_exit_code(built, capsys):
    from ml.data.__main__ import main
    _, db, archive = built
    assert main(["--database", str(db), "--archive", str(archive)]) == 0
    out = capsys.readouterr().out
    assert "player x fixture rows : 9" in out and "1 double" not in out and "[pass] unique_player_fixture" in out


def test_frames_are_read_only(built):
    _, db, _ = built
    before = db.read_bytes()
    frames.load(db)
    assert db.read_bytes() == before
