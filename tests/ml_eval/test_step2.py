"""Stage 3, step 2: Mahalanobis and the Euclidean plus cosine hybrid, on synthetic data only."""

from __future__ import annotations

import numpy as np
import pytest

from ml.eval import crossseason, harness
from ml.experiments.step2 import ALPHA_GRID, HybridMethod, MahalanobisMethod, step2_methods, top_k

from .test_shrinkage import B0, simulate


def test_whitening_gives_the_mahalanobis_distance():
    rng = np.random.default_rng(0)
    train = rng.multivariate_normal([0, 0, 0], [[1, .8, 0], [.8, 1, 0], [0, 0, 2]], size=500)
    m = MahalanobisMethod("m", "")
    m.fit(train)
    assert np.cov(m.embed(train), rowvar=False, ddof=0) == pytest.approx(np.eye(3), abs=1e-4)  # the ridge
    x, y = rng.normal(size=3), rng.normal(size=3)
    inv = np.linalg.inv(np.cov(train, rowvar=False, ddof=0))
    assert np.sum((m.embed(x) - m.embed(y)) ** 2) == pytest.approx((x - y) @ inv @ (x - y), rel=1e-4)


def test_mahalanobis_counts_a_duplicated_statistic_once():
    """Two copies of one statistic: Euclidean counts it twice, Mahalanobis (nearly) once."""
    rng = np.random.default_rng(1)
    base = rng.normal(size=(400, 2))
    dup = np.column_stack([base[:, 0], base[:, 0] + rng.normal(0, 1e-3, 400), base[:, 1]])
    m = MahalanobisMethod("m", "")
    m.fit(dup)
    x, y = np.array([1.0, 1.0, 0.0]), np.array([0.0, 0.0, 0.0])   # differ only on the duplicated statistic
    u, v = np.array([0.0, 0.0, 1.0]), np.array([0.0, 0.0, 0.0])   # differ only on the other one
    ratio = np.sum((m.embed(x) - m.embed(y)) ** 2) / np.sum((m.embed(u) - m.embed(v)) ** 2)
    assert ratio == pytest.approx(1.0, rel=0.1)                     # Euclidean would give 2


def test_mahalanobis_is_fitted_on_training_rows_only():
    a, b = simulate(n=50)
    m = step2_methods()[0]
    harness.evaluate(m, a, b, B0, "t", 80, 1)
    assert m.fit_rows[:harness.FOLDS] == [2 * 40] * harness.FOLDS   # 40 training players × 2 halves


def test_hybrid_ends_are_euclidean_and_cosine():
    rng = np.random.default_rng(2)
    xa, xb = rng.normal(size=(8, 4)), rng.normal(size=(8, 4))
    h = HybridMethod("h", "")
    h.alpha = 1.0
    e = harness._cross(xa, xb, "euclidean")
    assert np.argsort(h.cross(xa, xb), axis=1).tolist() == np.argsort(e, axis=1).tolist()
    h.alpha = 0.0
    c = harness._cross(xa, xb, "cosine")
    assert np.argsort(h.cross(xa, xb), axis=1).tolist() == np.argsort(c, axis=1).tolist()


def test_hybrid_tunes_towards_euclidean_when_only_size_differs():
    """Every player has the same shape and a different size: cosine cannot tell them apart."""
    rng = np.random.default_rng(3)
    size = rng.uniform(0.5, 3, 40)[:, None]
    shape = np.array([1.0, 2.0, 0.5, 1.5])
    xa = size * shape + rng.normal(0, .01, (40, 4))
    xb = size * shape + rng.normal(0, .01, (40, 4))
    assert HybridMethod("h", "").tune_halves(xa, xb) >= 0.8


def test_hybrid_tunes_towards_cosine_when_only_shape_is_stable():
    """Each player keeps his shape but his size changes between halves: Euclidean is misled."""
    rng = np.random.default_rng(4)
    shape = rng.normal(size=(40, 6))
    xa = shape * rng.uniform(0.3, 3, (40, 1))
    xb = shape * rng.uniform(0.3, 3, (40, 1))
    assert HybridMethod("h", "").tune_halves(xa, xb) <= 0.2


def test_hybrid_tuning_never_sees_scored_players_on_either_exam():
    a, b = simulate(n=50)
    h = step2_methods()[2]
    harness.evaluate(h, a, b, B0, "t", 80, 1)
    assert h.tune_calls[:harness.FOLDS] == [(40, 40)] * harness.FOLDS
    assert all(c["setting"] in ALPHA_GRID for c in h.chosen)
    this = ((a[B0] + b[B0]) / 2).assign(minutes=1800.0, position="DEF")
    past = this[B0].iloc[:30].copy().assign(minutes=2500.0)
    h2 = step2_methods()[2]
    r = crossseason.score(h2, past, this, past.index, this.index, B0, "DEF", np.random.default_rng(1))
    assert r["ranks"].min() >= 1
    assert h2.tune_calls == [(24, 44)] * harness.FOLDS     # 30 − 6 held-out queries; 50 − 6 candidates


def test_mahalanobis_with_shrinkage_runs_on_both_exams():
    a, b = simulate(n=40)
    m = step2_methods()[1]
    s = {x.position: x for x in harness.evaluate(m, a, b, B0, "t", 80, 1)}["ALL"]
    assert s.mrr > 0
    this = ((a[B0] + b[B0]) / 2).assign(minutes=a["minutes"] + b["minutes"], position="DEF")
    past = this[B0].iloc[:30].copy().assign(minutes=2500.0)
    r = crossseason.score(m, past, this, past.index, this.index, B0, "DEF", np.random.default_rng(1), (a, b))
    assert r["ranks"].min() >= 1


def test_top_k_excludes_self():
    d = np.array([[0, 2, 1], [2, 0, 3], [1, 3, 0]], float)
    assert top_k(d, 1).ravel().tolist() == [2, 0, 0]
