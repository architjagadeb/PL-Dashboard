"""EXPERIMENTAL variants of the similarity service, each isolated and compared with the frozen baseline.

  uv run python -m backend.similarity.experiments ablation        # 1: B0 without raw goals and assists
  uv run python -m backend.similarity.experiments roles-template  # 2: blank role-tag sheet (owner fills it)
  uv run python -m backend.similarity.experiments roles --tags FILE
  uv run python -m backend.similarity.experiments distance        # 3: distance-based warnings

Nothing here changes the baseline: the service and SimilaritySettings are used as they are, and a variant
is only ever a modified COPY of the settings (dataclasses.replace) or a filter applied after the baseline
ranking. No variant is part of V1. Outputs go under data/analysis/similarity-review/ (git-ignored),
never overwritten.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.evaluation.workflow import WorkflowError, ensure_private
from backend.similarity import read_model
from backend.similarity.review import OUT_ROOT, ReviewError, _write
from backend.similarity.service import RANKED, similar_players
from backend.similarity.settings import SimilaritySettings

SHEETS = Path("data/analysis/similarity-review/dataset-3/sheets")
FILLED = SHEETS / "main-candidates.filled.csv"
QUERIES = SHEETS / "main-queries.filled.csv"


def reviewed(path: Path = QUERIES) -> dict[str, int]:
    """The owner's reviewed query players, read from the local (git-ignored) review sheet."""
    if not path.exists():
        return {}
    q = pd.read_csv(path, keep_default_na=False)
    return {str(r["query"]): int(r["query_id"]) for _, r in q.iterrows()}
RATING = "rating (useful/plausible/wrong/unsure)"

# --- 1. feature ablation ------------------------------------------------------------------------

ABLATED = ("goals_scored", "assists")


def ablation_settings(base: SimilaritySettings = SimilaritySettings()) -> SimilaritySettings:
    """B0 minus raw goals and assists (xG and xA kept). A copy; the baseline settings are unchanged."""
    return replace(base, name="experiment-b0-no-raw-goals-assists",
                   features={p: tuple(f for f in fs if f not in ABLATED) for p, fs in base.features.items()})


def _ranked_ids(model, settings, positions=POSITIONS) -> dict[int, list[int]]:
    p = model.players
    ids = p.index[p["position"].isin(positions) & (p["minutes"] >= settings.min_minutes)]
    out = {}
    for i in ids:
        r = similar_players(model, int(i), settings)
        if r.outcome == RANKED:
            out[int(i)] = [c.player_id for c in r.candidates]
    return out


def compare(model, base: SimilaritySettings, variant: SimilaritySettings) -> pd.DataFrame:
    """Per query player: overlap of the baseline and variant lists (same K, same pool)."""
    a, b = _ranked_ids(model, base), _ranked_ids(model, variant)
    rows = []
    for q in sorted(set(a) & set(b)):
        x, y = a[q], b[q]
        rows.append({"position": model.players.at[q, "position"], "query_id": q, "query": model.players.at[q, "name"],
                     "k": len(x), "kept": len(set(x) & set(y)), "jaccard": len(set(x) & set(y)) / len(set(x) | set(y)),
                     "same_top1": x[0] == y[0]})
    return pd.DataFrame(rows)


def ratings(path: Path = FILLED) -> dict[tuple[int, int], str]:
    if not path.exists():
        return {}
    f = pd.read_csv(path, keep_default_na=False)
    return {(int(r.query_id), int(r.candidate_id)): r[RATING] for _, r in f.iterrows()}


def reviewed_detail(model, base, variant, rated: dict) -> pd.DataFrame:
    """For each reviewed query: every candidate in either list, with its rank in each and the owner's rating."""
    rows = []
    for name, q in reviewed().items():
        rb, rv = similar_players(model, q, base), similar_players(model, q, variant)
        full = {c.player_id: c for c in similar_players(model, q, variant, k=10_000).candidates}
        bfull = {c.player_id: c for c in similar_players(model, q, base, k=10_000).candidates}
        ib, iv = [c.player_id for c in rb.candidates], [c.player_id for c in rv.candidates]
        for cid in dict.fromkeys(ib + iv):
            c = full[cid]
            top = max(c.contributions, key=c.contributions.get)
            rows.append({"query": name, "candidate": c.name, "baseline_rank": bfull[cid].rank,
                         "variant_rank": c.rank, "in_baseline": cid in ib, "in_variant": cid in iv,
                         "owner_rating": rated.get((q, cid), "not rated"),
                         "baseline_distance": round(bfull[cid].distance, 2), "variant_distance": round(c.distance, 2),
                         "variant_top_feature": f"{model.labels.get(top, top)} {c.contributions[top]:.0%}"})
    return pd.DataFrame(rows)


# --- 2. role-aware filtering --------------------------------------------------------------------

ROLES = {"DEF": ("CB", "FB", "WB"), "MID": ("DM", "CM", "AM", "WM"), "FWD": ("ST", "WF", "SS")}
# Which roles may be compared (EXPERIMENTAL; the owner may change it). Symmetric; each role is compatible
# with itself. A hybrid player (two tags) is compatible with anything compatible with either tag.
COMPATIBLE = {("FB", "WB"), ("DM", "CM"), ("CM", "AM"), ("AM", "WM"), ("ST", "SS"), ("WF", "SS")}


def compatible(a: set[str], b: set[str], pairs=COMPATIBLE) -> bool:
    return any(x == y or (x, y) in pairs or (y, x) in pairs for x in a for y in b)


def role_template(model, settings, queries: list[int], depth: int = 20) -> pd.DataFrame:
    """Players to tag: each outfield reviewed query and its baseline top `depth`. Role columns are blank."""
    rows, seen = [], {}
    for q in queries:
        r = similar_players(model, q, settings, k=depth)
        for pid, why in [(q, "query")] + [(c.player_id, f"rank {c.rank} for {r.player['name']}") for c in r.candidates]:
            seen.setdefault(pid, []).append(why)
    p = model.players
    for pid, why in seen.items():
        rows.append({"player_id": pid, "name": p.at[pid, "name"], "club": p.at[pid, "club"],
                     "position": p.at[pid, "position"], "minutes": int(p.at[pid, "minutes"]),
                     "allowed_roles": "/".join(ROLES[p.at[pid, "position"]]), "included_because": "; ".join(why),
                     "primary_role": "", "secondary_role": "", "certainty (sure/unsure)": "", "basis_or_notes": ""})
    return pd.DataFrame(rows).sort_values(["position", "name"]).reset_index(drop=True)


def read_tags(path: Path, model) -> dict[int, set[str]]:
    t = pd.read_csv(path, keep_default_na=False)
    tags = {}
    for _, r in t.iterrows():
        if not r["primary_role"]:
            continue
        roles = {r["primary_role"]} | ({r["secondary_role"]} if r["secondary_role"] else set())
        allowed = ROLES[model.players.at[int(r["player_id"]), "position"]]
        if not roles <= set(allowed):
            raise ReviewError(f"{r['name']}: roles {sorted(roles)} are not among {allowed}")
        tags[int(r["player_id"])] = roles
    return tags


def role_filtered(model, query: int, settings, tags: dict[int, set[str]], pairs=COMPATIBLE) -> dict:
    """Baseline ranking (same pool, same scaling), keeping only role-compatible TAGGED candidates.
    Untagged candidates are skipped and counted, never assumed compatible."""
    base = similar_players(model, query, settings)
    k = len(base.candidates)
    if query not in tags:
        return {"status": "query not tagged", "candidates": [], "skipped_untagged": 0}
    kept, untagged, incompatible = [], 0, 0
    for c in similar_players(model, query, settings, k=10_000).candidates:
        if c.player_id not in tags:
            untagged += 1
        elif compatible(tags[query], tags[c.player_id], pairs):
            kept.append(c)
            if len(kept) == k:
                break
        else:
            incompatible += 1
    return {"status": "ok" if len(kept) == k else f"only {len(kept)} compatible tagged candidates",
            "candidates": kept, "skipped_untagged": untagged, "skipped_incompatible": incompatible}


# --- 3. distance warnings -----------------------------------------------------------------------

def nearest_distances(model, settings) -> pd.DataFrame:
    p = model.players
    rows = []
    for i in p.index[p["position"].isin(POSITIONS) & (p["minutes"] >= settings.min_minutes)]:
        r = similar_players(model, int(i), settings)
        if r.outcome == RANKED:
            rows.append({"position": r.player["position"], "query_id": int(i), "query": r.player["name"],
                         "nearest": r.candidates[0].distance, "kth": r.candidates[-1].distance,
                         "mean_list": float(np.mean([c.distance for c in r.candidates]))})
    d = pd.DataFrame(rows)
    d["nearest_pct_in_position"] = d.groupby("position")["nearest"].rank(pct=True)
    return d


def thresholds(d: pd.DataFrame, quantiles=(0.75, 0.9)) -> pd.DataFrame:
    rows = []
    for pos, g in d.groupby("position"):
        row = {"position": pos, "players": len(g), "nearest_median": round(g["nearest"].median(), 2)}
        for q in quantiles:
            t = g["nearest"].quantile(q)
            row[f"p{int(q * 100)}"] = round(t, 2)
            row[f"flagged_at_p{int(q * 100)}"] = int((g["nearest"] > t).sum())
        rows.append(row)
    return pd.DataFrame(rows).set_index("position").loc[[p for p in POSITIONS if p in set(d["position"])]].reset_index()


# --- CLI ----------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m backend.similarity.experiments")
    ap.add_argument("command", choices=["ablation", "roles-template", "roles", "distance"])
    ap.add_argument("--tags", type=Path, help="roles: the filled role-tag sheet")
    ap.add_argument("--database", type=Path, default=read_model.DEFAULT_DATABASE)
    ap.add_argument("--out", type=Path, default=OUT_ROOT)
    args = ap.parse_args(argv)
    base = SimilaritySettings()
    try:
        model = read_model.load(args.database)
        out = args.out / f"dataset-{model.dataset['version']}" / "experiments"
        ensure_private(out)
        if args.command == "ablation":
            variant = ablation_settings(base)
            cmp, detail = compare(model, base, variant), reviewed_detail(model, base, variant, ratings())
            _write(cmp, out / "ablation" / "overlap.csv")
            _write(detail, out / "ablation" / "reviewed.csv")
            print(cmp.groupby("position").agg(queries=("query_id", "size"), median_kept=("kept", "median"),
                                              median_jaccard=("jaccard", "median"), same_top1=("same_top1", "mean")))
        elif args.command == "roles-template":
            outfield = [q for q in reviewed().values() if model.players.at[q, "position"] != "GKP"]
            t = role_template(model, base, outfield)
            _write(t, out / "roles" / "role-tags.csv")
            print(f"Role-tag sheet: {len(t)} players ({t['position'].value_counts().to_dict()}); roles left blank")
        elif args.command == "roles":
            if not args.tags:
                raise ReviewError("roles needs --tags")
            tags = read_tags(args.tags, model)
            rows = []
            for name, q in reviewed().items():
                if model.players.at[q, "position"] == "GKP":
                    continue
                r = role_filtered(model, q, base, tags)
                for rank, c in enumerate(r["candidates"], 1):
                    rows.append({"query": name, "rank": rank, "baseline_rank": c.rank, "candidate": c.name,
                                 "distance": round(c.distance, 2), "status": r["status"],
                                 "skipped_untagged": r["skipped_untagged"]})
            _write(pd.DataFrame(rows), out / "roles" / "results.csv")
            print(pd.DataFrame(rows).to_string(index=False))
        else:
            d = nearest_distances(model, base)
            _write(d, out / "distance" / "nearest.csv")
            _write(thresholds(d), out / "distance" / "thresholds.csv")
            print(thresholds(d).to_string(index=False))
    except (FileNotFoundError, read_model.ReadModelError, WorkflowError, ReviewError, ValueError, KeyError) as e:
        print(f"Experiment problem: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
