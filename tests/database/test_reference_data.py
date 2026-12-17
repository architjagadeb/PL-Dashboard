"""Reference seed (0002) against RELATIONAL_SCHEMA section 10 and the column checks (C-9)."""

import re


def test_seasons(conn):
    rows = conn.execute("SELECT season_id, granularity FROM season ORDER BY start_year").fetchall()
    assert len(rows) == 21
    assert rows[0] == ("2006/07", "season") and rows[-1] == ("2026/27", "match")
    assert [g for _, g in rows].count("match") == 1


def test_positions(conn):
    assert [r[0] for r in conn.execute("SELECT position_code FROM position ORDER BY sort_order")] == ["GKP", "DEF", "MID", "FWD"]


def test_catalogue_matches_both_statistic_tables(conn):
    codes = [r[0] for r in conn.execute("SELECT statistic_code FROM statistic ORDER BY sort_order")]
    assert len(codes) == 26
    for table in ("player_match", "player_past_season"):
        columns = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        assert [c for c in columns if c in codes] == codes  # same set, same order


def test_value_types_match_column_types(conn):
    types = {r[1]: r[2] for r in conn.execute("PRAGMA table_info(player_match)")}
    for code, value_type in conn.execute("SELECT statistic_code, value_type FROM statistic"):
        assert types[code] == {"integer": "INTEGER", "decimal": "REAL"}[value_type], code


def test_allows_negative_matches_column_checks(conn):
    for table in ("player_match", "player_past_season"):
        sql = conn.execute("SELECT sql FROM sqlite_schema WHERE name = ?", (table,)).fetchone()[0]
        for code, allows_negative in conn.execute("SELECT statistic_code, allows_negative FROM statistic"):
            line = next(l for l in sql.splitlines() if re.match(rf"\s+{code}\s", l))
            non_negative = f"{code} >= 0" in line or f"{code} IN (0, 1)" in line
            assert non_negative != bool(allows_negative), (table, code)


def test_availability_covers_every_season_and_statistic(conn):
    """V-04 / C-10 for every seeded season: one row per (FPL, season, statistic)."""
    assert conn.execute("SELECT count(*) FROM statistic_availability").fetchone()[0] == 21 * 26
    missing = conn.execute(
        "SELECT s.season_id, st.statistic_code FROM season AS s CROSS JOIN statistic AS st"
        " LEFT JOIN statistic_availability AS sa ON sa.provider_code = 'FPL' AND sa.season_id = s.season_id"
        " AND sa.statistic_code = st.statistic_code WHERE sa.provider_code IS NULL").fetchall()
    assert missing == []


BOUNDARIES = {  # first season recorded, ANALYTICAL_FEASIBILITY 4.5 (Inferred)
    "tackles": 2025, "clearances_blocks_interceptions": 2025, "recoveries": 2025,
    "defensive_contribution": 2024,
    "expected_goals": 2022, "expected_assists": 2022, "expected_goal_involvements": 2022,
    "expected_goals_conceded": 2022, "starts": 2022,
    "influence": 2016, "creativity": 2016, "threat": 2016, "ict_index": 2016,
}


def test_availability_follows_the_provisional_boundaries(conn):
    rows = conn.execute(
        "SELECT sa.statistic_code, s.start_year, sa.is_recorded, sa.evidence FROM statistic_availability AS sa"
        " JOIN season AS s ON s.season_id = sa.season_id").fetchall()
    for code, year, recorded, evidence in rows:
        expected = 0 if year < BOUNDARIES.get(code, 0) else 1
        assert recorded == expected, (code, year)
        if year < 2026:
            assert evidence.startswith("Inferred, provisional"), (code, year)
    assert sum(1 for r in rows if r[2] == 0) == 3 * 19 + 18 + 5 * 16 + 4 * 10
