"""FR-67 / AC-121 stability: odd vs even gameweek top-K Jaccard for every configuration, against the
ICT-per-90 baseline and the exact random expectation, with paired player bootstrap intervals; and the
pre-registered selection rule (config.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.similarity import engine


def _boot_counts(n: int, rng: np.random.Generator, resamples: int) -> np.ndarray:
    idx = rng.integers(0, n, (resamples, n))
    counts = np.zeros((resamples, n))
    np.add.at(counts, (np.repeat(np.arange(resamples), n), idx.ravel()), 1)
    return counts / n  # each row: weights giving one resampled mean


def run(data, config) -> dict[str, pd.DataFrame]:
    configs = engine.configurations(config)
    alpha = (1 - config.bootstrap_confidence) / 2
    rows, base_rows, sel_rows = [], [], []
    for p_index, pos in enumerate(POSITIONS):
        k = config.k(pos)
        for h in config.half_minutes:
            odd, even = data.halves(pos, h)
            n = len(odd)
            j = np.empty((len(configs), n))
            dropped_all = []
            for c_index, cfg in enumerate(configs):
                metric = cfg[2]
                _, _, used_o, drop_o = data.prepared(odd, cfg, pos)
                _, _, used_e, drop_e = data.prepared(even, cfg, pos)
                drop = tuple(sorted(set(drop_o) | set(drop_e)))
                xo, wo, _, _ = data.prepared(odd, cfg, pos, drop=drop)
                xe, we, _, _ = data.prepared(even, cfg, pos, drop=drop)
                j[c_index] = engine.jaccard_rows(engine.neighbours(xo, wo, metric, k), engine.neighbours(xe, we, metric, k))
                dropped_all.append(" ".join(drop))
            ict = engine.jaccard_rows(engine.ict_neighbours(odd["ict_index"].to_numpy(), k),
                                      engine.ict_neighbours(even["ict_index"].to_numpy(), k))
            rand = engine.random_jaccard(n, k)
            rng = np.random.default_rng(np.random.SeedSequence([config.seed, 53, p_index, h]))
            w = _boot_counts(n, rng, config.bootstrap_resamples)       # B × n
            means = j @ w.T                                              # C × B
            ict_means = ict @ w.T                                        # B
            lo = lambda a: np.quantile(a, alpha, axis=-1)  # noqa: E731
            hi = lambda a: np.quantile(a, 1 - alpha, axis=-1)  # noqa: E731
            mean_j = j.mean(axis=1)
            d_ict = means - ict_means
            passes = (lo(d_ict) > 0) & (lo(means) > rand)
            base_rows.append({"position": pos, "half_minutes": h, "n_players": n, "k": min(k, n - 1),
                              "ict_mean": ict.mean(), "ict_ci_low": lo(ict_means), "ict_ci_high": hi(ict_means),
                              "random_expected": rand, "configs": len(configs), "configs_passing": int(passes.sum())})
            ref = int(np.argmax(np.where(passes, mean_j, -np.inf))) if passes.any() else None
            d_ref = means - means[ref] if ref is not None else None
            for c_index, cfg in enumerate(configs):
                row = {"position": pos, "half_minutes": h, "set": cfg[0], "normalisation": cfg[1], "metric": cfg[2],
                       "weighting": cfg[3], "config": engine.label(cfg), "n_players": n, "k": min(k, n - 1),
                       "dropped": dropped_all[c_index], "mean_jaccard": mean_j[c_index],
                       "ci_low": lo(means[c_index]), "ci_high": hi(means[c_index]),
                       "diff_ict": mean_j[c_index] - ict.mean(), "diff_ict_low": lo(d_ict[c_index]),
                       "diff_ict_high": hi(d_ict[c_index]), "random_expected": rand, "passes_baselines": bool(passes[c_index])}
                if ref is not None:
                    row.update({"diff_reference": mean_j[c_index] - mean_j[ref], "diff_reference_low": lo(d_ref[c_index]),
                                "diff_reference_high": hi(d_ref[c_index]),
                                "indistinguishable_from_reference": bool(passes[c_index] and lo(d_ref[c_index]) <= 0 <= hi(d_ref[c_index]))})
                rows.append(row)
            if h == config.primary_half_minutes:
                # "all": the pre-registered rule. "no_reliability_weights": the same rule without the
                # reliability-weighted configurations, whose weights come from these same halves
                # (post-hoc sensitivity check, labelled as such).
                for scope, allowed in (("all", np.ones(len(configs), bool)),
                                       ("no_reliability_weights", np.array([c[3] != "reliability" for c in configs]))):
                    ok = passes & allowed
                    r = int(np.argmax(np.where(ok, mean_j, -np.inf))) if ok.any() else None
                    d = means - means[r] if r is not None else None
                    group = [] if r is None else [engine.label(c) for i, c in enumerate(configs)
                                                  if ok[i] and lo(d[i]) <= 0 <= hi(d[i])]
                    outcome = ("none beats baselines" if r is None else
                               "shortlist" if len(group) <= config.shortlist_max else "inconclusive")
                    sel_rows.append({"scope": scope, "position": pos, "half_minutes": h, "n_players": n,
                                     "configs": int(allowed.sum()), "configs_passing": int(ok.sum()),
                                     "reference": engine.label(configs[r]) if r is not None else "",
                                     "reference_mean": mean_j[r] if r is not None else np.nan,
                                     "indistinguishable": len(group), "outcome": outcome,
                                     "shortlist": " ".join(group) if outcome == "shortlist" else ""})
    stab = pd.DataFrame(rows)
    factors = []
    for factor in ("set", "normalisation", "metric", "weighting"):
        g = stab.groupby(["position", "half_minutes", factor])
        f = g.agg(mean_jaccard=("mean_jaccard", "mean"), best=("mean_jaccard", "max"),
                  share_passing=("passes_baselines", "mean")).reset_index().rename(columns={factor: "value"})
        f.insert(2, "factor", factor)
        factors.append(f)
    return {"stability": stab, "stability_baselines": pd.DataFrame(base_rows),
            "stability_by_factor": pd.concat(factors, ignore_index=True), "selection": pd.DataFrame(sel_rows)}
