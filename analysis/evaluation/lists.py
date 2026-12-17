"""Candidate lists for every query player: B0–B3 at the reference configuration, plus two controls.

- Configuration lists: K nearest by `config.metric` on `config.normalisation`-scaled features with
  `config.weighting` weights, scaled within the position's frozen pool; ties by row order (player key),
  exactly as Phase 5.3 (engine.neighbours). Features missing for the whole pool are dropped, as in 5.3.
- ICT control: K nearest on ICT index per 90 (the FR-67 baseline).
- Random control: K players drawn uniformly without replacement, seeded per query player.
The query player is never in its own lists (checked); K is capped at N − 1.
"""

from __future__ import annotations

import numpy as np

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine

SEED_KEY_RANDOM = 54


def k_for(config, position: str, n: int) -> int:
    return min(config.k(position), n - 1)


def build(frozen, config, position: str) -> dict[int, dict[str, tuple[int, ...]]]:
    pool = frozen.pool(position)
    ids = pool.index.to_numpy()
    n = len(ids)
    if n < 2:
        raise ValueError(f"the {position} pool has {n} player(s): no candidates")
    k = k_for(config, position, n)
    out = {int(q): {} for q in ids}
    for fs in config.sets:
        feats = frozen.features(fs, position)
        whole = [f for f in feats if pool[f].isna().all()]
        frame, _ = engine.normalise(pool, [f for f in feats if f not in whole], config.normalisation)
        if frame.shape[1] == 0:
            raise ValueError(f"{fs} has no usable feature in the {position} pool")
        nb = engine.neighbours(frame.to_numpy(float), engine.weights(list(frame.columns), config.weighting),
                               config.metric, k)
        for i, q in enumerate(ids):
            out[int(q)][fs] = tuple(int(ids[j]) for j in nb[i])
    ict = engine.ict_neighbours(pool["ict_index"].to_numpy(float), k)
    p_index = POSITIONS.index(position)
    for i, q in enumerate(ids):
        out[int(q)]["ICT"] = tuple(int(ids[j]) for j in ict[i])
        rng = np.random.default_rng(np.random.SeedSequence([config.seed, SEED_KEY_RANDOM, p_index, int(q)]))
        out[int(q)]["RANDOM"] = tuple(int(x) for x in rng.choice(ids[ids != q], k, replace=False))
    for q, lists in out.items():
        for name, members in lists.items():
            if q in members or len(set(members)) != len(members) or len(members) != k:
                raise AssertionError(f"invalid {name} list for a {position} query")
    return out


def build_all(frozen, config) -> dict[str, dict[int, dict[str, tuple[int, ...]]]]:
    return {position: build(frozen, config, position) for position in POSITIONS}


def union(lists: dict[str, tuple[int, ...]]) -> list[int]:
    """Unique candidates across a query's lists, in player-key order (each is rated once)."""
    return sorted({m for members in lists.values() for m in members})


def random_expected_recall(k: int, n: int) -> float:
    """Expected share of a fixed set of in-pool nominees found by K random picks from N − 1 candidates."""
    return k / (n - 1)


def via_phase53(data, config, position: str) -> dict[int, dict[str, tuple[int, ...]]]:
    """The same configuration lists through the Phase 5.3 code path (Data.season + Data.prepared), used
    to check that lists built from the frozen inputs are identical."""
    rates = data.season(position, config.level)
    ids = rates.index.to_numpy()
    k = k_for(config, position, len(ids))
    out = {int(q): {} for q in ids}
    for fs in config.sets:
        x, w, _, _ = data.prepared(rates, (fs, config.normalisation, config.metric, config.weighting), position,
                                   config.level)
        nb = engine.neighbours(x, w, config.metric, k)
        for i, q in enumerate(ids):
            out[int(q)][fs] = tuple(int(ids[j]) for j in nb[i])
    return out
