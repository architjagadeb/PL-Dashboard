"""Capture a run that fetches only changed data, then optionally ingest it.

    uv run python -m backend.collect [--archive data/raw/fpl] [--max-age-days 7] [--ingest]

It calls the live FPL API (one request per second) and writes new files into the archive; it never
overwrites one. It takes the daily update's lock, so it cannot overlap the 06:00 job.

Exit codes: 0 complete (and ingested, with --ingest), 1 failed or incomplete, 2 nothing captured
(the gameweek is not final, or another update is running), 3 aborted before anything was written.
"""

from __future__ import annotations

import argparse
import fcntl
import sys
from pathlib import Path

from backend.collect.capture import capture
from backend.ingestion.update import DEFAULT_ARCHIVE, DEFAULT_DATABASE, DEFAULT_LOG, LOCK


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m backend.collect", description=__doc__.splitlines()[0])
    ap.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    ap.add_argument("--max-age-days", type=float, default=7.0,
                    help="refetch any player summary older than this (default 7)")
    ap.add_argument("--ingest", action="store_true", help="ingest the run into the database if it is complete")
    ap.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = ap.parse_args(argv)
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("another update is running; nothing captured", file=sys.stderr)
            return 2
        result = capture(args.archive, max_age_days=args.max_age_days)
        print(f"{result.status}: {result.message}")
        if result.run_id:
            print(f"run {result.run_id} (season {result.season}); previous {result.previous_run}; "
                  f"summaries fetched {result.fetched}, reused {result.reused}; reasons {result.reasons}; "
                  f"event-live fetched {result.live_fetched}; {result.requests} requests")
        if result.status in ("not_final",):
            return 2
        if result.status == "aborted":
            return 3
        if result.status != "complete":
            return 1
        if args.ingest:
            from backend.ingestion.pipeline import ingest
            outcome = ingest(args.archive, args.database, result.run_id, log_path=DEFAULT_LOG)
            print(f"ingestion: {outcome.outcome}" + (f" ({outcome.failure_category})" if outcome.failure_category else ""))
            return 0 if outcome.outcome == "succeeded" else 1
        return 0


if __name__ == "__main__":
    sys.exit(main())
