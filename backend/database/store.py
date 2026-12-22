"""C4 read and write interface used by ingestion (C3). All SQL for ingestion lives here
(ADR-0002 requirement 7). The write order follows RELATIONAL_SCHEMA section 9."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from backend.transformations.canonical import STATISTICS

PROVIDER = "FPL"


class StoreBusy(Exception):
    """Another ingestion holds the write lock (I-3)."""


@dataclass
class StoredState:
    """What C3 needs from C4 to stage one season (DATA_FLOW 7.1)."""
    club_mapping: dict[str, tuple[int, str | None]] = field(default_factory=dict)   # provider club id → (club_id, code)
    clubs: dict[int, tuple[str, str]] = field(default_factory=dict)                 # club_id → (name, short_name)
    club_seasons: set[int] = field(default_factory=set)
    club_by_code: dict[str, set[int]] = field(default_factory=dict)                 # any season
    player_mapping: dict[str, tuple[int, str]] = field(default_factory=dict)        # provider player id → (player_id, code)
    players: dict[int, tuple[str, str, str, str | None]] = field(default_factory=dict)
    player_by_code: dict[str, set[int]] = field(default_factory=dict)               # any season
    player_seasons: dict[int, tuple[int, str, str, str | None, str, int | None, float | None]] = field(default_factory=dict)
    gameweeks: dict[int, tuple[str, int, int]] = field(default_factory=dict)
    fixture_mapping: dict[str, int] = field(default_factory=dict)                   # provider fixture id → fixture_id
    fixtures: dict[int, tuple[Any, ...]] = field(default_factory=dict)              # fixture_id → (gw, kickoff, home, away, hs, as)
    match_rows: dict[tuple[int, int], tuple[str, dict[str, Any]]] = field(default_factory=dict)  # → (venue, stats)
    past_seasons: dict[tuple[int, str], dict[str, Any]] = field(default_factory=dict)


def _db(value):
    return float(value) if isinstance(value, Decimal) else value


class IngestionStore:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # ----- transaction control (I-3: the write lock is held for the whole ingestion)
    def begin(self) -> None:
        self.conn.execute("PRAGMA busy_timeout = 0")
        try:
            self.conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            # busy_timeout 0: a competing ingestion fails at once instead of waiting (G-0)
            if (getattr(exc, "sqlite_errorcode", 0) & 0xFF) == sqlite3.SQLITE_BUSY:
                raise StoreBusy(str(exc)) from exc
            raise

    def commit(self) -> None:
        self.conn.execute("COMMIT")

    def rollback(self) -> None:
        if self.conn.in_transaction:
            self.conn.execute("ROLLBACK")

    # ----- reads
    def latest_succeeded_source_time(self) -> str | None:  # V-01
        row = self.conn.execute(
            "SELECT source_run_time_utc FROM ingestion_run WHERE outcome = 'succeeded' AND provider_code = ?"
            " ORDER BY source_run_time_utc DESC LIMIT 1", (PROVIDER,)).fetchone()
        return row[0] if row else None

    def availability(self) -> dict[tuple[str, str], bool]:
        return {(s, c): bool(r) for s, c, r in self.conn.execute(
            "SELECT season_id, statistic_code, is_recorded FROM statistic_availability WHERE provider_code = ?", (PROVIDER,))}

    def missing_availability(self, seasons: list[str]) -> list[tuple[str, str]]:  # V-04
        if not seasons:
            return []
        values = ", ".join("(?)" for _ in seasons)
        return self.conn.execute(
            f"WITH batch_season (season_id) AS (VALUES {values})"
            " SELECT b.season_id, st.statistic_code FROM batch_season AS b CROSS JOIN statistic AS st"
            " LEFT JOIN statistic_availability AS sa ON sa.provider_code = ? AND sa.season_id = b.season_id"
            " AND sa.statistic_code = st.statistic_code WHERE sa.provider_code IS NULL"
            " ORDER BY b.season_id, st.sort_order", (*seasons, PROVIDER)).fetchall()

    def season_exists(self, season_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM season WHERE season_id = ?", (season_id,)).fetchone() is not None

    def read_state(self, season_id: str) -> StoredState:
        c, s = self.conn, StoredState()
        for pid, club_id, code in c.execute(
                "SELECT provider_club_id, club_id, provider_club_code FROM club_provider_mapping"
                " WHERE provider_code = ? AND season_id = ?", (PROVIDER, season_id)):
            s.club_mapping[pid] = (club_id, code)
        for club_id, code in c.execute(
                "SELECT club_id, provider_club_code FROM club_provider_mapping WHERE provider_code = ?"
                " AND provider_club_code IS NOT NULL", (PROVIDER,)):
            s.club_by_code.setdefault(code, set()).add(club_id)
        s.clubs = {r[0]: (r[1], r[2]) for r in c.execute("SELECT club_id, name, short_name FROM club")}
        s.club_seasons = {r[0] for r in c.execute("SELECT club_id FROM club_season WHERE season_id = ?", (season_id,))}
        for pid, player_id, code in c.execute(
                "SELECT provider_player_id, player_id, provider_player_code FROM player_provider_mapping"
                " WHERE provider_code = ? AND season_id = ?", (PROVIDER, season_id)):
            s.player_mapping[pid] = (player_id, code)
        for player_id, code in c.execute(
                "SELECT player_id, provider_player_code FROM player_provider_mapping WHERE provider_code = ?", (PROVIDER,)):
            s.player_by_code.setdefault(code, set()).add(player_id)
        s.players = {r[0]: tuple(r[1:]) for r in c.execute(
            "SELECT player_id, first_name, last_name, display_name, birth_date FROM player")}
        s.player_seasons = {r[0]: tuple(r[1:]) for r in c.execute(
            "SELECT player_id, club_id, position_code, lifecycle_status, availability, provider_status,"
            " price_tenths, selected_by_percent FROM player_season WHERE season_id = ?", (season_id,))}
        s.gameweeks = {r[0]: tuple(r[1:]) for r in c.execute(
            "SELECT gameweek_number, deadline_utc, is_finished, is_data_checked FROM gameweek WHERE season_id = ?",
            (season_id,))}
        s.fixture_mapping = dict(c.execute(
            "SELECT provider_fixture_id, fixture_id FROM fixture_provider_mapping WHERE provider_code = ? AND season_id = ?",
            (PROVIDER, season_id)))
        s.fixtures = {r[0]: tuple(r[1:]) for r in c.execute(
            "SELECT fixture_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score, away_score"
            " FROM fixture WHERE season_id = ?", (season_id,))}
        cols = ", ".join(STATISTICS)
        for row in c.execute(f"SELECT player_id, fixture_id, venue, {cols} FROM player_match WHERE season_id = ?",
                             (season_id,)):
            s.match_rows[(row[0], row[1])] = (row[2], dict(zip(STATISTICS, row[3:])))
        for row in c.execute(f"SELECT player_id, season_id, {cols} FROM player_past_season"):
            s.past_seasons[(row[0], row[1])] = dict(zip(STATISTICS, row[2:]))
        return s

    # ----- writes, in RELATIONAL_SCHEMA section 9 order
    def insert_run(self, source_run_id: str, source_time: str, started_at: str) -> int:
        return self.conn.execute(
            "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, outcome)"
            " VALUES (?, ?, ?, ?, 'succeeded')", (PROVIDER, source_run_id, source_time, started_at)).lastrowid

    def finish_run(self, run_id: int, finished_at: str, season_id: str, latest_final_gameweek: int | None) -> None:
        self.conn.execute(
            "UPDATE ingestion_run SET finished_at_utc = ?, latest_final_season_id = ?, latest_final_gameweek_number = ?"
            " WHERE run_id = ?",
            (finished_at, season_id if latest_final_gameweek is not None else None, latest_final_gameweek, run_id))

    def upsert_gameweek(self, season_id, number, deadline, finished, checked, run_id, *, new: bool) -> None:
        if new:
            self.conn.execute("INSERT INTO gameweek VALUES (?, ?, ?, ?, ?, ?, ?)",
                              (season_id, number, deadline, int(finished), int(checked), run_id, run_id))
        else:
            self.conn.execute(
                "UPDATE gameweek SET deadline_utc = ?, is_finished = ?, is_data_checked = ?, last_updated_by_run = ?"
                " WHERE season_id = ? AND gameweek_number = ?",
                (deadline, int(finished), int(checked), run_id, season_id, number))

    def insert_club(self, name, short_name, run_id) -> int:
        return self.conn.execute("INSERT INTO club (name, short_name, created_by_run, last_updated_by_run)"
                                 " VALUES (?, ?, ?, ?)", (name, short_name, run_id, run_id)).lastrowid

    def update_club(self, club_id, name, short_name, run_id) -> None:
        self.conn.execute("UPDATE club SET name = ?, short_name = ?, last_updated_by_run = ? WHERE club_id = ?",
                          (name, short_name, run_id, club_id))

    def insert_club_season(self, club_id, season_id, run_id) -> None:
        self.conn.execute("INSERT INTO club_season VALUES (?, ?, ?)", (club_id, season_id, run_id))

    def insert_club_mapping(self, season_id, provider_club_id, club_id, code, run_id) -> None:
        self.conn.execute("INSERT INTO club_provider_mapping VALUES (?, ?, ?, ?, ?, ?)",
                          (PROVIDER, season_id, provider_club_id, club_id, code, run_id))

    def insert_player(self, first, last, display, birth, run_id) -> int:
        return self.conn.execute(
            "INSERT INTO player (first_name, last_name, display_name, birth_date, created_by_run, last_updated_by_run)"
            " VALUES (?, ?, ?, ?, ?, ?)", (first, last, display, birth, run_id, run_id)).lastrowid

    def update_player(self, player_id, first, last, display, birth, run_id) -> None:
        self.conn.execute(
            "UPDATE player SET first_name = ?, last_name = ?, display_name = ?, birth_date = ?, last_updated_by_run = ?"
            " WHERE player_id = ?", (first, last, display, birth, run_id, player_id))

    def insert_player_mapping(self, season_id, provider_player_id, player_id, code, run_id) -> None:
        self.conn.execute("INSERT INTO player_provider_mapping VALUES (?, ?, ?, ?, ?, ?)",
                          (PROVIDER, season_id, provider_player_id, player_id, code, run_id))

    def upsert_player_season(self, player_id, season_id, club_id, position, lifecycle, availability, status, price_tenths,
                             selected_by_percent, run_id, *, new: bool) -> None:
        if new:
            self.conn.execute(
                "INSERT INTO player_season (player_id, season_id, club_id, position_code, lifecycle_status, availability,"
                " provider_status, price_tenths, selected_by_percent, created_by_run, last_updated_by_run)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (player_id, season_id, club_id, position, lifecycle, availability, status, price_tenths,
                 selected_by_percent, run_id, run_id))
        else:
            self.conn.execute(
                "UPDATE player_season SET club_id = ?, position_code = ?, lifecycle_status = ?, availability = ?,"
                " provider_status = ?, price_tenths = ?, selected_by_percent = ?, last_updated_by_run = ?"
                " WHERE player_id = ? AND season_id = ?",
                (club_id, position, lifecycle, availability, status, price_tenths, selected_by_percent, run_id,
                 player_id, season_id))

    def insert_transition(self, player_id, season_id, from_status, to_status, cause, provider_status, run_id) -> None:
        self.conn.execute(
            "INSERT INTO lifecycle_transition (player_id, season_id, from_status, to_status, cause, provider_status, run_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)", (player_id, season_id, from_status, to_status, cause, provider_status, run_id))

    def upsert_fixture(self, fixture_id, season_id, gw, kickoff, home, away, hs, as_, run_id) -> int:
        if fixture_id is None:
            return self.conn.execute(
                "INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score,"
                " away_score, created_by_run, last_updated_by_run) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (season_id, gw, kickoff, home, away, hs, as_, run_id, run_id)).lastrowid
        self.conn.execute(
            "UPDATE fixture SET gameweek_number = ?, kickoff_utc = ?, home_club_id = ?, away_club_id = ?,"
            " home_score = ?, away_score = ?, last_updated_by_run = ? WHERE fixture_id = ?",
            (gw, kickoff, home, away, hs, as_, run_id, fixture_id))
        return fixture_id

    def insert_fixture_mapping(self, season_id, provider_fixture_id, fixture_id, code, run_id) -> None:
        self.conn.execute("INSERT INTO fixture_provider_mapping VALUES (?, ?, ?, ?, ?, ?)",
                          (PROVIDER, season_id, provider_fixture_id, fixture_id, code, run_id))

    def insert_match_rows(self, rows: list[tuple]) -> None:
        cols = ", ".join(STATISTICS)
        marks = ", ".join("?" for _ in range(len(STATISTICS) + 5))
        self.conn.executemany(
            f"INSERT INTO player_match (player_id, fixture_id, season_id, venue, {cols}, created_by_run) VALUES ({marks})",
            [tuple(_db(v) for v in row) for row in rows])

    def insert_past_seasons(self, rows: list[tuple]) -> None:
        cols = ", ".join(STATISTICS)
        marks = ", ".join("?" for _ in range(len(STATISTICS) + 3))
        self.conn.executemany(
            f"INSERT INTO player_past_season (player_id, season_id, {cols}, created_by_run) VALUES ({marks})",
            [tuple(_db(v) for v in row) for row in rows])

    def insert_diagnostics(self, run_id: int, diagnostics) -> None:
        self.conn.executemany(
            "INSERT INTO run_diagnostic (run_id, severity, kind, season_id, statistic_code, provider_reference,"
            " expected_value, observed_value, difference, message)"
            " VALUES (?, ?, ?, (SELECT season_id FROM season WHERE season_id = ?), ?, ?, ?, ?, ?, ?)",
            # season_id only if C4 knows the season, so recording a failed run cannot fail on the reference
            [(run_id, d.severity, d.kind, d.season_id, d.statistic_code, d.provider_reference, d.expected_value,
              d.observed_value, d.difference, d.message) for d in diagnostics])

    def record_failed_run(self, source_run_id, source_time, started_at, finished_at, category, diagnostics) -> int:
        """A separate transaction, after the data transaction was rolled back (DATA_FLOW 7.4)."""
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            run_id = self.conn.execute(
                "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc,"
                " finished_at_utc, outcome, failure_category) VALUES (?, ?, ?, ?, ?, 'failed', ?)",
                (PROVIDER, source_run_id, source_time, started_at, finished_at, category)).lastrowid
            self.insert_diagnostics(run_id, diagnostics)
            self.conn.execute("COMMIT")
        except Exception:
            self.rollback()
            raise
        return run_id
