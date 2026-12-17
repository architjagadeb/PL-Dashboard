"""uv run python -m analysis.similarity.sensitivity.resampling_run [--dataset-version N] [--resamples B]

Stage 6 (F2), POST-HOC: pool subsampling with re-selection. Written to its own folder so the Stage 4–5
sensitivity outputs are not touched. Every resample has its own seed, so results do not depend on how the
work is split across processes."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import replace
from pathlib import Path

from analysis.eda.report import write
from analysis.eda.source import DatasetMismatch, read_snapshot
from analysis.similarity import stability
from analysis.similarity.pools import Data
from analysis.similarity.sensitivity import resampling
from analysis.similarity.sensitivity.config import SensitivityConfig


def run(database: Path, output_root: Path, sc: SensitivityConfig) -> tuple[dict, dict]:
    started = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
    snapshot = read_snapshot(database, sc)
    data = Data(snapshot, sc.primary)
    primary = stability.run(data, sc.primary)
    outputs = {"resampling_full_pool_check": resampling.verify_full_pool(data, sc)}
    outputs.update(resampling.run(data, sc, str(database), primary["selection"], primary["stability"]))
    outputs["missing_exclusions"] = data.missing_log()
    directory = output_root / f"dataset-{snapshot.dataset['version']}"
    manifest = write(outputs, directory, dataset=snapshot.dataset, requested_version=sc.dataset_version,
                     config=sc.as_dict(), tasks=["resampling (F2)"], started_at=started,
                     analysis="Phase 5.3 POST-HOC sensitivity analysis F2 (Stage 6): subsampling with re-selection; "
                              "not the pre-registered primary analysis")
    return outputs, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.similarity.sensitivity.resampling_run", description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/pl_dashboard.sqlite"))
    parser.add_argument("--output", type=Path, default=Path("data/analysis/similarity-sensitivity/resampling"))
    parser.add_argument("--dataset-version", type=int, default=SensitivityConfig().dataset_version)
    parser.add_argument("--resamples", type=int, default=SensitivityConfig().subsample_resamples)
    args = parser.parse_args(argv)
    base = SensitivityConfig()
    sc = replace(base, primary=replace(base.primary, dataset_version=args.dataset_version),
                 subsample_resamples=args.resamples)
    try:
        outputs, manifest = run(args.database, args.output, sc)
    except DatasetMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    d = manifest["dataset"]
    print(f"Stage 6 resampling on dataset {d['version_read']}: {len(outputs)} tables → "
          f"{args.output / ('dataset-' + str(d['version_read']))}")
    print(f"outputs digest: {manifest['outputs_digest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
