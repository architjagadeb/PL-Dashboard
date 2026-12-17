"""uv run python -m analysis.similarity [--dataset-version N]"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import replace
from pathlib import Path

from analysis.eda.report import write
from analysis.eda.source import DatasetMismatch, read_snapshot
from analysis.similarity import fullseason, relevance, stability
from analysis.similarity.config import SimilarityConfig
from analysis.similarity.pools import Data

TASKS = ["stability", "fullseason", "relevance"]


def run(database: Path, output_root: Path, config: SimilarityConfig) -> tuple[dict, dict]:
    started = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
    snapshot = read_snapshot(database, config)
    data = Data(snapshot, config)
    outputs = {}
    for module in (stability, fullseason, relevance):
        outputs.update(module.run(data, config))
    outputs["missing_exclusions"] = data.missing_log()  # Stage 2 (F6): every pool, with exclusions and reasons
    directory = output_root / f"dataset-{snapshot.dataset['version']}"
    manifest = write(outputs, directory, dataset=snapshot.dataset, requested_version=config.dataset_version,
                     config=config.as_dict(), tasks=TASKS, started_at=started,
                     analysis="Phase 5.3 similarity experiments (ROADMAP 7.3)")
    return outputs, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.similarity", description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/pl_dashboard.sqlite"))
    parser.add_argument("--output", type=Path, default=Path("data/analysis/similarity"))
    parser.add_argument("--dataset-version", type=int, default=SimilarityConfig.dataset_version)
    args = parser.parse_args(argv)
    config = replace(SimilarityConfig(), dataset_version=args.dataset_version)
    try:
        outputs, manifest = run(args.database, args.output, config)
    except DatasetMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    d = manifest["dataset"]
    print(f"Similarity experiments on dataset {d['version_read']} ({d['season_id']}, gameweeks 1–{d['latest_final_gameweek']}): "
          f"{len(outputs)} tables → {args.output / ('dataset-' + str(d['version_read']))}")
    print(f"outputs digest: {manifest['outputs_digest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
