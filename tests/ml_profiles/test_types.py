"""Player types on made-up players: found when they are there, refused when they are not."""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.similarity.settings import B0
from ml.profiles import types as ty

STATS = list(B0["MID"])


def frame(kinds, seed, noise=0.15, minutes=900):
    rng = np.random.default_rng(seed)
    level = np.where(np.asarray(kinds)[:, None] == 1, [2, 2, .5, .5, .5, 2, 2], [.5, .5, 2, 2, 2, .5, .5])
    f = pd.DataFrame(np.abs(level + rng.normal(0, noise, level.shape)), columns=STATS)
    return f.assign(position="MID", minutes=minutes)


def test_finds_two_clear_types_and_describes_them():
    kinds = [1] * 25 + [0] * 35
    out = ty.position_types(frame(kinds, 0), frame(kinds, 1), frame(kinds, 2), "MID", 450)
    assert out["status"] == "ok" and [t["players"] for t in out["types"]] == [35, 25]      # largest first
    assert out["types"][0]["difference"]["tackles"] > 0 > out["types"][0]["difference"]["goals_scored"]
    assert out["members"]["0"][1] > 0.9 and all(abs(sum(m) - 1) < 0.01 for m in out["members"].values())
    assert not any(k in t for t in out["types"] for k in ("name", "role", "score", "rank"))


def test_one_cloud_gives_no_types():
    rng = np.random.default_rng(3)
    f = pd.DataFrame(rng.normal(5, 1, (80, 7)), columns=STATS).assign(position="MID", minutes=900)
    out = ty.position_types(f, f, f, "MID", 450)
    assert out["status"] == "not_offered" and out["reason"] and out["members"] == {}


def test_types_that_do_not_last_are_refused():
    kinds = np.array([1] * 25 + [0] * 35)
    other = np.random.default_rng(5).permutation(kinds)
    out = ty.position_types(frame(kinds, 0), frame(kinds, 1), frame(other, 2), "MID", 450)
    assert out["status"] == "not_offered" and "half of the gameweeks" in out["reason"]
    assert out["checks"]["refit"] >= ty.MIN_REFIT > ty.MIN_HALVES > out["checks"]["halves"]


def test_small_pool_and_missing_values():
    kinds = [1] * 25 + [0] * 35
    f = frame(kinds, 0)
    assert "at least 40" in ty.position_types(f.head(30), f, f, "MID", 450)["reason"]
    f.loc[0, "tackles"] = np.nan                                  # left out, never read as zero
    out = ty.position_types(f, frame(kinds, 1), frame(kinds, 2), "MID", 450)
    assert out["pool_size"] == 59 and "0" not in out["members"]
