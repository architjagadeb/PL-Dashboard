"""Self-retrieval harness: known answers on synthetic profiles, the leakage rule, V1 fidelity."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from analysis.similarity import engine
from ml.eval import harness, report
from ml.eval.methods import Method, PCAMethod, baselines

FEATURES = ["goals_scored", "assists", "clearances_blocks_interceptions", "recoveries", "tackles",
            "expected_goals", "expected_assists", "saves", "bps", "threat"]


def halves(noise: float, n: int = 40, positions=("DEF", "MID"), seed: int = 1):
    """Each player has fixed true rates; each half observes them plus noise. Known answer: at low noise
    every player's nearest other-half profile is his own."""
    rng = np.random.default_rng(seed)
    rows_a, rows_b, idx = [], [], []
    pid = 0
    for pos in positions:
        truth = rng.uniform(0, 3, size=(n, len(FEATURES)))
        for t in truth:
            pid += 1
            idx.append(pid)
            rows_a.append({"position": pos, "minutes": 600, **dict(zip(FEATURES, t + rng.normal(0, noise, len(t))))})
            rows_b.append({"position": pos, "minutes": 600, **dict(zip(FEATURES, t + rng.normal(0, noise, len(t))))})
    return pd.DataFrame(rows_a, index=idx), pd.DataFrame(rows_b, index=idx)


def run(method, a, b, minutes=270):
    return {s.position: s for s in harness.evaluate(method, a, b, FEATURES, "test", minutes, seed=7)}


def test_known_answer_low_noise_is_perfect():
    a, b = halves(noise=0.01)
    s = run(Method("e", "", features="all"), a, b)
    assert s["ALL"].recall[1] == 1.0 and s["ALL"].mrr == 1.0


def test_known_answer_degrades_with_noise_towards_random():
    scores = [run(Method("e", "", features="all"), *halves(noise=x))["ALL"].recall[1] for x in (0.05, 0.5, 5.0)]
    assert scores[0] > scores[1] > scores[2]
    pure = run(Method("e", "", features="all"), *halves(noise=1000.0))["ALL"]
    assert abs(pure.recall[1] - pure.random_recall[1]) < 0.06


def test_random_expectations():
    a, b = halves(noise=0.1, n=20)
    s = run(Method("e", ""), a, b)["DEF"]
    assert s.random_recall == pytest.approx({1: 1 / 20, 5: 5 / 20, 10: 10 / 20})
    assert s.random_mrr == pytest.approx(sum(1 / k for k in range(1, 21)) / 20)


def test_ranks_count_ties_against_the_method():
    d = np.array([[1.0, 1.0, 2.0], [0.5, 0.0, 3.0], [0.0, 0.0, 0.0]])
    assert harness.ranks_of_self(d).tolist() == [2, 1, 3]


def test_minutes_threshold_and_missing_values_qualify_players():
    a, b = halves(noise=0.1, n=10)
    a.loc[1, "minutes"] = 100
    b.loc[2, FEATURES[0]] = np.nan
    players, missing = harness.qualify(a[a.position == "DEF"], b[b.position == "DEF"], FEATURES, 270)
    assert 1 not in players and 2 not in players and missing == 1 and len(players) == 8


def test_splits():
    s = harness.splits(list(range(1, 16)))
    assert s["odd_even"] == ([1, 3, 5, 7, 9, 11, 13, 15], [2, 4, 6, 8, 10, 12, 14])
    assert s["first_second"] == (list(range(1, 9)), list(range(9, 16)))


def test_v1_exact_uses_b0_and_v1_engine_distances():
    a, b = halves(noise=0.3, n=15, positions=("MID",))
    method = next(m for m in baselines() if m.name == "v1_exact")
    s = run(method, a, b)["MID"]
    assert s.features == ["goals_scored", "assists", "clearances_blocks_interceptions", "recoveries", "tackles",
                          "expected_goals", "expected_assists"]
    # Recompute A→B ranks directly with V1's engine and compare.
    za, _ = engine.normalise(a, s.features, "zscore")
    zb, _ = engine.normalise(b, s.features, "zscore")
    x = np.vstack([za.to_numpy(), zb.to_numpy()])
    d = engine.distances(x, engine.weights(s.features, "equal"), "euclidean")[:15, 15:]
    assert s.ranks[:15] == harness.ranks_of_self(d).tolist()


def test_gkp_b0_is_the_goalkeeper_set():
    m = next(m for m in baselines() if m.name == "v1_exact")
    assert m.feature_list("GKP", FEATURES) == ["saves", "clearances_blocks_interceptions", "recoveries", "tackles",
                                               "expected_assists"]


def test_v1_all_features_uses_every_usable_statistic():
    a, b = halves(noise=0.3, n=12)
    s = run(next(m for m in baselines() if m.name == "v1_all_features"), a, b)["DEF"]
    assert s.features == FEATURES


def test_constant_feature_is_dropped_and_recorded():
    a, b = halves(noise=0.3, n=12)
    a["saves"] = 0.0
    s = run(Method("e", ""), a, b)["DEF"]
    assert "saves" in s.dropped and "saves" not in s.features


class Memoriser(Method):
    """A cheating method: it remembers each training row exactly and maps it to a one-hot identity, so a
    player it was trained on is found perfectly. If the harness leaked held-out players into training,
    this would score perfectly; with the leakage rule it scores near random."""

    def __init__(self):
        super().__init__("memoriser", "", learned=True)

    def fit(self, train):
        self.seen = [tuple(np.round(r, 9)) for r in train]
        self.n = len(train) // 2

    def embed(self, x):
        out = np.zeros((len(x), self.n + 1))
        for i, r in enumerate(x):
            key = tuple(np.round(r, 9))
            hit = self.seen.index(key) % self.n if key in self.seen else self.n
            out[i, hit] = 1.0 if hit < self.n else 0.0
            # Unseen rows get an arbitrary value from their own content, so a held-out player's two
            # halves are unrelated, as they would be for any method that learned nothing about him.
            out[i, -1] += np.random.default_rng(abs(hash(key)) % 2**32).random()
        return out


def test_leakage_rule_held_out_players_are_never_trained_on():
    a, b = halves(noise=2.0, n=40, positions=("DEF",))
    s = run(Memoriser(), a, b)["DEF"]
    assert s.recall[1] < 0.2  # memorising cannot help held-out players


def test_the_memoriser_would_be_perfect_if_it_saw_the_players():
    """Control for the test above: fitted on everyone, it finds everyone, so the low score there is the
    harness's doing."""
    a, b = halves(noise=2.0, n=40, positions=("DEF",))
    m = Memoriser()
    x_a, x_b = a[FEATURES].to_numpy(), b[FEATURES].to_numpy()
    m.fit(np.vstack([x_a, x_b]))
    d = harness._cross(m.embed(x_a), m.embed(x_b), "euclidean")
    assert (harness.ranks_of_self(d) == 1).all()


def test_pca_is_fitted_only_on_training_players():
    a, b = halves(noise=0.2, n=30, positions=("DEF",))
    seen = []

    class Spy(PCAMethod):
        def fit(self, train):
            seen.append(len(train))
            super().fit(train)

    run(Spy("pca", ""), a, b)
    assert seen[:5] == [48] * 5  # 5 folds: 24 training players × 2 halves; then one fit for the overlap


def test_cosine_and_league_scaling_run():
    a, b = halves(noise=0.2)
    for m in baselines():
        s = run(m, a, b)
        assert 0 <= s["ALL"].recall[1] <= 1


def test_report_has_a_table_per_split_and_threshold():
    a, b = halves(noise=0.3)
    scores = [{**s.as_dict(), "min_minutes": 270} for s in harness.evaluate(Method("e", ""), a, b, FEATURES,
                                                                             "odd_even", 270, 7)]
    payload = {"run_id": "x", "dataset": {"version": 1, "latest_final_season_id": "s",
                                          "latest_final_gameweek_number": 2},
               "seed": 7, "folds": 5, "overlap_k": 10, "git_commit": "", "splits": {"odd_even": {"half_a": [1],
                                                                                              "half_b": [2]}},
               "scores": scores}
    text = report.markdown(payload)
    assert "## odd_even, 270+ minutes per half" in text and "| *random* | DEF |" in text


def test_paired_difference_is_zero_against_itself_and_positive_for_a_better_method():
    same = harness.paired_difference([1, 2, 3, 1, 2, 3], [1, 2, 3, 1, 2, 3], seed=1)
    assert same["mrr_difference"] == 0 and same["ci"] == (0.0, 0.0)
    better = harness.paired_difference([1] * 20, [3] * 20, seed=1)
    assert better["mrr_difference"] == pytest.approx(2 / 3) and better["ci"][0] > 0
