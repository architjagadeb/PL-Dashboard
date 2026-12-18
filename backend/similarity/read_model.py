"""Read-only product read model: current-season per-90 rates with names, clubs and positions.

Per-90 rates come from the analysis code (read_snapshot, season_totals, per90), so they are the same
numbers the evaluation used. A statistic missing (NULL) in a played match makes the season value
missing, never zero (season_totals). The database is opened read-only and never changed.
"""

from __future__ import annotations

import sqlite3
import urllib.parse
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import per90, rate_codes, season_totals
from analysis.eda.source import read_snapshot

DEFAULT_DATABASE = Path("data/pl_dashboard.sqlite")


class ReadModelError(RuntimeError):
    """The database has no usable current dataset, or it changed while being read."""


@dataclass(frozen=True)
class ReadModel:
    dataset: dict            # version, finished_at_utc, season, latest final gameweek
    players: pd.DataFrame    # index player_id: name, club, position, minutes, lifecycle_status, per-90 columns
    labels: dict             # statistic_code -> label


def _read_only(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(path)
    return sqlite3.connect("file:" + urllib.parse.quote(str(path.resolve())) + "?mode=ro", uri=True, autocommit=True)


def _names(path: Path) -> tuple[int, str, pd.DataFrame]:
    conn = _read_only(path)
    try:
        conn.execute("BEGIN")
        row = conn.execute("SELECT dataset_version, latest_final_season_id FROM current_dataset").fetchone()
        if row is None:
            raise ReadModelError("the database has no successful ingestion run")
        names = pd.read_sql_query(
            "SELECT ps.player_id, p.display_name AS name, p.first_name, p.last_name, c.short_name AS club"
            " FROM player_season AS ps JOIN player AS p ON p.player_id = ps.player_id"
            " JOIN club AS c ON c.club_id = ps.club_id WHERE ps.season_id = ?", conn, params=(row[1],))
        return int(row[0]), row[1], names.set_index("player_id")
    finally:
        conn.close()


def load(database: Path = DEFAULT_DATABASE) -> ReadModel:
    version, season, names = _names(database)
    snapshot = read_snapshot(database, replace(EdaConfig(), dataset_version=version, season_id=season,
                                               include_inactive=True))
    if snapshot.dataset["version"] != version:  # an update finished between the two reads
        raise ReadModelError("the dataset changed while it was being read; try again")
    totals = season_totals(snapshot)
    codes = rate_codes(snapshot)
    rates = per90(totals, codes)
    players = (totals[["position_code", "minutes", "lifecycle_status"]].rename(columns={"position_code": "position"})
               .join(names, how="left").join(rates, how="left"))
    labels = dict(zip(snapshot.statistics["statistic_code"], snapshot.statistics["label"]))
    return ReadModel(snapshot.dataset, players, labels)
