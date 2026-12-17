"""Phase 5.4 statistics: exact values on small hand-checkable inputs."""

from __future__ import annotations

import numpy as np
import pytest

from analysis.evaluation import stats


def test_sign_flip_exact_values():
    assert stats.sign_flip_p([1, 2, 3], "greater") == 1 / 8          # only the observed signs reach mean 2
    assert stats.sign_flip_p([1, 2, 3], "two-sided") == 2 / 8        # all + or all −
    assert stats.sign_flip_p([1, -1], "greater") == 3 / 4            # means 0, 1, −1, 0 against observed 0
    assert stats.sign_flip_p([0, 0, 0], "greater") == 1.0
    assert np.isnan(stats.sign_flip_p([], "greater"))
    with pytest.raises(ValueError):
        stats.sign_flip_p([1.0, np.nan])
    with pytest.raises(ValueError):
        stats.sign_flip_p(np.ones(21), max_n=20)


def test_sign_flip_chunking_matches_direct_enumeration():
    rng = np.random.default_rng(1)
    d = rng.normal(0.3, 1, 17)                                        # 2^17 > one chunk
    signs = 1 - 2 * ((np.arange(1 << 17)[:, None] >> np.arange(17)) & 1)
    direct = ((signs * d).mean(axis=1) >= d.mean() - 1e-12).mean()
    assert stats.sign_flip_p(d, "greater") == direct


def test_sign_flip_false_positive_rate_under_the_null():
    rng = np.random.default_rng(2)
    rejections = sum(stats.sign_flip_p(rng.normal(0, 1, 12), "greater") <= 0.025 for _ in range(400))
    assert rejections / 400 <= 0.045                                  # nominal 0.025; exact test


def test_holm_matches_hand_calculation_and_skips_untestable():
    adjusted, reject = stats.holm([0.01, 0.04, 0.03], 0.05)
    assert np.allclose(adjusted, [0.03, 0.06, 0.06]) and reject.tolist() == [True, False, False]
    adjusted, reject = stats.holm([0.01, np.nan, 0.02], 0.05)        # NaN: excluded from m, never rejected
    assert np.allclose(adjusted[[0, 2]], [0.02, 0.02]) and np.isnan(adjusted[1]) and reject.tolist() == [True, False, True]


def test_weighted_kappa():
    assert stats.weighted_kappa([0, 1, 2, 3], [0, 1, 2, 3], 4) == pytest.approx(1.0)
    # hand calculation: O = diag-ish; one disagreement by 1 category among 4 items
    a, b = [0, 1, 2, 3], [0, 1, 3, 3]
    o = np.zeros((4, 4)); np.add.at(o, (a, b), 1); o /= 4
    e = np.outer(o.sum(1), o.sum(0)); i, j = np.indices((4, 4)); w = (i - j) ** 2 / 9
    assert stats.weighted_kappa(a, b, 4) == pytest.approx(1 - (w * o).sum() / (w * e).sum())
    assert np.isnan(stats.weighted_kappa([2, 2], [2, 2], 4))         # no variation: undefined


def test_stratified_bootstrap_is_seeded_and_exact_for_constants():
    d, strata = np.full(8, 0.5), np.repeat(["GKP", "DEF"], 4)
    assert stats.stratified_bootstrap_ci(d, strata, 100, np.random.default_rng(0)) == (0.5, 0.5)
    d = np.arange(8.0)
    a = stats.stratified_bootstrap_ci(d, strata, 500, np.random.default_rng(3))
    assert a == stats.stratified_bootstrap_ci(d, strata, 500, np.random.default_rng(3)) and a[0] < d.mean() < a[1]
