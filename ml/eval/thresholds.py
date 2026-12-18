"""Threshold experiment (ML_ROADMAP Stage 3): how profile quality and coverage change with the
product's season-minutes threshold. V1 and the app are not changed: this only scores.

Thresholds (season minutes):
- fixed: 450 and 900 (900 is V1's validated threshold; 450 its floor);
- automatic: ``share`` × 90 × final gameweeks so far (default 30%; 405 at gameweek 15), so the bar
  rises with the season instead of being fixed.

For a season threshold T, a player is covered by the product if his season minutes are at least T.
In the harness, each half's profile must come from a fair share of T: at least T × (gameweeks in the
half ÷ all final gameweeks). Quality is self-retrieval (recall, MRR) and list stability (the
Jaccard overlap of each player's product-length list, 5 or 10, between the halves: Phase 5.3's measure).

    uv run python -m ml.eval.thresholds [--share 0.3] [--fixed 450 900]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from ml.data import frames
from ml.eval import harness
from ml.eval.__main__ import RESULTS, SEED
from ml.eval.methods import baselines

POSITIONS = (*harness.POSITIONS, "ALL")


def automatic(share: float, gameweeks: int) -> float:
    return share * 90 * gameweeks


def coverage(season: pd.DataFrame, threshold: float) -> dict[str, int]:
    pool = season[season["minutes"] >= threshold]
    out = {p: int((pool["position"] == p).sum()) for p in harness.POSITIONS}
    out["ALL"] = int(len(pool))
    return out


def run(data: frames.MLData, thresholds: dict[str, float], seed: int, methods=None) -> dict:
    """``methods``: the methods to score (default: the baselines); v1_exact must be among them."""
    methods = methods if methods is not None else baselines()
    usable = list(data.rate_codes)
    season = frames.per90(data, data.final_gameweeks)
    total = len(data.final_gameweeks)
    out = {"thresholds": thresholds, "coverage": {}, "scores": [], "paired_vs_v1": []}
    for label, t in thresholds.items():
        out["coverage"][label] = coverage(season, t)
    for split, (ga, gb) in harness.splits(list(data.final_gameweeks)).items():
        a, b = frames.per90(data, ga), frames.per90(data, gb)
        for label, t in thresholds.items():
            per_half = (t * len(ga) / total, t * len(gb) / total)
            scored = {m.name: harness.evaluate(m, a, b, usable, split, per_half, seed) for m in methods}
            for rows in scored.values():
                out["scores"] += [{**s.as_dict(), "threshold": label, "season_minutes": t,
                                   "half_minutes": per_half} for s in rows]
            base = {s.position: s for s in scored["v1_exact"]}
            for name, rows in scored.items():
                if name != "v1_exact":
                    out["paired_vs_v1"] += [{"method": name, "split": split, "threshold": label, "position": s.position,
                                             **harness.paired_difference(s.ranks, base[s.position].ranks, seed)}
                                            for s in rows]
    return out


def markdown(payload: dict, methods=("v1_exact", "v1_all_features", "cosine")) -> str:
    lines = [f"# Threshold experiment {payload['run_id']}", "",
             f"Dataset {payload['dataset']['version']}, final gameweeks {payload['gameweeks']}; seed {payload['seed']}. "
             "Covered: players with the season minutes in the product pool. n: players qualifying in both halves "
             "of the split. Stability: Jaccard of the product-length list (GKP/FWD 5, DEF/MID 10) between halves.", ""]
    for split in ("odd_even", "first_second"):
        lines += [f"## {split}", "", "| Threshold | Pos | Covered | n | Method | R@1 | R@10 | MRR | Stability |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for label, t in payload["thresholds"].items():
            for pos in POSITIONS:
                for m in methods:
                    s = next((x for x in payload["scores"] if x["split"] == split and x["threshold"] == label
                              and x["position"] == pos and x["method"] == m), None)
                    if s is None:
                        continue
                    r = s["recall"]
                    lines.append(f"| {label} ({t:.0f}) | {pos} | {payload['coverage'][label][pos]} | {s['players']} | {m} "
                                 f"| {r.get('1', r.get(1)):.2f} | {r.get('10', r.get(10)):.2f} | {s['mrr']:.2f} "
                                 f"| {s['stability']:.2f} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.eval.thresholds", description=__doc__.splitlines()[0])
    ap.add_argument("--database", type=Path, default=frames.DEFAULT_DATABASE)
    ap.add_argument("--share", type=float, default=0.3)
    ap.add_argument("--fixed", type=int, nargs="*", default=[450, 900])
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    data = frames.load(args.database)
    thresholds = {f"auto {args.share:.0%}": automatic(args.share, len(data.final_gameweeks))}
    thresholds.update({str(t): float(t) for t in args.fixed})
    payload = {"run_id": dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ"), "experiment": "thresholds",
               "dataset": data.dataset, "gameweeks": len(data.final_gameweeks), "seed": args.seed,
               **run(data, thresholds, args.seed)}
    RESULTS.mkdir(parents=True, exist_ok=True)
    stem = RESULTS / f"thresholds-{payload['run_id']}"
    stem.with_suffix(".json").write_text(json.dumps(payload, indent=2, default=str))
    text = markdown(payload)
    stem.with_suffix(".md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
