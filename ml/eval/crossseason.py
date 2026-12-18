"""Cross-season test (ML_ROADMAP Stage 3): does a player's profile from LAST season's FPL season totals
find him among THIS season's profiles?

- Last season: per-90 rates from ``player_past_season`` totals (season totals only; FPL publishes no
  per-match history for past seasons). Only statistics recorded in both seasons are used
  (``statistic_availability``); for 2025/26 that is all 26.
- Queries: players with at least ``past_minutes`` last season and ``this_minutes`` this season.
- Candidates: EVERY player in this season's pool for his position (``this_minutes``+), including
  players with no last season, so the test is as hard as the product's real pool.
- Position: this season's. FPL's past-season rows carry no position; a player who changed position
  is compared in his current one (a known limit).
- Scaling: z-score within each season's own position pool, as V1. Last season is never merged into
  this season's pool.
- Learned methods (PCA): fitted, fold by fold, on rows of players outside the held-out queries only.

One direction (last → this), because the candidate set is this season's pool.

    uv run python -m ml.eval.crossseason [--past-season 2025/26] [--past-minutes 900] [--this-minutes 450 900]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.similarity import engine
from ml.data import frames
from ml.eval import harness
from ml.eval.__main__ import RESULTS, SEED
from ml.eval.methods import Method, baselines


def shared_statistics(data: frames.MLData, past_season: str) -> tuple[list[str], list[str]]:
    """Rate statistics recorded in both seasons, and the ones left out."""
    a = data.snapshot.availability
    recorded = lambda season: set(a.loc[(a["season_id"] == season) & (a["is_recorded"] == 1), "statistic_code"])  # noqa: E731
    both = recorded(past_season) & recorded(data.dataset["latest_final_season_id"])
    used = [c for c in data.rate_codes if c in both]
    return used, [c for c in data.rate_codes if c not in both]


def past_per90(data: frames.MLData, season: str, codes: list[str]) -> pd.DataFrame:
    past = data.snapshot.past
    rows = past[(past["season_id"] == season) & (past["minutes"] > 0)].set_index("player_id")
    rates = rows[codes].div(rows["minutes"], axis=0) * 90
    return rates.assign(minutes=rows["minutes"])


def ranks_of_truth(d: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """1-based rank of column truth[i] in row i; ties count against."""
    true = d[np.arange(len(d)), truth][:, None]
    other = np.ones_like(d, dtype=bool)
    other[np.arange(len(d)), truth] = False
    return 1 + ((d < true) | ((d == true) & other)).sum(axis=1)


def score(method: Method, past: pd.DataFrame, this: pd.DataFrame, queries: pd.Index, candidates: pd.Index,
          usable: list[str], position: str, rng: np.random.Generator) -> dict:
    wanted = method.feature_list(position, usable)
    past_pool = past.loc[past.index.intersection(candidates.union(queries))]
    zp, _ = engine.normalise(past_pool[wanted], wanted, "zscore")
    zt, _ = engine.normalise(this.loc[candidates, wanted], wanted, "zscore")
    used = [f for f in wanted if f in zp.columns and f in zt.columns]
    xq = zp.loc[queries, used].to_numpy(float)
    xc = zt[used].to_numpy(float)
    truth = np.array([candidates.get_loc(q) for q in queries])
    metric = "euclidean" if method.learned else method.metric
    if not method.learned:
        ranks = ranks_of_truth(harness._cross_rect(method.embed(xq), method.embed(xc), metric), truth)
    else:
        fold = rng.permutation(len(queries)) % harness.FOLDS
        ranks = np.zeros(len(queries), int)
        xp_all = zp.loc[:, used]
        for f in range(harness.FOLDS):
            test = fold == f
            held = set(queries[test])
            train = np.vstack([xp_all[~xp_all.index.isin(held)].to_numpy(float),
                               zt.loc[[c for c in candidates if c not in held], used].to_numpy(float)])
            method.fit(train)
            d = harness._cross_rect(method.embed(xq), method.embed(xc), metric)
            ranks[test] = ranks_of_truth(d, truth)[test]
    n = len(candidates)
    return {"method": method.name, "position": position, "queries": len(queries), "candidates": n,
            "features": used, "recall": {k: float(np.mean(ranks <= k)) for k in harness.K_VALUES},
            "mrr": float(np.mean(1 / ranks)),
            "random_recall": {k: min(k, n) / n for k in harness.K_VALUES},
            "random_mrr": harness.harmonic(n) / n, "ranks": ranks.tolist()}


def run(data: frames.MLData, past_season: str, past_minutes: float, this_minutes: list[float], seed: int) -> dict:
    usable, left_out = shared_statistics(data, past_season)
    this = frames.per90(data, data.final_gameweeks)
    past = past_per90(data, past_season, usable)
    out = {"past_season": past_season, "past_minutes": past_minutes, "statistics_used": usable,
           "statistics_left_out": left_out, "results": []}
    for t in this_minutes:
        # League-wide scaling is left out: it needs one pool across positions per season, and the harness
        # already found it no better than within-position scaling (ML_EVAL_BASELINES.md section 4).
        for method in [m for m in baselines() if m.scaling == "position"]:
            rng = np.random.default_rng(seed)
            rows, all_ranks, all_n = [], [], []
            for pos in harness.POSITIONS:
                cand = this.index[(this["position"] == pos) & (this["minutes"] >= t)]
                cand = cand[this.loc[cand, usable].notna().all(axis=1).to_numpy()].sort_values()
                eligible = past.index[(past["minutes"] >= past_minutes)
                                      & past[usable].notna().all(axis=1)]
                queries = cand.intersection(eligible).sort_values()
                if len(queries) < 2:
                    continue
                past_pos = past.loc[past.index.intersection(this.index[this["position"] == pos])]
                past_pos = past_pos[(past_pos["minutes"] >= past_minutes) & past_pos[usable].notna().all(axis=1)]
                r = score(method, past_pos, this, queries, cand, usable, pos, rng)
                rows.append(r)
                all_ranks.append(np.array(r["ranks"]))
                all_n += [r["candidates"]] * r["queries"]
            if not rows:
                continue
            ranks, sizes = np.concatenate(all_ranks), np.array(all_n)
            rows.append({"method": method.name, "position": "ALL", "queries": int(len(ranks)),
                         "candidates": int(sum(r["candidates"] for r in rows)), "features": [],
                         "recall": {k: float(np.mean(ranks <= k)) for k in harness.K_VALUES},
                         "mrr": float(np.mean(1 / ranks)),
                         "random_recall": {k: float(np.mean(np.minimum(k, sizes) / sizes)) for k in harness.K_VALUES},
                         "random_mrr": float(np.mean([harness.harmonic(n) / n for n in sizes])),
                         "ranks": ranks.tolist()})
            out["results"] += [{**r, "this_minutes": t} for r in rows]
    for r in out["results"]:  # paired MRR difference with v1_exact on the same queries
        base = next(b for b in out["results"] if b["method"] == "v1_exact" and b["position"] == r["position"]
                    and b["this_minutes"] == r["this_minutes"])
        diff = 1 / np.array(r["ranks"]) - 1 / np.array(base["ranks"])
        lo, hi = harness._bootstrap(diff, np.random.default_rng(seed), 2000)
        r["mrr_vs_v1"] = {"difference": float(diff.mean()), "ci": (lo, hi)}
    return out


def markdown(payload: dict) -> str:
    lines = [f"# Cross-season test {payload['run_id']}", "",
             f"Last season {payload['past_season']} ({payload['past_minutes']:.0f}+ minutes) → this season "
             f"(gameweeks 1–{payload['dataset']['latest_final_gameweek_number']}). Statistics used: "
             f"{len(payload['statistics_used'])}; left out: {payload['statistics_left_out'] or 'none'}.", "",
             "| This season | Pos | Queries | Candidates | Method | R@1 | R@5 | R@10 | MRR | MRR vs V1 (95% CI) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for t in sorted({r["this_minutes"] for r in payload["results"]}):
        for pos in (*harness.POSITIONS, "ALL"):
            here = [r for r in payload["results"] if r["this_minutes"] == t and r["position"] == pos]
            if not here:
                continue
            r0 = here[0]
            k = lambda d, x: d.get(x, d.get(str(x)))  # noqa: E731
            lines.append(f"| {t:.0f}+ | {pos} | {r0['queries']} | {r0['candidates']} | *random* "
                         f"| {k(r0['random_recall'], 1):.2f} | {k(r0['random_recall'], 5):.2f} "
                         f"| {k(r0['random_recall'], 10):.2f} | {r0['random_mrr']:.2f} | |")
            for r in here:
                d = r["mrr_vs_v1"]
                cmp = "" if r["method"] == "v1_exact" else f"{d['difference']:+.2f} ({d['ci'][0]:+.2f} to {d['ci'][1]:+.2f})"
                lines.append(f"| | | | | {r['method']} | {k(r['recall'], 1):.2f} | {k(r['recall'], 5):.2f} "
                             f"| {k(r['recall'], 10):.2f} | {r['mrr']:.2f} | {cmp} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.eval.crossseason", description=__doc__.splitlines()[0])
    ap.add_argument("--database", type=Path, default=frames.DEFAULT_DATABASE)
    ap.add_argument("--past-season", default="2025/26")
    ap.add_argument("--past-minutes", type=float, default=900)
    ap.add_argument("--this-minutes", type=float, nargs="*", default=[450, 900])
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    data = frames.load(args.database)
    payload = {"run_id": dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ"), "experiment": "cross-season",
               "dataset": data.dataset, "seed": args.seed,
               **run(data, args.past_season, args.past_minutes, args.this_minutes, args.seed)}
    RESULTS.mkdir(parents=True, exist_ok=True)
    stem = RESULTS / f"crossseason-{payload['run_id']}"
    stem.with_suffix(".json").write_text(json.dumps(payload, indent=2, default=str))
    text = markdown(payload)
    stem.with_suffix(".md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
