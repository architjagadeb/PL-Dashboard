"""Phase 5.2 feature-engineering evidence on a synthetic database (no FPL data)."""

from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from analysis.eda.source import DatasetMismatch, read_snapshot
from analysis.features import candidates, catalogue, missing, normalisation
from analysis.features.__main__ import run
from analysis.features.config import FeatureConfig
from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from tests.ingestion.archive_builder import base_data, write_run

RUN = "20261216T154842Z"
CONFIG = replace(FeatureConfig(), dataset_version=1, levels=(90, 150))


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "store.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    write_run(tmp_path / "archive", RUN, base_data())
    assert ingest(tmp_path / "archive", path, RUN, log_path=tmp_path / "log").outcome == "succeeded"
    return path


def test_dataset_version_checked(db):
    with pytest.raises(DatasetMismatch):
        read_snapshot(db, FeatureConfig())


def test_deterministic_and_read_only(db, tmp_path):
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    _, a = run(db, tmp_path / "a", CONFIG)
    _, b = run(db, tmp_path / "b", CONFIG)
    assert a["outputs_digest"] == b["outputs_digest"] and "manifest.json" not in a["outputs"]
    assert a["analysis"].startswith("Phase 5.2") and list(a["configuration"]["levels"]) == [90, 150]
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before


def test_no_player_names_in_outputs(db, tmp_path):
    run(db, tmp_path / "out", CONFIG)
    text = "".join(p.read_text() for p in (tmp_path / "out" / "dataset-1").glob("*.csv"))
    for name in ("Ada", "One", "Bo", "Two", "Cy", "Three"):
        assert f",{name}," not in text and f",{name}\n" not in text


def test_candidate_set_rules(db):
    snap = read_snapshot(db, CONFIG)
    cat = catalogue.run(snap, CONFIG)["catalogue"]
    sets = candidates.build(cat, CONFIG)
    for (name, pos, level), features in sets.items():
        roles = {catalogue.role(f) for f in features}
        assert not roles & {"playing_time", "discipline"}  # context, never features
        b0 = set(sets[("B0", pos, level)])
        assert b0 <= set(features)  # every variant extends the baseline
        if name == "B0":
            assert not b0 & set(CONFIG.af_exclusions) and roles <= {"individual_output"}
        if name == "B1":
            assert set(features) - b0 <= set(CONFIG.fpl_indices)
        if name == "B3":
            assert set(features) - b0 <= set(CONFIG.af_exclusions)


def test_rare_statistics_are_not_candidates(db):
    snap = read_snapshot(db, CONFIG)
    cat = catalogue.run(snap, CONFIG)["catalogue"]
    sets = candidates.build(cat, CONFIG)
    rare = cat[cat["rare_in_position"]]
    for r in rare.itertuples():
        for name in candidates.SETS:
            assert r.statistic not in sets[(name, r.position, r.level)]


def test_normalisation_properties():
    x = pd.Series([0.0, 1.0, 2.0, 3.0, 30.0])
    z, mm, rb, pc = (normalisation.transform(x, m) for m in ("zscore", "minmax", "robust", "percentile"))
    assert abs(z.mean()) < 1e-12 and z.std(ddof=0) == pytest.approx(1)
    assert mm.min() == 0 and mm.max() == 1 and pc.max() == 1
    # linear rescalings share one leverage; ranks reduce it
    lev = lambda t: float(((t - t.mean()) ** 2).max() / ((t - t.mean()) ** 2).sum())  # noqa: E731
    assert lev(z) == pytest.approx(lev(mm)) == pytest.approx(lev(rb)) and lev(pc) < lev(z)
    assert normalisation.transform(pd.Series([0.0, 0.0, 0.0, 0.0, 1.0]), "robust") is None  # IQR = 0
    assert normalisation.transform(pd.Series([2.0, 2.0]), "zscore") is None


def test_shrinkage_formula_and_k_zero_is_raw():
    totals = pd.DataFrame({"minutes": [90.0, 900.0], "goals_scored": [1.0, 5.0]})
    prior = pd.Series({"goals_scored": 0.3})
    raw = missing.shrink(totals, ["goals_scored"], 0, prior)
    assert raw["goals_scored"].tolist() == pytest.approx([1.0, 0.5])
    s = missing.shrink(totals, ["goals_scored"], 90, prior)
    assert s.loc[0, "goals_scored"] == pytest.approx((1 + 0.3) / 180 * 90)  # pulled halfway at 90 minutes
    assert abs(s.loc[1, "goals_scored"] - 0.5) < abs(s.loc[0, "goals_scored"] - 1.0)  # low minutes move most
