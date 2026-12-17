"""uv run python -m analysis.eda [--dataset-version N] [--only TASK ...]"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import replace
from pathlib import Path

from analysis.eda import correlation, distributions, missingness, outliers, playing_time, pools, published, reliability
from analysis.eda.config import EdaConfig
from analysis.eda.report import write
from analysis.eda.source import DatasetMismatch, read_snapshot

TASKS = {"pools": pools, "distributions": distributions, "reliability": reliability, "correlation": correlation,
         "missingness": missingness, "outliers": outliers, "playing_time": playing_time}


def run(database: Path, output_root: Path, config: EdaConfig, only: list[str] | None = None) -> tuple[dict, dict]:
    started = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
    snapshot = read_snapshot(database, config)
    names = only or list(TASKS)
    outputs = {}
    for name in names:
        outputs.update(TASKS[name].run(snapshot, config))
    outputs.update(published.compare(outputs, config))
    directory = output_root / f"dataset-{snapshot.dataset['version']}"
    manifest = write(outputs, directory, dataset=snapshot.dataset, requested_version=config.dataset_version,
                     config=config.as_dict(), tasks=names, started_at=started)
    return outputs, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.eda", description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/pl_dashboard.sqlite"))
    parser.add_argument("--output", type=Path, default=Path("data/analysis/eda"))
    parser.add_argument("--dataset-version", type=int, default=EdaConfig.dataset_version)
    parser.add_argument("--only", nargs="+", choices=sorted(TASKS))
    args = parser.parse_args(argv)
    config = replace(EdaConfig(), dataset_version=args.dataset_version)
    try:
        outputs, manifest = run(args.database, args.output, config, args.only)
    except DatasetMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    d = manifest["dataset"]
    print(f"EDA on dataset {d['version_read']} ({d['season_id']}, gameweeks 1–{d['latest_final_gameweek']}): "
          f"{len(outputs)} tables → {args.output / ('dataset-' + str(d['version_read']))}")
    print(f"outputs digest: {manifest['outputs_digest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
