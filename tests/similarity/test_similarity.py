"""Phase 5.3 similarity experiments on synthetic data (no FPL data)."""

from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from analysis.eda.source import DatasetMismatch, read_snapshot
from analysis.similarity import engine
from analysis.similarity.__main__ import run
from analysis.similarity.config import SimilarityConfig
from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from tests.ingestion.archive_builder import base_data, stats, write_run

RUN = "20261216T154842Z"
CONFIG = replace(SimilarityConfig(), dataset_version=1, set_level=90, levels=(90, 150), primary_half_minutes=60,
                 half_minutes=(60,), bootstrap_resamples=50,
                 top_k=(("GKP", 3), ("DEF", 3), ("MID", 3), ("FWD", 3)))


def _synthetic():
    """base_data plus 12 players per position over gameweeks 1 (odd) and 2 (even), seeded."""
    data = base_data()
    rng = np.random.default_rng(7)
    pid = 10
    for etype in (1, 2, 3, 4):
        for _ in range(12):
            team = 1 + pid % 2
            data["players"][pid] = {"code": 5000 + pid, "first_name": "Syn", "second_name": f"P{pid}",
                                    "web_name": f"P{pid}", "team": team, "element_type": etype, "status": "a",
                                    "birth_date": None}
            data["history"][pid] = [
                (fx, stats(minutes=int(rng.integers(60, 91)), starts=1, saves=int(rng.integers(0, 6)),
                           tackles=int(rng.integers(0, 6)), recoveries=int(rng.integers(0, 9)),
                           clearances_blocks_interceptions=int(rng.integers(0, 8)),
                           expected_goals=round(float(rng.uniform(0, 0.8)), 2),
                           expected_assists=round(float(rng.uniform(0, 0.5)), 2),
                           goals_scored=int(rng.integers(0, 2)), assists=int(rng.integers(0, 2)),
                           threat=round(float(rng.uniform(0, 60)), 1), creativity=round(float(rng.uniform(0, 50)), 1),
                           ict_index=round(float(rng.uniform(0, 12)), 1), influence=round(float(rng.uniform(0, 40)), 1),
                           bps=int(rng.integers(0, 30)), goals_conceded=int(rng.integers(0, 3)),
                           expected_goals_conceded=round(float(rng.uniform(0, 2)), 2)))
                for fx in (1, 2)]
            pid += 1
    return data


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("sim")
    path = tmp / "store.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    write_run(tmp / "archive", RUN, _synthetic())
    assert ingest(tmp / "archive", path, RUN, log_path=tmp / "log").outcome == "succeeded"
    return path


# --- engine --------------------------------------------------------------------------------------

def test_neighbours_exclude_self_and_are_deterministic():
    x = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 0.0], [5.0, 5.0]])
    for metric in ("euclidean", "manhattan", "cosine", "hybrid"):
        nb = engine.neighbours(x, np.ones(2), metric, 2)
        assert nb.shape == (4, 2)
        assert all(i not in row for i, row in enumerate(nb))
        assert (nb == engine.neighbours(x, np.ones(2), metric, 2)).all()
    # tie between rows 1 and 2 from row 0 is broken by row order
    assert engine.neighbours(x, np.ones(2), "euclidean", 1)[0, 0] == 1


def test_cosine_ignores_magnitude_euclidean_does_not():
    x = np.array([[1.0, 1.0], [3.0, 3.0], [1.0, 0.9]])
    assert engine.distances(x, np.ones(2), "cosine")[0, 1] == pytest.approx(0)
    assert engine.neighbours(x, np.ones(2), "euclidean", 1)[0, 0] == 2


def test_weights():
    w = engine.weights(["goals_scored", "expected_goals", "tackles"], "category")
    assert w[0] == w[1] and w[2] == pytest.approx(2 * w[0]) and w.mean() == pytest.approx(1)
    w = engine.weights(["goals_scored", "tackles"], "reliability", {"goals_scored": -0.2, "tackles": 0.6})
    assert w[0] == 0 and w[1] > 0
    assert (engine.weights(["a", "b"], "reliability", {"a": -0.1, "b": float("nan")}) == 1).all()


def test_random_jaccard_exact():
    assert engine.random_jaccard(3, 1) == pytest.approx(0.5)  # 2 others, pick 1 each: same with p = 1/2
    assert engine.random_jaccard(4, 5) == pytest.approx(1.0)  # k capped at n − 1: both lists are everyone
    rng = np.random.default_rng(0)
    sims = [len(set(a) & set(b)) / len(set(a) | set(b))
            for a, b in ((rng.choice(20, 5, replace=False), rng.choice(20, 5, replace=False)) for _ in range(20000))]
    assert engine.random_jaccard(21, 5) == pytest.approx(np.mean(sims), abs=0.005)


def test_jaccard_rows():
    a, b = np.array([[1, 2], [3, 4]]), np.array([[2, 1], [4, 5]])
    assert engine.jaccard_rows(a, b).tolist() == pytest.approx([1.0, 1 / 3])


# --- end to end ----------------------------------------------------------------------------------

def test_dataset_version_checked(db):
    with pytest.raises(DatasetMismatch):
        read_snapshot(db, SimilarityConfig())


def test_deterministic_read_only_and_no_names(db, tmp_path):
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    _, a = run(db, tmp_path / "a", CONFIG)
    _, b = run(db, tmp_path / "b", CONFIG)
    assert a["outputs_digest"] == b["outputs_digest"]
    assert a["analysis"].startswith("Phase 5.3")
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before
    text = "".join(p.read_text() for p in (tmp_path / "a" / "dataset-1").glob("*.csv"))
    assert "Syn" not in text and "Ada" not in text


def test_selection_rule_invariants(db, tmp_path):
    outputs, _ = run(db, tmp_path / "out", CONFIG)
    stab, sel = outputs["stability"], outputs["selection"]
    assert len(stab) == 4 * len(engine.configurations(CONFIG))
    for row in sel.itertuples():
        s = stab[stab["position"] == row.position]
        if row.scope == "no_reliability_weights":
            s = s[s["weighting"] != "reliability"]
        passing = s[s["passes_baselines"]]
        if passing.empty:
            assert row.outcome == "none beats baselines"
            continue
        assert row.reference_mean == pytest.approx(passing["mean_jaccard"].max())
        assert (row.outcome == "shortlist") == (row.indistinguishable <= CONFIG.shortlist_max)
        if row.outcome != "shortlist":
            assert not row.shortlist  # no winner named when the rule cannot distinguish
    assert set(sel["outcome"]) <= {"shortlist", "inconclusive", "none beats baselines"}
    assert (outputs["missing_check"]["with_undefined_feature"] == 0).all()
