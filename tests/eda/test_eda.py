"""Phase 5.1 EDA on a synthetic database (ingested from a synthetic archive; no FPL data)."""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from analysis.eda import outliers, reliability
from analysis.eda.__main__ import main, run
from analysis.eda.config import EdaConfig
from analysis.eda.frames import per90, season_totals, spearman
from analysis.eda.source import DatasetMismatch, read_snapshot
from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from tests.ingestion.archive_builder import base_data, stats, write_run

RUN = "20261216T154842Z"
CONFIG = replace(EdaConfig(), dataset_version=1)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "store.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    data = base_data()
    data["history_past"][1].append(("2021/22", stats(minutes=900, goals_scored=2, expected_goals=0.0)))
    write_run(tmp_path / "archive", RUN, data)
    assert ingest(tmp_path / "archive", path, RUN, log_path=tmp_path / "log").outcome == "succeeded"
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---- clarification 1: dataset version

def test_default_version_refused_when_current_differs(db):
    with pytest.raises(DatasetMismatch, match="requested dataset version 3, but the current dataset is 1"):
        read_snapshot(db, EdaConfig())


def test_override_must_exist_in_current_dataset(db):
    with pytest.raises(DatasetMismatch):
        read_snapshot(db, replace(EdaConfig(), dataset_version=2))
    assert read_snapshot(db, CONFIG).dataset["version"] == 1


def test_database_without_a_dataset_is_refused(tmp_path):
    path = tmp_path / "empty.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    with pytest.raises(DatasetMismatch, match="no successful ingestion run"):
        read_snapshot(path, CONFIG)


def test_cli_refuses_mismatch_with_exit_code_2(db, tmp_path):
    assert main(["--database", str(db), "--output", str(tmp_path / "out")]) == 2


def test_manifest_records_version_read_and_requested(db, tmp_path):
    _, manifest = run(db, tmp_path / "out", CONFIG)
    assert manifest["dataset"]["requested_version"] == 1 and manifest["dataset"]["version_read"] == 1
    assert manifest["dataset"]["latest_final_gameweek"] == 2 and manifest["dataset"]["season_id"] == "2026/27"


# ---- isolation: read-only

def test_source_is_read_only_and_database_unchanged(db, tmp_path):
    before = digest(db)
    run(db, tmp_path / "out", CONFIG)
    assert digest(db) == before
    from analysis.eda.source import _connect_read_only
    conn = _connect_read_only(db)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("DELETE FROM player")
    conn.close()


def test_missing_database_is_not_created(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_snapshot(tmp_path / "absent.sqlite", CONFIG)
    assert not (tmp_path / "absent.sqlite").exists()


# ---- clarification 2: reproducibility

def test_two_runs_give_identical_hashes_and_timestamps_are_not_hashed(db, tmp_path):
    _, first = run(db, tmp_path / "a", CONFIG)
    _, second = run(db, tmp_path / "b", CONFIG)
    assert first["outputs"] == second["outputs"] and first["outputs_digest"] == second["outputs_digest"]
    for name, sha in first["outputs"].items():
        assert hashlib.sha256((tmp_path / "a" / "dataset-1" / name).read_bytes()).hexdigest() == sha
    assert "manifest.json" not in first["outputs"]
    assert set(first["timestamps"]) == {"started_at_utc", "finished_at_utc"}


def test_manifest_records_configuration_and_dependency_versions(db, tmp_path):
    _, manifest = run(db, tmp_path / "out", CONFIG)
    saved = json.loads((tmp_path / "out" / "dataset-1" / "manifest.json").read_text())
    assert saved["configuration"] == json.loads(json.dumps(CONFIG.as_dict()))
    assert saved["configuration"]["seed"] == CONFIG.seed
    assert {"python", "numpy", "pandas", "sqlite", "git_commit"} <= set(saved["environment"])


def test_bootstrap_is_deterministic_for_a_seed():
    x = np.arange(30.0)
    y = x + np.random.default_rng(0).normal(0, 5, 30)
    draw = lambda seed: reliability._bootstrap(x, y, np.random.default_rng(seed), CONFIG)  # noqa: E731
    assert draw(7) == draw(7)
    assert draw(7) != draw(8)


# ---- calculations

def test_per90_follows_ac027_and_zero_minutes_are_undefined(db):
    snap = read_snapshot(db, CONFIG)
    totals = season_totals(snap)
    rates = per90(totals, ["goals_scored", "tackles"])
    # player 1: 1 goal in 165 minutes (90 + 75)
    assert rates.loc[1, "goals_scored"] == pytest.approx(1 / 165 * 90)
    assert 3 not in rates.index  # player 3 has 0 minutes: no per-90 value, not zero


def test_not_recorded_values_stay_missing(db):
    snap = read_snapshot(db, CONFIG)
    past = snap.past.set_index(["player_id", "season_id"])
    assert math.isnan(past.loc[(1, "2020/21"), "expected_goals"])  # not recorded before 2022/23
    assert math.isnan(past.loc[(1, "2021/22"), "expected_goals"])
    outputs, _ = run(db, db.parent / "out", CONFIG, ["missingness"])
    assert not outputs["missing_past_seasons"]["conflict"].any()


def test_spearman_without_scipy():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert math.isnan(spearman([0, 0, 0], [1, 2, 3]))


# ---- clarification 3 and 4: no names; scope protection

def test_outputs_contain_no_player_names(db, tmp_path):
    snap = read_snapshot(db, CONFIG)
    assert not {"display_name", "first_name", "last_name"} & set(snap.players.columns)
    run(db, tmp_path / "out", CONFIG)
    text = "".join(p.read_text() for p in (tmp_path / "out" / "dataset-1").glob("*.csv"))
    for name in ("Ada", "One", "Bo", "Two", "Cy", "Three"):
        assert f",{name}," not in text and f",{name}\n" not in text


def test_outliers_are_flagged_never_removed():
    values = pd.Series([1.0, 1.1, 0.9, 1.0, 1.05, 0.95, 9.0])
    z = outliers.robust_z(values)
    assert len(z) == len(values) and abs(z.iloc[-1]) > CONFIG.robust_z_flag and (abs(z.iloc[:-1]) < 3.5).all()


def test_population_is_not_reduced_by_outlier_flags(db, tmp_path):
    outputs, _ = run(db, tmp_path / "out", CONFIG, ["distributions", "outliers"])
    d = outputs["distributions_per90"]
    assert d[(d.min_minutes == 1) & (d.statistic == "tackles")]["n"].sum() == 2  # both players with minutes


def test_minutes_bands_are_descriptive_configuration_only():
    assert "FR-28" in open("analysis/eda/config.py").read()  # documented as not an FR-28 threshold
    assert EdaConfig().minutes_bands == (1, 90, 270, 450, 900)


def test_source_is_marked_temporary():
    text = open("analysis/eda/source.py").read()
    assert "TEMPORARY" in text and "C4's read interface" in text
