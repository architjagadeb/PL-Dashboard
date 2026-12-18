"""Position percentiles on synthetic per-90 data."""

from __future__ import annotations

import inspect

import numpy as np
import pandas as pd
import pytest

from ml.profiles import percentiles as pc


def rates(seed=0, per_position=30):
    rng = np.random.default_rng(seed)
    rows = []
    for pos in pc.POSITIONS:
        for i in range(per_position):
            rows.append({"player_id": f"{pos}{i}", "position": pos, "minutes": 450 + 50 * i,
                         **{s: rng.gamma(2, 1) for s in pc.CANDIDATES}})
    df = pd.DataFrame(rows).set_index("player_id")
    df["red_cards"] = 0.0
    df.loc[df.index[::10], "red_cards"] = 0.1          # only 10% have any: withheld
    return df


def test_mid_rank_percentiles_with_ties():
    assert list(pc.percentile_ranks([1, 2, 3, 4])) == [12.5, 37.5, 62.5, 87.5]
    assert list(pc.percentile_ranks([0, 0, 0, 5])) == [37.5, 37.5, 37.5, 87.5]


def test_pool_is_one_position_at_the_threshold():
    r = rates()
    t = pc.percentiles(r, 900)
    eligible = r[r.minutes >= 900]
    assert set(t.player_id) == set(eligible.index)
    for pos, g in t.groupby("position"):
        assert (g.pool_size == (eligible.position == pos).sum()).all()
    other = r.copy()
    other.loc[other.position == "MID", list(pc.CANDIDATES)] *= 100     # midfielders change
    t2 = pc.percentiles(other, 900)
    keep = lambda x: x[x.position == "DEF"].reset_index(drop=True)    # noqa: E731
    pd.testing.assert_frame_equal(keep(t), keep(t2))                  # defenders unaffected


def test_statistics_are_never_combined():
    r = rates()
    t = pc.percentiles(r, 900)
    changed = r.copy()
    changed["tackles"] = changed["tackles"][::-1].to_numpy()          # reshuffle one statistic
    t2 = pc.percentiles(changed, 900)
    rest = lambda x: x[x.statistic != "tackles"].reset_index(drop=True)  # noqa: E731
    pd.testing.assert_frame_equal(rest(t), rest(t2))
    assert set(t.columns) == {"player_id", "position", "statistic", "per90", "percentile", "pool_size", "lower", "equal"}
    assert t.groupby(["player_id", "statistic"]).size().max() == 1
    names = [n for n, _ in inspect.getmembers(pc, inspect.isfunction)]
    assert not [n for n in names if any(w in n for w in ("mean", "average", "overall", "score", "combine", "rating"))]


def test_rare_and_excluded_statistics_are_withheld():
    r = rates()
    p = pc.pools(r, 900)
    assert "red_cards" not in p["DEF"].stats and "fewer than" in p["DEF"].withheld["red_cards"]
    for s in pc.STAT_EXCLUSIONS:
        assert s not in pc.CANDIDATES
    assert {"bps", "ict_index", "clean_sheets", "defensive_contribution"} <= set(pc.STAT_EXCLUSIONS)


def test_labels_say_where_he_sits_not_how_good():
    row = {"statistic": "tackles", "position": "MID", "per90": 2.5, "pool_size": 55, "lower": 40, "equal": 1,
           "percentile": 73.64}
    text = pc.label(row, 900)
    assert text == ("2.50 tackles per 90: more than 40 of the 54 other midfielders with 900+ minutes "
                    "(percentile 74 in this group).")   # "other" = pool size minus the player
    zero = pc.label({**row, "per90": 0.0, "lower": 0, "equal": 20, "percentile": 16.4}, 900)
    assert zero.startswith("No tackles so far; 19 of the 54 other midfielders")
    small = pc.label({**row, "position": "FWD", "pool_size": 13, "lower": 5, "equal": 1}, 900)
    assert "Small group (13 players)" in small
    for t in (text, zero, small):
        assert not any(w in t.lower() for w in ("best", "top", "elite", "good", "poor", "worst", "rank", "better"))


@pytest.mark.parametrize("threshold", [450, 900, 1300])
def test_threshold_moves_the_pool(threshold):
    r = rates()
    t = pc.percentiles(r, threshold)
    assert (r.loc[t.player_id.unique(), "minutes"] >= threshold).all()
