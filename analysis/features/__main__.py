"""uv run python -m analysis.features [--dataset-version N]"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import replace
from pathlib import Path

from analysis.eda.report import write
from analysis.eda.source import DatasetMismatch, read_snapshot
from analysis.features import catalogue, candidates, definitions, missing, normalisation, per90, redundancy
from analysis.features.config import FeatureConfig

TASKS = ["catalogue", "candidates", "per90", "redundancy", "normalisation", "missing", "definitions"]


def run(database: Path, output_root: Path, config: FeatureConfig) -> tuple[dict, dict]:
    started = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
    snapshot = read_snapshot(database, config)
    outputs = catalogue.run(snapshot, config)
    sets = candidates.build(outputs["catalogue"], config)
    outputs["candidate_sets"] = candidates.run_table(sets)
    outputs.update(per90.run(snapshot, config))
    for module in (redundancy, normalisation, missing, definitions):
        outputs.update(module.run(snapshot, config, sets))
    directory = output_root / f"dataset-{snapshot.dataset['version']}"
    manifest = write(outputs, directory, dataset=snapshot.dataset, requested_version=config.dataset_version,
                     config=config.as_dict(), tasks=TASKS, started_at=started,
                     analysis="Phase 5.2 feature engineering evidence (ROADMAP 7.2)")
    return outputs, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.features", description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/pl_dashboard.sqlite"))
    parser.add_argument("--output", type=Path, default=Path("data/analysis/features"))
    parser.add_argument("--dataset-version", type=int, default=FeatureConfig.dataset_version)
    args = parser.parse_args(argv)
    config = replace(FeatureConfig(), dataset_version=args.dataset_version)
    try:
        outputs, manifest = run(args.database, args.output, config)
    except DatasetMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    d = manifest["dataset"]
    print(f"Feature evidence on dataset {d['version_read']} ({d['season_id']}, gameweeks 1–{d['latest_final_gameweek']}): "
          f"{len(outputs)} tables → {args.output / ('dataset-' + str(d['version_read']))}")
    print(f"outputs digest: {manifest['outputs_digest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
