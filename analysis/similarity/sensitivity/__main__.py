"""uv run python -m analysis.similarity.sensitivity [--dataset-version N]

Post-hoc sensitivity analyses (F7–F9; F1 multiplicity, Stage 5). Also re-checks that the pre-registered rule, re-applied by this
module, reproduces the primary selection exactly (`consistency_with_primary`)."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

from analysis.eda.report import write
from analysis.eda.source import DatasetMismatch, read_snapshot
from analysis.similarity import stability
from analysis.similarity.pools import Data
from analysis.similarity.sensitivity import ablation, multiplicity, robust, ties
from analysis.similarity.sensitivity.config import SensitivityConfig

TASKS = ["ties (F9)", "robust (F8)", "ablation (F7)", "consistency_with_primary", "multiplicity (F1)"]


def run(database: Path, output_root: Path, sc: SensitivityConfig) -> tuple[dict, dict]:
    started = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
    snapshot = read_snapshot(database, sc)
    data = Data(snapshot, sc.primary)
    outputs = {}
    for module in (ties, robust, ablation):
        outputs.update(module.run(data, sc))
    primary_out = stability.run(data, sc.primary)
    outputs.update(multiplicity.run(data, sc, primary_out["stability"]))
    primary = primary_out["selection"]
    primary = primary[primary["scope"] == "all"].set_index("position")
    det = outputs["ties_rule_variants"]
    det = det[det["variant"].str.startswith("deterministic")].set_index("position")
    outputs["consistency_with_primary"] = pd.DataFrame([{
        "position": p, "primary_reference": primary.loc[p, "reference"], "reapplied_reference": det.loc[p, "reference"],
        "primary_not_distinguished": int(primary.loc[p, "indistinguishable"]),
        "reapplied_not_distinguished": int(det.loc[p, "not_distinguished"]),
        "primary_passing": int(primary.loc[p, "configs_passing"]), "reapplied_passing": int(det.loc[p, "passing"]),
        "identical": bool(primary.loc[p, "reference"] == det.loc[p, "reference"]
                          and primary.loc[p, "indistinguishable"] == det.loc[p, "not_distinguished"]
                          and primary.loc[p, "configs_passing"] == det.loc[p, "passing"])} for p in primary.index])
    if not outputs["consistency_with_primary"]["identical"].all():
        raise RuntimeError("re-applied rule does not reproduce the primary selection")
    outputs["missing_exclusions"] = data.missing_log()
    directory = output_root / f"dataset-{snapshot.dataset['version']}"
    manifest = write(outputs, directory, dataset=snapshot.dataset, requested_version=sc.dataset_version,
                     config=sc.as_dict(), tasks=TASKS, started_at=started,
                     analysis="Phase 5.3 POST-HOC sensitivity analyses (audit F7–F9, F1); not the pre-registered primary analysis")
    return outputs, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.similarity.sensitivity", description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/pl_dashboard.sqlite"))
    parser.add_argument("--output", type=Path, default=Path("data/analysis/similarity-sensitivity"))
    parser.add_argument("--dataset-version", type=int, default=SensitivityConfig().dataset_version)
    args = parser.parse_args(argv)
    sc = SensitivityConfig(primary=replace(SensitivityConfig().primary, dataset_version=args.dataset_version))
    try:
        outputs, manifest = run(args.database, args.output, sc)
    except DatasetMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    d = manifest["dataset"]
    print(f"Post-hoc sensitivity analyses on dataset {d['version_read']}: {len(outputs)} tables → "
          f"{args.output / ('dataset-' + str(d['version_read']))}")
    print(f"outputs digest: {manifest['outputs_digest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
