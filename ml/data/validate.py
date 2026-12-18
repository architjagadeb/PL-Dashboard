"""Validation checks on the modelling frames (ML_ROADMAP section 3).

Each check returns a ``Check`` with a pass or fail and an aggregate detail line: counts only, never
player names or IDs (BR-11). The ingestion pipeline already rejects bad runs before they are stored;
these checks verify the stored state the models read, so a problem is caught even if it came in
another way.

Keys: a player's match is identified by (player_id, fixture_id). A double gameweek is two rows, so
uniqueness is checked on player and fixture, never on player and gameweek.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pandas as pd

from ml.data.frames import MLData, _read_only

# FPL records at most 90 minutes per match (stoppage time is not counted).
MAX_MINUTES = 90


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


def rows_per_gameweek(data: MLData) -> Check:
    """Every final gameweek has match rows, and every fixture in it has rows for both clubs."""
    m = data.matches
    counts = m.groupby("gameweek_number").size()
    empty = [g for g in data.final_gameweeks if counts.get(g, 0) == 0]
    sides = m.groupby("fixture_id")["venue"].nunique()
    fixture_gw = m.drop_duplicates("fixture_id").set_index("fixture_id")["gameweek_number"]
    one_sided = sorted(int(f) for f in sides.index[sides < 2] if fixture_gw[f] in data.final_gameweeks)
    detail = ", ".join(f"GW{int(g)}: {int(n)}" for g, n in counts.items())
    problems = []
    if empty:
        problems.append(f"final gameweeks without rows: {empty}")
    if one_sided:
        problems.append(f"{len(one_sided)} fixture(s) with rows for one club only")
    return Check("rows_per_gameweek", not problems, "; ".join(problems) or f"rows per gameweek: {detail}")


def minutes_range(data: MLData) -> Check:
    minutes = data.matches["minutes"]
    negative, over, missing = int((minutes < 0).sum()), int((minutes > MAX_MINUTES).sum()), int(minutes.isna().sum())
    ok = negative == 0 and over == 0
    return Check("minutes_range", ok, f"{negative} negative, {over} over {MAX_MINUTES}, {missing} missing "
                                      f"(min {minutes.min():.0f}, max {minutes.max():.0f})")


def unique_player_fixture(data: MLData) -> Check:
    dup = int(data.matches.duplicated(["player_id", "fixture_id"]).sum())
    doubles = int((data.gameweeks["fixtures"] > 1).sum())
    return Check("unique_player_fixture", dup == 0,
                 f"{dup} duplicate player-fixture rows; {doubles} player-gameweeks are double gameweeks")


def known_ids(data: MLData, database: Path) -> Check:
    """Every player ID is in the player table, and every fixture ID in the fixture table."""
    conn = _read_only(database)
    try:
        players = {r[0] for r in conn.execute("SELECT player_id FROM player")}
        fixtures = {r[0] for r in conn.execute("SELECT fixture_id FROM fixture")}
    finally:
        conn.close()
    unknown_p = set(data.matches["player_id"]) - players
    unknown_f = set(data.matches["fixture_id"]) - fixtures
    return Check("known_ids", not unknown_p and not unknown_f,
                 f"{len(unknown_p)} unknown player IDs, {len(unknown_f)} unknown fixture IDs "
                 f"({data.matches['player_id'].nunique()} players, {data.matches['fixture_id'].nunique()} fixtures)")


def totals_match_source(data: MLData, database: Path, archive: Path | None) -> Check:
    """Each player's stored match rows sum to his season totals in the raw bootstrap file the dataset
    was ingested from. Skipped (and reported) when the archive is not available."""
    if archive is None or not archive.exists():
        return Check("totals_match_source", True, "skipped: no raw archive given")
    # Imported here: the archive reader is only needed for this check.
    from backend.transformations.fpl_archive import ArchiveError, read_run

    conn = _read_only(database)
    try:
        source_run, mapping = _source(conn, data.dataset["version"], data.dataset["latest_final_season_id"])
    finally:
        conn.close()
    try:
        run = read_run(archive, source_run, only_keys=set())
    except ArchiveError as exc:
        return Check("totals_match_source", False, f"could not read source run: {exc}")
    elements = {int(e["id"]): e for e in run.of("bootstrap-static")[0].body["elements"]}
    sums = data.matches.groupby("player_id")[list(data.stat_codes)].sum(min_count=1)
    mismatched, compared = 0, 0
    for pid, row in sums.iterrows():
        element = elements.get(mapping.get(pid))
        if element is None:
            continue
        compared += 1
        for code in data.stat_codes:
            if code not in element or pd.isna(row[code]):
                continue
            if abs(Decimal(str(element[code])) - Decimal(str(round(float(row[code]), 2)))) > Decimal("0.011"):
                mismatched += 1
                break
    return Check("totals_match_source", mismatched == 0,
                 f"{compared} players compared with source run {source_run}; {mismatched} with a differing total")


def _source(conn: sqlite3.Connection, version: int, season: str) -> tuple[str, dict[int, int]]:
    run = conn.execute("SELECT source_run_id FROM ingestion_run WHERE run_id = ?", (version,)).fetchone()[0]
    mapping = dict(conn.execute("SELECT player_id, CAST(provider_player_id AS INTEGER) FROM player_provider_mapping"
                                " WHERE provider_code = 'FPL' AND season_id = ?", (season,)))
    return run, mapping


def run_all(data: MLData, database: Path, archive: Path | None = None) -> list[Check]:
    return [rows_per_gameweek(data), minutes_range(data), unique_player_fixture(data), known_ids(data, database),
            totals_match_source(data, database, archive)]
