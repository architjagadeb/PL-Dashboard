"""F1 (post-hoc): multiplicity-aware baseline tests, Romano–Wolf step-down max-T.

For each position, at the primary half threshold, every one of the 192 configurations is tested against
each baseline separately, as two families:
  - vs ICT per 90:  per-player difference D = J_config − J_ICT (paired, same players);
  - vs random:      D = J_config − r, with r the exact random expectation.
One-sided H0: mean(D) ≤ 0 against H1: mean(D) > 0.

Statistic: studentised t = mean(D) / se, se = sd(D, ddof=1) / sqrt(n).
Resampling: `multiplicity_resamples` player resamples with replacement, SHARED by all configurations and
both families (so their dependence is preserved). Bootstrap statistic: t* = (mean* − mean) / se*.
Step-down (Romano & Wolf 2005): configurations in decreasing order of t; the adjusted p-value of the
j-th is the share of resamples whose max t* over all configurations not ranked above it is ≥ t_(j),
made monotone (cumulative maximum). p-values use the (1 + count) / (1 + B) convention.
Decision: rejected (beats that baseline) when adjusted p ≤ `multiplicity_alpha`, one-sided 0.025, the
evidence level of the pre-registered rule (lower bound of a two-sided 95% interval).

AC-121 (statistical reading; SIMILARITY_MODEL section 9, decision 11): a configuration beats the baselines
only when BOTH families reject it (intersection–union). For any one configuration, the probability of a
false "beats both" claim is ≤ alpha. Across all configurations, a false claim can come from a false
rejection in either family, so the joint family-wise bound over both families is ≤ 2 × alpha (union bound);
use alpha / 2 per family for a joint alpha.

Degenerate cases, counted in the output:
  - observed se = 0, i.e. below 1e-12 × max(1, max|D|) (all players have the same difference, up to
    floating-point noise): t is undefined; the configuration is
    reported as not testable, never rejected, and left out of the max over resamples;
  - resample se* = 0 (same tolerance; all resampled differences equal): t* uses the observed se instead.
The unadjusted results of the primary rule are reported alongside, unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine
from analysis.similarity.sensitivity.common import half_arrays, ict_jaccard
from analysis.similarity.stability import _boot_counts


SE_TOLERANCE = 1e-12  # relative to max(1, max |D|): standard errors below this count as zero


def romano_wolf(d: np.ndarray, weights: np.ndarray, alpha: float) -> dict[str, np.ndarray | int]:
    """d: configurations × players differences; weights: resamples × players (counts / n), shared."""
    c, n = d.shape
    mean = d.mean(axis=1)
    sd = d.std(axis=1, ddof=1)
    se = sd / np.sqrt(n)
    scale = np.maximum(1.0, np.abs(d).max(axis=1))
    testable = se > SE_TOLERANCE * scale          # float noise on a constant row is not variation
    t = np.where(testable, mean / np.where(testable, se, 1.0), np.nan)
    m1 = d @ weights.T                                       # C × B resampled means
    m2 = (d * d) @ weights.T
    var = np.clip(m2 - m1 * m1, 0, None) * n / (n - 1)
    se_b = np.sqrt(var / n)
    degenerate = (se_b <= SE_TOLERANCE * scale[:, None]) & testable[:, None]
    se_use = np.where(degenerate, se[:, None], se_b)
    with np.errstate(invalid="ignore", divide="ignore"):
        t_b = (m1 - mean[:, None]) / se_use
    t_b[~testable] = -np.inf                                  # untestable: excluded from every max
    b = weights.shape[0]
    p_unadj = np.where(testable, (1 + (t_b >= t[:, None]).sum(axis=1)) / (1 + b), np.nan)
    order = np.argsort(np.where(testable, -t, np.inf), kind="stable")
    ranked = order[testable[order]]
    suffix_max = np.maximum.accumulate(t_b[ranked][::-1], axis=0)[::-1]   # max over configs ranked j and below
    p_step = (1 + (suffix_max >= t[ranked][:, None]).sum(axis=1)) / (1 + b)
    p_adj = np.full(c, np.nan)
    p_adj[ranked] = np.maximum.accumulate(p_step)
    return {"mean": mean, "se": se, "t": t, "p_unadjusted": p_unadj, "p_adjusted": p_adj,
            "reject_unadjusted": np.nan_to_num(p_unadj, nan=1.0) <= alpha,
            "reject_adjusted": np.nan_to_num(p_adj, nan=1.0) <= alpha,
            "untestable": int((~testable).sum()), "degenerate_resample_cells": int(degenerate.sum())}


def run(data, sc, primary_stability: pd.DataFrame) -> dict[str, pd.DataFrame]:
    pc = sc.primary
    h = pc.primary_half_minutes
    configs = engine.configurations(pc)
    labels = [engine.label(c) for c in configs]
    prim = primary_stability[primary_stability["half_minutes"] == h].set_index(["position", "config"])
    rows, summary = [], []
    for p_index, pos in enumerate(POSITIONS):
        k = pc.k(pos)
        j = []
        for c in configs:
            xo, wo, xe, we, _, _ = half_arrays(data, pos, h, c)
            j.append(engine.jaccard_rows(engine.neighbours(xo, wo, c[2], k), engine.neighbours(xe, we, c[2], k)))
        j = np.array(j)
        n = j.shape[1]
        ict, rand = ict_jaccard(data, pos, h, k), engine.random_jaccard(n, k)
        rng = np.random.default_rng(np.random.SeedSequence([sc.seed, 81, p_index]))
        w = _boot_counts(n, rng, sc.multiplicity_resamples)
        vs_ict = romano_wolf(j - ict[None, :], w, sc.multiplicity_alpha)
        vs_rand = romano_wolf(j - rand, w, sc.multiplicity_alpha)
        both_adj = vs_ict["reject_adjusted"] & vs_rand["reject_adjusted"]
        both_unadj = vs_ict["reject_unadjusted"] & vs_rand["reject_unadjusted"]
        original = np.array([bool(prim.loc[(pos, lab), "passes_baselines"]) for lab in labels])
        for i, lab in enumerate(labels):
            rows.append({"position": pos, "config": lab, "n_players": n, "k": min(k, n - 1),
                         "mean_jaccard": j[i].mean(), "ict_mean": ict.mean(), "random_expected": rand,
                         "original_rule_passes": original[i],
                         **{f"ict_{key}": vs_ict[key][i] for key in ("t", "p_unadjusted", "p_adjusted",
                                                                       "reject_unadjusted", "reject_adjusted")},
                         **{f"random_{key}": vs_rand[key][i] for key in ("t", "p_unadjusted", "p_adjusted",
                                                                          "reject_unadjusted", "reject_adjusted")},
                         "beats_both_unadjusted_studentised": both_unadj[i], "beats_both_adjusted": both_adj[i]})
        summary.append({"position": pos, "n_players": n, "k": min(k, n - 1), "configs": len(configs),
                        "resamples": sc.multiplicity_resamples, "alpha_one_sided": sc.multiplicity_alpha,
                        "original_rule_passes_both": int(original.sum()),
                        "studentised_unadjusted_beats_ict": int(vs_ict["reject_unadjusted"].sum()),
                        "studentised_unadjusted_beats_random": int(vs_rand["reject_unadjusted"].sum()),
                        "studentised_unadjusted_beats_both": int(both_unadj.sum()),
                        "adjusted_beats_ict": int(vs_ict["reject_adjusted"].sum()),
                        "adjusted_beats_random": int(vs_rand["reject_adjusted"].sum()),
                        "adjusted_beats_both": int(both_adj.sum()),
                        "min_adjusted_p_ict": np.nanmin(vs_ict["p_adjusted"]),
                        "min_adjusted_p_random": np.nanmin(vs_rand["p_adjusted"]),
                        "untestable_ict": vs_ict["untestable"], "untestable_random": vs_rand["untestable"],
                        "degenerate_resample_cells_ict": vs_ict["degenerate_resample_cells"],
                        "degenerate_resample_cells_random": vs_rand["degenerate_resample_cells"]})
    return {"multiplicity_by_config": pd.DataFrame(rows), "multiplicity_summary": pd.DataFrame(summary)}
