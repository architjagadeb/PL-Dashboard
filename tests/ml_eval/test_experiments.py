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


def summary(method, past, this, queries, candidates, seed=1):
    r = crossseason.score(method, past, this, queries, candidates, FEATURES, "DEF", np.random.default_rng(seed))
    sizes = np.full(len(queries), r["candidates"])
    return crossseason.summarise(method.name, "DEF", r["ranks"], r["overlap"], sizes, r["candidates"], r["features"],
                                 np.random.default_rng(seed))


@pytest.mark.parametrize("method", baselines(), ids=lambda m: m.name)
def test_cross_season_known_answer(method):
    past, this, queries, candidates = cross(noise=0.01)
    if method.scaling == "league":
        pytest.skip("league scaling is not run in the cross-season exam")
    r = summary(method, past, this, queries, candidates)
    assert r["recall"][1] >= 0.9 and r["candidates"] == 45 and r["queries"] == 25


def test_cross_season_noise_falls_towards_random():
    past, this, queries, candidates = cross(noise=1000.0)
    r = summary(Method("e", ""), past, this, queries, candidates)
    assert r["recall"][10] < 0.5 and r["random_recall"][10] == pytest.approx(10 / 45)


def test_cross_season_reports_the_same_metrics_as_the_halves_exam():
    past, this, queries, candidates = cross(noise=0.0, extra=0)  # same players, same scaling pool
    r = summary(Method("e", ""), past, this, queries, candidates)
    assert set(r["ci"]) == {"r1", "r5", "r10", "mrr", "overlap"}
    assert r["overlap"] == pytest.approx(1.0)  # identical seasons: the same 10 nearest others
    lo, hi = r["ci"]["r5"]
    assert lo <= r["recall"][5] <= hi


def test_cross_season_pca_never_trains_on_held_out_queries():
    past, this, queries, candidates = cross(noise=0.5)
    seen = []

    class Spy(baselines()[-1].__class__):
        def fit(self, train):
            seen.append(len(train))
            super().fit(train)

    crossseason.score(Spy("pca", ""), past, this, queries, candidates, FEATURES, "DEF", np.random.default_rng(1))
    assert seen[:5] == [(25 - 5) + (45 - 5)] * 5  # each fold leaves out 5 queries' past and present rows


def test_football_method_drops_composites_and_team_statistics():
    from ml.eval.methods import FPL_COMPOSITES, TEAM_LEVEL
    m = next(x for x in baselines() if x.name == "v1_football")
    usable = FEATURES + ["bonus", "ict_index", "influence", "creativity", "clean_sheets", "goals_conceded",
                         "expected_goals_conceded", "starts"]
    kept = m.feature_list("MID", usable)
    assert not set(kept) & (FPL_COMPOSITES | TEAM_LEVEL)
    assert {"goals_scored", "tackles", "saves", "starts"} <= set(kept) and "bps" not in kept and "threat" not in kept


def test_football_method_runs_on_both_exams():
    a, b = halves(noise=0.05, n=15)
    m = next(x for x in baselines() if x.name == "v1_football")
    s = {x.position: x for x in harness.evaluate(m, a, b, FEATURES, "t", 270, 1)}
    assert s["ALL"].recall[1] > 0.9 and "threat" not in s["DEF"].features and "bps" not in s["DEF"].features
    past, this, queries, candidates = cross(noise=0.01)
    assert summary(m, past, this, queries, candidates)["recall"][1] > 0.9


def test_movers_and_stayers_are_scored_separately():
    """Movers' profiles change between seasons (a new role); stayers' do not. Known answer: stayers are
    found far more often than movers, and every query lands in exactly one group."""
    past, this, queries, candidates = cross(noise=0.05, n=30, extra=10)
    movers = queries[:12]
    rng = np.random.default_rng(9)
    past.loc[movers, FEATURES] = rng.uniform(0, 3, size=(len(movers), len(FEATURES)))  # a different player now
    groups = pd.Series({pid: ("movers" if pid in set(movers) else "stayers") for pid in queries})
    rows = crossseason.score_setting(past, this, FEATURES, 0, 0, [Method("v1_exact", "")], 1, groups)
    by = {r["position"]: r for r in rows}
    assert by["movers"]["queries"] == 12 and by["stayers"]["queries"] == 18 and by["ALL"]["queries"] == 30
    assert by["stayers"]["mrr"] > by["movers"]["mrr"] + 0.4
    assert crossseason.group_counts(rows) == {"ALL": 30, "stayers": 18, "movers": 12}


def test_club_groups_from_join_dates():
    dates = pd.Series({1: "2019-07-01", 2: "2026-07-15", 3: "2026-01-20", 4: None, 5: "2025-08-14T00:00:00Z"})
    g = crossseason.club_groups(dates, "2025/26")
    assert g.to_dict() == {1: "stayers", 2: "movers", 3: "mid-season movers", 5: "stayers"}  # 4 unknown


def test_without_groups_there_is_no_split():
    past, this, queries, candidates = cross(noise=0.05)
    rows = crossseason.score_setting(past, this, FEATURES, 0, 0, [Method("v1_exact", "")], 1)
    assert {r["position"] for r in rows} == {"DEF", "ALL"}


def test_cross_season_overlap_has_a_random_expectation():
    """With 6 queries a top-10 list is everyone else, so overlap is 1 whatever the method: the random
    expectation says so."""
    past, this, queries, candidates = cross(noise=1000.0, n=6, extra=10)
    r = summary(Method("e", ""), past, this, queries, candidates)
    assert r["overlap"] == pytest.approx(1.0) and r["random_overlap"] == pytest.approx(1.0)
