"""F1 (Stage 5): Romano–Wolf step-down max-T, synthetic data."""

from __future__ import annotations

import numpy as np
import pytest

from analysis.similarity.sensitivity.multiplicity import romano_wolf
from analysis.similarity.sensitivity.__main__ import run
from analysis.similarity.sensitivity.config import SensitivityConfig
from analysis.similarity.stability import _boot_counts
from tests.similarity.test_similarity import CONFIG, db  # noqa: F401


def _w(n, b=2000, seed=0):
    return _boot_counts(n, np.random.default_rng(seed), b)


def _correlated(rng, c, n, shift):
    common = rng.normal(size=n)
    return 0.7 * common[None, :] + 0.7 * rng.normal(size=(c, n)) + np.asarray(shift)[:, None]


def test_detects_a_real_effect_and_not_null_configurations():
    rng = np.random.default_rng(1)
    d = _correlated(rng, 8, 60, [1.0] + [0.0] * 7)
    out = romano_wolf(d, _w(60), 0.025)
    assert out["reject_adjusted"][0] and out["reject_adjusted"][1:].sum() == 0


def test_adjusted_p_values_are_monotone_and_not_below_unadjusted():
    rng = np.random.default_rng(2)
    d = _correlated(rng, 15, 40, np.linspace(-0.2, 0.6, 15))
    out = romano_wolf(d, _w(40), 0.025)
    assert (out["p_adjusted"] >= out["p_unadjusted"] - 1e-12).all()
    order = np.argsort(-out["t"])
    assert (np.diff(out["p_adjusted"][order]) >= -1e-12).all()
    single = romano_wolf(d[:1], _w(40), 0.025)          # one hypothesis: no adjustment
    assert single["p_adjusted"][0] == pytest.approx(single["p_unadjusted"][0])


def test_family_wise_error_under_the_global_null():
    rng = np.random.default_rng(3)
    any_rejection = 0
    sims = 200
    for s in range(sims):
        d = _correlated(rng, 10, 40, [0.0] * 10)
        any_rejection += romano_wolf(d, _w(40, b=400, seed=s), 0.05)["reject_adjusted"].any()
    assert any_rejection / sims <= 0.10                   # nominal 0.05; Monte Carlo and small-n tolerance


def test_degenerate_cases_are_counted_not_silently_rejected():
    d = np.vstack([np.full(10, 0.3), np.random.default_rng(4).normal(0.1, 1, 10)])
    out = romano_wolf(d, _w(10), 0.025)
    assert out["untestable"] == 1 and np.isnan(out["p_adjusted"][0]) and not out["reject_adjusted"][0]
    tiny = np.array([[0.0, 0.0, 1.0]])                     # n = 3: some resamples are all one value
    out = romano_wolf(tiny, _w(3, b=500), 0.025)
    assert out["degenerate_resample_cells"] > 0 and np.isfinite(out["p_adjusted"]).all()


def test_ac121_requires_both_adjusted_comparisons(db, tmp_path):  # noqa: F811
    sc = SensitivityConfig(primary=CONFIG, tie_seeds=2, multiplicity_resamples=500)
    out, manifest = run(db, tmp_path / "m", sc)
    m = out["multiplicity_by_config"]
    assert (m["beats_both_adjusted"] == (m["ict_reject_adjusted"] & m["random_reject_adjusted"])).all()
    assert (m["ict_p_adjusted"].dropna() >= m["ict_p_unadjusted"].dropna() - 1e-12).all()
    s = out["multiplicity_summary"]
    assert (s["adjusted_beats_both"] <= s[["adjusted_beats_ict", "adjusted_beats_random"]].min(axis=1)).all()
    assert manifest["configuration"]["multiplicity_resamples"] == 500
