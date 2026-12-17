"""Seeded, stratified query selection with familiarity screening.

Each position's pool is split at its median minutes: players ordered by (minutes, player key); the
first floor(N/2) form the lower stratum, the rest the upper. Within each stratum the players are put
in a seeded random order (the queue). Selection walks each queue: a player the reviewer can assess is
taken, one who cannot is skipped and logged as replaced, until `queries_per_stratum` are taken. If a
stratum runs out, the walk continues in the other stratum of the same position (logged). A player
without a screening decision stops the walk: they are returned as `needed`, so screening proceeds in
order and the reviewer only sees the names the selection actually reaches.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS

SEED_KEY_QUEUE, SEED_KEY_REPEATS, SEED_KEY_REFS = 55, 56, 57
STRATA = ("lower", "upper")


def queues(frozen, config) -> dict[tuple[str, str], list[int]]:
    out = {}
    for p_index, position in enumerate(POSITIONS):
        pool = frozen.pool(position).reset_index()
        ordered = pool.sort_values(["minutes", "player_id"], kind="stable")["player_id"].to_list()
        half = len(ordered) // 2
        for s_index, (stratum, members) in enumerate(zip(STRATA, (ordered[:half], ordered[half:]))):
            rng = np.random.default_rng(np.random.SeedSequence([config.seed, SEED_KEY_QUEUE, p_index, s_index]))
            out[(position, stratum)] = [int(x) for x in rng.permutation(sorted(members))]
    return out


def resolve(queue_map: dict, decisions: dict[int, bool], config) -> tuple[pd.DataFrame, list[int], pd.DataFrame]:
    """Returns (selected, needed, log). Selection is complete when `needed` is empty."""
    selected, needed, log = [], [], []
    for position in POSITIONS:
        seen: set[int] = set()
        for stratum in STRATA:
            blocked = False
            plan = [(stratum, q) for q in queue_map[(position, stratum)]]
            other = STRATA[1 - STRATA.index(stratum)]
            plan += [(other, q) for q in queue_map[(position, other)]]   # fallback, same position
            count = 0
            for source, q in plan:
                if count == config.queries_per_stratum:
                    break
                if q in seen:
                    continue
                if q not in decisions:
                    if q not in needed:
                        needed.append(q)
                    blocked = True
                    break
                seen.add(q)
                if decisions[q]:
                    count += 1
                    selected.append({"position": position, "stratum": stratum, "player_id": q,
                                     "from_other_stratum": source != stratum})
                    if source != stratum:
                        log.append({"position": position, "stratum": stratum, "event": "filled from other stratum"})
                else:
                    log.append({"position": position, "stratum": source, "event": "not assessable: replaced"})
            if not blocked and count < config.queries_per_stratum:
                raise ValueError(f"not enough assessable {position} players to select {config.queries_per_stratum} "
                                 f"per stratum")
    return (pd.DataFrame(selected, columns=["position", "stratum", "player_id", "from_other_stratum"]),
            needed, pd.DataFrame(log, columns=["position", "stratum", "event"]))


def repeats(selected: pd.DataFrame, config) -> list[int]:
    """Query players repeated at the end of the rating packet: one each from distinct, seeded positions."""
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, SEED_KEY_REPEATS]))
    positions = [p for p in POSITIONS if (selected["position"] == p).any()]
    chosen = rng.choice(positions, config.repeat_queries, replace=False)
    return [int(rng.choice(sorted(selected.loc[selected["position"] == p, "player_id"]))) for p in chosen]


def refs(selected: pd.DataFrame, repeat_ids: list[int], config) -> dict[str, tuple[int, bool]]:
    """Opaque references: Q01… for the selected queries in seeded order, then the repeats."""
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, SEED_KEY_REFS]))
    ids = [int(x) for x in rng.permutation(sorted(selected["player_id"]))]
    out = {f"Q{i + 1:02d}": (q, False) for i, q in enumerate(ids)}
    out.update({f"Q{len(ids) + i + 1:02d}": (q, True) for i, q in enumerate(repeat_ids)})
    return out
