"""Feature relevance (leave one feature out) and positional compatibility.

Relevance: for B0 and B1 with equal weights, every normalisation × metric, the overlap between the
full feature list's matches and the matches without one feature (full season, each level), and the
change in odd/even stability at the primary half threshold (B0 only).

Compatibility (FR-22): outfield players pooled across DEF, MID and FWD at the set level (450+) on B0 (the same seven
features for all three); share of each query's top 10 that has the query's FPL position, against the
share expected from random selection. Context for FR-22, which already fixes within-position pools.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine


def run(data, config) -> dict[str, pd.DataFrame]:
    rel, stab, compat = [], [], []
    h = config.primary_half_minutes
    for pos in POSITIONS:
        k = config.k(pos)
        odd, even = data.halves(pos, h)
        for fs in ("B0", "B1"):
            for norm in config.normalisations:
                for metric in config.metrics:
                    cfg = (fs, norm, metric, "equal")
                    for level in config.levels:
                        rates = data.season(pos, level)
                        x, w, used, _ = data.prepared(rates, cfg, pos, level)
                        full = engine.neighbours(x, w, metric, k)
                        for f in used:
                            xd, wd, _, _ = data.prepared(rates, cfg, pos, level, drop=(f,))
                            if xd.shape[1] == 0:
                                continue
                            rel.append({"position": pos, "level": level, "set": fs, "normalisation": norm, "metric": metric,
                                        "statistic": f, "overlap_without": float(np.mean(engine.jaccard_rows(
                                            full, engine.neighbours(xd, wd, metric, k))))})
                    if fs != "B0":
                        continue
                    def stab_of(drop=()):
                        xo, wo, _, d1 = data.prepared(odd, cfg, pos, drop=drop)
                        xe, we, _, d2 = data.prepared(even, cfg, pos, drop=drop)
                        dd = tuple(sorted(set(d1) | set(d2) | set(drop)))
                        xo, wo, used_o, _ = data.prepared(odd, cfg, pos, drop=dd)
                        xe, we, _, _ = data.prepared(even, cfg, pos, drop=dd)
                        if xo.shape[1] == 0:
                            return np.nan, used_o
                        return float(np.mean(engine.jaccard_rows(engine.neighbours(xo, wo, metric, k),
                                                                 engine.neighbours(xe, we, metric, k)))), used_o
                    base, used_h = stab_of()
                    for f in used_h:
                        s, _ = stab_of((f,))
                        stab.append({"position": pos, "normalisation": norm, "metric": metric, "statistic": f,
                                     "stability_full": base, "stability_without": s, "change": s - base})
    level = config.set_level
    pooled = pd.concat([data.season(p, level).assign(position=p) for p in ("DEF", "MID", "FWD")])
    # a feature missing for a whole position pool (missing-feature policy) cannot be used when pooling
    feats = [f for f in data.features("B0", "DEF") if pooled[f].notna().all()]
    if not data.features("B0", "DEF") == data.features("B0", "MID") == data.features("B0", "FWD"):
        return {"feature_relevance": pd.DataFrame(rel), "feature_relevance_stability": pd.DataFrame(stab),
                "positional_compatibility": pd.DataFrame()}  # B0 differs across outfield: no common space
    positions = pooled["position"].to_numpy()
    n = len(pooled)
    for norm in config.normalisations:
        frame, _ = engine.normalise(pooled, feats, norm)
        x = frame.to_numpy(float)
        for metric in config.metrics:
            nb = engine.neighbours(x, np.ones(x.shape[1]), metric, 10)
            same = (positions[nb] == positions[:, None]).mean(axis=1)
            for p in ("DEF", "MID", "FWD"):
                mask = positions == p
                compat.append({"level": level, "normalisation": norm, "metric": metric, "query_position": p, "pool": n,
                               "share_same_position": float(same[mask].mean()),
                               "random_expected": (mask.sum() - 1) / (n - 1)})
    return {"feature_relevance": pd.DataFrame(rel), "feature_relevance_stability": pd.DataFrame(stab),
            "positional_compatibility": pd.DataFrame(compat)}
