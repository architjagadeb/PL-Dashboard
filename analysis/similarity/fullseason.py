"""Full-season experiments at the descriptive levels (450+, 900+), per position:

- sensitivity: overlap of match lists between configurations that differ in exactly one factor;
- separation: median (distance to K-th) ÷ (distance to 1st) − 1 (ANALYTICAL_FEASIBILITY E10);
- explainability: how concentrated each query–match contribution is in a few features (FR-26, NFR-28),
  from exact per-metric decompositions checked against the distance (`engine.contribution_terms`). Each row
  states what its shares are shares of (`contribution_basis`); shares are comparable only within one metric;
- minutes level: the same 900+ query players matched from the 450+ and the 900+ pool (E8);
- missing values: eligible players with any undefined feature (expected 0).
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine

FACTORS = ("set", "normalisation", "metric", "weighting")


def _contributions(x: np.ndarray, w: np.ndarray, metric: str, nb: np.ndarray) -> dict:
    """Median top-1 share, top-3 share and effective number of features over query–match pairs.

    Terms come from `engine.contribution_terms`. Every pair's terms are checked against the metric's own
    distance (squared for Euclidean); a mismatch above 1e-9 is an error. Pairs at zero distance, or with a
    zero-norm profile under cosine, have no shares and are counted as skipped.
    """
    out = {"contribution_basis": engine.CONTRIBUTION_BASIS[metric], "contribution_pairs": 0,
           "contribution_pairs_skipped": 0, "decomposition_max_abs_error": np.nan,
           "median_top1_share": np.nan, "median_top3_share": np.nan, "median_effective_features": np.nan}
    if metric == "hybrid":
        return out
    d = engine.distances(x, w, metric)
    target = d ** 2 if metric == "euclidean" else d
    top1, top3, eff, err = [], [], [], 0.0
    for i, row in enumerate(nb):
        for jj in row:
            c = engine.contribution_terms(x[i], x[jj], w, metric)
            if c is None:
                out["contribution_pairs_skipped"] += 1
                continue
            total = c.sum()
            err = max(err, abs(total - target[i, jj]))
            if total <= 0:
                out["contribution_pairs_skipped"] += 1
                continue
            s = np.sort(c / total)[::-1]
            top1.append(s[0])
            top3.append(s[:3].sum())
            eff.append(1 / (s ** 2).sum())
    if err > 1e-9:
        raise ArithmeticError(f"{metric} contribution terms do not sum to the distance (error {err})")
    out["contribution_pairs"] = len(top1)
    out["decomposition_max_abs_error"] = err
    if top1:
        out.update({"median_top1_share": float(np.median(top1)), "median_top3_share": float(np.median(top3)),
                    "median_effective_features": float(np.median(eff))})
    return out


def run(data, config) -> dict[str, pd.DataFrame]:
    configs = engine.configurations(config)
    sens, sep, e8, missing = [], [], [], []
    for pos in POSITIONS:
        k = config.k(pos)
        for level in config.levels:
            rates = data.season(pos, level)
            missing.append({"position": pos, "level": level, "players": len(rates),
                            "with_undefined_feature": int(rates[sorted({f for s in config.feature_sets
                                                                        for f in data.features(s, pos, level)})]
                                                          .isna().any(axis=1).sum())})
            nbs = {}
            for cfg in configs:
                x, w, used, dropped = data.prepared(rates, cfg, pos, level)
                nb = engine.neighbours(x, w, cfg[2], k)
                nbs[cfg] = nb
                row = {"position": pos, "level": level, "set": cfg[0], "normalisation": cfg[1], "metric": cfg[2],
                       "weighting": cfg[3], "players": len(rates), "dropped": " ".join(dropped)}
                if cfg[2] != "hybrid":
                    d = engine.distances(x, w, cfg[2])
                    np.fill_diagonal(d, np.inf)
                    s = np.sort(d, axis=1)
                    kk = min(k, len(x) - 1)
                    ok = s[:, 0] > 0
                    row.update({"median_ratio_kth_to_1st": float(np.median(s[ok, kk - 1] / s[ok, 0] - 1)) if ok.any() else np.nan,
                                "share_zero_nearest": float((~ok).mean())})
                contrib = _contributions(x, w, cfg[2], nb)
                row.update({k_: contrib[k_] for k_ in ("median_top1_share", "median_top3_share",
                                                       "median_effective_features")})
                row["n_features"] = len(used)
                row.update({k_: contrib[k_] for k_ in ("contribution_basis", "contribution_pairs",
                                                       "contribution_pairs_skipped", "decomposition_max_abs_error")})
                sep.append(row)
            for f_index, factor in enumerate(FACTORS):
                groups = defaultdict(dict)
                for cfg, nb in nbs.items():
                    groups[cfg[:f_index] + cfg[f_index + 1:]][cfg[f_index]] = nb
                pairs = defaultdict(list)
                for members in groups.values():
                    for a, b in combinations(sorted(members), 2):
                        pairs[(a, b)].append(float(np.mean(engine.jaccard_rows(members[a], members[b]))))
                for (a, b), vals in pairs.items():
                    sens.append({"position": pos, "level": level, "factor": factor, "value_a": a, "value_b": b,
                                 "combinations": len(vals), "mean_overlap": np.mean(vals),
                                 "min_overlap": np.min(vals), "max_overlap": np.max(vals)})
        # E8: same 900+ queries, 450+ pool vs 900+ pool, features from the set level for both.
        low, high = data.season(pos, min(config.levels)), data.season(pos, max(config.levels))
        minutes = data.totals["minutes"]
        for cfg in configs:
            xl, wl, _, _ = data.prepared(low, cfg, pos)
            xh, wh, _, _ = data.prepared(high, cfg, pos)
            nl, nh = engine.neighbours(xl, wl, cfg[2], k), engine.neighbours(xh, wh, cfg[2], k)
            ids_l, ids_h = low.index.to_numpy(), high.index.to_numpy()
            pos_l = {pid: i for i, pid in enumerate(ids_l)}
            a = np.array([ids_l[nl[pos_l[pid]]] for pid in ids_h])
            b = ids_h[nh]
            under = np.mean([minutes.loc[m] < max(config.levels) for m in a.ravel()])
            e8.append({"position": pos, "set": cfg[0], "normalisation": cfg[1], "metric": cfg[2], "weighting": cfg[3],
                       "pool_low": len(low), "pool_high": len(high), "queries": len(high),
                       "mean_overlap": float(np.mean(engine.jaccard_rows(a, b))), "share_low_matches_under_high": under})
    return {"sensitivity": pd.DataFrame(sens), "separation_explainability": pd.DataFrame(sep),
            "minutes_level": pd.DataFrame(e8), "missing_check": pd.DataFrame(missing)}
