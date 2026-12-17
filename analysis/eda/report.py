"""Writes the output tables and the run manifest.

Reproducibility (NFR-27, AC-118):
- outputs are CSV with a fixed float format and a fixed row order, so the same dataset and
  configuration give byte-identical files;
- the manifest records the dataset actually read, the complete configuration, the seed and the
  environment, and the SHA-256 of each output table;
- timestamps are recorded separately and are NOT part of any hash.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import platform
import sqlite3
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FLOAT_FORMAT = "%.10g"


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def write(outputs: dict[str, pd.DataFrame], directory: Path, *, dataset: dict, requested_version: int,
          config: dict, tasks: list[str], started_at: str,
          analysis: str = "Phase 5.1 exploratory data analysis (ROADMAP 7.1)") -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name in sorted(outputs):
        text = outputs[name].to_csv(index=False, float_format=FLOAT_FORMAT, lineterminator="\n")
        (directory / f"{name}.csv").write_text(text, encoding="utf-8")
        hashes[f"{name}.csv"] = hashlib.sha256(text.encode()).hexdigest()
    digest = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(hashes.items())).encode()).hexdigest()
    status = _git("status", "--porcelain")
    manifest = {
        "analysis": analysis,
        "dataset": {"requested_version": requested_version, "version_read": dataset["version"],
                    "season_id": dataset["latest_final_season_id"],
                    "latest_final_gameweek": dataset["latest_final_gameweek_number"],
                    "dataset_finished_at_utc": dataset["finished_at_utc"]},
        "configuration": config,
        "tasks": tasks,
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__,
                        "sqlite": sqlite3.sqlite_version, "platform": platform.platform(),
                        "git_commit": _git("rev-parse", "HEAD"), "git_dirty": bool(status) if status is not None else None},
        "outputs": hashes,
        "outputs_digest": digest,
        "timestamps": {"started_at_utc": started_at,
                       "finished_at_utc": dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")},
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return manifest
