"""Compare two archived runs as ingestion would see them: the same players, the same per-match history,
the same past seasons, the same gameweek files. Prints counts only (BR-11).

    uv run python -m backend.collect.compare <run A> <run B> [--archive data/raw/fpl]

Response bytes can differ for reasons ingestion ignores (an element-summary also lists upcoming
fixtures, and bootstrap carries live fantasy fields), so the comparison is on the parsed parts the
pipeline reads: element-summary ``history`` and ``history_past``, the 26 season totals and club of
every bootstrap player, finished fixtures, and event-live statistics.
Exit code 0 when they agree, 1 when they differ.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from backend.transformations.canonical import STATISTICS
from backend.transformations.fpl_archive import read_run


def _done(fixtures: list) -> dict:
    return {f["id"]: (f.get("event"), f.get("team_h"), f.get("team_a"), f.get("team_h_score"), f.get("team_a_score"))
            for f in fixtures if f.get("team_h_score") is not None}


def _live(files) -> dict:
    return {f.key: {e["id"]: {s: e["stats"].get(s) for s in STATISTICS} for e in f.body["elements"]} for f in files}


def compare(archive: Path, run_a: str, run_b: str) -> dict[str, int]:
    a, b = read_run(archive, run_a), read_run(archive, run_b)
    out: dict[str, int] = {}
    sa = {f.key: f.body for f in a.of("element-summary")}
    sb = {f.key: f.body for f in b.of("element-summary")}
    out["players_only_in_a"] = len(sa.keys() - sb.keys())
    out["players_only_in_b"] = len(sb.keys() - sa.keys())
    common = sa.keys() & sb.keys()
    out["players_compared"] = len(common)
    out["history_differs"] = sum(sa[k]["history"] != sb[k]["history"] for k in common)
    out["history_past_differs"] = sum(sa[k]["history_past"] != sb[k]["history_past"] for k in common)
    ea = {e["id"]: e for e in a.of("bootstrap-static")[0].body["elements"]}
    eb = {e["id"]: e for e in b.of("bootstrap-static")[0].body["elements"]}
    out["bootstrap_totals_or_club_differ"] = sum(
        any(str(ea[i].get(s)) != str(eb[i].get(s)) for s in (*STATISTICS, "team")) for i in ea.keys() & eb.keys())
    out["finished_fixtures_differ"] = int(_done(a.of("fixtures")[0].body) != _done(b.of("fixtures")[0].body))
    la, lb = _live(a.of("event-live")), _live(b.of("event-live"))
    out["event_live_gameweeks_only_in_one"] = len(la.keys() ^ lb.keys())
    out["event_live_differs"] = sum(la[g] != lb[g] for g in la.keys() & lb.keys())
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m backend.collect.compare", description=__doc__.splitlines()[0])
    ap.add_argument("run_a")
    ap.add_argument("run_b")
    ap.add_argument("--archive", type=Path, default=Path("data/raw/fpl"))
    args = ap.parse_args(argv)
    result = compare(args.archive, args.run_a, args.run_b)
    for k, v in result.items():
        print(f"{k:36} {v}")
    differs = any(v for k, v in result.items() if k not in ("players_compared",))
    print("AGREE" if not differs else "DIFFER")
    return 1 if differs else 0


if __name__ == "__main__":
    sys.exit(main())
