"""F9 (post-hoc): tie-breaking. The primary run breaks exact ties by row order (internal player key) in
both halves. Here every configuration is re-run at the primary half threshold with ties broken by a
seeded random key (`tie_seeds` seeds), and the hybrid is re-run with average instead of ordinal ranks.
The pre-registered rule is re-applied, unchanged, to each variant for comparison."""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine
from analysis.similarity.sensitivity.common import (apply_rule, boot_weights, boundary_ties, half_arrays,
                                                    ict_jaccard, neighbours_average_rank_hybrid,
                                                    neighbours_random_ties)


def run(data, sc) -> dict[str, pd.DataFrame]:
    pc = sc.primary
    h = pc.primary_half_minutes
    configs = engine.configurations(pc)
    labels = [engine.label(c) for c in configs]
    summary, by_seed, hybrid_rows, rules = [], [], [], []
    for p_index, pos in enumerate(POSITIONS):
        k = pc.k(pos)
        arrays = [half_arrays(data, pos, h, c) for c in configs]
        n = len(arrays[0][0])
        ict, rand, w = ict_jaccard(data, pos, h, k), engine.random_jaccard(n, k), boot_weights(pc, p_index, h, n)
        det = np.array([engine.jaccard_rows(engine.neighbours(xo, wo, c[2], k), engine.neighbours(xe, we, c[2], k))
                        for c, (xo, wo, xe, we, _, _) in zip(configs, arrays)])
        det_rule = apply_rule(det, ict, rand, w, pc, labels)
        rules.append({"position": pos, "variant": "deterministic row order (primary)", "seed": "",
                      **{k_: v for k_, v in det_rule.items() if k_ != "group"}})
        seeds = np.empty((sc.tie_seeds, len(configs)))
        for s in range(sc.tie_seeds):
            js = np.empty_like(det)
            for c_index, (c, (xo, wo, xe, we, _, _)) in enumerate(zip(configs, arrays)):
                rng = np.random.default_rng(np.random.SeedSequence([sc.seed, 71, s, p_index, c_index]))
                js[c_index] = engine.jaccard_rows(neighbours_random_ties(xo, wo, c[2], k, rng),
                                                  neighbours_random_ties(xe, we, c[2], k, rng))
            seeds[s] = js.mean(axis=1)
            r = apply_rule(js, ict, rand, w, pc, labels)
            by_seed.append({"position": pos, "seed": s, **{k_: v for k_, v in r.items() if k_ != "group"}})
        for c_index, (c, (xo, wo, xe, we, _, _)) in enumerate(zip(configs, arrays)):
            v = seeds[:, c_index]
            summary.append({"position": pos, "config": labels[c_index], "set": c[0], "normalisation": c[1],
                            "metric": c[2], "weighting": c[3], "n_players": n, "k": min(k, n - 1),
                            "boundary_tie_queries": boundary_ties(xo, wo, c[2], k) + boundary_ties(xe, we, c[2], k),
                            "deterministic_mean": det[c_index].mean(), "seed_min": v.min(), "seed_median": np.median(v),
                            "seed_max": v.max(), "seed_sd": v.std(ddof=1),
                            "seeds_differing": int((np.abs(v - det[c_index].mean()) > 1e-12).sum()),
                            "deterministic_minus_seed_median": det[c_index].mean() - np.median(v)})
        avg = det.copy()
        for c_index, (c, (xo, wo, xe, we, _, _)) in enumerate(zip(configs, arrays)):
            if c[2] != "hybrid":
                continue
            avg[c_index] = engine.jaccard_rows(neighbours_average_rank_hybrid(xo, wo, k),
                                               neighbours_average_rank_hybrid(xe, we, k))
            hybrid_rows.append({"position": pos, "config": labels[c_index], "ordinal_rank_mean": det[c_index].mean(),
                                "average_rank_mean": avg[c_index].mean(),
                                "difference": avg[c_index].mean() - det[c_index].mean()})
        r = apply_rule(avg, ict, rand, w, pc, labels)
        rules.append({"position": pos, "variant": "hybrid with average ranks", "seed": "",
                      **{k_: v for k_, v in r.items() if k_ != "group"}})
    return {"ties_by_config": pd.DataFrame(summary), "ties_rule_by_seed": pd.DataFrame(by_seed),
            "hybrid_average_rank": pd.DataFrame(hybrid_rows), "ties_rule_variants": pd.DataFrame(rules)}
