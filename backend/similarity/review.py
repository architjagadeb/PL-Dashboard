"""Local scouting review of the similarity service: roster, automated diagnostics, review sheets.

  uv run python -m backend.similarity.review roster
  uv run python -m backend.similarity.review diagnostics
  uv run python -m backend.similarity.review sheet --players 12,34,... [--min-minutes 450 --label experimental]

Everything is written under data/analysis/similarity-review/ (git-ignored; refused otherwise) and
nothing is overwritten. The diagnostics report evidence and patterns only; they do not judge the model.
Players from the Phase 5.4 review are kept out of the roster and refused in sheets, so judgments are
not coloured by remembered ratings. Rankings, configuration and confidence come unchanged from
backend.similarity.service.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.evaluation.workflow import WorkflowError, ensure_private
from backend.similarity import read_model
from backend.similarity.service import RANKED, similar_players
from backend.similarity.settings import SimilaritySettings

OUT_ROOT = Path("data/analysis/similarity-review")
PREVIOUS_REVIEW = Path("data/analysis/evaluation/dataset-3/selection/selection.csv")
RATINGS = ("useful", "plausible", "wrong", "unsure")
EXPLANATION_RATINGS = ("sensible", "uninformative", "misleading", "unsure")
CONFIDENCE_RATINGS = ("right", "wrong", "unsure")
EXPLAINED_RANKS = 3
DOMINANT_SHARE = 0.5


class ReviewError(RuntimeError):
    pass


def previous_review_players(path: Path = PREVIOUS_REVIEW) -> set[int]:
    """Query players of the Phase 5.4 review (read locally, never printed)."""
    return set(pd.read_csv(path)["player_id"].astype(int)) if path.exists() else set()


def _write(frame: pd.DataFrame, path: Path) -> Path:
    if path.exists():
        raise ReviewError(f"{path} already exists; nothing was overwritten")
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return path


# --- roster -------------------------------------------------------------------------------------

def roster(model, settings: SimilaritySettings, excluded: set[int]) -> pd.DataFrame:
    p = model.players
    p = p[p["position"].isin(POSITIONS) & (p["minutes"] >= settings.floor_min_minutes)]
    out = pd.DataFrame({
        "player_id": p.index, "name": p["name"], "club": p["club"], "position": p["position"],
        "minutes": p["minutes"].astype(int),
        "tier": ["validated (900+)" if m >= settings.validated_min_minutes else "experimental (450-899)"
                 for m in p["minutes"]],
        "left_league": p["lifecycle_status"] != "active",
        "goals_per90": p["goals_scored"].round(2), "assists_per90": p["assists"].round(2),
        "xg_per90": p["expected_goals"].round(2), "xa_per90": p["expected_assists"].round(2),
    })
    out = out[~out["player_id"].isin(excluded)]
    order = {pos: i for i, pos in enumerate(POSITIONS)}
    return out.sort_values(["tier", "position", "minutes"], key=lambda s: s.map(order) if s.name == "position"
                           else s, ascending=[False, True, False]).reset_index(drop=True)


# --- diagnostics --------------------------------------------------------------------------------

def _all_results(model, settings: SimilaritySettings) -> list:
    p = model.players
    ids = p.index[p["position"].isin(POSITIONS) & (p["minutes"] >= settings.min_minutes)]
    return [r for r in (similar_players(model, int(i), settings) for i in ids) if r.outcome == RANKED]


def pairs(results: list, model) -> pd.DataFrame:
    rows = []
    for r in results:
        for c in r.candidates:
            top = max(c.contributions, key=c.contributions.get)
            rows.append({"position": r.player["position"], "query_id": r.player["player_id"],
                         "query": r.player["name"], "rank": c.rank, "candidate_id": c.player_id,
                         "candidate": c.name, "distance": c.distance, "same_club": c.club == r.player["club"],
                         "top_feature": model.labels.get(top, top), "top_share": c.contributions[top],
                         "pool_others": int(r.pool["eligible"]) - 1,
                         "same_club_others": None})
    out = pd.DataFrame(rows)
    pool = model.players
    for (pos, q), idx in out.groupby(["position", "query_id"]).groups.items():
        eligible = set(out.loc[out["position"] == pos, "query_id"])
        club = pool.at[q, "club"]
        out.loc[idx, "same_club_others"] = sum(1 for i in eligible if i != q and pool.at[i, "club"] == club)
    return out


def hubs(pr: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for pos, g in pr.groupby("position"):
        queries = g.drop_duplicates("query_id")[["query_id", "query"]]
        counts = g["candidate_id"].value_counts()
        for qid, name in queries.itertuples(index=False):
            rows.append({"position": pos, "player_id": qid, "name": name, "appears_in_lists": int(counts.get(qid, 0)),
                         "lists_in_position": len(queries)})
    return pd.DataFrame(rows).sort_values(["position", "appears_in_lists"], ascending=[True, False])


def overlap(model, settings: SimilaritySettings) -> pd.DataFrame:
    low = replace(settings, min_minutes=settings.floor_min_minutes)
    rows = []
    for r in _all_results(model, settings):
        a = [c.player_id for c in r.candidates]
        lr = similar_players(model, r.player["player_id"], low)
        b = [c.player_id for c in lr.candidates]
        rows.append({"position": r.player["position"], "query_id": r.player["player_id"], "query": r.player["name"],
                     "jaccard_900_vs_450": len(set(a) & set(b)) / len(set(a) | set(b)),
                     "kept_from_900_list": len(set(a) & set(b)),
                     "under_900_in_450_list": sum(c.below_validated_minutes for c in lr.candidates), "k": len(a)})
    return pd.DataFrame(rows)


def summary(pr: pd.DataFrame, hb: pd.DataFrame, ov: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for pos in POSITIONS:
        g, h, o = pr[pr["position"] == pos], hb[hb["position"] == pos], ov[ov["position"] == pos]
        if g.empty:
            continue
        k = int(g["rank"].max())
        dom = g[g["top_share"] > DOMINANT_SHARE]
        first, last = g[g["rank"] == 1]["distance"], g[g["rank"] == k]["distance"]
        expected_same = (g.drop_duplicates("query_id")["same_club_others"].astype(float)
                         / g.drop_duplicates("query_id")["pool_others"]).mean()
        top_hub = h.iloc[0]
        rows.append({
            "position": pos, "queries": g["query_id"].nunique(), "k": k,
            "pairs_one_feature_over_half": f"{len(dom)} of {len(g)} ({len(dom) / len(g):.0%})",
            "most_often_dominant": "; ".join(f"{f} {n}" for f, n in dom["top_feature"].value_counts().head(3).items()),
            "most_listed_player": f"{top_hub['name']} in {top_hub['appears_in_lists']} lists (average {k})",
            "never_listed": f"{int((h['appears_in_lists'] == 0).sum())} of {len(h)}",
            "same_club_share": f"{g['same_club'].mean():.1%} (random pick: {expected_same:.1%})",
            "nearest_distance_median_p10_p90": f"{first.median():.2f} ({first.quantile(.1):.2f}-{first.quantile(.9):.2f})",
            "kth_distance_median": f"{last.median():.2f}",
            "overlap_900_vs_450_median": f"{o['jaccard_900_vs_450'].median():.2f}" if len(o) else "",
            "kept_from_900_list_median": f"{o['kept_from_900_list'].median():.0f} of {k}" if len(o) else "",
        })
    return pd.DataFrame(rows)


def diagnostics(model, settings: SimilaritySettings) -> dict[str, pd.DataFrame]:
    pr = pairs(_all_results(model, settings), model)
    hb = hubs(pr)
    ov = overlap(model, settings)
    return {"summary": summary(pr, hb, ov), "pairs": pr, "hubs": hb, "overlap_900_vs_450": ov}


# --- review sheet -------------------------------------------------------------------------------

def sheet(model, settings: SimilaritySettings, player_ids: list[int], excluded: set[int]) -> dict[str, pd.DataFrame]:
    clash = sorted(set(player_ids) & excluded)
    if clash:
        raise ReviewError(f"{len(clash)} chosen player(s) were query players in the Phase 5.4 review")
    if len(set(player_ids)) != len(player_ids):
        raise ReviewError("a player is listed twice")
    candidates, queries = [], []
    for pid in player_ids:
        r = similar_players(model, pid, settings)
        if r.outcome != RANKED:
            raise ReviewError(f"player {pid} gets no list at {settings.min_minutes}+ minutes: {r.reasons[0]}")
        base = {"query_id": pid, "query": r.player["name"], "query_club": r.player["club"],
                "position": r.player["position"], "query_minutes": r.player["minutes"],
                "min_minutes": settings.min_minutes, "configuration_status": r.configuration_status,
                "confidence": r.confidence}
        queries.append({**base, "confidence_reasons": " | ".join(r.reasons), "expected_missing_1": "",
                        "expected_missing_2": "", "confidence_label (right/wrong/unsure)": "", "notes": ""})
        for c in r.candidates:
            candidates.append({**base, "rank": c.rank, "candidate_id": c.player_id, "candidate": c.name,
                               "club": c.club, "minutes": c.minutes,
                               "under_validated_minutes": c.below_validated_minutes, "distance": round(c.distance, 2),
                               "matches_on": " | ".join(c.matches_on), "differs_on": " | ".join(c.differs_on),
                               "rating (useful/plausible/wrong/unsure)": "",
                               "explanation (sensible/uninformative/misleading/unsure)":
                                   "" if c.rank <= EXPLAINED_RANKS else "n/a",
                               "notes": ""})
    return {"candidates": pd.DataFrame(candidates), "queries": pd.DataFrame(queries)}


# --- CLI ----------------------------------------------------------------------------------------

def _print_roster(r: pd.DataFrame) -> None:
    for (tier, pos), g in r.groupby(["tier", "position"], sort=False):
        print(f"\n{pos}, {tier}: {len(g)} players")
        print(g.drop(columns=["tier", "position"]).to_string(index=False))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m backend.similarity.review")
    ap.add_argument("command", choices=["roster", "diagnostics", "sheet"])
    ap.add_argument("--players", help="sheet: comma-separated player IDs")
    ap.add_argument("--min-minutes", type=int, help="sheet: threshold (default 900; 450 for the experimental test)")
    ap.add_argument("--label", default="main", help="sheet: name of the sheet, e.g. main or experimental")
    ap.add_argument("--database", type=Path, default=read_model.DEFAULT_DATABASE)
    ap.add_argument("--out", type=Path, default=OUT_ROOT)
    args = ap.parse_args(argv)
    settings = SimilaritySettings()
    if args.min_minutes is not None:
        settings = replace(settings, min_minutes=args.min_minutes)
    try:
        model = read_model.load(args.database)
        out = args.out / f"dataset-{model.dataset['version']}"
        ensure_private(out)
        excluded = previous_review_players()
        if args.command == "roster":
            r = roster(model, settings, excluded)
            path = _write(r, out / "roster.csv")
            print(f"Roster written to {path} ({len(r)} players; {len(excluded)} Phase 5.4 query players left out)")
            _print_roster(r[r["tier"] == "validated (900+)"])
        elif args.command == "diagnostics":
            d = diagnostics(model, settings)
            for name, frame in d.items():
                _write(frame, out / "diagnostics" / f"{name}.csv")
            print("Evidence only: these figures describe patterns and do not judge the model.\n")
            print(d["summary"].set_index("position").T.to_string())
            print(f"\nDetails written to {out / 'diagnostics'}")
        else:
            if not args.players:
                raise ReviewError("sheet needs --players")
            ids = [int(x) for x in args.players.split(",") if x.strip()]
            s = sheet(model, settings, ids, excluded)
            for name, frame in s.items():
                _write(frame, out / "sheets" / f"{args.label}-{name}.csv")
            print(f"Sheets written to {out / 'sheets'}: {len(ids)} players, {len(s['candidates'])} candidate rows")
    except (FileNotFoundError, read_model.ReadModelError, WorkflowError, ReviewError, ValueError) as e:
        print(f"Review problem: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
