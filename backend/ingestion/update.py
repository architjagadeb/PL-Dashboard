"""Scheduled update (Phase 4 task 12; OQ-02 decided 2026-12-17): capture with S1, then ingest.

1. Run S1 (`scripts/archive_fpl_raw.py`) unchanged. It is the only thing that calls the FPL API.
   It is never given --include-provisional.
2. If S1 exits 0, find the one manifest it wrote and ingest that run (pipeline.ingest).
   If the current gameweek is not yet confirmed, S1 skips the player summaries and ingestion
   rejects the run (G-6, `incomplete_run`); the last valid dataset stays live.
3. Log each step to S4.

A lock file stops two updates overlapping (for example a manual update during the scheduled one).
"""

from __future__ import annotations

import argparse
import fcntl
import subprocess
import sys
import time
from pathlib import Path

from backend.ingestion import run_log
from backend.ingestion.pipeline import ingest

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ARCHIVE = REPO / "data/raw/fpl"
DEFAULT_DATABASE = REPO / "data/pl_dashboard.sqlite"
DEFAULT_LOG = REPO / "data/logs/ingestion.log"
LOCK = REPO / "data/logs/update.lock"
CAPTURE_TIMEOUT_SECONDS = 3 * 60 * 60


def capture_command(archive: Path) -> list[str]:
    return [sys.executable, str(REPO / "scripts/archive_fpl_raw.py"), "--archive-dir", str(archive)]


def _manifests(archive: Path) -> set[Path]:
    return {p for p in archive.glob("*/runs/*.json") if not p.name.endswith(".verification.json")}


def update(archive: Path = DEFAULT_ARCHIVE, database: Path = DEFAULT_DATABASE, log: Path = DEFAULT_LOG,
           *, capture: list[str] | None = None, lock: Path = LOCK) -> int:
    run_log.configure(log)
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            run_log.record(event="update", step="lock", outcome="refused", message="another update is running")
            return 1
        return _update(archive, database, capture or capture_command(archive))


def _update(archive: Path, database: Path, capture: list[str]) -> int:
    before, started = _manifests(archive), time.monotonic()
    try:
        completed = subprocess.run(capture, cwd=REPO, timeout=CAPTURE_TIMEOUT_SECONDS)
        code = completed.returncode
    except subprocess.TimeoutExpired:
        code = None
    new = sorted(_manifests(archive) - before)
    seconds = round(time.monotonic() - started, 1)
    if code != 0:
        run_log.record(event="update", step="capture", outcome="failed", exit_code=code, seconds=seconds,
                       new_runs=[p.stem for p in new], message="capture failed or timed out; nothing ingested")
        return 1
    if len(new) != 1:
        run_log.record(event="update", step="capture", outcome="failed", exit_code=code, seconds=seconds,
                       new_runs=[p.stem for p in new], message="expected exactly one new capture run; nothing ingested")
        return 1
    run_id = new[0].stem
    run_log.record(event="update", step="capture", outcome="succeeded", source_run_id=run_id, seconds=seconds)
    result = ingest(archive, database, run_id)  # logs its own S4 line
    print(f"update: captured {run_id}; ingestion {result.outcome}"
          + (f" ({result.failure_category})" if result.failure_category else ""))
    return 0 if result.outcome == "succeeded" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.ingestion.update", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    args = parser.parse_args(argv)
    return update(args.archive, args.database, args.log)


if __name__ == "__main__":
    sys.exit(main())
