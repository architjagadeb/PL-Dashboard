"""Reliability of every candidate feature at each level, and redundancy between candidates.

For each strongly correlated pair (|r| > threshold, per-90, by position and level) the reliability of
both members is reported, so Phase 5.3 can see which carries the more consistent signal. Nothing is dropped.
"""

from __future__ import annotations

from itertools import combinations

import pandas as pd

from analysis.eda.frames import POSITIONS, pearson
from analysis.eda.source import Snapshot
from analysis.features.common import level_rates, rng_for, rho_with_interval, split_half
from analysis.features.config import FeatureConfig


def run(snapshot: Snapshot, config: FeatureConfig, sets: dict) -> dict[str, pd.DataFrame]:
    rel_rows, pair_rows, set_rows = [], [], []
    for p_index, pos in enumerate(POSITIONS):
        for level in config.levels:
            union = list(dict.fromkeys(s for k, v in sets.items() if k[1] == pos and k[2] == level for s in v))
            _, _, odd, even = split_half(snapshot, union, pos, config.half_minutes, level)
            rel = {}
            for s_index, code in enumerate(union):
                r, lo, hi = rho_with_interval(odd[code], even[code], rng_for(config, 53, p_index, level, s_index), config)
                rel[code] = (r, lo, hi)
                rel_rows.append({"position": pos, "level": level, "statistic": code, "n_players": len(odd),
                                 "rho": r, "ci_low": lo, "ci_high": hi})
            _, rates = level_rates(snapshot, union, pos, level)
            strong = set()
            for a, b in combinations(union, 2):
                r = pearson(rates[a], rates[b])
                if abs(r) > config.correlation_threshold:
                    strong.add((a, b))
                    pair_rows.append({"position": pos, "level": level, "a": a, "b": b, "pearson": r,
                                      "rho_a": rel[a][0], "ci_low_a": rel[a][1], "rho_b": rel[b][0], "ci_low_b": rel[b][1],
                                      "more_reliable": a if rel[a][0] > rel[b][0] else b if rel[b][0] > rel[a][0] else "tie"})
            for name in ("B0", "B1", "B2", "B3"):
                members = set(sets[(name, pos, level)])
                inside = [f"{a}~{b}" for a, b in sorted(strong) if a in members and b in members]
                set_rows.append({"set": name, "position": pos, "level": level, "n_features": len(members),
                                 "strong_pairs": len(inside), "pairs": " ".join(inside)})
    return {"reliability_candidates": pd.DataFrame(rel_rows), "redundancy_pairs": pd.DataFrame(pair_rows),
            "redundancy_by_set": pd.DataFrame(set_rows)}
