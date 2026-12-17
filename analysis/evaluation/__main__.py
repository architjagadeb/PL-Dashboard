"""uv run python -m analysis.evaluation <command> [--dataset-version N] [--workspace DIR] ...

Phase 5.4 evaluation. `workload` writes aggregate counts only. Every other command reads or creates
real review material and refuses to run without `--confirm <command>` (an explicit approval gate):

  freeze              dataset → frozen inputs (names, clubs, internal keys)
  screening-form      next screening round (names only)
  screening-record F  record a filled screening round
  select              lock the query players and references
  nomination-form     nomination template and rosters (names only; no model output)
  nominations-lock F  validate and lock the independent nominations
  packet              blinded rating packet (MODEL OUTPUT, blinded; only after the nominations lock)
  ratings-lock F      validate and lock the completed ratings
  analyse             unblind and run the pre-registered analysis
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import replace
from pathlib import Path

from analysis.eda.report import write
from analysis.eda.source import DatasetMismatch
from analysis.evaluation import workflow, workload
from analysis.evaluation.config import EvaluationConfig
from analysis.evaluation.forms import FormError
from analysis.evaluation.locks import LockError

GATED = {"freeze": None, "screening-form": None, "screening-record": "filled", "select": None,
         "nomination-form": None, "nominations-lock": "filled", "packet": None, "ratings-lock": "filled",
         "analyse": None}


def _config(version: int) -> EvaluationConfig:
    base = EvaluationConfig()
    return replace(base, primary=replace(base.primary, dataset_version=version))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis.evaluation", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    w = sub.add_parser("workload", help="pool sizes and expected workload (aggregate only)")
    w.add_argument("--output", type=Path, default=Path("data/analysis/evaluation/workload"))
    for name, extra in GATED.items():
        g = sub.add_parser(name)
        if extra:
            g.add_argument(extra, type=Path)
        g.add_argument("--confirm", required=True, metavar=name,
                       help=f"must be exactly '{name}': confirms this real-data step is approved")
        g.add_argument("--workspace", type=Path)
    for p in sub.choices.values():
        p.add_argument("--database", type=Path, default=Path("data/pl_dashboard.sqlite"))
        p.add_argument("--dataset-version", type=int, default=EvaluationConfig().dataset_version)
    args = parser.parse_args(argv)
    config = _config(args.dataset_version)
    try:
        if args.command == "workload":
            outputs, dataset = workload.run(args.database, config)
            manifest = write(outputs, args.output / f"dataset-{args.dataset_version}", dataset=dataset,
                             requested_version=args.dataset_version, config=config.as_dict(), tasks=["workload"],
                             started_at=dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z"),
                             analysis="Phase 5.4 evaluation workload: aggregate counts only; no review material")
            print(outputs["pools"].to_string(index=False))
            print(outputs["workload_totals"].T.to_string(header=False))
            print(f"outputs digest: {manifest['outputs_digest']}")
            return 0
        if args.confirm != args.command:
            print(f"refused: pass --confirm {args.command} to run this real-data step", file=sys.stderr)
            return 3
        ws = args.workspace or Path(f"data/analysis/evaluation/dataset-{args.dataset_version}")
        step = args.command
        if step == "freeze":
            result = workflow.freeze(args.database, ws, config)
            print(f"frozen dataset {result['dataset']['version']}: {result['frozen_digest']}")
        elif step == "screening-form":
            path = workflow.screening_form(ws, config)
            print(path or "screening complete: run select")
        elif step == "screening-record":
            print(f"recorded {len(workflow.screening_record(ws, config, args.filled))} decision(s)")
        elif step == "select":
            print(f"selection locked: {workflow.select(ws, config)['sha256']}")
        elif step == "nomination-form":
            print(workflow.nomination_form(ws, config))
        elif step == "nominations-lock":
            print(f"nominations locked: {workflow.nominations_lock(ws, config, args.filled)['sha256']}")
        elif step == "packet":
            print(workflow.packet(ws, config))
        elif step == "ratings-lock":
            print(f"ratings locked: {workflow.ratings_lock(ws, config, args.filled)['sha256']}")
        elif step == "analyse":
            print(f"outputs digest: {workflow.analyse(ws, config)['outputs_digest']}")
        return 0
    except (DatasetMismatch, LockError, FormError, workflow.WorkflowError, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
