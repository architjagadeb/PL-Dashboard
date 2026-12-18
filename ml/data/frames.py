"""Read-only modelling frames from the V1 database (ML_ROADMAP section 3, Stage 1).

Three frames, all built from the current dataset in one consistent read:

- ``matches``: one row per player and fixture (the database key, so a double gameweek is two rows),
  with gameweek, kickoff, venue, the player's club, the opponent, his position and all 26 statistics.
  A NULL statistic stays NaN; it is never turned into zero.
- ``gameweeks``: one row per player and gameweek. A double gameweek's two fixtures are summed and
  ``fixtures`` says how many there were (1 or 2). A statistic NULL in a played fixture makes the
  gameweek value NaN, the same rule as V1's season totals.
- ``blank_gameweeks``: every (club, final gameweek) with no fixture.

``per90(data, gameweeks)`` gives per-90 rates over any set of gameweeks by calling V1's own
``season_totals`` and ``per90`` (analysis.eda.frames), so a window's numbers are exactly what V1
would compute for the same matches. Nothing here writes to the database.
"""

from __future__ import annotations

import sqlite3
import urllib.parse
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import per90 as v1_per90
from analysis.eda.frames import rate_codes, season_totals
from analysis.eda.source import Snapshot, read_snapshot

DEFAULT_DATABASE = Path("data/pl_dashboard.sqlite")


@dataclass(frozen=True)
class MLData:
    dataset: dict                  # version, finish time, season, latest final gameweek
    snapshot: Snapshot             # V1's snapshot, for reuse of its totals and per-90 code
    matches: pd.DataFrame          # player × fixture
    gameweeks: pd.DataFrame        # player × gameweek (doubles summed)
    blank_gameweeks: pd.DataFrame  # club × final gameweek with no fixture
    final_gameweeks: tuple[int, ...]
    stat_codes: tuple[str, ...]    # the 26 statistics, catalogue order
    rate_codes: tuple[str, ...]    # those with a per-90 rate (minutes and starts excluded by V1)


def _read_only(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(path)
    return sqlite3.connect("file:" + urllib.parse.quote(str(path.resolve())) + "?mode=ro", uri=True, autocommit=True)


def _current(path: Path) -> tuple[int, str]:
    conn = _read_only(path)
    try:
        row = conn.execute("SELECT dataset_version, latest_final_season_id FROM current_dataset").fetchone()
    finally:
        conn.close()
    if row is None:
        raise LookupError("the database has no successful ingestion run")
    return int(row[0]), row[1]


def _context(path: Path, season: str) -> tuple[pd.DataFrame, pd.DataFrame, list[int], list[int]]:
    """Fixture context per player match, fixtures, final gameweeks and clubs, in one read transaction."""
    conn = _read_only(path)
    try:
        conn.execute("BEGIN")
        q = lambda sql, *p: pd.read_sql_query(sql, conn, params=p)  # noqa: E731
        context = q("SELECT pmc.player_id, pmc.fixture_id, pmc.club_id, pmc.opponent_club_id, f.kickoff_utc"
                    " FROM player_match_club AS pmc JOIN fixture AS f ON f.fixture_id = pmc.fixture_id"
                    " WHERE pmc.season_id = ?", season)
        fixtures = q("SELECT fixture_id, gameweek_number, home_club_id, away_club_id FROM fixture WHERE season_id = ?",
                     season)
        final = q("SELECT gameweek_number FROM gameweek WHERE season_id = ? AND is_finished = 1 AND is_data_checked = 1"
                  " ORDER BY gameweek_number", season)
        clubs = q("SELECT club_id FROM club_season WHERE season_id = ?", season)
        return context, fixtures, [int(g) for g in final["gameweek_number"]], [int(c) for c in clubs["club_id"]]
    finally:
        conn.close()


def load(database: Path = DEFAULT_DATABASE) -> MLData:
    version, season = _current(database)
    snapshot = read_snapshot(database, replace(EdaConfig(), dataset_version=version, season_id=season,
                                               include_inactive=True))
    context, fixtures, final_gws, clubs = _context(database, season)
    if snapshot.dataset["version"] != version:
        raise LookupError("the dataset changed while it was being read; try again")
    codes = tuple(snapshot.stat_codes)
    positions = snapshot.players.set_index("player_id")["position_code"]
    matches = (snapshot.matches.merge(context, on=["player_id", "fixture_id"], how="left", validate="one_to_one")
               .assign(position=lambda m: m["player_id"].map(positions)))
    matches = matches[["player_id", "fixture_id", "gameweek_number", "kickoff_utc", "venue", "club_id",
                       "opponent_club_id", "position", *codes]]
    return MLData(snapshot.dataset, snapshot, matches, gameweek_frame(matches, codes),
                  blank_gameweeks(fixtures, clubs, final_gws), tuple(final_gws), codes, tuple(rate_codes(snapshot)))


def gameweek_frame(matches: pd.DataFrame, codes: Iterable[str]) -> pd.DataFrame:
    """Player × gameweek. Sums a double gameweek's fixtures; NULL in a played fixture gives NaN."""
    codes = list(codes)
    keys = ["player_id", "gameweek_number"]
    grouped = matches.groupby(keys)
    sums = grouped[codes].sum(min_count=1)
    played = matches["minutes"].isna() | (matches["minutes"] > 0)
    null_in_played = matches.loc[played, codes].isna().groupby(
        [matches.loc[played, k] for k in keys]).any()
    sums = sums.mask(null_in_played.reindex(index=sums.index, columns=codes, fill_value=False).astype(bool))
    out = sums.assign(fixtures=grouped.size(), position=grouped["position"].first()).reset_index()
    return out[[*keys, "position", "fixtures", *codes]]


def blank_gameweeks(fixtures: pd.DataFrame, clubs: Iterable[int], final_gws: Iterable[int]) -> pd.DataFrame:
    playing = set(zip(fixtures["home_club_id"], fixtures["gameweek_number"])) | set(
        zip(fixtures["away_club_id"], fixtures["gameweek_number"]))
    rows = [(c, g) for g in final_gws for c in sorted(clubs) if (c, g) not in playing]
    return pd.DataFrame(rows, columns=["club_id", "gameweek_number"])


def per90(data: MLData, gameweeks: Iterable[int]) -> pd.DataFrame:
    """Per-90 rates over the given gameweeks, by V1's own code: index player_id, columns
    ``minutes``, ``position`` and every rate statistic. Players with no minutes in the window are absent."""
    wanted = set(gameweeks)
    m = data.snapshot.matches
    totals = season_totals(data.snapshot, m[m["gameweek_number"].isin(wanted)])
    rates = v1_per90(totals, list(data.rate_codes))
    return totals.loc[rates.index, ["minutes", "position_code"]].rename(
        columns={"position_code": "position"}).join(rates)
