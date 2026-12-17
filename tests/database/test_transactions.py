"""Ingestion transaction behaviour (RELATIONAL_SCHEMA sections 9, 9.1 and 11.2: TX-1 to TX-8).

File database in WAL mode, with separate connections for writer, second writer and reader.
"""

import sqlite3

import pytest

from backend.database.connection import connect

from .conftest import SEASON, T, finish_run, load_minimal_dataset, start_run, ts

DATA_TABLES = [
    "gameweek", "club", "club_season", "club_provider_mapping", "player", "player_provider_mapping",
    "player_season", "fixture", "fixture_provider_mapping", "player_match", "player_past_season", "lifecycle_transition",
]


def snapshot(c):
    return {t: c.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall() for t in DATA_TABLES}


def version(c):
    row = c.execute("SELECT dataset_version FROM current_dataset").fetchone()
    return row[0] if row else None


def count(c, table):
    return c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def second_ingestion(c):
    r = start_run(c, "20261223T154842Z", ts(23))
    c.execute("INSERT INTO gameweek VALUES (?, 16, ?, 1, 1, ?, ?)", (SEASON, ts(19), r, r))
    c.execute("UPDATE gameweek SET last_updated_by_run = ? WHERE season_id = ? AND gameweek_number = 15", (r, SEASON))
    c.execute("UPDATE player_season SET provider_status = 'd', last_updated_by_run = ? WHERE player_id = 1", (r,))
    f = c.execute(
        "INSERT INTO fixture (season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score, away_score,"
        " created_by_run, last_updated_by_run) VALUES (?, 16, ?, 2, 1, 2, 2, ?, ?)", (SEASON, ts(20), r, r)).lastrowid
    c.execute("INSERT INTO player_match (player_id, fixture_id, season_id, venue, minutes, created_by_run)"
              " VALUES (1, ?, ?, 'away', 45, ?)", (f, SEASON, r))
    return r


def test_tx5_run_row_cannot_point_at_a_missing_gameweek(conn):
    conn.execute("BEGIN IMMEDIATE")
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute(
            "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, outcome,"
            " latest_final_season_id, latest_final_gameweek_number) VALUES ('FPL', 'x', ?, ?, 'succeeded', ?, 1)",
            (T, T, SEASON))
    conn.execute("ROLLBACK")


def test_tx1_first_ingestion(conn):
    assert version(conn) is None
    r = load_minimal_dataset(conn)
    assert version(conn) == r == 1
    assert count(conn, "player_match") == 2
    assert conn.execute("SELECT latest_final_gameweek_number FROM current_dataset").fetchone() == (15,)


def test_tx2_subsequent_ingestion_keeps_provenance(conn):
    load_minimal_dataset(conn)
    r = second_ingestion(conn)
    finish_run(conn, r, 16)
    assert version(conn) == 2
    assert conn.execute("SELECT created_by_run, last_updated_by_run FROM player_season WHERE player_id = 1").fetchone() == (1, 2)
    assert conn.execute("SELECT fixture_id, created_by_run FROM player_match WHERE player_id = 1 ORDER BY 1").fetchall() == [(1, 1), (2, 2)]


def test_tx3_reingestion_creates_new_version_with_identical_data(conn):
    load_minimal_dataset(conn)
    before = snapshot(conn)
    r = start_run(conn)  # same archive run again; nothing changed, so nothing is written
    finish_run(conn, r, 15)
    assert version(conn) == 2
    assert snapshot(conn) == before


def test_tx4_mid_sequence_failure_leaves_nothing(conn):
    load_minimal_dataset(conn)
    before, runs = snapshot(conn), count(conn, "ingestion_run")
    r = start_run(conn, "20261230T154842Z", ts(30))
    conn.execute("INSERT INTO gameweek VALUES (?, 17, ?, 1, 1, ?, ?)", (SEASON, ts(26), r, r))
    f = conn.execute(
        "INSERT INTO fixture (season_id, gameweek_number, home_club_id, away_club_id, created_by_run, last_updated_by_run)"
        " VALUES (?, 17, 1, 2, ?, ?)", (SEASON, r, r)).lastrowid
    with pytest.raises(sqlite3.IntegrityError, match="accepted result"):
        conn.execute("INSERT INTO player_match (player_id, fixture_id, season_id, venue, created_by_run)"
                     " VALUES (1, ?, ?, 'home', ?)", (f, SEASON, r))
    conn.execute("ROLLBACK")
    assert snapshot(conn) == before
    assert count(conn, "ingestion_run") == runs
    assert version(conn) == 1


def test_tx4b_and_tx8_failed_run_recorded_separately(conn):
    load_minimal_dataset(conn)
    rolled_back = start_run(conn, "20261230T154842Z", ts(30))
    conn.execute("ROLLBACK")
    conn.execute("BEGIN IMMEDIATE")
    failed = conn.execute(
        "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, finished_at_utc,"
        " outcome, failure_category) VALUES ('FPL', '20261230T154842Z', ?, ?, ?, 'failed', 'validation')",
        (ts(30), ts(30), ts(30))).lastrowid
    conn.execute("INSERT INTO run_diagnostic (run_id, severity, kind, message) VALUES (?, 'failure', 'structural_failure', 'x')", (failed,))
    conn.execute("COMMIT")
    assert version(conn) == 1  # a failed attempt never becomes a dataset version
    assert conn.execute("SELECT outcome FROM ingestion_run ORDER BY run_id DESC LIMIT 1").fetchone() == ("failed",)
    assert failed == rolled_back  # TX-8: the rolled-back run_id is reused; it was never committed


def test_tx6_one_writer_at_a_time(db_path):
    writer, other = connect(db_path), sqlite3.connect(db_path, autocommit=True, timeout=0)
    start_run(writer)
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        other.execute("BEGIN IMMEDIATE")
    writer.execute("ROLLBACK")
    writer.close()
    other.close()


def test_tx7_reader_sees_last_commit_during_a_write(db_path):
    writer, reader = connect(db_path), connect(db_path)
    load_minimal_dataset(writer)
    r = second_ingestion(writer)
    assert version(reader) == 1 and count(reader, "gameweek") == 1
    finish_run(writer, r, 16)
    assert version(reader) == 2 and count(reader, "gameweek") == 2
    writer.close()
    reader.close()


def test_c13_failed_run_without_failure_diagnostic_is_detected(conn):
    """C-13 is enforced by C3, not the schema; the V-07 audit must catch a violation."""
    conn.execute(
        "INSERT INTO ingestion_run (provider_code, source_run_id, source_run_time_utc, started_at_utc, outcome,"
        " failure_category) VALUES ('FPL', 'x', ?, ?, 'failed', 'validation')", (T, T))
    bad = conn.execute(
        "SELECT r.run_id FROM ingestion_run AS r LEFT JOIN (SELECT run_id, MAX(severity = 'failure') AS has_failure"
        " FROM run_diagnostic GROUP BY run_id) AS d ON d.run_id = r.run_id"
        " WHERE (r.outcome = 'failed') <> COALESCE(d.has_failure, 0)").fetchall()
    assert bad == [(1,)]
