"""F7 (post-hoc): correlated-feature group ablations.

Each approved group is removed together from sets B0–B2 (equal weights, every normalisation × metric).
Two different effects are reported separately:
- recommendation lists: full-season (each level) overlap of each player's top-K with and without the group;
- stability: change in odd/even mean Jaccard at the primary half threshold, with a paired player-bootstrap
  95% interval (the primary run's resampling scheme; unadjusted for multiplicity).
A group only partly present in a set is ablated as far as it is present and marked `partial`; a group
absent from a set is recorded as such.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine
from analysis.similarity.sensitivity.common import boot_weights, half_arrays


def run(data, sc) -> dict[str, pd.DataFrame]:
    pc = sc.primary
    h = pc.primary_half_minutes
    alpha = (1 - pc.bootstrap_confidence) / 2
    lists, stab, coverage = [], [], []
    for p_index, pos in enumerate(POSITIONS):
        k = pc.k(pos)
        n = len(data.halves(pos, h)[0])
        w = boot_weights(pc, p_index, h, n)
        for fs in sc.ablation_sets:
            for gname, members in sc.groups:
                for scope, level in [("halves", None)] + [("season", lv) for lv in pc.levels]:
                    feats = data.features(fs, pos, level)
                    present = tuple(f for f in members if f in feats)
                    coverage.append({"position": pos, "set": fs, "group": gname, "pool": scope,
                                     "minutes": h if level is None else level,
                                     "present": " ".join(present), "absent": " ".join(f for f in members if f not in feats),
                                     "status": "absent" if not present else "partial" if len(present) < len(members) else "complete",
                                     "remaining_features": len(feats) - len(present)})
                    if not present or len(feats) == len(present):
                        continue
                    for norm in pc.normalisations:
                        for metric in pc.metrics:
                            c = (fs, norm, metric, sc.ablation_weighting)
                            base = {"position": pos, "set": fs, "group": gname, "present": " ".join(present),
                                    "partial": len(present) < len(members), "normalisation": norm, "metric": metric}
                            if level is None:
                                xo, wo, xe, we, _, _ = half_arrays(data, pos, h, c)
                                full = engine.jaccard_rows(engine.neighbours(xo, wo, metric, k), engine.neighbours(xe, we, metric, k))
                                xo, wo, xe, we, used, _ = half_arrays(data, pos, h, c, drop=present)
                                abl = engine.jaccard_rows(engine.neighbours(xo, wo, metric, k), engine.neighbours(xe, we, metric, k))
                                diff = (abl - full) @ w.T
                                stab.append({**base, "half_minutes": h, "n_players": n, "n_features_after": len(used),
                                             "stability_full": full.mean(), "stability_ablated": abl.mean(),
                                             "change": abl.mean() - full.mean(), "change_ci_low": np.quantile(diff, alpha),
                                             "change_ci_high": np.quantile(diff, 1 - alpha)})
                            else:
                                rates = data.season(pos, level)
                                x, wt, _, _ = data.prepared(rates, c, pos, level)
                                xa, wa, used, _ = data.prepared(rates, c, pos, level, drop=present)
                                lists.append({**base, "level": level, "players": len(rates), "n_features_after": len(used),
                                              "list_overlap": float(np.mean(engine.jaccard_rows(
                                                  engine.neighbours(x, wt, metric, k), engine.neighbours(xa, wa, metric, k))))})
    return {"ablation_coverage": pd.DataFrame(coverage), "ablation_lists": pd.DataFrame(lists),
            "ablation_stability": pd.DataFrame(stab)}
