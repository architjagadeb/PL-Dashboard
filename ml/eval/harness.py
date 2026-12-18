"""Self-retrieval harness (ML_ROADMAP section 4): does a method find a player as his own closest match
when his profile is built from two separate halves of his gameweeks?

For each split (odd/even gameweeks, first/second half) and each position:
1. qualified players: at least ``min_minutes`` in BOTH halves, and no missing per-90 value in either;
2. features: the method's list, minus any with no variation in either half (dropped and recorded);
3. scaling within each half (position pool, or the whole league), as the method says;
4. distances from every half-A profile to every half-B profile (V1's engine), and the reverse;
5. the rank of the true player among the half-B candidates. Ties count against the method: a
   candidate at exactly the same distance ranks ahead of the true player.

Metrics, per position and overall (overall pools the queries; retrieval is always within position):
recall@1, @5, @10, mean reciprocal rank (MRR), and top-10 overlap (Jaccard of a player's 10 nearest
other players in half A and in half B, the Phase 5.3 stability measure). Random expectations:
recall@k = k/n and MRR = H(n)/n for n candidates.

Leakage rule: a learned method is fitted, fold by fold, on the training players' rows only, and
scored only on the held-out players' queries. The method never receives a held-out player's row.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from analysis.similarity import engine
from ml.eval.methods import Method

POSITIONS = ("GKP", "DEF", "MID", "FWD")
PRODUCT_K = {"GKP": 5, "DEF": 10, "MID": 10, "FWD": 5}   # V1's list lengths, for list stability
K_VALUES = (1, 5, 10)
OVERLAP_K = 10
FOLDS = 5


@dataclass
class Scores:
    method: str
    split: str
    position: str
    players: int
    features: list[str]
    dropped: list[str]
    recall: dict[int, float]
    mrr: float
    overlap: float
    stability: float          # Jaccard of the product-length list (5 or 10) between halves, as Phase 5.3
    random_recall: dict[int, float]
    random_mrr: float
    recall1_ci: tuple[float, float] = (np.nan, np.nan)
    mrr_ci: tuple[float, float] = (np.nan, np.nan)
    ci: dict = field(default_factory=dict)            # metric -> 95% bootstrap interval over players
    ranks: list[int] = field(default_factory=list, repr=False)
    overlaps: list[float] = field(default_factory=list, repr=False)  # per player, top-10 Jaccard

    def as_dict(self) -> dict:
        d = asdict(self)
        d.pop("ranks")
        d.pop("overlaps")
        return d


def splits(gameweeks: list[int]) -> dict[str, tuple[list[int], list[int]]]:
    gws = sorted(gameweeks)
    mid = (len(gws) + 1) // 2
    return {"odd_even": ([g for g in gws if g % 2 == 1], [g for g in gws if g % 2 == 0]),
            "first_second": (gws[:mid], gws[mid:])}


def qualify(a: pd.DataFrame, b: pd.DataFrame, features: list[str],
            min_minutes: float | tuple[float, float]) -> tuple[pd.Index, int]:
    """Players with the minimum minutes in both halves (one value, or one per half) and every feature
    present in both. Also returns how many otherwise-qualified players were left out for a missing value."""
    min_a, min_b = min_minutes if isinstance(min_minutes, tuple) else (min_minutes, min_minutes)
    both = a.index[a["minutes"] >= min_a].intersection(b.index[b["minutes"] >= min_b])
    complete = both[a.loc[both, features].notna().all(axis=1).to_numpy() & b.loc[both, features].notna().all(axis=1).to_numpy()]
    return complete.sort_values(), len(both) - len(complete)


def _zscore(frame: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    out, _ = engine.normalise(frame, features, "zscore")
    return out


def _cross(xa: np.ndarray, xb: np.ndarray, metric: str) -> np.ndarray:
    """n × n distances from each half-A row to each half-B row, by V1's engine."""
    n = len(xa)
    d = engine.distances(np.vstack([xa, xb]), np.ones(xa.shape[1]), metric)
    return d[:n, n:]


def _cross_rect(xq: np.ndarray, xc: np.ndarray, metric: str) -> np.ndarray:
    """q × c distances from query rows to candidate rows (different counts), by V1's engine."""
    q = len(xq)
    d = engine.distances(np.vstack([xq, xc]), np.ones(xq.shape[1]), metric)
    return d[:q, q:]


def ranks_of_self(d: np.ndarray) -> np.ndarray:
    """1-based rank of the diagonal in each row; ties count against."""
    diag = np.diag(d)[:, None]
    ahead = (d < diag) | ((d == diag) & ~np.eye(len(d), dtype=bool))
    return 1 + ahead.sum(axis=1)


def _within_top(x: np.ndarray, metric: str, k: int) -> np.ndarray:
    return engine.neighbours(x, np.ones(x.shape[1]), metric, k)


def harmonic(n: int) -> float:
    return float(np.sum(1.0 / np.arange(1, n + 1)))


def _bootstrap(values: np.ndarray, rng: np.random.Generator, reps: int = 1000) -> tuple[float, float]:
    if len(values) < 2:
        return (np.nan, np.nan)
    idx = rng.integers(0, len(values), size=(reps, len(values)))
    means = values[idx].mean(axis=1)
    return (float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975)))


def score_position(method: Method, a: pd.DataFrame, b: pd.DataFrame, usable: list[str], position: str,
                   players: pd.Index, scaled_league: tuple[pd.DataFrame, pd.DataFrame] | None,
                   rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, float, list[str], list[str]]:
    """Ranks of self, shape (2, n): row 0 is A→B and row 1 is B→A; the top-10 overlap per player; and
    the mean list stability at the product's list length."""
    wanted = method.feature_list(position, usable)
    pa, pb = a.loc[players, wanted], b.loc[players, wanted]
    if method.scaling == "league":
        za, zb = scaled_league[0].loc[players], scaled_league[1].loc[players]
    else:
        za, zb = _zscore(pa, wanted), _zscore(pb, wanted)
    used = [f for f in wanted if f in za.columns and f in zb.columns]
    dropped = [f for f in wanted if f not in used]
    xa, xb = za[used].to_numpy(float), zb[used].to_numpy(float)

    n = len(players)
    if getattr(method, "shrinks", False):
        return _score_shrunk(method, a, b, players, used, dropped, position, rng)
    if getattr(method, "tunes_distance", False):
        return _score_tuned(method, xa, xb, used, dropped, position, rng)
    if not method.learned:
        ea, eb = method.embed(xa), method.embed(xb)
        ranks = np.vstack([ranks_of_self(_cross(ea, eb, method.metric)),
                           ranks_of_self(_cross(eb, ea, method.metric))])
    else:
        # Leakage rule: fit on training players' rows only; score only held-out players' queries.
        fold = rng.permutation(n) % FOLDS
        r_ab, r_ba = np.zeros(n, int), np.zeros(n, int)
        for f in range(FOLDS):
            test = fold == f
            method.fit(np.vstack([xa[~test], xb[~test]]))
            ea, eb = method.embed(xa), method.embed(xb)
            r_ab[test] = ranks_of_self(_cross(ea, eb, "euclidean"))[test]
            r_ba[test] = ranks_of_self(_cross(eb, ea, "euclidean"))[test]
        ranks = np.vstack([r_ab, r_ba])
        method.fit(np.vstack([xa, xb]))  # for the overlap measure only (no identity is used)
        ea, eb = method.embed(xa), method.embed(xb)

    def jaccard(k: int) -> np.ndarray:
        k = min(k, n - 1)
        if k <= 0:
            return np.full(n, np.nan)
        return engine.jaccard_rows(_within_top(ea, method.metric, k), _within_top(eb, method.metric, k))
    return ranks, jaccard(OVERLAP_K), float(np.nanmean(jaccard(PRODUCT_K[position]))), used, dropped


def _score_shrunk(method, a: pd.DataFrame, b: pd.DataFrame, players: pd.Index, used: list[str], dropped: list[str],
                  position: str, rng: np.random.Generator):
    """A shrinkage method (ml.experiments.shrinkage), under the leakage rule: for each fold the noise,
    the prior, the strength (and PCA, if inner) are fitted on the other folds' players; ranks, overlap
    and stability are taken for the held-out players only, from that fold's profiles."""
    n = len(players)
    pa, pb = a.loc[players, used + ["minutes"]], b.loc[players, used + ["minutes"]]
    fold = rng.permutation(n) % FOLDS
    r_ab, r_ba = np.zeros(n, int), np.zeros(n, int)
    overlap, stability = np.full(n, np.nan), np.full(n, np.nan)
    for f in range(FOLDS):
        test = fold == f
        train = players[~test]
        fitted = method.fit_halves(pa, pb, used, train)
        pools, _ = method.apply({"a": pa, "b": pb}, {"a": train, "b": train}, used, fitted.s2, fitted.setting)
        method.chosen.append({"position": position, "fold": f, "setting": fitted.setting})
        xa = method.standardise(pools["a"], pa, used)   # V1's scale: the observed pool's mean and SD
        xb = method.standardise(pools["b"], pb, used)
        metric = method.metric
        if method.inner.learned:
            method.inner.fit(np.vstack([xa[~test], xb[~test]]))
            metric = "euclidean"
        ea, eb = method.inner.embed(xa), method.inner.embed(xb)
        r_ab[test] = ranks_of_self(_cross(ea, eb, metric))[test]
        r_ba[test] = ranks_of_self(_cross(eb, ea, metric))[test]
        for k, store in ((OVERLAP_K, overlap), (PRODUCT_K[position], stability)):
            k = min(k, n - 1)
            if k > 0:
                store[test] = engine.jaccard_rows(_within_top(ea, metric, k), _within_top(eb, metric, k))[test]
    return np.vstack([r_ab, r_ba]), overlap, float(np.nanmean(stability)), used, dropped


def _score_tuned(method, xa: np.ndarray, xb: np.ndarray, used: list[str], dropped: list[str], position: str,
                 rng: np.random.Generator):
    """A method that tunes its own distance (ml.experiments.step2.HybridMethod), under the leakage rule:
    per fold it is tuned on the other folds' players only, and only the held-out players are scored."""
    from ml.experiments.step2 import top_k
    n = len(xa)
    fold = rng.permutation(n) % FOLDS
    r_ab, r_ba = np.zeros(n, int), np.zeros(n, int)
    overlap, stability = np.full(n, np.nan), np.full(n, np.nan)
    for f in range(FOLDS):
        test = fold == f
        method.chosen.append({"position": position, "fold": f, "setting": method.tune_halves(xa[~test], xb[~test])})
        d = method.cross(xa, xb)
        r_ab[test] = ranks_of_self(d)[test]
        r_ba[test] = ranks_of_self(d.T)[test]
        daa, dbb = method.cross(xa, xa), method.cross(xb, xb)
        for k, store in ((OVERLAP_K, overlap), (PRODUCT_K[position], stability)):
            k = min(k, n - 1)
            if k > 0:
                store[test] = engine.jaccard_rows(top_k(daa, k), top_k(dbb, k))[test]
    return np.vstack([r_ab, r_ba]), overlap, float(np.nanmean(stability)), used, dropped


def evaluate(method: Method, a: pd.DataFrame, b: pd.DataFrame, usable: list[str], split: str,
             min_minutes: float | tuple[float, float], seed: int) -> list[Scores]:
    """Scores per position plus 'ALL'. ``a`` and ``b``: per-90 frames (index player_id; columns
    minutes, position and the statistics) for the two halves."""
    rng = np.random.default_rng(seed)
    qualified = {}
    for pos in POSITIONS:
        sub_a, sub_b = a[a["position"] == pos], b[b["position"] == pos]
        qualified[pos] = qualify(sub_a, sub_b, usable, min_minutes)[0]
    league = None
    if method.scaling == "league":
        everyone = pd.Index(np.concatenate([q.to_numpy() for q in qualified.values()]))
        league = (_zscore(a.loc[everyone], usable), _zscore(b.loc[everyone], usable))
    out, all_ranks, all_n, all_overlaps, stabilities = [], [], [], [], []
    for pos in POSITIONS:
        players = qualified[pos]
        n = len(players)
        if n < 2:
            continue
        ranks, overlap, stability, used, dropped = score_position(method, a, b, usable, pos, players, league, rng)
        out.append(_scores(method.name, split, pos, n, used, dropped, ranks, overlap, stability, [n] * n, rng))
        all_ranks.append(ranks)
        all_n += [n] * n
        all_overlaps.append(overlap)
        stabilities.append((stability, n))
    if all_ranks:
        ranks = np.hstack(all_ranks)
        overlap = np.concatenate(all_overlaps)
        stability = sum(o * n for o, n in stabilities) / sum(n for _, n in stabilities)
        out.append(_scores(method.name, split, "ALL", sum(s.players for s in out), [], [], ranks, overlap,
                           stability, all_n, rng))
    return out


def _scores(method, split, pos, players, used, dropped, ranks, overlap, stability, pool_sizes, rng) -> Scores:
    """``ranks``: (2, players), both directions. Each player is one unit for the bootstrap interval:
    his two directions are averaged, so they are not counted as independent."""
    sizes = np.array(pool_sizes)
    recall = {k: float(np.mean(ranks <= k)) for k in K_VALUES}
    per_player = player_values(ranks, overlap)
    ci = {name: _bootstrap(v[~np.isnan(v)], rng) for name, v in per_player.items()}
    random_recall = {k: float(np.mean(np.minimum(k, sizes) / sizes)) for k in K_VALUES}
    random_mrr = float(np.mean([harmonic(n) / n for n in sizes]))
    return Scores(method, split, pos, players, used, dropped, recall, float(np.mean(1 / ranks)),
                  float(np.nanmean(overlap)), stability, random_recall, random_mrr, ci["r1"], ci["mrr"], ci,
                  ranks.ravel().tolist(), [float(x) for x in overlap])


def player_values(ranks: np.ndarray, overlap: np.ndarray) -> dict[str, np.ndarray]:
    """One value per player for each metric (ranks: (directions, players)); the unit of the bootstrap."""
    ranks = np.atleast_2d(ranks)
    out = {f"r{k}": (ranks <= k).mean(axis=0).astype(float) for k in K_VALUES}
    out["mrr"] = (1 / ranks).mean(axis=0)
    out["overlap"] = np.asarray(overlap, float)
    return out


def paired_difference(ranks: list[int], baseline_ranks: list[int], seed: int, reps: int = 2000) -> dict:
    """MRR of a method minus MRR of the baseline on the SAME players (both directions averaged per
    player), with a bootstrap 95% interval over players. An interval above 0 means the method finds
    players' own profiles more reliably than the baseline on this data."""
    a = (1 / np.asarray(ranks, float).reshape(2, -1)).mean(axis=0)
    b = (1 / np.asarray(baseline_ranks, float).reshape(2, -1)).mean(axis=0)
    diff = a - b
    lo, hi = _bootstrap(diff, np.random.default_rng(seed), reps)
    return {"mrr_difference": float(diff.mean()), "ci": (lo, hi), "players": len(diff)}
