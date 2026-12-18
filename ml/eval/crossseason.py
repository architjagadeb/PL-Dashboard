"""Cross-season exam (ML_ROADMAP Stage 3): does a player's profile from LAST season's FPL season totals
find him among THIS season's profiles?

- Last season: per-90 rates from ``player_past_season`` totals (season totals only; FPL publishes no
  per-match history for past seasons). Only statistics recorded in both seasons are used
  (``statistic_availability``); for 2025/26 that is all 26.
- Queries: players with at least ``past_minutes`` last season and ``this_minutes`` this season.
- Candidates: EVERY player in this season's pool for his position (``this_minutes``+), including
  players with no last season, so the exam is as hard as the product's real pool.
- Position: this season's. FPL's past-season rows carry no position; a player who changed position
  is compared in his current one (a known limit).
- Scaling: z-score within each season's own position pool, as V1. Last season is never merged into
  this season's pool.
- Learned methods (PCA): fitted, fold by fold, on rows of players outside the held-out queries only.
- Metrics: recall@1/5/10 and MRR (last → this), and top-10 overlap: for each query, the Jaccard of his
  10 nearest other queries in last season's space and in this season's. 95% bootstrap intervals over
  players, as in the halves exam.
- Movers and stayers: FPL's past-season rows carry no club, but the bootstrap gives each player's
  ``team_join_date``, the day he joined his current club. Against last season's dates:
    stayers            joined before last season started: same club all last season and this one;
    movers             joined after last season ended: a different club last season;
    mid-season movers  joined during last season: last season's totals mix two clubs.
  Read from the raw bootstrap the dataset was ingested from (the archive), never stored. Limits: a
  loan's join date is the loan's; a player who left and came back has his latest join date; a club
  promoted or relegated counts as the same club.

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

GROUPS = ("ALL", "stayers", "movers", "mid-season movers")
# First and last match days of each past season the exam can use (public fixture calendar).
SEASON_DATES = {"2025/26": ("2025-08-15", "2026-05-24")}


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


def current_clubs(data: frames.MLData) -> pd.Series:
    """Each player's club this season: the club of his latest match row."""
    m = data.matches.sort_values(["gameweek_number", "fixture_id"])
    return m.groupby("player_id")["club_id"].last()


def ranks_of_truth(d: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """1-based rank of column truth[i] in row i; ties count against."""
    true = d[np.arange(len(d)), truth][:, None]
    other = np.ones_like(d, dtype=bool)
    other[np.arange(len(d)), truth] = False
    return 1 + ((d < true) | ((d == true) & other)).sum(axis=1)


def score(method: Method, past: pd.DataFrame, this: pd.DataFrame, queries: pd.Index, candidates: pd.Index,
          usable: list[str], position: str, rng: np.random.Generator,
          halves: tuple[pd.DataFrame, pd.DataFrame] | None = None) -> dict:
    """Per-query ranks and top-10 overlaps for one position. ``past``: last season's position pool.
    ``halves``: this season's odd/even per-90 frames, needed by shrinkage methods only."""
    wanted = method.feature_list(position, usable)
    zp, _ = engine.normalise(past[wanted], wanted, "zscore")
    zt, _ = engine.normalise(this.loc[candidates, wanted], wanted, "zscore")
    used = [f for f in wanted if f in zp.columns and f in zt.columns]
    xq = zp.loc[queries, used].to_numpy(float)
    xc = zt[used].to_numpy(float)
    truth = np.array([candidates.get_loc(q) for q in queries])
    metric = "euclidean" if method.learned and not getattr(method, "shrinks", False) else method.metric
    if getattr(method, "shrinks", False):
        return _score_shrunk(method, past, this, queries, candidates, used, position, rng, halves)
    if getattr(method, "tunes_distance", False):
        return _score_tuned(method, xq, xc, queries, candidates, truth, used, position, rng)
    if not method.learned:
        eq, ec = method.embed(xq), method.embed(xc)
        ranks = ranks_of_truth(harness._cross_rect(eq, ec, metric), truth)
    else:
        fold = rng.permutation(len(queries)) % harness.FOLDS
        ranks = np.zeros(len(queries), int)
        for f in range(harness.FOLDS):
            held = set(queries[fold == f])
            train = np.vstack([zp.loc[~zp.index.isin(held), used].to_numpy(float),
                               zt.loc[[c for c in candidates if c not in held], used].to_numpy(float)])
            method.fit(train)
            ranks[fold == f] = ranks_of_truth(harness._cross_rect(method.embed(xq), method.embed(xc), metric),
                                              truth)[fold == f]
        method.fit(np.vstack([zp[used].to_numpy(float), zt[used].to_numpy(float)]))  # overlap only
        eq, ec = method.embed(xq), method.embed(xc)
    # Top-10 overlap among the queries: nearest others by last season vs by this season.
    k = min(harness.OVERLAP_K, len(queries) - 1)
    this_q = ec[truth]
    overlap = (engine.jaccard_rows(engine.neighbours(eq, np.ones(eq.shape[1]), metric, k),
                                   engine.neighbours(this_q, np.ones(this_q.shape[1]), metric, k))
               if k > 0 else np.full(len(queries), np.nan))
    return {"queries": queries, "candidates": len(candidates), "features": used, "ranks": ranks,
            "overlap": overlap}


def _score_shrunk(method, past: pd.DataFrame, this: pd.DataFrame, queries: pd.Index, candidates: pd.Index,
                  used: list[str], position: str, rng: np.random.Generator, halves) -> dict:
    """Shrinkage under the leakage rule: per fold, held-out queries are removed from every pool before
    the noise, prior, strength (and PCA) are fitted; their ranks and overlaps come from that fold."""
    if halves is None:
        raise ValueError("shrinkage needs this season's halves to estimate noise")
    past_p = past[used + ["minutes"]]
    this_p = this.loc[candidates, used + ["minutes"]]
    fold = rng.permutation(len(queries)) % harness.FOLDS
    ranks, overlap = np.zeros(len(queries), int), np.full(len(queries), np.nan)
    truth = np.array([candidates.get_loc(q) for q in queries])
    k = min(harness.OVERLAP_K, len(queries) - 1)
    for f in range(harness.FOLDS):
        test = fold == f
        held = queries[test]
        if not len(held):
            continue
        fitted = method.fit_cross(past_p, this_p, halves, used, queries, held)
        method.chosen.append({"position": position, "fold": f, "setting": fitted.setting})
        pools, _ = method.apply({"past": past_p, "this": this_p},
                                {"past": past_p.index.difference(held), "this": candidates.difference(held)},
                                used, fitted.s2, fitted.setting)
        zp = pd.DataFrame(method.standardise(pools["past"], past_p, used), index=past_p.index)
        zt = pd.DataFrame(method.standardise(pools["this"], this_p, used), index=this_p.index)
        xq, xc = zp.loc[queries].to_numpy(float), zt.to_numpy(float)
        metric = method.metric
        if method.inner.learned:
            method.inner.fit(np.vstack([zp.loc[~zp.index.isin(held)].to_numpy(float),
                                        zt.loc[~zt.index.isin(held)].to_numpy(float)]))
            metric = "euclidean"
        eq, ec = method.inner.embed(xq), method.inner.embed(xc)
        ranks[test] = ranks_of_truth(harness._cross_rect(eq, ec, metric), truth)[test]
        if k > 0:
            this_q = ec[truth]
            overlap[test] = engine.jaccard_rows(engine.neighbours(eq, np.ones(eq.shape[1]), metric, k),
                                                engine.neighbours(this_q, np.ones(this_q.shape[1]), metric, k))[test]
    return {"queries": queries, "candidates": len(candidates), "features": used, "ranks": ranks, "overlap": overlap}


def _score_tuned(method, xq: np.ndarray, xc: np.ndarray, queries: pd.Index, candidates: pd.Index, truth: np.ndarray,
                 used: list[str], position: str, rng: np.random.Generator) -> dict:
    """A method that tunes its distance (the hybrid): per fold, tuned on the other folds' queries against
    candidates without the held-out players; only held-out queries are scored."""
    from ml.experiments.step2 import top_k
    fold = rng.permutation(len(queries)) % harness.FOLDS
    ranks, overlap = np.zeros(len(queries), int), np.full(len(queries), np.nan)
    k = min(harness.OVERLAP_K, len(queries) - 1)
    for f in range(harness.FOLDS):
        test = fold == f
        if not test.any():
            continue
        keep = np.ones(len(candidates), bool)
        keep[truth[test]] = False                        # held-out players leave the candidate pool too
        new_index = np.cumsum(keep) - 1
        setting = method.tune(xq[~test], xc[keep], new_index[truth[~test]])
        method.chosen.append({"position": position, "fold": f, "setting": setting})
        ranks[test] = ranks_of_truth(method.cross(xq, xc), truth)[test]
        if k > 0:
            this_q = xc[truth]
            overlap[test] = engine.jaccard_rows(top_k(method.cross(xq, xq), k),
                                                top_k(method.cross(this_q, this_q), k))[test]
    return {"queries": queries, "candidates": len(candidates), "features": used, "ranks": ranks, "overlap": overlap}


def summarise(method: str, position: str, ranks: np.ndarray, overlap: np.ndarray, pool_sizes: np.ndarray,
              candidates: int, features: list[str], rng: np.random.Generator,
              overlap_pools: np.ndarray | None = None) -> dict:
    """``overlap_pools``: per query, how many queries share his position (the overlap's pool). With few
    queries a top-10 list is nearly everyone, so the overlap is read against ``random_overlap``."""
    values = harness.player_values(ranks, overlap)
    pools = np.full(len(ranks), len(ranks)) if overlap_pools is None else np.asarray(overlap_pools)
    random_overlap = float(np.mean([engine.random_jaccard(int(n), min(harness.OVERLAP_K, int(n) - 1)) for n in pools]))
    return {"method": method, "position": position, "queries": int(len(ranks)), "candidates": int(candidates),
            "features": features,
            "recall": {k: float(values[f"r{k}"].mean()) for k in harness.K_VALUES},
            "mrr": float(values["mrr"].mean()), "overlap": float(np.nanmean(overlap)),
            "ci": {name: harness._bootstrap(v[~np.isnan(v)], rng) for name, v in values.items()},
            "random_recall": {k: float(np.mean(np.minimum(k, pool_sizes) / pool_sizes)) for k in harness.K_VALUES},
            "random_mrr": float(np.mean([harness.harmonic(int(n)) / n for n in pool_sizes])),
            "random_overlap": random_overlap,
            "ranks": ranks.tolist(), "overlaps": [float(x) for x in overlap]}


def club_groups(join_dates: pd.Series, season: str) -> pd.Series:
    """player_id -> "stayers" | "movers" | "mid-season movers" from the date he joined his current club;
    players without a join date are left out (unknown)."""
    start, end = SEASON_DATES[season]
    dates = pd.to_datetime(join_dates, errors="coerce", utc=True, format="mixed").dropna().dt.tz_convert(None)
    out = pd.Series("mid-season movers", index=dates.index)
    out[dates < pd.Timestamp(start)] = "stayers"
    out[dates > pd.Timestamp(end)] = "movers"
    return out


def join_dates(data: frames.MLData, database: Path, archive: Path) -> pd.Series:
    """player_id -> team_join_date, from the bootstrap file of the run the dataset was ingested from."""
    from backend.transformations.fpl_archive import read_run
    from ml.data.validate import _read_only, _source
    conn = _read_only(database)
    try:
        run_id, mapping = _source(conn, data.dataset["version"], data.dataset["latest_final_season_id"])
    finally:
        conn.close()
    elements = read_run(archive, run_id, only_keys=set()).of("bootstrap-static")[0].body["elements"]
    by_fpl = {int(e["id"]): e.get("team_join_date") for e in elements}
    return pd.Series({pid: by_fpl.get(fpl) for pid, fpl in mapping.items()}, dtype=object).dropna()


def score_setting(past: pd.DataFrame, this: pd.DataFrame, usable: list[str], past_minutes: float,
                  this_minutes: float, methods: list[Method], seed: int, groups: pd.Series | None = None,
                  halves: tuple[pd.DataFrame, pd.DataFrame] | None = None) -> list[dict]:
    """Every method at one setting: per position, ALL, and per club group when ``groups``
    (player_id -> label) is given. ``past`` and ``this``: per-90 frames (``this`` with a position column)."""
    out = []
    for method in methods:
        rng = np.random.default_rng(seed)
        parts = []
        for pos in harness.POSITIONS:
            cand = this.index[(this["position"] == pos) & (this["minutes"] >= this_minutes)]
            cand = cand[this.loc[cand, usable].notna().all(axis=1).to_numpy()].sort_values()
            past_pos = past.loc[past.index.intersection(this.index[this["position"] == pos])]
            past_pos = past_pos[(past_pos["minutes"] >= past_minutes) & past_pos[usable].notna().all(axis=1)]
            queries = cand.intersection(past_pos.index).sort_values()
            if len(queries) < 2:
                continue
            r = score(method, past_pos, this, queries, cand, usable, pos, rng, halves)
            sizes = np.full(len(queries), r["candidates"])
            out.append(summarise(method.name, pos, r["ranks"], r["overlap"], sizes, r["candidates"], r["features"], rng))
            parts.append((r, sizes, np.full(len(queries), len(queries))))
        if not parts:
            continue
        ids = np.concatenate([p[0]["queries"].to_numpy() for p in parts])
        ranks = np.concatenate([p[0]["ranks"] for p in parts])
        overlap = np.concatenate([p[0]["overlap"] for p in parts])
        sizes = np.concatenate([p[1] for p in parts])
        opools = np.concatenate([p[2] for p in parts])
        total = sum(p[0]["candidates"] for p in parts)
        out.append(summarise(method.name, "ALL", ranks, overlap, sizes, total, [], rng, opools))
        if groups is not None:
            labels = groups.reindex(ids).to_numpy()
            for label in GROUPS[1:]:
                mask = labels == label
                if mask.sum() >= 2:
                    out.append(summarise(method.name, label, ranks[mask], overlap[mask], sizes[mask], total, [], rng,
                                         opools[mask]))
    paired(out, seed)
    return out


def run_setting(data: frames.MLData, past_season: str, past_minutes: float, this_minutes: float,
                methods: list[Method], seed: int, groups: pd.Series | None = None) -> list[dict]:
    usable, _ = shared_statistics(data, past_season)
    ga, gb = harness.splits(list(data.final_gameweeks))["odd_even"]
    return score_setting(past_per90(data, past_season, usable), frames.per90(data, data.final_gameweeks), usable,
                         past_minutes, this_minutes, methods, seed, groups,
                         (frames.per90(data, ga), frames.per90(data, gb)))


def paired(results: list[dict], seed: int) -> None:
    """Adds each row's MRR difference from v1_exact on the same queries, with a bootstrap interval."""
    for r in results:
        base = next((b for b in results if b["method"] == "v1_exact" and b["position"] == r["position"]), None)
        if base is None:
            continue
        diff = (harness.player_values(np.array(r["ranks"]), np.array(r["overlaps"]))["mrr"]
                - harness.player_values(np.array(base["ranks"]), np.array(base["overlaps"]))["mrr"])
        r["mrr_vs_v1"] = {"difference": float(diff.mean()),
                          "ci": harness._bootstrap(diff, np.random.default_rng(seed), 2000)}


def group_counts(rows: list[dict]) -> dict:
    """How many queries fall in each club group (from v1_exact's rows)."""
    return {r["position"]: r["queries"] for r in rows if r["method"] == "v1_exact" and r["position"] in GROUPS}


def methods_for_crossseason() -> list[Method]:
    # League-wide scaling needs one pool across positions per season; the halves exam already found it
    # no better than within-position scaling (ML_EVAL_BASELINES.md section 4), so it is left out here.
    return [m for m in baselines() if m.scaling == "position"]


def markdown(payload: dict) -> str:
    k = lambda d, x: d.get(x, d.get(str(x)))  # noqa: E731
    lines = [f"# Cross-season exam {payload['run_id']}", "",
             f"Last season {payload['past_season']} ({payload['past_minutes']:.0f}+ minutes) → this season "
             f"(gameweeks 1–{payload['dataset']['latest_final_gameweek_number']}). Statistics used: "
             f"{len(payload['statistics_used'])}; left out: {payload['statistics_left_out'] or 'none'}. "
             f"Movers/stayers: {payload['movers_note']}", "",
             "| This season | Group | Queries | Method | R@1 | R@5 (95% CI) | R@10 | MRR (95% CI) | Overlap (95% CI) | MRR vs V1 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for t, rows in payload["settings"].items():
        for pos in (*harness.POSITIONS, *GROUPS):
            here = [r for r in rows if r["position"] == pos]
            if not here:
                continue
            r0 = here[0]
            lines.append(f"| {t}+ | {pos} | {r0['queries']} | *random* | {k(r0['random_recall'], 1):.2f} "
                         f"| {k(r0['random_recall'], 5):.2f} | {k(r0['random_recall'], 10):.2f} | {r0['random_mrr']:.2f} | {r0['random_overlap']:.2f} | |")
            for r in here:
                ci, d = r["ci"], r.get("mrr_vs_v1")
                cmp = "" if r["method"] == "v1_exact" or d is None else \
                    f"{d['difference']:+.2f} ({d['ci'][0]:+.2f} to {d['ci'][1]:+.2f})"
                lines.append(f"| | | | {r['method']} | {k(r['recall'], 1):.2f} "
                             f"| {k(r['recall'], 5):.2f} ({ci['r5'][0]:.2f}–{ci['r5'][1]:.2f}) | {k(r['recall'], 10):.2f} "
                             f"| {r['mrr']:.2f} ({ci['mrr'][0]:.2f}–{ci['mrr'][1]:.2f}) "
                             f"| {r['overlap']:.2f} ({ci['overlap'][0]:.2f}–{ci['overlap'][1]:.2f}) | {cmp} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.eval.crossseason", description=__doc__.splitlines()[0])
    ap.add_argument("--database", type=Path, default=frames.DEFAULT_DATABASE)
    ap.add_argument("--past-season", default="2025/26")
    ap.add_argument("--past-minutes", type=float, default=900)
    ap.add_argument("--this-minutes", type=float, nargs="*", default=[450, 900])
    ap.add_argument("--archive", type=Path, default=Path("data/raw/fpl"), help="raw archive, for join dates")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    data = frames.load(args.database)
    used, left_out = shared_statistics(data, args.past_season)
    groups = club_groups(join_dates(data, args.database, args.archive), args.past_season) if args.archive.exists() else None
    settings = {f"{t:.0f}": run_setting(data, args.past_season, args.past_minutes, t, methods_for_crossseason(),
                                        args.seed, groups) for t in args.this_minutes}
    payload = {"run_id": dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ"), "experiment": "cross-season",
               "dataset": data.dataset, "seed": args.seed, "past_season": args.past_season,
               "past_minutes": args.past_minutes, "statistics_used": used, "statistics_left_out": left_out,
               "movers_note": ("by team_join_date against last season's dates " + "–".join(SEASON_DATES[args.past_season])
                               if groups is not None else "unavailable: no raw archive for join dates"),
               "group_counts": {t: group_counts(rows) for t, rows in settings.items()},
               "settings": settings}
    RESULTS.mkdir(parents=True, exist_ok=True)
    stem = RESULTS / f"crossseason-{payload['run_id']}"
    stem.with_suffix(".json").write_text(json.dumps(payload, indent=2, default=str))
    text = markdown(payload)
    stem.with_suffix(".md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
