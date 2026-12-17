"""F8 (post-hoc): robust scaling.

1. Disclosure: every feature dropped under each normalisation (undefined: IQR, SD or range of 0, or a
   constant), by pool. Under robust scaling, DEF `goals_scored` is dropped in every odd/even split.
2. Small non-zero IQRs: for robust scaling, each feature's IQR, SD, IQR/SD and share of the set's variance
   after scaling; flagged when that share exceeds `dominance_factor` × the equal share (a descriptive flag).
3. Common feature set: every normalisation re-run at the primary half threshold on the features defined
   under ALL normalisations in both halves, so normalisations are compared on identical features; the
   pre-registered rule is re-applied, unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.features.normalisation import transform
from analysis.similarity import engine
from analysis.similarity.sensitivity.common import apply_rule, boot_weights, half_arrays, ict_jaccard


def _robust_rows(rates: pd.DataFrame, feats: list[str], sc, base: dict) -> list[dict]:
    scaled = {f: transform(rates[f], "robust") for f in feats}
    defined = [f for f in feats if scaled[f] is not None]
    var = pd.Series({f: scaled[f].var(ddof=0) for f in defined})
    share = var / var.sum() if len(var) and var.sum() > 0 else var
    rows = []
    for f in feats:
        x = rates[f]
        iqr, sd = x.quantile(0.75) - x.quantile(0.25), x.std(ddof=0)
        row = {**base, "statistic": f, "n_features": len(feats), "iqr": iqr, "sd": sd,
               "iqr_to_sd": iqr / sd if sd > 0 else np.nan, "defined": f in defined}
        if f in defined:
            row.update({"robust_variance_share": share[f], "equal_share": 1 / len(defined),
                        "dominates": bool(share[f] > sc.dominance_factor / len(defined)),
                        "robust_max_abs": float(scaled[f].abs().max())})
        rows.append(row)
    return rows


def run(data, sc) -> dict[str, pd.DataFrame]:
    pc = sc.primary
    configs = engine.configurations(pc)
    labels = [engine.label(c) for c in configs]
    dropped, small, common_cfg, common_rule = [], [], [], []
    for pos in POSITIONS:
        for h in pc.half_minutes:
            for fs in pc.feature_sets:
                for norm in pc.normalisations:
                    *_, used, d = half_arrays(data, pos, h, (fs, norm, "euclidean", "equal"))
                    dropped.append({"pool": "halves", "position": pos, "minutes": h, "set": fs, "normalisation": norm,
                                    "n_features": len(used) + len(d), "dropped": " ".join(d)})
                odd, even = data.halves(pos, h)
                for half, rates in (("odd", odd), ("even", even)):
                    small += _robust_rows(rates, data.features(fs, pos), sc,
                                          {"pool": f"halves:{half}", "position": pos, "minutes": h, "set": fs})
        for level in pc.levels:
            rates = data.season(pos, level)
            for fs in pc.feature_sets:
                for norm in pc.normalisations:
                    _, _, used, d = data.prepared(rates, (fs, norm, "euclidean", "equal"), pos, level)
                    dropped.append({"pool": "season", "position": pos, "minutes": level, "set": fs,
                                    "normalisation": norm, "n_features": len(used) + len(d), "dropped": " ".join(d)})
                small += _robust_rows(rates, data.features(fs, pos, level), sc,
                                      {"pool": "season", "position": pos, "minutes": level, "set": fs})
    h = pc.primary_half_minutes
    for p_index, pos in enumerate(POSITIONS):
        k = pc.k(pos)
        common_drop = {}
        for fs in pc.feature_sets:
            common_drop[fs] = tuple(sorted({f for norm in pc.normalisations
                                            for f in half_arrays(data, pos, h, (fs, norm, "euclidean", "equal"))[5]}))
        js, primary = [], []
        for c in configs:
            xo, wo, xe, we, used, _ = half_arrays(data, pos, h, c, drop=common_drop[c[0]])
            js.append(engine.jaccard_rows(engine.neighbours(xo, wo, c[2], k), engine.neighbours(xe, we, c[2], k)))
            po, pw, pe, pwe, _, _ = half_arrays(data, pos, h, c)
            primary.append(engine.jaccard_rows(engine.neighbours(po, pw, c[2], k), engine.neighbours(pe, pwe, c[2], k)).mean())
            common_cfg.append({"position": pos, "config": engine.label(c), "set": c[0], "normalisation": c[1],
                               "metric": c[2], "weighting": c[3], "common_features_removed": " ".join(common_drop[c[0]]),
                               "n_features": len(used), "mean_jaccard_common": js[-1].mean(),
                               "mean_jaccard_primary": primary[-1]})
        j = np.array(js)
        n = j.shape[1]
        r = apply_rule(j, ict_jaccard(data, pos, h, k), engine.random_jaccard(n, k), boot_weights(pc, p_index, h, n),
                       pc, labels)
        common_rule.append({"position": pos, "removed_by_set": "; ".join(f"{s}: {' '.join(v) or '-'}" for s, v in common_drop.items()),
                            **{k_: v for k_, v in r.items() if k_ != "group"}})
    cc = pd.DataFrame(common_cfg)
    by_norm = (cc.groupby(["position", "normalisation"])[["mean_jaccard_common", "mean_jaccard_primary"]].mean()
               .reset_index())
    return {"robust_dropped_features": pd.DataFrame(dropped), "robust_small_iqr": pd.DataFrame(small),
            "common_features_by_config": cc, "common_features_by_normalisation": by_norm,
            "common_features_rule": pd.DataFrame(common_rule)}
