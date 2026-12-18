"""Stage 3, step 1: shrinkage, on synthetic data only."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.eval import crossseason, harness
from ml.experiments import shrinkage
from ml.experiments.explain_shrunk import explain_pair
from ml.experiments.shrinkage import ShrinkMethod, stage3_methods
from ml.eval.methods import Method

B0 = ["goals_scored", "assists", "clearances_blocks_interceptions", "recoveries", "tackles", "expected_goals",
      "expected_assists"]


def simulate(n=60, low=(90, 240), high=(700, 900), tau=(1, 1, 1, .05, .05, .05, .05), s2=(.2, .2, .2, 1, 1, 1, 1),
             share_low=.5, seed=0):
    """Two halves of the same players. True rates θ spread by ``tau`` per statistic; each half's observed
    rate adds noise of variance s² · 90 / minutes. The default: three informative statistics, four that
    are mostly noise, and half the players with few minutes."""
    rng = np.random.default_rng(seed)
    theta = 2 + rng.normal(0, 1, (n, 7)) * np.array(tau)

    def half():
        k = int(n * share_low)
        m = np.concatenate([rng.uniform(*low, k), rng.uniform(*high, n - k)])
        x = theta + rng.normal(0, 1, (n, 7)) * np.sqrt(np.array(s2)[None, :] * 90 / m[:, None])
        return pd.DataFrame(x, columns=B0, index=range(1, n + 1)).assign(minutes=m, position="DEF")
    return half(), half()


def method(name):
    return next(m for m in stage3_methods() if m.name == name)


def mrr(m, a, b):
    return {s.position: s for s in harness.evaluate(m, a, b, B0, "t", 80, 1)}["ALL"].mrr


# --- the formula ----------------------------------------------------------------------------------

def test_shrink_formula_pulls_by_minutes():
    frame = pd.DataFrame({"goals_scored": [1.0, 1.0], "minutes": [90.0, 900.0]}, index=[1, 2])
    out = shrinkage.shrink(frame, ["goals_scored"], pd.Series({"goals_scored": 0.0}), pd.Series({"goals_scored": 90.0}))
    assert out["goals_scored"].tolist() == pytest.approx([0.5, 900 / 990])  # halfway at k minutes; ~9% at 10k


def test_noise_and_spread_are_recovered():
    a, b = simulate(n=4000, low=(300, 300), high=(300, 300), tau=(1,) * 7, s2=(.5,) * 7, seed=3)
    s2 = shrinkage.noise_variance(a, b, B0)
    _, tau2 = shrinkage.prior(a, B0, s2)
    assert s2.to_numpy() == pytest.approx(0.5, rel=0.1) and tau2.to_numpy() == pytest.approx(1.0, rel=0.1)


def test_scaling_keeps_the_observed_scale():
    """Standardising with the observed pool's SD keeps the pull: a fully shrunk statistic is all zeros,
    where re-standardising by its own spread would have restored it."""
    obs = pd.DataFrame({"tackles": [1.0, 2.0, 3.0], "minutes": [90.0] * 3})
    flat = shrinkage.shrink(obs, ["tackles"], pd.Series({"tackles": 2.0}), pd.Series({"tackles": 1e9}))
    assert np.abs(shrinkage.standardise(flat, obs, ["tackles"])).max() < 1e-6


# --- known answers ------------------------------------------------------------------------------------

def test_shrinkage_clearly_helps_noisy_low_minute_players():
    a, b = simulate()
    base, shrunk = mrr(method("v1_exact"), a, b), mrr(method("v1_shrunk_per_stat"), a, b)
    assert shrunk > base + 0.15


def test_shrinkage_changes_almost_nothing_for_high_minute_players():
    a, b = simulate(low=(1500, 1700), high=(1500, 1700), tau=(1,) * 7, s2=(1.0,) * 7)
    # Pure empirical Bayes (multiplier 1): every weight m / (m + k) stays above 0.9 ...
    s2 = shrinkage.noise_variance(a, b, B0)
    _, tau2 = shrinkage.prior(a, B0, s2)
    k = shrinkage.eb_strength(s2, tau2)
    assert (a["minutes"].min() / (a["minutes"].min() + k)).min() > 0.9
    # ... and retrieval is the same within 0.03.
    assert abs(mrr(method("v1_shrunk_per_stat"), a, b) - mrr(method("v1_exact"), a, b)) < 0.03


def test_tuning_can_switch_shrinkage_off():
    a, b = simulate(low=(1500, 1700), high=(1500, 1700), tau=(1,) * 7, s2=(.05,) * 7)
    m = method("v1_shrunk_shared")
    mrr(m, a, b)
    assert {c["setting"] for c in m.chosen} == {0.0}


# --- leakage rule -------------------------------------------------------------------------------------

def test_halves_fits_never_see_scored_players():
    a, b = simulate(n=50)
    m = method("v1_shrunk_per_stat")
    harness.evaluate(m, a, b, B0, "t", 80, 1)
    seen = [set(c) for c in m.fit_calls]
    left_out = [set(range(1, 51)) - s for s in seen]
    assert len(seen) == harness.FOLDS
    assert all(9 <= len(x) <= 11 for x in left_out)                     # one fold each
    assert set().union(*left_out) == set(range(1, 51))                   # every player is scored once
    assert all(not (x & y) for i, x in enumerate(left_out) for y in left_out[i + 1:])  # never twice


def test_prior_ignores_held_out_rows():
    """Changing a held-out player's numbers must not change what the fold learned."""
    a, b = simulate(n=40)
    train = a.index[:30]
    m = method("v1_shrunk_per_stat")
    before = m.fit_halves(a, b, B0, train)
    a2 = a.copy()
    a2.loc[a.index[30:], B0] = 1e6
    after = m.fit_halves(a2, b, B0, train)
    assert before.setting == after.setting and before.s2.equals(after.s2)


def test_cross_season_fits_never_see_held_out_queries():
    a, b = simulate(n=40)
    this = (a[B0] + b[B0]) / 2
    this = this.assign(minutes=a["minutes"] + b["minutes"], position="DEF")
    past = this[B0].iloc[:30].copy().assign(minutes=2500.0)
    queries, candidates = past.index, this.index
    m = method("v1_shrunk_per_stat")
    r = crossseason.score(m, past, this, queries, candidates, B0, "DEF", np.random.default_rng(1), (a, b))
    assert len(m.fit_calls) == harness.FOLDS and r["ranks"].min() >= 1
    for seen in m.fit_calls:
        held = set(queries) - set(seen)
        assert 5 <= len(held) <= 7                                       # one fold of 30 queries
        assert not held & set(seen)


def test_cross_season_shrinkage_needs_this_seasons_halves():
    a, b = simulate(n=20)
    with pytest.raises(ValueError):
        crossseason.score(method("v1_shrunk_shared"), a, b, a.index, b.index, B0, "DEF", np.random.default_rng(1))


# --- the fair re-test and explanations -----------------------------------------------------------------

def test_stage3_methods_use_only_v1s_statistics():
    usable = B0 + ["bps", "ict_index", "clean_sheets", "saves"]
    for m in stage3_methods():
        assert m.feature_list("DEF", usable) == B0, m.name
    assert {m.name for m in stage3_methods() if isinstance(m, ShrinkMethod)} == {
        "v1_shrunk_shared", "v1_shrunk_per_stat", "cosine_b0_shrunk", "pca_b0_shrunk"}


@pytest.mark.parametrize("name", ["cosine_b0_shrunk", "pca_b0_shrunk"])
def test_shrunk_cosine_and_pca_run_and_help_in_the_noisy_case(name):
    a, b = simulate()
    plain = {"cosine_b0_shrunk": "cosine_b0", "pca_b0_shrunk": "pca_b0"}[name]
    assert mrr(method(name), a, b) > mrr(method(plain), a, b)


def test_explanations_work_on_shrunk_values():
    """Worked example (ML_EVAL_BASELINES.md section 13): V1's explanation code, on shrunk values."""
    obs = pd.DataFrame({"tackles": [3.0, 1.0, 2.0, 2.0], "expected_goals": [0.10, 0.50, 0.30, 0.30],
                        "minutes": [180.0, 1800.0, 900.0, 900.0]}, index=[1, 2, 3, 4])
    feats = ["tackles", "expected_goals"]
    mu = pd.Series({"tackles": 2.0, "expected_goals": 0.30})
    k = pd.Series({"tackles": 180.0, "expected_goals": 900.0})
    shrunk = shrinkage.shrink(obs, feats, mu, k)
    assert shrunk.loc[1, "tackles"] == pytest.approx(2.5)               # 180 minutes, k = 180: halfway
    out = explain_pair(1, 2, obs, shrunk, feats, {"tackles": "Tackles", "expected_goals": "xG"})
    z = shrinkage.standardise(shrunk, obs, feats)
    assert out["terms"].sum() == pytest.approx(((z[0] - z[1]) ** 2).sum())  # terms sum to the squared distance
    assert sum(out["shares"].values()) == pytest.approx(1.0)
    assert all("(estimated) per 90" in x and "observed" in x for x in out["matches_on"] + out["differs_on"])
    assert out["differs_on"] == [
        "Tackles (estimated) per 90: 2.50 vs 1.09 (candidate much lower; 74% of the difference); observed 3.00 vs 1.00",
        "xG (estimated) per 90: 0.27 vs 0.43 (candidate higher; 26% of the difference); observed 0.10 vs 0.50"]


def test_plain_method_has_no_shrinkage_path():
    assert not getattr(Method("x", ""), "shrinks", False)
