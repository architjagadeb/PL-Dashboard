"""Run the self-retrieval harness on the current dataset and write a versioned results file and report.

    uv run python -m ml.eval [--min-minutes 270] [--check-minutes 450] [--seed 20261218]

Writes ml/eval/results/<run-id>.json and <run-id>.md (git-ignored: per-position aggregates of
FPL-derived data, BR-11). Prints the main table. Reads the database only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from ml.data import frames
from ml.eval import harness, report
from ml.eval.methods import baselines

RESULTS = Path("ml/eval/results")
SEED = 20261218


def run(data: frames.MLData, thresholds: list[int], seed: int) -> dict:
    usable = list(data.rate_codes)
    out = {"splits": {}, "scores": []}
    for split, (ga, gb) in harness.splits(list(data.final_gameweeks)).items():
        a, b = frames.per90(data, ga), frames.per90(data, gb)
        out["splits"][split] = {"half_a": ga, "half_b": gb}
        for minutes in thresholds:
            scored = {m.name: harness.evaluate(m, a, b, usable, split, minutes, seed) for m in baselines()}
            for rows in scored.values():
                out["scores"] += [{**s.as_dict(), "min_minutes": minutes} for s in rows]
            base = {s.position: s for s in scored["v1_exact"]}
            for name, rows in scored.items():
                if name == "v1_exact":
                    continue
                for s in rows:
                    out.setdefault("paired_vs_v1", []).append(
                        {"method": name, "split": split, "min_minutes": minutes, "position": s.position,
                         **harness.paired_difference(s.ranks, base[s.position].ranks, seed)})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.eval", description=__doc__.splitlines()[0])
    ap.add_argument("--database", type=Path, default=frames.DEFAULT_DATABASE)
    ap.add_argument("--min-minutes", type=int, default=270, help="per half (default 270, as Phase 5.3)")
    ap.add_argument("--check-minutes", type=int, default=450, help="sensitivity threshold per half")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", type=Path, default=RESULTS)
    args = ap.parse_args(argv)
    data = frames.load(args.database)
    thresholds = [args.min_minutes] + ([args.check_minutes] if args.check_minutes != args.min_minutes else [])
    results = run(data, thresholds, args.seed)
    run_id = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ""
    meta = {"run_id": run_id, "harness_version": "1", "dataset": data.dataset, "seed": args.seed,
            "min_minutes_per_half": args.min_minutes, "check_minutes_per_half": args.check_minutes,
            "k_values": list(harness.K_VALUES), "overlap_k": harness.OVERLAP_K, "folds": harness.FOLDS,
            "git_commit": commit, "methods": [{"name": m.name, "description": m.description} for m in baselines()]}
    args.out.mkdir(parents=True, exist_ok=True)
    payload = {**meta, **results}
    (args.out / f"{run_id}.json").write_text(json.dumps(payload, indent=2, default=str))
    text = report.markdown(payload)
    (args.out / f"{run_id}.md").write_text(text)
    print(text)
    print(f"\nWritten: {args.out / (run_id + '.json')} and .md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
