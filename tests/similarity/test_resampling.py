"""F2 (Stage 6): subsampling with re-selection, synthetic data."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from analysis.eda.source import read_snapshot
from analysis.similarity import engine, stability
from analysis.similarity.pools import Data
from analysis.similarity.sensitivity import resampling
from analysis.similarity.sensitivity.config import SensitivityConfig
from analysis.similarity.sensitivity.resampling_run import run
from tests.similarity.test_similarity import CONFIG, db  # noqa: F401

SC = SensitivityConfig(primary=CONFIG, subsample_resamples=6, subsample_chunk=2, subsample_workers=2)


@pytest.fixture
def data(db):  # noqa: F811
    return Data(read_snapshot(db, SC), CONFIG)


def test_restructured_computation_matches_primary(data):
    assert resampling.verify_full_pool(data, SC)["identical_to_primary"].all()


def test_full_pool_resample_reproduces_the_primary_selection(data):
    """With m = n the subsample is the whole pool; with the primary bootstrap seed the re-applied rule must
    give the primary reference, group size and pass count."""
    primary = stability.run(data, CONFIG)["selection"]
    primary = primary[primary["scope"] == "all"].set_index("position")
    labels = [engine.label(c) for c in engine.configurations(CONFIG)]
    for p_index, pos in enumerate(("GKP", "DEF", "MID", "FWD")):
        odd, even = data.halves(pos, CONFIG.primary_half_minutes)
        sets = {fs: data.features(fs, pos) for fs in CONFIG.feature_sets}
        boot = np.random.default_rng(np.random.SeedSequence([CONFIG.seed, 53, p_index, CONFIG.primary_half_minutes]))
        r = resampling._one(odd, even, sets, CONFIG, CONFIG.k(pos), np.random.default_rng(0), boot, len(odd), labels)
        assert r["reference"] == primary.loc[pos, "reference"]
        assert r["not_distinguished"] == primary.loc[pos, "indistinguishable"]
        assert r["passing"] == primary.loc[pos, "configs_passing"]


def test_subsample_is_without_replacement_and_seeded():
    rng = lambda: np.random.default_rng(np.random.SeedSequence([1, 91, 0, 3]))  # noqa: E731
    a, b = np.sort(rng().choice(21, math.ceil(0.8 * 21), replace=False)), np.sort(rng().choice(21, 17, replace=False))
    assert len(a) == 17 == len(set(a)) and (a == b).all()


def test_run_reselects_and_is_independent_of_work_split(db, tmp_path):  # noqa: F811
    out_a, man_a = run(db, tmp_path / "a", SC)
    _, man_b = run(db, tmp_path / "b", replace(SC, subsample_chunk=5, subsample_workers=1))
    assert man_a["outputs_digest"] == man_b["outputs_digest"]          # same seeds → same results
    assert "POST-HOC" in man_a["analysis"] and man_a["configuration"]["subsample_resamples"] == 6
    per = out_a["resampling_by_resample"]
    v = per[per["valid"]]
    assert ((v["reference"].fillna("") == "") | (v["reference_mean"] <= v["best_by_mean_value"] + 1e-12)).all()
    assert (v["best_by_mean_beats_both"] == (v["best_by_mean"] == v["reference"])).all()
    s = out_a["resampling_summary"]
    assert (s[["outcome_inconclusive", "outcome_shortlist", "outcome_none_beats_baselines"]].sum(axis=1)
            == s["valid_resamples"]).all()
    assert (s["subsample_m"] == np.ceil(0.8 * s["n_players"])).all()
    f = out_a["resampling_selection_frequency"]
    totals = f.groupby("position")["times_best_by_mean"].sum()
    assert (totals.sort_index() == s.set_index("position")["valid_resamples"].sort_index()).all()
    text = "".join(p.read_text() for p in (tmp_path / "a" / "dataset-1").glob("*.csv"))
    assert "Syn" not in text
