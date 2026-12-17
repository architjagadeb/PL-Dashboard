"""Command line: python -m backend.ingestion RUN_ID [--dry-run] [--preview N]"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from backend.database.connection import connect
from backend.database.store import IngestionStore
from backend.ingestion.pipeline import ingest, preview

DEFAULT_ARCHIVE = Path("data/raw/fpl")
DEFAULT_DATABASE = Path("data/pl_dashboard.sqlite")
DEFAULT_LOG = Path("data/logs/ingestion.log")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.ingestion", description=__doc__)
    parser.add_argument("run_id", help="archived capture run ID, e.g. 20261216T154842Z")
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--dry-run", action="store_true", help="validate and write, then roll back")
    parser.add_argument("--preview", type=int, metavar="N", help="read and validate the first N players only; no database writes")
    args = parser.parse_args(argv)

    if args.preview is not None:
        availability = {}
        if args.database.exists():
            conn = connect(args.database)
            availability = IngestionStore(conn).availability()
            conn.close()
        batch, diagnostics = preview(args.archive, args.run_id, args.preview, availability)
        print(f"preview of {len(batch.players)} players: {sum(1 for r in batch.match_rows if r.provider_player_id in {p.provider_player_id for p in batch.players})} match rows, "
              f"{len(batch.past_seasons)} past-season rows")
        print(f"diagnostics: {dict(Counter((d.severity, d.kind) for d in diagnostics)) or 'none'}")
        for d in diagnostics[:10]:
            print(f"  {d.severity} {d.kind}: {d.message}")
        return 1 if any(d.severity == "error" for d in diagnostics) else 0

    result = ingest(args.archive, args.database, args.run_id, dry_run=args.dry_run, log_path=args.log)
    print(f"{result.outcome}: run {result.source_run_id}" + (f" → ingestion run {result.run_id}" if result.run_id else ""))
    if result.failure_category:
        print(f"failure category: {result.failure_category}")
    if result.message:
        print(result.message)
    for key, value in result.counts.items():
        print(f"  {key}: {value}")
    print(f"warnings: {result.warnings}, errors: {result.errors}")
    for d in [d for d in result.diagnostics if d.severity != "warning"][:10]:
        print(f"  {d.severity} {d.kind}: {d.message}")
    return 0 if result.outcome in ("succeeded", "dry_run") else 1


if __name__ == "__main__":
    sys.exit(main())
