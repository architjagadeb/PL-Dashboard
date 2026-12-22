"""Shared fixtures for the C4 integrity tests. All data here is synthetic (BR-11)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.database.connection import connect
from backend.database.migrate import migrate

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS = REPO_ROOT / "docs" / "database"
T = "2026-12-16T15:48:42.000000Z"
SEASON = "2026/27"


def ts(day: int, hour: int = 12) -> str:
    return f"2026-12-{day:02d}T{hour:02d}:00:00.000000Z"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test.sqlite"
    conn = connect(path)
    migrate(conn)
    conn.close()
    return path


@pytest.fixture
def conn(db_path: Path):
    c = connect(db_path)
    yield c
    c.close()


def start_run(c: sqlite3.Connection, source: str = "20261216T154842Z", source_time: str = T) -> int:
    """Section 9 step 1: open the transaction and insert the run row with NULL latest gameweek."""
    c.execute("BEGIN IMMEDIATE")
    cur = c.execute(
        "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, outcome)"
        " VALUES ('FPL', ?, ?, ?, 'succeeded')",
        (source, source_time, T),
    )
    return cur.lastrowid


def finish_run(c: sqlite3.Connection, run_id: int, gameweek: int) -> None:
    """Section 9 steps 5–6: complete the run row, then commit."""
    c.execute(
        "UPDATE ingestion_run SET finished_at_utc = ?, latest_final_season_id = ?, latest_final_gameweek_number = ?"
        " WHERE run_id = ?",
        (T, SEASON, gameweek, run_id),
    )
    c.execute("COMMIT")


def load_minimal_dataset(c: sqlite3.Connection) -> int:
    """First ingestion: two clubs, two players, one played fixture with match rows (TX-1 shape)."""
    r = start_run(c)
    c.execute("INSERT INTO gameweek VALUES (?, 15, ?, 1, 1, ?, ?)", (SEASON, ts(13), r, r))
    for name, short, code in (("Arsenal", "ARS", "3"), ("Chelsea", "CHE", "8")):
        club = c.execute(
            "INSERT INTO club (name, short_name, created_by_run, last_updated_by_run) VALUES (?, ?, ?, ?)",
            (name, short, r, r),
        ).lastrowid
        c.execute("INSERT INTO club_season VALUES (?, ?, ?)", (club, SEASON, r))
        c.execute("INSERT INTO club_provider_mapping VALUES ('FPL', ?, ?, ?, ?, ?)", (SEASON, str(club), club, code, r))
    for i, (club, position) in enumerate(((1, "MID"), (2, "DEF")), start=1):
        p = c.execute(
            "INSERT INTO player (first_name, last_name, display_name, birth_date, created_by_run, last_updated_by_run)"
            " VALUES (?, ?, ?, '1999-02-28', ?, ?)",
            (f"First{i}", f"Last{i}", f"Player {i}", r, r),
        ).lastrowid
        c.execute("INSERT INTO player_provider_mapping VALUES ('FPL', ?, ?, ?, ?, ?)", (SEASON, str(p), p, str(100 + p), r))
        c.execute("INSERT INTO player_season VALUES (?, ?, ?, ?, 'active', NULL, 'a', ?, ?, NULL, NULL)", (p, SEASON, club, position, r, r))
    f = c.execute(
        "INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score, away_score,"
        " created_by_run, last_updated_by_run) VALUES (?, 15, ?, 1, 2, 2, 1, ?, ?)",
        (SEASON, ts(13), r, r),
    ).lastrowid
    c.execute("INSERT INTO fixture_provider_mapping VALUES ('FPL', ?, '150', ?, NULL, ?)", (SEASON, f, r))
    c.execute(
        "INSERT INTO player_match (player_id, fixture_id, season_id, venue, minutes, goals_scored, bps, starts,"
        " expected_goals, created_by_run) VALUES (1, ?, ?, 'home', 90, 1, -2, 1, 0.45, ?)",
        (f, SEASON, r),
    )
    c.execute(
        "INSERT INTO player_match (player_id, fixture_id, season_id, venue, minutes, goals_scored, bps, starts,"
        " expected_goals, created_by_run) VALUES (2, ?, ?, 'away', 0, 0, 0, 0, 0.0, ?)",
        (f, SEASON, r),
    )
    c.execute(
        "INSERT INTO player_past_season (player_id, season_id, minutes, starts, bps, expected_goals, created_by_run)"
        " VALUES (1, '2025/26', 2500, 28, -3, NULL, ?)",
        (r,),
    )
    finish_run(c, r, 15)
    return r
