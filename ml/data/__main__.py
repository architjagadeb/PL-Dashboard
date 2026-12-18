"""Build the modelling frames and run the validation checks. Prints counts only (BR-11).

    uv run python -m ml.data [--database data/pl_dashboard.sqlite] [--archive data/raw/fpl]

Exit codes: 0 every check passed, 1 a check failed, 2 the database could not be read.
Reads only; nothing is written.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ml.data import frames, validate


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.data", description=__doc__.splitlines()[0])
    ap.add_argument("--database", type=Path, default=frames.DEFAULT_DATABASE)
    ap.add_argument("--archive", type=Path, default=Path("data/raw/fpl"),
                    help="raw archive for the totals check (skipped if missing)")
    args = ap.parse_args(argv)
    try:
        data = frames.load(args.database)
    except (FileNotFoundError, LookupError) as exc:
        print(f"Database problem: {exc}", file=sys.stderr)
        return 2
    d = data.dataset
    print(f"Dataset {d['version']} ({d['latest_final_season_id']}, final gameweeks "
          f"{min(data.final_gameweeks, default=0)}-{max(data.final_gameweeks, default=0)})")
    print(f"  player x fixture rows : {len(data.matches)} ({data.matches['player_id'].nunique()} players, "
          f"{data.matches['fixture_id'].nunique()} fixtures)")
    print(f"  player x gameweek rows: {len(data.gameweeks)} ({int((data.gameweeks['fixtures'] > 1).sum())} double)")
    print(f"  blank club-gameweeks  : {len(data.blank_gameweeks)}")
    print(f"  per-90 statistics     : {len(data.rate_codes)} of {len(data.stat_codes)}")
    checks = validate.run_all(data, args.database, args.archive)
    print("Checks:")
    for c in checks:
        print(f"  [{'pass' if c.passed else 'FAIL'}] {c.name}: {c.detail}")
    return 0 if all(c.passed for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
