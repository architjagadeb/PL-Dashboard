"""Every statement in SQL_QUERIES.md runs against the schema, returns the expected rows,
and uses the access paths INDEXING_STRATEGY.md relies on."""

import re

import pytest

from .conftest import DOCS, SEASON, load_minimal_dataset

PARAMS = {
    "season_id": SEASON, "include_inactive": 0, "player_id": 1, "provider_code": "FPL",
    "id_1": 1, "id_2": 2, "id_3": 99, "id_4": 98, "provider_player_id": "1", "provider_player_code": "101",
    "batch_season_1": SEASON, "batch_season_2": "2025/26", "batch_season_3": "2024/25",
}


def documented_queries():
    doc = (DOCS / "SQL_QUERIES.md").read_text()
    queries = {}
    for qid, block in re.findall(r"^## ([QV]-\d\d)\b.*?```sql\n(.*?)```", doc, re.S | re.M):
        queries[qid] = [re.sub(r"--[^\n]*", "", s).strip() for s in block.split(";") if s.strip()]
    return queries


QUERIES = documented_queries()


@pytest.fixture
def loaded(conn):
    load_minimal_dataset(conn)
    return conn


def run(c, sql):
    return c.execute(sql, {k: v for k, v in PARAMS.items() if f":{k}" in sql}).fetchall()


def test_all_sixteen_query_sets_documented():
    assert sorted(QUERIES) == [f"Q-0{i}" for i in range(1, 8)] + [f"V-0{i}" for i in range(1, 10)]


@pytest.mark.parametrize("qid", sorted(QUERIES))
def test_documented_query_runs(loaded, qid):
    for sql in QUERIES[qid]:
        run(loaded, sql)


def test_q01_status(loaded):
    assert run(loaded, QUERIES["Q-01"][0]) == [(1, "2026-12-16T15:48:42.000000Z", SEASON, 15)]
    assert run(loaded, QUERIES["Q-01"][1])[0][:2] == (1, "succeeded")


def test_q03_population_with_missing_counts(loaded):
    rows = {r[0]: r for r in run(loaded, QUERIES["Q-03"][0])}
    assert set(rows) == {1, 2}
    # match_rows, appearances, minutes total and missing count
    assert rows[1][11:15] == (1, 1, 90, 0)
    assert rows[2][11:15] == (1, 0, 0, 0)  # 0 minutes: a match row, not an appearance


def test_q03_excludes_inactive_unless_asked(loaded):
    loaded.execute("UPDATE player_season SET lifecycle_status = 'inactive', last_updated_by_run = 1 WHERE player_id = 2")
    assert [r[0] for r in run(loaded, QUERIES["Q-03"][0])] == [1]
    PARAMS["include_inactive"] = 1
    try:
        assert sorted(r[0] for r in run(loaded, QUERIES["Q-03"][0])) == [1, 2]
    finally:
        PARAMS["include_inactive"] = 0


def test_q05_history_has_opponent_and_venue(loaded):
    rows = run(loaded, QUERIES["Q-05"][0])
    assert [(r[0], r[2], r[4]) for r in rows] == [(15, "home", "Chelsea")]


def test_q06_past_season_null_resolves_through_availability(loaded):
    (row,) = run(loaded, QUERIES["Q-06"][0])
    assert row[1] == "2025/26"
    availability = {(s, code): rec for s, code, rec in run(loaded, QUERIES["Q-06"][1])}
    assert availability[("2025/26", "expected_goals")] == 1  # NULL + recorded → `missing`
    assert availability[("2025/26", "tackles")] == 1


def test_q07_unknown_ids_are_simply_absent(loaded):
    assert sorted(r[0] for r in run(loaded, QUERIES["Q-07"][0])) == [1, 2]


def test_v04_reports_only_gaps_in_batch_seasons(loaded):
    assert run(loaded, QUERIES["V-04"][0]) == []
    loaded.execute("DELETE FROM statistic_availability WHERE season_id IN ('2025/26', '2010/11') AND statistic_code = 'tackles'")
    assert run(loaded, QUERIES["V-04"][0]) == [("2025/26", "tackles")]  # 2010/11 is not in the batch


@pytest.mark.parametrize("qid", ["V-06", "V-07", "V-08", "V-09"])
def test_audits_find_no_problems(loaded, qid):
    results = [run(loaded, sql) for sql in QUERIES[qid]]
    if qid == "V-06":
        assert results == [[("ok",)], []]
    else:
        assert results == [[]]


def plan(c, sql):
    return " | ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN " + sql, {k: v for k, v in PARAMS.items() if f":{k}" in sql}))


def test_profile_and_history_use_primary_key_prefix(loaded):
    """INDEXING_STRATEGY section 7 rule 4: catch a change that turns these into full scans."""
    for sql in (QUERIES["Q-04"][0], QUERIES["Q-05"][0], QUERIES["Q-07"][0]):
        assert "SEARCH pm USING INDEX sqlite_autoindex_player_match_1 (player_id=?" in plan(loaded, sql)
    assert "SEARCH pps USING INDEX sqlite_autoindex_player_past_season_1 (player_id=?)" in plan(loaded, QUERIES["Q-06"][0])


def test_status_reads_run_table_backwards_without_sorting(loaded):
    for sql in QUERIES["Q-01"]:
        p = plan(loaded, sql)
        assert "SCAN ingestion_run" in p and "TEMP B-TREE" not in p


def test_directory_is_the_documented_full_scan(loaded):
    assert "SCAN pm USING INDEX sqlite_autoindex_player_match_1" in plan(loaded, QUERIES["Q-03"][0])
