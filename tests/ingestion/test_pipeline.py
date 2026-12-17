"""Ingestion behaviour on synthetic archives (DATA_FLOW 5–7; VALIDATION_RULES.md)."""

from __future__ import annotations

import gzip
import json
import sqlite3
import time

import pytest

from backend.database import store as store_module
from backend.database.connection import connect
from backend.ingestion.pipeline import ingest, preview

from .archive_builder import SEASON_LABEL, stats, write_run
from .conftest import RUN_0, RUN_1, RUN_2

DATA_TABLES = ["gameweek", "club", "club_season", "club_provider_mapping", "player", "player_provider_mapping",
               "player_season", "lifecycle_transition", "fixture", "fixture_provider_mapping", "player_match",
               "player_past_season"]


def snapshot(query):
    return {t: query(f"SELECT * FROM {t} ORDER BY 1, 2") for t in DATA_TABLES}


def failures(query, run_id):
    return query("SELECT severity, kind FROM run_diagnostic WHERE run_id = ? ORDER BY diagnostic_id", run_id)


def assert_rejected(result, query, category, *, error_kind=None):
    assert result.outcome == "failed" and result.failure_category == category, result.message
    rows = failures(query, result.run_id)
    assert ("failure", category) in rows  # C-13: at least one failure diagnostic
    if error_kind:
        assert ("error", error_kind) in rows
    assert query("SELECT outcome, failure_category FROM ingestion_run WHERE run_id = ?", result.run_id) == [("failed", category)]


# ---------- the happy path

def test_first_ingestion(run, data, query):
    result = run(RUN_1, data)
    assert result.outcome == "succeeded" and result.run_id == 1
    assert query("SELECT dataset_version, latest_final_gameweek_number FROM current_dataset") == [(1, 2)]
    assert query("SELECT count(*) FROM player_match") == [(6,)]
    assert query("SELECT count(*) FROM fixture WHERE home_score IS NOT NULL") == [(2,)]  # gameweek 3 not final
    assert query("SELECT player_id, lifecycle_status, availability FROM player_season ORDER BY 1") == [
        (1, "active", None), (2, "active", None), (3, "inactive", "unavailable_to_league")]
    assert query("SELECT count(*) FROM lifecycle_transition") == [(0,)]  # first stored state: no transition
    assert query("SELECT venue FROM player_match WHERE player_id = 1 ORDER BY fixture_id") == [("home",), ("away",)]
    assert query("SELECT bps, expected_goals FROM player_match WHERE player_id = 1 AND fixture_id = 2") == [(-2, 0.05)]


def test_not_recorded_values_stored_as_null(run, data, query):
    run(RUN_1, data)
    rows = dict(query("SELECT season_id, expected_goals FROM player_past_season WHERE player_id = 1"))
    assert rows == {"2025/26": 4.1, "2020/21": None}  # xG not recorded before 2022/23 (0003, provisional)
    assert query("SELECT tackles FROM player_past_season WHERE season_id = '2025/26'") == [(11,)]


def test_reingestion_is_idempotent(run, data, query):
    run(RUN_1, data)
    before = snapshot(query)
    result = run(RUN_1, data)
    assert result.outcome == "succeeded" and result.run_id == 2
    assert all(v == 0 for v in result.counts.values()), result.counts
    assert snapshot(query) == before
    assert query("SELECT dataset_version FROM current_dataset") == [(2,)]


def test_dry_run_writes_nothing(run, data, query):
    result = run(RUN_1, data, dry_run=True)
    assert result.outcome == "dry_run" and result.counts["match_rows_new"] == 6
    assert query("SELECT count(*) FROM ingestion_run") == [(0,)]
    assert query("SELECT count(*) FROM player") == [(0,)]


def test_version_2_manifest_with_final_labels(run, data, query):
    assert run(RUN_1, data, version=2).outcome == "succeeded"


def test_subset_preview(archive, data):
    write_run(archive, RUN_1, data)
    batch, diagnostics = preview(archive, RUN_1, 2)
    assert [p.provider_player_id for p in batch.players] == ["1", "2"] and diagnostics == []


def test_event_live_difference_is_a_warning(run, data, query):
    data["live_overrides"][(1, 1)] = {"bps": 31}
    result = run(RUN_1, data)
    assert result.outcome == "succeeded" and result.warnings == 1
    assert query("SELECT severity, kind, statistic_code, difference FROM run_diagnostic") == [
        ("warning", "event_live_difference", "bps", 1.0)]


# ---------- gates

def test_gate0_refused_while_another_ingestion_runs(run, data, db, archive, query):
    write_run(archive, RUN_1, data)
    holder = sqlite3.connect(db, autocommit=True)
    holder.execute("BEGIN IMMEDIATE")
    try:
        started = time.monotonic()
        result = ingest(archive, db, RUN_1)
        assert time.monotonic() - started < 1.0  # refused at once, not after waiting for the lock
    finally:
        holder.execute("ROLLBACK")
        holder.close()
    assert result.outcome == "refused"
    assert query("SELECT count(*) FROM ingestion_run") == [(0,)]


def test_gate1_older_run_rejected(run, data, query):
    run(RUN_2, data)
    assert_rejected(run(RUN_0, data), query, "run_order")
    assert query("SELECT dataset_version FROM current_dataset") == [(1,)]


def test_run_ids_compared_as_times_not_text(run, data, query):
    """I-6: '…T154842Z' vs '…T154842.5Z' — as text '.' < 'Z' would put the later run first."""
    assert run("20261216T154842.500000Z", data).outcome == "succeeded"
    assert_rejected(run("20261216T154842Z", data), query, "run_order")


def test_gate2_checksum_mismatch(archive, db, data, query, tmp_path):
    write_run(archive, RUN_1, data)
    target = next((archive / SEASON_LABEL / "element-summary" / "2").glob("*.json.gz"))
    body = json.loads(gzip.decompress(target.read_bytes()))
    body["history"][0]["minutes"] = 89
    target.write_bytes(gzip.compress(json.dumps(body).encode()))
    assert_rejected(ingest(archive, db, RUN_1), query, "integrity_failure")


def test_gate2_missing_file(archive, db, data, query):
    write_run(archive, RUN_1, data)
    next((archive / SEASON_LABEL / "fixtures").glob("*.json.gz")).unlink()
    assert_rejected(ingest(archive, db, RUN_1), query, "integrity_failure")


@pytest.mark.parametrize("manifest", [{"status": "partial"}, {"failures": [{"endpoint": "x"}]},
                                      {"captured_counts": {"bootstrap_static": 1, "fixtures": 1, "event_live": 2, "element_summary": 2}}])
def test_gate3_incomplete_run(run, data, query, manifest):
    assert_rejected(run(RUN_1, data, manifest=manifest), query, "incomplete_run")


def test_gate3_provisional_file(run, data, query):
    result = run(RUN_1, data, version=2, labels={"element-summary/1": "provisional"})
    assert_rejected(result, query, "provisional_data")


def test_d4_v1_finality_evidence_missing(run, data, query):
    assert_rejected(run(RUN_1, data, manifest={"current_gameweek_data_checked": False}), query, "finality_failure")


def test_d4_v1_finality_contradicted(run, data, query):
    assert_rejected(run(RUN_1, data, manifest={"current_gameweek": 3}), query, "finality_failure")


def test_d1_6_history_row_in_unconfirmed_gameweek(run, data, query):
    data["events"][1]["data_checked"] = False  # gameweek 2 (current) not confirmed
    result = run(RUN_1, data)
    assert result.outcome == "failed" and result.failure_category in ("finality_failure", "incomplete_run")


def test_unexpected_structure(run, data, query):
    data["players"][1]["team"] = "1"  # string where an integer is expected
    assert_rejected(run(RUN_1, data), query, "unexpected_structure")


# ---------- validation (errors reject)

def test_additive_mismatch(run, data, query):
    data["total_overrides"][1] = {"goals_scored": 2}
    assert_rejected(run(RUN_1, data), query, "additive_mismatch", error_kind="additive_mismatch")
    assert query("SELECT count(*) FROM player") == [(0,)]


def test_decimal_additive_check_is_exact(run, data, query):
    data["total_overrides"][1] = {"expected_goals": "0.67"}  # 0.61 + 0.05 = 0.66 exactly
    assert_rejected(run(RUN_1, data), query, "additive_mismatch")


def test_fixture_with_the_same_club_twice_is_structural(run, data, query):
    data["fixtures"][0]["team_a"] = 1  # 'Alpha v Alpha'; history rows' opponents no longer match either
    result = run(RUN_1, data)
    assert result.outcome == "failed" and result.failure_category == "structural_failure"


@pytest.mark.parametrize("override", [{"opponent_team": 1}, {"team_h_score": 3}, {"round": 2}, {"fixture": 99}])
def test_venue_contract(run, data, query, override):
    """RELATIONAL_SCHEMA 8.1: opponent is the fixture's other club; scores and round agree; fixture exists."""
    data["history_overrides"][(1, 1)] = override
    assert_rejected(run(RUN_1, data), query, "structural_failure", error_kind="structural_failure")


def test_two_clubs_with_one_code_is_an_identity_conflict(run, data, query):
    data["teams"][1]["code"] = 3
    assert_rejected(run(RUN_1, data), query, "identity_conflict", error_kind="identity_conflict")
    assert query("SELECT count(*) FROM club") == [(0,)]


def test_club_code_already_mapped_this_season_is_not_merged(run, data, query):
    """A new provider club ID whose code matches a club already mapped this season under another ID."""
    run(RUN_1, data)
    data["teams"][0]["id"] = 9
    for p in data["players"].values():
        p["team"] = 9 if p["team"] == 1 else p["team"]
    for f in data["fixtures"]:
        f["team_h"], f["team_a"] = (9 if f["team_h"] == 1 else f["team_h"]), (9 if f["team_a"] == 1 else f["team_a"])
    result = run(RUN_2, data)
    assert result.outcome == "failed"
    assert ("error", "identity_conflict") in failures(query, result.run_id)
    assert query("SELECT count(*) FROM club") == [(2,)]


def test_duplicate_code_is_an_identity_conflict(run, data, query):
    data["players"][2]["code"] = 1001
    assert_rejected(run(RUN_1, data), query, "identity_conflict", error_kind="identity_conflict")


def test_nonzero_value_where_not_recorded_rejects(run, data, query):
    data["history_past"][1][1] = ("2020/21", stats(minutes=1500, expected_goals=1.2))
    assert_rejected(run(RUN_1, data), query, "structural_failure")
    # the diagnostic names the player, season, statistic and supplied value
    assert query("SELECT provider_reference, season_id, statistic_code, expected_value, observed_value FROM run_diagnostic"
                 " WHERE severity = 'error'") == [("FPL:element:1", "2020/21", "expected_goals", 0.0, 1.2)]


# ---------- staging: I-1 and the OQ-04 interim rule

def test_changed_final_match_row_rejected(run, data, query):
    run(RUN_1, data)
    before = snapshot(query)
    data["history"][1][0] = (1, stats(minutes=90, goals_scored=2, bps=30, influence=40.2, expected_goals=0.61, starts=1))
    assert_rejected(run(RUN_2, data), query, "changed_final_match", error_kind="changed_final_match")
    assert snapshot(query) == before and query("SELECT dataset_version FROM current_dataset") == [(1,)]


def test_changed_past_season_total_rejected(run, data, query):
    run(RUN_1, data)
    data["history_past"][1][0] = ("2025/26", stats(minutes=2001, goals_scored=5, starts=22, expected_goals=4.10, tackles=11))
    assert_rejected(run(RUN_2, data), query, "changed_final_match")


def test_changed_fixture_result_rejected(run, data, query):
    run(RUN_1, data)
    data["fixtures"][0]["team_h_score"] = 3
    assert_rejected(run(RUN_2, data), query, "changed_final_match")


def test_missing_stored_match_row_rejected(run, data, query):
    run(RUN_1, data)
    data["history"][2] = data["history"][2][1:]
    assert_rejected(run(RUN_2, data), query, "changed_final_match")


def test_conflicting_birth_date_rejected(run, data, query):
    run(RUN_1, data)
    data["players"][1]["birth_date"] = "1998-01-02"
    assert_rejected(run(RUN_2, data), query, "identity_conflict")


def test_missing_birth_date_is_not_a_conflict(run, data, query):
    run(RUN_1, data)
    data["players"][1]["birth_date"] = None
    assert run(RUN_2, data).outcome == "succeeded"
    assert query("SELECT birth_date FROM player WHERE player_id = 1") == [("1998-01-01",)]


# ---------- updates, new data and lifecycle

def test_new_gameweek_adds_rows_and_keeps_provenance(run, data, query):
    run(RUN_1, data)
    data["events"][1]["is_current"] = False
    data["events"][2].update(finished=True, data_checked=True, is_current=True)
    data["fixtures"][2].update(team_h_score=0, team_a_score=0)
    for pid in (1, 2, 3):
        data["history"][pid].append((3, stats(minutes=10)))
    data["players"][1]["web_name"] = "Ada One"
    result = run(RUN_2, data)
    assert result.outcome == "succeeded", result.message
    assert query("SELECT count(*) FROM player_match WHERE created_by_run = 2") == [(3,)]
    assert query("SELECT display_name, created_by_run, last_updated_by_run FROM player WHERE player_id = 1") == [("Ada One", 1, 2)]
    assert query("SELECT created_by_run, last_updated_by_run FROM player WHERE player_id = 2") == [(1, 1)]


def test_lifecycle_transitions(run, data, query):
    run(RUN_1, data)
    removed = data["players"].pop(2)  # absent from a complete run
    history = data["history"].pop(2)
    data["players"][3]["status"] = "a"  # returns
    assert run(RUN_2, data).outcome == "succeeded"
    assert query("SELECT player_id, from_status, to_status, cause FROM lifecycle_transition ORDER BY player_id") == [
        (2, "active", "inactive", "absent_from_complete_run"), (3, "inactive", "active", "returned")]
    data["players"][2], data["history"][2] = removed, history
    data["players"][1]["status"] = "u"
    assert run("20261230T120000Z", data).outcome == "succeeded"
    assert query("SELECT player_id, cause FROM lifecycle_transition WHERE run_id = 3 ORDER BY 1") == [
        (1, "provider_unavailable"), (2, "returned")]
    assert query("SELECT availability FROM player_season WHERE player_id = 1") == [("unavailable_to_league",)]


# ---------- commit failure and recording

def test_commit_failure_rolls_back_everything(run, data, query, monkeypatch):
    def boom(self, rows):
        raise sqlite3.OperationalError("disk I/O error (simulated)")
    monkeypatch.setattr(store_module.IngestionStore, "insert_past_seasons", boom)
    assert_rejected(run(RUN_1, data), query, "commit_failure")
    assert query("SELECT count(*) FROM player_match") == [(0,)] and query("SELECT * FROM current_dataset") == []


def test_every_failed_run_has_a_failure_diagnostic(run, data, query):
    run(RUN_1, data, manifest={"status": "partial"})
    data["total_overrides"][1] = {"goals_scored": 9}
    run(RUN_2, data)
    bad = query("SELECT r.run_id FROM ingestion_run AS r LEFT JOIN (SELECT run_id, MAX(severity = 'failure') AS f"
                " FROM run_diagnostic GROUP BY run_id) AS d ON d.run_id = r.run_id"
                " WHERE (r.outcome = 'failed') <> COALESCE(d.f, 0)")
    assert bad == [] and query("SELECT count(*) FROM ingestion_run WHERE outcome = 'failed'") == [(2,)]


def test_outcomes_logged_to_s4(run, data, tmp_path):
    run(RUN_1, data)
    run(RUN_0, data)
    lines = [json.loads(l) for l in (tmp_path / "ingestion.log").read_text().splitlines()]
    assert [(l["outcome"], l["failure_category"]) for l in lines] == [("succeeded", None), ("failed", "run_order")]


def test_schema_must_be_migrated(archive, data, tmp_path):
    write_run(archive, RUN_1, data)
    empty = tmp_path / "empty.sqlite"
    connect(empty).close()
    with pytest.raises(RuntimeError, match="not up to date"):
        ingest(archive, empty, RUN_1)


def test_fixture_stats_compared_with_history(run, data, query):
    data["fixtures"][0]["stats"] = [
        {"identifier": "goals_scored", "h": [{"value": 1, "element": 1}], "a": []},   # agrees with history
        {"identifier": "bps", "h": [{"value": 31, "element": 1}], "a": [{"value": 10, "element": 2}]},  # player 1 differs
    ]
    result = run(RUN_1, data)
    assert result.outcome == "succeeded" and result.warnings == 1
    assert query("SELECT kind, statistic_code FROM run_diagnostic") == [("consistency_difference", "bps")]
