"""F2 (post-hoc, Stage 6): selection under pool resampling.

A robustness investigation, not a replacement for the pre-registered primary result.

Each position's common odd/even pool (primary half threshold) is subsampled WITHOUT replacement to
m = ceil(`subsample_fraction` × n) players, `subsample_resamples` times, each with its own seed. Inside every
subsample everything is rebuilt from that subsample alone:
  - normalisation (fitted on the subsample's odd and even halves; a feature undefined in either half is
    dropped for that configuration, as in the primary run);
  - reliability weights (split-half Spearman within the subsample);
  - neighbour lists for all 192 configurations, with the position's fixed top-K (FR-67);
  - the ICT-per-90 baseline and the exact random expectation for m players;
  - the UNCHANGED pre-registered rule (paired player bootstrap within the subsample, both baselines,
    re-selection of the best passing configuration, the not-distinguished group, the outcome).
Nothing from the full-sample selection is carried into a subsample.

Why subsampling: resampling with replacement would duplicate players, and a duplicate is its own nearest
neighbour at distance 0. Limits: a subsample is a smaller pool (K is a larger share of it; the random
expectation rises), its players overlap heavily with other subsamples (so resamples are not independent
evidence), and for GKP and FWD (n = 20, 21) the underlying pool is small however many resamples are drawn.

Computation: normalisation depends only on (set, normalisation) and the hybrid reuses the Euclidean and
cosine distances, so these are computed once per subsample. `verify_full_pool` checks that this path
reproduces the primary per-player Jaccard values exactly on the full pool.
"""

from __future__ import annotations

import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.eda.source import read_snapshot
from analysis.similarity import engine
from analysis.similarity.pools import Data
from analysis.similarity.sensitivity.common import apply_rule, half_arrays
from analysis.similarity.stability import _boot_counts


def _neighbours_from(de, dc, dm, metric: str, k: int) -> np.ndarray:
    """engine.neighbours, from precomputed distance matrices (diagonals already +inf)."""
    n = len(de)
    if metric == "euclidean":
        return np.argsort(de, axis=1, kind="stable")[:, :k]
    if metric == "manhattan":
        return np.argsort(dm, axis=1, kind="stable")[:, :k]
    if metric == "cosine":
        return np.argsort(dc, axis=1, kind="stable")[:, :k]
    ranks = (np.argsort(np.argsort(de, axis=1, kind="stable"), axis=1, kind="stable")
             + np.argsort(np.argsort(dc, axis=1, kind="stable"), axis=1, kind="stable"))
    return np.lexsort((np.tile(np.arange(n), (n, 1)), de, ranks), axis=1)[:, :k]


def _dists(x, w):
    out = []
    for metric in ("euclidean", "cosine", "manhattan"):
        d = engine.distances(x, w, metric)
        np.fill_diagonal(d, np.inf)
        out.append(d)
    return out


def jaccard_matrix(odd: pd.DataFrame, even: pd.DataFrame, feature_sets: dict, pc, k: int) -> tuple[np.ndarray, int]:
    """Per-player Jaccard for every configuration (engine.configurations order) on the given pool.
    Returns the matrix and the number of configurations left with no usable feature (invalid)."""
    configs = engine.configurations(pc)
    index = {c: i for i, c in enumerate(configs)}
    feats_all = sorted({f for fs in feature_sets.values() for f in fs})
    rel = engine.split_reliability(odd, even, feats_all)
    j = np.full((len(configs), len(odd)), np.nan)
    kk = min(k, len(odd) - 1)
    empty = 0
    for fs in pc.feature_sets:
        feats = [f for f in feature_sets[fs] if not (odd[f].isna().all() or even[f].isna().all())]
        for norm in pc.normalisations:
            fo, _ = engine.normalise(odd, feats, norm)
            fe, _ = engine.normalise(even, feats, norm)
            used = [f for f in feats if f in fo.columns and f in fe.columns]
            if not used:
                empty += len(pc.metrics) * len(pc.weightings)
                continue
            xo, xe = fo[used].to_numpy(float), fe[used].to_numpy(float)
            for weighting in pc.weightings:
                w = engine.weights(used, weighting, rel)
                do, de_ = _dists(xo, w), _dists(xe, w)
                for metric in pc.metrics:
                    j[index[(fs, norm, metric, weighting)]] = engine.jaccard_rows(
                        _neighbours_from(*do, metric, kk), _neighbours_from(*de_, metric, kk))
    return j, empty


def _one(odd, even, feature_sets, pc, k, rng_sub, rng_boot, m, labels):
    sub = np.sort(rng_sub.choice(len(odd), m, replace=False))
    o, e = odd.iloc[sub], even.iloc[sub]
    j, empty = jaccard_matrix(o, e, feature_sets, pc, k)
    kk = min(k, m - 1)
    ict = engine.jaccard_rows(engine.ict_neighbours(o["ict_index"].to_numpy(), kk),
                              engine.ict_neighbours(e["ict_index"].to_numpy(), kk))
    rand = engine.random_jaccard(m, kk)
    valid = empty == 0 and np.isfinite(j).all()
    if not valid:
        return {"valid": False, "empty_configs": empty}
    r = apply_rule(j, ict, rand, _boot_counts(m, rng_boot, pc.bootstrap_resamples), pc, labels)
    means = j.mean(axis=1)
    best = int(np.argmax(means))
    return {"valid": True, "empty_configs": 0, "means": means, "ict_mean": ict.mean(), "random_expected": rand,
            "passing": r["passing"], "reference": r["reference"], "reference_mean": r["reference_mean"],
            "not_distinguished": r["not_distinguished"], "outcome": r["outcome"], "group": r["group"],
            "best_by_mean": labels[best], "best_by_mean_value": means[best],
            # the best-by-mean configuration passes both baselines exactly when it is also the reference
            # (the reference is the best by mean among passing configurations)
            "best_by_mean_beats_both": labels[best] == r["reference"]}


# --- worker processes (each reads the database itself, read-only) ---------------------------------
_W: dict = {}


def _init(database: str, sc) -> None:
    from pathlib import Path
    data = Data(read_snapshot(Path(database), sc), sc.primary)
    pc = sc.primary
    _W.update(sc=sc, pools={pos: data.halves(pos, pc.primary_half_minutes) for pos in POSITIONS},
              sets={pos: {fs: data.features(fs, pos) for fs in pc.feature_sets} for pos in POSITIONS},
              labels=[engine.label(c) for c in engine.configurations(pc)])


def _chunk(args):
    p_index, pos, rs = args
    sc, pc = _W["sc"], _W["sc"].primary
    odd, even = _W["pools"][pos]
    m = math.ceil(sc.subsample_fraction * len(odd))
    out = []
    for r in rs:
        res = _one(odd, even, _W["sets"][pos], pc, pc.k(pos),
                   np.random.default_rng(np.random.SeedSequence([sc.seed, 91, p_index, r])),
                   np.random.default_rng(np.random.SeedSequence([sc.seed, 92, p_index, r])), m, _W["labels"])
        out.append((p_index, r, res))
    return out


def verify_full_pool(data, sc) -> pd.DataFrame:
    """The restructured computation must reproduce the primary per-player Jaccard values exactly."""
    pc = sc.primary
    rows = []
    for pos in POSITIONS:
        odd, even = data.halves(pos, pc.primary_half_minutes)
        fast, _ = jaccard_matrix(odd, even, {fs: data.features(fs, pos) for fs in pc.feature_sets}, pc, pc.k(pos))
        ref = []
        for c in engine.configurations(pc):
            xo, wo, xe, we, _, _ = half_arrays(data, pos, pc.primary_half_minutes, c)
            ref.append(engine.jaccard_rows(engine.neighbours(xo, wo, c[2], pc.k(pos)),
                                           engine.neighbours(xe, we, c[2], pc.k(pos))))
        identical = bool(np.array_equal(fast, np.array(ref)))
        rows.append({"position": pos, "configs": len(ref), "players": len(odd), "identical_to_primary": identical})
        if not identical:
            raise RuntimeError(f"restructured computation differs from the primary for {pos}")
    return pd.DataFrame(rows)


def run(data, sc, database: str, primary_selection: pd.DataFrame, primary_stability: pd.DataFrame) -> dict[str, pd.DataFrame]:
    pc = sc.primary
    labels = [engine.label(c) for c in engine.configurations(pc)]
    tasks = []
    for p_index, pos in enumerate(POSITIONS):
        rs = list(range(sc.subsample_resamples))
        tasks += [(p_index, pos, rs[i:i + sc.subsample_chunk]) for i in range(0, len(rs), sc.subsample_chunk)]
    results = []
    with ProcessPoolExecutor(max_workers=sc.subsample_workers, initializer=_init, initargs=(database, sc)) as ex:
        for part in ex.map(_chunk, tasks):
            results += part
    results.sort(key=lambda t: (t[0], t[1]))
    full_sel = primary_selection[primary_selection["scope"] == "all"].set_index("position")
    full = primary_stability[primary_stability["half_minutes"] == pc.primary_half_minutes]
    per, freq, summary = [], [], []
    for p_index, pos in enumerate(POSITIONS):
        res = [t[2] for t in results if t[0] == p_index]
        ok = [r for r in res if r["valid"]]
        n = len(data.halves(pos, pc.primary_half_minutes)[0])
        m = math.ceil(sc.subsample_fraction * n)
        k = min(pc.k(pos), m - 1)
        fmean = full[full["position"] == pos].set_index("config")["mean_jaccard"]
        frank = fmean.rank(ascending=False, method="min")
        ref_full = full_sel.loc[pos, "reference"]
        for r_i, r in enumerate(res):
            row = {"position": pos, "resample": r_i, "valid": r["valid"]}
            if r["valid"]:
                row.update({"passing": r["passing"], "reference": r["reference"], "reference_mean": r["reference_mean"],
                            "not_distinguished": r["not_distinguished"], "outcome": r["outcome"],
                            "best_by_mean": r["best_by_mean"], "best_by_mean_value": r["best_by_mean_value"],
                            "best_by_mean_beats_both": r["best_by_mean_beats_both"],
                            "ict_mean": r["ict_mean"], "random_expected": r["random_expected"],
                            "reference_full_sample_mean": fmean.get(r["reference"], np.nan),
                            "reference_full_sample_rank": frank.get(r["reference"], np.nan)})
            per.append(row)
        # each configuration's average over all valid subsamples: the pool-size-matched comparison for the
        # selected configuration (its full-sample mean also differs because a subsample is a smaller pool)
        sub_avg = dict(zip(labels, np.mean([r["means"] for r in ok], axis=0))) if ok else {}
        sel_opt = pd.Series([r["reference_mean"] - sub_avg[r["reference"]] for r in ok if r["reference"]])
        pool_shift = pd.Series([sub_avg[lab] - fmean[lab] for lab in labels]) if ok else pd.Series(dtype=float)
        refs = pd.Series([r["reference"] for r in ok if r["reference"]])
        bests = pd.Series([r["best_by_mean"] for r in ok])
        groups = pd.Series([g for r in ok for g in r["group"]])
        for lab in labels:
            freq.append({"position": pos, "config": lab, "times_reference": int((refs == lab).sum()),
                         "times_best_by_mean": int((bests == lab).sum()), "times_not_distinguished": int((groups == lab).sum()),
                         "full_sample_mean": fmean[lab], "full_sample_rank": int(frank[lab]),
                         "subsample_average_mean": sub_avg.get(lab, np.nan)})
        p = pd.DataFrame([x for x in per if x["position"] == pos and x["valid"]])
        sel_mean = p["reference_mean"].dropna()
        optimism = (p["reference_mean"] - p["reference_full_sample_mean"]).dropna()
        summary.append({
            "position": pos, "n_players": n, "subsample_m": m, "k": k, "k_share_of_candidates": k / (m - 1),
            "random_expected_full": engine.random_jaccard(n, min(pc.k(pos), n - 1)), "random_expected_subsample": engine.random_jaccard(m, k),
            "resamples": len(res), "valid_resamples": len(ok),
            "outcome_inconclusive": int((p["outcome"] == "inconclusive").sum()),
            "outcome_shortlist": int((p["outcome"] == "shortlist").sum()),
            "outcome_none_beats_baselines": int((p["outcome"] == "none beats baselines").sum()),
            "full_sample_reference": ref_full,
            "resamples_with_full_sample_reference": int((refs == ref_full).sum()),
            "distinct_references": int(refs.nunique()), "modal_reference": refs.mode().iloc[0] if len(refs) else "",
            "modal_reference_share": float((refs == refs.mode().iloc[0]).mean()) if len(refs) else np.nan,
            "distinct_best_by_mean": int(bests.nunique()),
            # a reference exists only when some configuration passes both baselines (unadjusted rule)
            "share_with_a_reference": float(p["reference"].fillna("").ne("").mean()),
            "share_best_by_mean_beats_both": float(p["best_by_mean_beats_both"].mean()),
            "share_reference_changed_from_full_sample": float((p["reference"].fillna("") != ref_full).mean()),
            "passing_median": p["passing"].median(), "passing_min": p["passing"].min(), "passing_max": p["passing"].max(),
            "not_distinguished_median": p["not_distinguished"].median(), "not_distinguished_q05": p["not_distinguished"].quantile(0.05),
            "not_distinguished_q95": p["not_distinguished"].quantile(0.95),
            "not_distinguished_full_sample": int(full_sel.loc[pos, "indistinguishable"]),
            "selected_mean_q05": sel_mean.quantile(0.05) if len(sel_mean) else np.nan,
            "selected_mean_median": sel_mean.median() if len(sel_mean) else np.nan,
            "selected_mean_q95": sel_mean.quantile(0.95) if len(sel_mean) else np.nan,
            "selected_full_sample_rank_median": p["reference_full_sample_rank"].median(),
            # selection optimism, pool-size matched: selected score − that configuration's subsample average
            "selection_optimism_median": sel_opt.median() if len(sel_opt) else np.nan,
            "selection_optimism_q05": sel_opt.quantile(0.05) if len(sel_opt) else np.nan,
            "selection_optimism_q95": sel_opt.quantile(0.95) if len(sel_opt) else np.nan,
            # pool-size effect alone: configurations' subsample average − full-sample mean (median over 192)
            "pool_size_shift_median": pool_shift.median() if len(pool_shift) else np.nan,
            # selected score − its full-sample mean: selection optimism AND pool-size effect combined
            "vs_full_sample_median": optimism.median() if len(optimism) else np.nan})
    return {"resampling_summary": pd.DataFrame(summary), "resampling_selection_frequency": pd.DataFrame(freq),
            "resampling_by_resample": pd.DataFrame(per)}
