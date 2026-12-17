"""TEMPORARY database access for Phase 5.1 EDA only.

This module is a stop-gap until C4's read interface exists (SYSTEM_ARCHITECTURE: C5 and T1 read C4
through that interface). It is deliberately isolated:
- it opens the database READ-ONLY (SQLite `mode=ro`) and never writes;
- nothing outside analysis/eda imports it, and it is not a repository or store layer;
- it reads no player names (EDA reports use internal IDs only).
Replace it with the C4 read interface when that is built; do not extend it into one.

The reads follow SQL_QUERIES Q-01, Q-03 and Q-05 (current dataset, population, current-season matches).
"""

from __future__ import annotations

import sqlite3
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from analysis.eda.config import EdaConfig


class DatasetMismatch(Exception):
    """The requested dataset version is not the current one, so it cannot be read."""


@dataclass(frozen=True)
class Snapshot:
    dataset: dict            # actual version read, finish time, latest final season and gameweek
    statistics: pd.DataFrame  # statistic catalogue, in sort order
    players: pd.DataFrame     # player_id, position_code, lifecycle_status, availability
    matches: pd.DataFrame     # one row per player and fixture, with gameweek_number
    past: pd.DataFrame        # past-season totals; NULL (NaN) where not recorded
    availability: pd.DataFrame  # season_id, statistic_code, is_recorded

    @property
    def stat_codes(self) -> list[str]:
        return list(self.statistics["statistic_code"])


def _connect_read_only(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(path)
    uri = "file:" + urllib.parse.quote(str(path.resolve())) + "?mode=ro"
    return sqlite3.connect(uri, uri=True, autocommit=True)


def read_snapshot(path: Path, config: EdaConfig) -> Snapshot:
    conn = _connect_read_only(path)
    try:
        conn.execute("BEGIN")  # one consistent read (WAL snapshot) for every query below
        row = conn.execute("SELECT dataset_version, finished_at_utc, latest_final_season_id,"
                           " latest_final_gameweek_number FROM current_dataset").fetchone()
        if row is None:
            raise DatasetMismatch("the database has no successful ingestion run, so there is no dataset to read")
        actual = int(row[0])
        if actual != config.dataset_version:
            raise DatasetMismatch(
                f"requested dataset version {config.dataset_version}, but the current dataset is {actual}. "
                "Only the current version exists in current_dataset; pass --dataset-version "
                f"{actual} to analyse it.")
        if row[2] != config.season_id:
            raise DatasetMismatch(f"the current dataset's latest final season is {row[2]}, not {config.season_id}")
        dataset = {"version": actual, "finished_at_utc": row[1], "latest_final_season_id": row[2],
                   "latest_final_gameweek_number": row[3]}

        q = lambda sql, *p: pd.read_sql_query(sql, conn, params=p)  # noqa: E731
        statistics = q("SELECT statistic_code, label, unit, value_type, allows_negative, is_additive, sort_order"
                       " FROM statistic ORDER BY sort_order")
        codes = list(statistics["statistic_code"])
        players = q("SELECT player_id, position_code, lifecycle_status, availability FROM player_season"
                    " WHERE season_id = ? AND (? = 1 OR lifecycle_status = 'active') ORDER BY player_id",
                    config.season_id, int(config.include_inactive))
        cols = ", ".join(f"pm.{c}" for c in codes)
        matches = q(f"SELECT pm.player_id, pm.fixture_id, f.gameweek_number, pm.venue, {cols}"
                    " FROM player_match AS pm JOIN fixture AS f ON f.fixture_id = pm.fixture_id"
                    " WHERE pm.season_id = ? ORDER BY pm.player_id, f.gameweek_number, pm.fixture_id",
                    config.season_id)
        past = q(f"SELECT player_id, season_id, {', '.join(codes)} FROM player_past_season"
                 " ORDER BY player_id, season_id")
        availability = q("SELECT season_id, statistic_code, is_recorded FROM statistic_availability"
                         " ORDER BY season_id, statistic_code")
        matches = matches[matches["player_id"].isin(players["player_id"])].reset_index(drop=True)
        return Snapshot(dataset, statistics, players, matches, past, availability)
    finally:
        conn.close()
