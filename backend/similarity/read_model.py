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
from analysis.eda.source import Snapshot, read_snapshot

DEFAULT_DATABASE = Path("data/pl_dashboard.sqlite")


class ReadModelError(RuntimeError):
    """The database has no usable current dataset, or it changed while being read."""


@dataclass(frozen=True)
class ReadModel:
    dataset: dict            # version, finished_at_utc, season, latest final gameweek
    players: pd.DataFrame    # index player_id: name, first/last name, birth_date, club (short), club_id, club_name,
                             # position, minutes, lifecycle_status, availability, per-90 columns
    labels: dict             # statistic_code -> label
    # Added for the profile API; not used by similarity.
    totals: pd.DataFrame | None = None      # index player_id: appearances and season totals by statistic_code
    statistics: pd.DataFrame | None = None  # catalogue: statistic_code, label, unit, value_type, sort_order
    not_recorded: frozenset = frozenset()   # statistic codes the provider did not record this season
    # Added for the directory and leaderboards; not used by similarity.
    market: pd.DataFrame | None = None      # index player_id: price (millions of pounds), selected_by (percent)
    snapshot: Snapshot | None = None        # match rows, for totals over the latest gameweeks
    opponents: pd.Series | None = None      # index (player_id, fixture_id): the opponent's short name

    def window_totals(self, gameweeks: int) -> pd.DataFrame:
        """Totals over the latest ``gameweeks`` final gameweeks, with season_totals' missing-value rules."""
        last = int(self.dataset["latest_final_gameweek_number"])
        m = self.snapshot.matches
        m = m[m["gameweek_number"].between(last - gameweeks + 1, last)]
        return season_totals(self.snapshot, m)[["appearances", *self.snapshot.stat_codes]]


def _read_only(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(path)
    return sqlite3.connect("file:" + urllib.parse.quote(str(path.resolve())) + "?mode=ro", uri=True, autocommit=True)


def _names(path: Path) -> tuple[int, str, pd.DataFrame, pd.Series]:
    conn = _read_only(path)
    try:
        conn.execute("BEGIN")
        row = conn.execute("SELECT dataset_version, latest_final_season_id FROM current_dataset").fetchone()
        if row is None:
            raise ReadModelError("the database has no successful ingestion run")
        names = pd.read_sql_query(
            "SELECT ps.player_id, p.display_name AS name, p.first_name, p.last_name, p.birth_date,"
            " c.short_name AS club, c.club_id, c.name AS club_name,"
            " ps.price_tenths / 10.0 AS price, ps.selected_by_percent AS selected_by"
            " FROM player_season AS ps JOIN player AS p ON p.player_id = ps.player_id"
            " JOIN club AS c ON c.club_id = ps.club_id WHERE ps.season_id = ?", conn, params=(row[1],))
        opponents = pd.read_sql_query(
            "SELECT pmc.player_id, pmc.fixture_id, c.short_name AS opponent FROM player_match_club AS pmc"
            " JOIN club AS c ON c.club_id = pmc.opponent_club_id WHERE pmc.season_id = ?", conn, params=(row[1],))
        return (int(row[0]), row[1], names.set_index("player_id"),
                opponents.set_index(["player_id", "fixture_id"])["opponent"].sort_index())
    finally:
        conn.close()


def load(database: Path = DEFAULT_DATABASE) -> ReadModel:
    version, season, names, opponents = _names(database)
    snapshot = read_snapshot(database, replace(EdaConfig(), dataset_version=version, season_id=season,
                                               include_inactive=True))
    if snapshot.dataset["version"] != version:  # an update finished between the two reads
        raise ReadModelError("the dataset changed while it was being read; try again")
    totals = season_totals(snapshot)
    codes = rate_codes(snapshot)
    rates = per90(totals, codes)
    players = (totals[["position_code", "minutes", "lifecycle_status", "availability"]]
               .rename(columns={"position_code": "position"})
               .join(names.drop(columns=["price", "selected_by"]), how="left").join(rates, how="left"))
    labels = dict(zip(snapshot.statistics["statistic_code"], snapshot.statistics["label"]))
    a = snapshot.availability
    not_recorded = frozenset(a.loc[(a["season_id"] == season) & (a["is_recorded"] == 0), "statistic_code"])
    return ReadModel(snapshot.dataset, players, labels, totals[["appearances", *snapshot.stat_codes]],
                     snapshot.statistics.reset_index(drop=True), not_recorded,
                     names[["price", "selected_by"]].astype(float).reindex(players.index), snapshot, opponents)
