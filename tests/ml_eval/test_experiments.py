"""Threshold experiment and cross-season test, on synthetic data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.eval import crossseason, harness, thresholds
from ml.eval.methods import Method, baselines

from .test_harness import FEATURES, halves


def test_automatic_threshold_is_30_percent_of_minutes_possible():
    assert thresholds.automatic(0.3, 15) == pytest.approx(405)
    assert thresholds.automatic(0.3, 38) == pytest.approx(1026)


def test_coverage_counts_the_product_pool():
    season = pd.DataFrame({"position": ["GKP", "DEF", "DEF", "MID"], "minutes": [900, 450, 1200, 100]})
    assert thresholds.coverage(season, 450) == {"GKP": 1, "DEF": 2, "MID": 0, "FWD": 0, "ALL": 3}


def test_per_half_minimums_can_differ():
    a, b = halves(noise=0.1, n=10)
    a.loc[1, "minutes"], b.loc[2, "minutes"] = 300, 300
    players, _ = harness.qualify(a[a.position == "DEF"], b[b.position == "DEF"], FEATURES, (400, 200))
    assert 1 not in players and 2 in players


def test_stability_uses_product_list_length():
    a, b = halves(noise=0.0, n=12, positions=("GKP",))
    s = {x.position: x for x in harness.evaluate(Method("e", ""), a, b, FEATURES, "t", 270, 1)}
    assert s["GKP"].stability == pytest.approx(1.0)  # identical halves: the same 5 nearest
    a, b = halves(noise=0.8, n=30, positions=("GKP",))
    s = {x.position: x for x in harness.evaluate(Method("e", ""), a, b, FEATURES, "t", 270, 1)}["GKP"]
    assert s.stability != s.overlap  # 5-player lists for GKP, not the 10-player overlap


def test_ranks_of_truth_with_more_candidates_than_queries():
    d = np.array([[0.2, 0.1, 0.5], [0.3, 0.3, 0.0]])
    assert crossseason.ranks_of_truth(d, np.array([0, 2])).tolist() == [2, 1]


def cross(noise: float, extra: int = 20, n: int = 25, seed: int = 3):
    """Queries have a past and a present profile from the same true rates; extra candidates have only a
    present one. Known answer: at low noise every query finds himself."""
    rng = np.random.default_rng(seed)
    truth = rng.uniform(0, 3, size=(n + extra, len(FEATURES)))
    ids = pd.Index(range(1, n + extra + 1))
    this = pd.DataFrame(truth + rng.normal(0, noise, truth.shape), index=ids, columns=FEATURES)
    this = this.assign(position="DEF", minutes=900)
    past = pd.DataFrame(truth[:n] + rng.normal(0, noise, (n, len(FEATURES))), index=ids[:n], columns=FEATURES)
    return past.assign(minutes=2000), this, ids[:n], ids


@pytest.mark.parametrize("method", baselines(), ids=lambda m: m.name)
def test_cross_season_known_answer(method):
    past, this, queries, candidates = cross(noise=0.01)
    if method.scaling == "league":
        pytest.skip("league scaling needs other positions; covered by the harness tests")
    r = crossseason.score(method, past, this, queries, candidates, FEATURES, "DEF", np.random.default_rng(1))
    assert r["recall"][1] >= 0.9 and r["candidates"] == 45 and r["queries"] == 25


def test_cross_season_noise_falls_towards_random():
    past, this, queries, candidates = cross(noise=1000.0)
    r = crossseason.score(Method("e", ""), past, this, queries, candidates, FEATURES, "DEF", np.random.default_rng(1))
    assert r["recall"][10] < 0.5 and r["random_recall"][10] == pytest.approx(10 / 45)


def test_cross_season_pca_never_trains_on_held_out_queries():
    past, this, queries, candidates = cross(noise=0.5)
    seen = []

    class Spy(baselines()[-1].__class__):
        def fit(self, train):
            seen.append(len(train))
            super().fit(train)

    crossseason.score(Spy("pca", ""), past, this, queries, candidates, FEATURES, "DEF", np.random.default_rng(1))
    assert seen == [(25 - 5) + (45 - 5)] * 5  # each fold leaves out 5 queries' past and present rows
