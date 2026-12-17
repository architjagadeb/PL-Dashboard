"""Eligible pool sizes and the expected review workload, as AGGREGATE counts only.

Reads the current dataset in memory (nothing with names or keys is written), builds every candidate
list, checks that lists built from the frozen inputs equal the Phase 5.3 code path, and counts unique
candidates per query player. The pre-screening draw assumes every drawn player is assessable; real
screening replaces some, so the draw total is an estimate within the reported min–max range.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.eda.source import read_snapshot
from analysis.evaluation import frozen as F
from analysis.evaluation import lists as L
from analysis.evaluation import queries as Q
from analysis.similarity.pools import Data


def run(database: Path, config) -> tuple[dict[str, pd.DataFrame], dict]:
    fz = F.freeze_from_db(database, config)
    data = Data(read_snapshot(Path(database), config.primary), config.primary)
    if data.snapshot.dataset["version"] != fz.dataset["version"]:
        raise RuntimeError("the dataset changed during the workload run")
    all_lists = L.build_all(fz, config)
    check, pools = [], []
    for position in POSITIONS:
        ref = L.via_phase53(data, config, position)
        same = all(all_lists[position][q][fs] == ref[q][fs] for q in ref for fs in config.sets)
        check.append({"position": position, "queries": len(ref), "identical_to_phase53_path": same})
        if not same:
            raise RuntimeError(f"lists from the frozen inputs differ from the Phase 5.3 path ({position})")
        n = len(all_lists[position])
        k = L.k_for(config, position, n)
        u = np.array([len(L.union(v)) for v in all_lists[position].values()])
        pools.append({"position": position, "pool": n, "candidates_per_query": n - 1, "k": k,
                      "k_share_of_candidates": k / (n - 1), "random_expected_recall": L.random_expected_recall(k, n),
                      "unique_candidates_min": int(u.min()), "unique_candidates_median": float(np.median(u)),
                      "unique_candidates_max": int(u.max()), "upper_bound_6k": min(6 * k, n - 1)})
    queue_map = Q.queues(fz, config)
    everyone = {q: True for v in queue_map.values() for q in v}
    selected, needed, _ = Q.resolve(queue_map, everyone, config)
    repeat_ids = Q.repeats(selected, config)
    position_of = fz.people.set_index("player_id")["position"]
    draw = []
    for q, rep in [(q, False) for q in selected["player_id"]] + [(q, True) for q in repeat_ids]:
        draw.append({"position": position_of[q], "repeat": rep, "items": len(L.union(all_lists[position_of[q]][q]))})
    d = pd.DataFrame(draw)
    per_pos = d.groupby(["position", "repeat"])["items"].agg(["count", "sum"]).reset_index()
    p = pd.DataFrame(pools).set_index("position")
    totals = pd.DataFrame([{
        "query_players": int((~d["repeat"]).sum()), "repeat_queries": int(d["repeat"].sum()),
        "draw_items_main": int(d.loc[~d["repeat"], "items"].sum()), "draw_items_repeats": int(d.loc[d["repeat"], "items"].sum()),
        "draw_items_total": int(d["items"].sum()),
        "range_items_main_min": int(sum(4 * p.loc[x, "unique_candidates_min"] for x in POSITIONS)),
        "range_items_main_max": int(sum(4 * p.loc[x, "unique_candidates_max"] for x in POSITIONS)),
        "nomination_roster_sizes": " ".join(f"{x}:{p.loc[x, 'pool']}" for x in POSITIONS),
        "screening_needed_after_draw": len(needed)}])
    return ({"pools": pd.DataFrame(pools), "draw_by_position": per_pos, "workload_totals": totals,
             "list_equivalence": pd.DataFrame(check), "missing_log": fz.missing_log}, fz.dataset)
