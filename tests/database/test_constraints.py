"""Every constraint the database enforces (RELATIONAL_SCHEMA section 8 and 11.1).

Each invalid write must fail with an IntegrityError for the stated reason, so a case
cannot pass by failing for an unrelated cause.
"""

import sqlite3

import pytest

from .conftest import T, ts


@pytest.fixture
def populated(conn):
    c = conn
    c.execute("INSERT INTO season VALUES ('2099/00', 'EPL', 2099, 'season')")
    c.execute("INSERT INTO season VALUES ('2027/28', 'EPL', 2027, 'match')")  # a match season with no clubs
    c.execute("BEGIN IMMEDIATE")
    c.execute(
        "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, outcome)"
        " VALUES ('FPL', '20261216T154842Z', ?, ?, 'succeeded')", (T, T))
    c.execute("INSERT INTO gameweek VALUES ('2026/27', 15, ?, 1, 1, 1, 1)", (T,))
    c.execute("UPDATE ingestion_run SET latest_final_season_id = '2026/27', latest_final_gameweek_number = 15,"
              " finished_at_utc = ? WHERE run_id = 1", (T,))
    for name in ("Arsenal", "Chelsea", "P", "Q"):
        c.execute("INSERT INTO club (name, short_name, created_by_run, last_updated_by_run) VALUES (?, ?, 1, 1)", (name, name[:3]))
    c.execute("INSERT INTO club_season VALUES (1, '2026/27', 1)")
    c.execute("INSERT INTO club_season VALUES (2, '2026/27', 1)")
    c.execute("INSERT INTO club_season VALUES (3, '2025/26', 1)")
    c.execute("INSERT INTO club_season VALUES (4, '2025/26', 1)")
    c.execute("INSERT INTO club_provider_mapping VALUES ('FPL', '2026/27', '1', 1, '3', 1)")
    c.execute("INSERT INTO player (first_name, last_name, display_name, birth_date, created_by_run, last_updated_by_run)"
              " VALUES ('A', 'B', 'AB', '1999-02-28', 1, 1)")
    c.execute("INSERT INTO player (first_name, last_name, display_name, birth_date, created_by_run, last_updated_by_run)"
              " VALUES ('C', 'D', 'CD', NULL, 1, 1)")
    c.execute("INSERT INTO player_provider_mapping VALUES ('FPL', '2026/27', '5', 1, '100', 1)")
    c.execute("INSERT INTO player_season VALUES (1, '2026/27', 1, 'DEF', 'active', NULL, 'a', 1, 1, NULL, NULL)")
    c.execute("INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score,"
              " away_score, created_by_run, last_updated_by_run) VALUES ('2026/27', 15, ?, 1, 2, 2, 1, 1, 1)", (T,))
    c.execute("INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id,"
              " created_by_run, last_updated_by_run) VALUES ('2026/27', NULL, NULL, 2, 1, 1, 1)")
    c.execute("INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score,"
              " away_score, created_by_run, last_updated_by_run) VALUES ('2026/27', 15, ?, 2, 1, 0, 0, 1, 1)", (T,))
    c.execute("INSERT INTO fixture_provider_mapping VALUES ('FPL', '2026/27', '10', 1, '999', 1)")
    c.execute("INSERT INTO player_match (player_id, fixture_id, season_id, venue, minutes, bps, starts, expected_goals,"
              " created_by_run) VALUES (1, 1, '2026/27', 'home', 90, -5, 1, 0.45, 1)")
    c.execute("INSERT INTO player_past_season (player_id, season_id, minutes, starts, bps, expected_goals, created_by_run)"
              " VALUES (1, '2025/26', 2000, 20, -3, NULL, 1)")
    c.execute("INSERT INTO lifecycle_transition (player_id, season_id, from_status, to_status, cause, run_id)"
              " VALUES (1, '2026/27', 'active', 'inactive', 'provider_unavailable', 1)")
    c.execute("INSERT INTO run_diagnostic (run_id, severity, kind, player_id, statistic_code, expected_value,"
              " observed_value, difference, message) VALUES (1, 'warning', 'per_90_mismatch', 1, 'minutes', 1.0, 1.1, 0.1, 'x')")
    c.execute("COMMIT")
    return c


def test_valid_writes_and_views(populated):
    c = populated
    c.execute("UPDATE player_season SET lifecycle_status = 'inactive', last_updated_by_run = 1 WHERE player_id = 1")
    c.execute("UPDATE fixture SET kickoff_utc = ? WHERE fixture_id = 2", (T,))
    assert c.execute("SELECT club_id, opponent_club_id FROM player_match_club").fetchone() == (1, 2)
    assert c.execute("SELECT dataset_version, latest_final_gameweek_number FROM current_dataset").fetchone() == (1, 15)


CHECK, FK, UNIQUE, TYPE = "CHECK constraint failed", "FOREIGN KEY constraint failed", "UNIQUE constraint failed", "cannot store"
NOT_NULL = "NOT NULL constraint failed"
RUN = "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, outcome"
PLAYER = "INSERT INTO player (first_name, last_name, display_name, birth_date, created_by_run, last_updated_by_run) VALUES ('A', 'B', 'AB', "
FIX = "INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score, away_score, created_by_run, last_updated_by_run) VALUES "
PM = "INSERT INTO player_match (player_id, fixture_id, season_id, venue, starts, created_by_run) VALUES "

INVALID = [
    # seasons
    ("season label year mismatch", "INSERT INTO season VALUES ('2026/28', 'EPL', 2026, 'match')", CHECK),
    ("season label pattern", "INSERT INTO season VALUES ('26/27', 'EPL', 2026, 'match')", CHECK),
    ("season granularity value", "INSERT INTO season VALUES ('2027/28', 'EPL', 2027, 'weekly')", CHECK),
    ("season granularity cannot change", "UPDATE season SET granularity = 'match' WHERE season_id = '2025/26'", "granularity cannot change"),
    # dates and times (R-3; the IS comparisons fixed in v0.2)
    ("timestamp without 6 fractional digits", "INSERT INTO gameweek VALUES ('2026/27', 16, '2026-12-19T11:00:00Z', 0, 0, 1, 1)", CHECK),
    ("timestamp 30 February", "INSERT INTO gameweek VALUES ('2026/27', 16, '2026-02-30T11:00:00.000000Z', 0, 0, 1, 1)", CHECK),
    ("timestamp month 13", "INSERT INTO schema_migration VALUES (105, 'x', '2026-13-01T00:00:00.000000Z')", CHECK),
    ("timestamp hour 25", "INSERT INTO gameweek VALUES ('2026/27', 17, '2026-12-16T25:00:00.000000Z', 0, 0, 1, 1)", CHECK),
    ("timestamp month 00", f"{RUN}) VALUES ('FPL', 'x', '2026-00-10T00:00:00.000000Z', '{T}', 'succeeded')", CHECK),
    ("nullable timestamp day 32", f"{FIX}('2026/27', NULL, '2026-12-32T10:00:00.000000Z', 1, 2, NULL, NULL, 1, 1)", CHECK),
    ("finished_at minute 61", f"{RUN}, finished_at_utc) VALUES ('FPL', 'x', '{T}', '{T}', 'succeeded', '2026-12-16T15:61:00.000000Z')", CHECK),
    ("migration timestamp free text", "INSERT INTO schema_migration VALUES (102, 'x', 'yesterday')", CHECK),
    ("birth date 30 February", PLAYER + "'1999-02-30', 1, 1)", CHECK),
    ("birth date month 13", PLAYER + "'1999-13-01', 1, 1)", CHECK),
    ("birth date 00", PLAYER + "'1999-00-00', 1, 1)", CHECK),
    # gameweeks
    ("gameweek number 39", f"INSERT INTO gameweek VALUES ('2026/27', 39, '{T}', 0, 0, 1, 1)", CHECK),
    ("boolean 2", f"INSERT INTO gameweek VALUES ('2026/27', 16, '{T}', 2, 0, 1, 1)", CHECK),
    ("gameweek run FK", f"INSERT INTO gameweek VALUES ('2026/27', 16, '{T}', 0, 0, 99, 99)", FK),
    ("STRICT type", f"INSERT INTO gameweek VALUES ('2026/27', 'x', '{T}', 0, 0, 1, 1)", TYPE),
    ("gameweek in season-granularity season", f"INSERT INTO gameweek VALUES ('2025/26', 1, '{T}', 1, 1, 1, 1)", "requires a match-granularity season"),
    # ingestion runs (C-12, C-17)
    ("failed run needs category", f"{RUN}) VALUES ('FPL', 'x', '{T}', '{T}', 'failed')", CHECK),
    ("succeeded run has no category", f"{RUN}, failure_category) VALUES ('FPL', 'x', '{T}', '{T}', 'succeeded', 'c')", CHECK),
    ("latest final gameweek: both or neither", f"{RUN}, latest_final_season_id) VALUES ('FPL', 'x', '{T}', '{T}', 'succeeded', '2026/27')", CHECK),
    ("latest final gameweek must exist", f"{RUN}, latest_final_season_id, latest_final_gameweek_number) VALUES ('FPL', 'x', '{T}', '{T}', 'succeeded', '2026/27', 20)", FK),
    ("run outcome value", f"{RUN}) VALUES ('FPL', 'x', '{T}', '{T}', 'pending')", CHECK),
    # mappings (C-16, D5)
    ("club mapping needs club season", "INSERT INTO club_provider_mapping VALUES ('FPL', '2024/25', '1', 1, '3', 1)", FK),
    ("club mapping duplicate code", "INSERT INTO club_provider_mapping VALUES ('FPL', '2026/27', '2', 2, '3', 1)", UNIQUE),
    ("player mapping duplicate code", "INSERT INTO player_provider_mapping VALUES ('FPL', '2026/27', '6', 2, '100', 1)", UNIQUE),
    ("player mapped twice in a season", "INSERT INTO player_provider_mapping VALUES ('FPL', '2026/27', '7', 1, '101', 1)", UNIQUE),
    ("FPL player mapping needs code", "INSERT INTO player_provider_mapping VALUES ('FPL', '2026/27', '8', 2, NULL, 1)", CHECK),
    # player seasons (C-1, availability)
    ("player season duplicate", "INSERT INTO player_season VALUES (1, '2026/27', 1, 'DEF', 'active', NULL, 'a', 1, 1, NULL, NULL)", UNIQUE),
    ("player season club not in season", "INSERT INTO player_season VALUES (2, '2026/27', 3, 'DEF', 'active', NULL, 'a', 1, 1, NULL, NULL)", FK),
    ("player season in season-granularity season", "INSERT INTO player_season VALUES (2, '2025/26', 3, 'DEF', 'active', NULL, 'a', 1, 1, NULL, NULL)", "requires a match-granularity season"),
    ("availability unknown value", "INSERT INTO player_season VALUES (2, '2026/27', 1, 'DEF', 'inactive', 'injured', 'i', 1, 1, NULL, NULL)", CHECK),
    ("negative price", "INSERT INTO player_season VALUES (2, '2026/27', 1, 'DEF', 'active', NULL, 'a', 1, 1, -1, NULL)", CHECK),
    ("ownership over 100%", "INSERT INTO player_season VALUES (2, '2026/27', 1, 'DEF', 'active', NULL, 'a', 1, 1, 50, 100.1)", CHECK),
    ("unavailable but active", "INSERT INTO player_season VALUES (2, '2026/27', 1, 'DEF', 'active', 'unavailable_to_league', 'u', 1, 1, NULL, NULL)", CHECK),
    ("position code", "INSERT INTO position VALUES ('ST', 'Striker', 5)", CHECK),
    # lifecycle (C-11)
    ("lifecycle same status", "INSERT INTO lifecycle_transition (player_id, season_id, from_status, to_status, cause, run_id) VALUES (1, '2026/27', 'active', 'active', 'returned', 1)", CHECK),
    ("lifecycle cause mismatch", "INSERT INTO lifecycle_transition (player_id, season_id, from_status, to_status, cause, run_id) VALUES (1, '2026/27', 'inactive', 'active', 'provider_unavailable', 1)", CHECK),
    # fixtures (C-2, C-3, C-4)
    ("fixture same clubs", f"{FIX}('2026/27', NULL, NULL, 1, 1, NULL, NULL, 1, 1)", CHECK),
    ("fixture one score", f"{FIX}('2026/27', NULL, NULL, 1, 2, 1, NULL, 1, 1)", CHECK),
    ("fixture negative score", f"{FIX}('2026/27', NULL, NULL, 1, 2, -1, 0, 1, 1)", CHECK),
    ("fixture gameweek must exist", f"{FIX}('2026/27', 20, NULL, 1, 2, NULL, NULL, 1, 1)", FK),
    ("fixture clubs not in season", f"{FIX}('2027/28', NULL, NULL, 1, 2, NULL, NULL, 1, 1)", FK),
    ("fixture in season-granularity season", f"{FIX}('2025/26', NULL, NULL, 3, 4, NULL, NULL, 1, 1)", "requires a match-granularity season"),
    ("fixture mapping in another season (C-8)", "INSERT INTO fixture_provider_mapping VALUES ('FPL', '2025/26', '11', 1, NULL, 1)", FK),
    ("remove result while match rows exist", "UPDATE fixture SET home_score = NULL, away_score = NULL WHERE fixture_id = 1", "result cannot be removed"),
    # match rows (C-5, C-7, C-9, C-15)
    ("match row duplicate", PM + "(1, 1, '2026/27', 'away', NULL, 1)", UNIQUE),
    ("match row season differs from fixture", PM + "(1, 3, '2027/28', 'home', NULL, 1)", FK),
    ("match row without player season (C-15)", PM + "(2, 1, '2026/27', 'home', NULL, 1)", FK),
    ("match row for fixture without result (C-7)", PM + "(1, 2, '2026/27', 'home', NULL, 1)", "requires a fixture with an accepted result"),
    ("venue value", PM + "(1, 1, '2026/27', 'neutral', NULL, 1)", CHECK),
    ("match starts 2", PM + "(1, 1, '2026/27', 'home', 2, 1)", CHECK),
    ("negative statistic", "INSERT INTO player_past_season (player_id, season_id, goals_scored, created_by_run) VALUES (2, '2025/26', -1, 1)", CHECK),
    ("decimal in integer statistic", "INSERT INTO player_past_season (player_id, season_id, goals_scored, created_by_run) VALUES (2, '2025/26', 1.5, 1)", TYPE),
    ("negative decimal statistic", "INSERT INTO player_past_season (player_id, season_id, expected_goals, created_by_run) VALUES (2, '2025/26', -0.1, 1)", CHECK),
    ("past season row in match season", "INSERT INTO player_past_season (player_id, season_id, minutes, created_by_run) VALUES (2, '2026/27', 1, 1)", "requires a season-granularity season"),
    # write-once (R-10)
    ("update player_match", "UPDATE player_match SET minutes = 1", "write-once"),
    ("delete player_match", "DELETE FROM player_match", "write-once"),
    ("update player_past_season", "UPDATE player_past_season SET minutes = 1", "write-once"),
    ("update club mapping", "UPDATE club_provider_mapping SET provider_club_code = '9'", "write-once"),
    ("delete player mapping", "DELETE FROM player_provider_mapping", "write-once"),
    ("update fixture mapping", "UPDATE fixture_provider_mapping SET provider_fixture_code = '1'", "write-once"),
    ("delete club season", "DELETE FROM club_season WHERE club_id = 2", "write-once"),
    ("update lifecycle transition", "UPDATE lifecycle_transition SET cause = 'returned'", "write-once"),
    # RESTRICT foreign keys (R-7)
    ("delete referenced player", "DELETE FROM player WHERE player_id = 1", FK),
    ("re-key referenced club", "UPDATE club SET club_id = 99 WHERE club_id = 1", FK),
    # reference data and diagnostics
    ("availability duplicate", "INSERT INTO statistic_availability VALUES ('FPL', '2025/26', 'minutes', 0, 'x')", UNIQUE),
    ("availability unknown statistic", "INSERT INTO statistic_availability VALUES ('FPL', '2025/26', 'shots', 1, 'x')", FK),
    ("diagnostic severity", "INSERT INTO run_diagnostic (run_id, severity, kind, message) VALUES (1, 'info', 'per_90_mismatch', 'x')", CHECK),
    ("diagnostic kind", "INSERT INTO run_diagnostic (run_id, severity, kind, message) VALUES (1, 'warning', 'other', 'x')", CHECK),
    ("diagnostic player FK", "INSERT INTO run_diagnostic (run_id, severity, kind, player_id, message) VALUES (1, 'warning', 'per_90_mismatch', 99, 'x')", FK),
    ("diagnostic message required", "INSERT INTO run_diagnostic (run_id, severity, kind) VALUES (1, 'warning', 'per_90_mismatch')", NOT_NULL),
]


@pytest.mark.parametrize("sql, reason", [(s, r) for _, s, r in INVALID], ids=[n for n, _, _ in INVALID])
def test_invalid_write_rejected(populated, sql, reason):
    populated.execute("SAVEPOINT invalid_write")
    try:
        with pytest.raises(sqlite3.IntegrityError) as err:
            populated.execute(sql)
        assert reason in str(err.value)
    finally:
        populated.execute("ROLLBACK TO invalid_write")
        populated.execute("RELEASE invalid_write")


def test_autoincrement_never_reuses_a_committed_key(populated):
    c = populated
    top = c.execute("INSERT INTO club (name, short_name, created_by_run, last_updated_by_run) VALUES ('X', 'X', 1, 1)").lastrowid
    c.execute("DELETE FROM club WHERE club_id = ?", (top,))
    again = c.execute("INSERT INTO club (name, short_name, created_by_run, last_updated_by_run) VALUES ('Y', 'Y', 1, 1)").lastrowid
    assert again == top + 1


def test_fixed_width_timestamps_sort_as_time():
    assert ts(16, 9) < ts(16, 10) < "2026-12-16T10:00:00.000001Z" < ts(17, 0)
