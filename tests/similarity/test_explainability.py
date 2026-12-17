"""Audit findings F4 and F5 (Stage 3): exact, metric-specific contribution decompositions."""

from __future__ import annotations

import numpy as np
import pytest

from analysis.similarity import engine
from analysis.similarity.fullseason import _contributions


@pytest.fixture
def profiles():
    rng = np.random.default_rng(11)
    return rng.normal(size=(30, 7)), rng.uniform(0.2, 3.0, 7)  # centred data: negative values included


def test_cosine_terms_sum_exactly_to_cosine_distance(profiles):
    x, w = profiles
    d = engine.distances(x, w, "cosine")
    for i, j in [(0, 1), (2, 9), (5, 17), (28, 3)]:
        c = engine.contribution_terms(x[i], x[j], w, "cosine")
        assert (c >= 0).all()                                  # non-negative, nothing clipped
        assert c.sum() == pytest.approx(d[i, j], abs=1e-12)    # includes normalisation and negative products


def test_cosine_terms_differ_from_the_withdrawn_positive_product_shares(profiles):
    x, w = profiles
    c = engine.contribution_terms(x[0], x[1], w, "cosine")
    withdrawn = np.clip(w * x[0] * x[1], 0, None)
    assert not np.allclose(c / c.sum(), withdrawn / withdrawn.sum())


def test_euclidean_terms_sum_to_squared_distance_and_manhattan_to_distance(profiles):
    x, w = profiles
    de, dm = engine.distances(x, w, "euclidean"), engine.distances(x, w, "manhattan")
    ce = engine.contribution_terms(x[3], x[4], w, "euclidean")
    cm = engine.contribution_terms(x[3], x[4], w, "manhattan")
    assert ce.sum() == pytest.approx(de[3, 4] ** 2) and ce.sum() != pytest.approx(de[3, 4])
    assert cm.sum() == pytest.approx(dm[3, 4])


def test_undefined_decompositions():
    w = np.ones(2)
    assert engine.contribution_terms(np.zeros(2), np.ones(2), w, "cosine") is None   # zero norm
    assert engine.contribution_terms(np.ones(2), np.ones(2), w, "hybrid") is None


def test_contribution_summary_labels_and_checks(profiles):
    x, w = profiles
    for metric in ("euclidean", "manhattan", "cosine"):
        nb = engine.neighbours(x, w, metric, 5)
        out = _contributions(x, w, metric, nb)
        assert out["contribution_basis"] == engine.CONTRIBUTION_BASIS[metric]
        assert out["decomposition_max_abs_error"] < 1e-9 and out["contribution_pairs"] == 30 * 5
        assert 0 < out["median_top1_share"] <= out["median_top3_share"] <= 1
    assert "squared" in engine.CONTRIBUTION_BASIS["euclidean"]
    assert "squared" not in engine.CONTRIBUTION_BASIS["manhattan"]
    hybrid = _contributions(x, w, "hybrid", engine.neighbours(x, w, "hybrid", 5))
    assert np.isnan(hybrid["median_top1_share"]) and hybrid["contribution_basis"].startswith("none")
