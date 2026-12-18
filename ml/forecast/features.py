"""Features for the learned forecasts (ML_ROADMAP Stage 4), every one known at forecast origin N.

Per player with a row in gameweek N, from gameweeks ≤ N only (``baselines.history``):
- minutes: last gameweek, mean of the last 3, mean of the last 5, season mean per gameweek;
- how often he plays: share of the last 5 gameweeks with any minutes, and with 60+;
- starts: in the last 5, and the season share;
- per-90 output for every forecast statistic, over the last 5 and over the season (NaN if no minutes);
- gameweeks he has been in the league;
- position (GKP, DEF, MID, FWD as one categorical code).

For the window N+1..N+3, from the FIXTURE SCHEDULE of his club at N (published before the season, so
known in advance; no results are used):
- fixtures in the window (blank and double gameweeks), home fixtures in it;
- mean FPL fixture difficulty (1–5) of those fixtures, from his side (team_h_difficulty at home,
  team_a_difficulty away). Caveat: the difficulties come from the latest archived fixtures snapshot,
  and FPL can revise them during the season. A run without them is reported alongside.

Availability (status, chance of playing) is NOT used: the archive has no bootstrap snapshot before
the deadlines of gameweeks 1–15 (ml/data/availability.py), so it would either be missing or leak.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ml.data.frames import _read_only
from ml.forecast import baselines as b

POSITION_CODE = {"GKP": 0, "DEF": 1, "MID": 2, "FWD": 3}


def schedule(database: Path, season_id: str, archive: Path | None = None) -> pd.DataFrame:
    """One row per (club, fixture): gameweek, home flag and that club's FPL difficulty (NaN without an archive)."""
    conn = _read_only(database)
    try:
        fx = pd.read_sql_query(
            "SELECT f.fixture_id, f.gameweek_number, f.home_club_id, f.away_club_id, "
            "CAST(m.provider_fixture_id AS INTEGER) AS fpl_id FROM fixture AS f "
            "LEFT JOIN fixture_provider_mapping AS m ON m.fixture_id = f.fixture_id AND m.provider_code = 'FPL' "
            "AND m.season_id = f.season_id WHERE f.season_id = ?", conn, params=(season_id,))
    finally:
        conn.close()
    diff = _difficulty(archive) if archive is not None else {}
    home = fx.assign(club_id=fx.home_club_id, home=1,
                     difficulty=fx.fpl_id.map(lambda i: diff.get(i, (np.nan, np.nan))[0]))
    away = fx.assign(club_id=fx.away_club_id, home=0,
                     difficulty=fx.fpl_id.map(lambda i: diff.get(i, (np.nan, np.nan))[1]))
    return pd.concat([home, away])[["club_id", "fixture_id", "gameweek_number", "home", "difficulty"]]


def _difficulty(archive: Path) -> dict[int, tuple[float, float]]:
    """FPL fixture id -> (home side's difficulty, away side's), from the newest archived fixtures file."""
    import gzip
    import json
    files = sorted(archive.glob("*/fixtures/*.json.gz"))
    if not files:
        return {}
    body = json.loads(gzip.decompress(files[-1].read_bytes()))
    return {int(f["id"]): (float(f["team_h_difficulty"]), float(f["team_a_difficulty"])) for f in body}


def build(gw: pd.DataFrame, origin: int, clubs: pd.Series, sched: pd.DataFrame) -> pd.DataFrame:
    """Feature rows for players with a row in gameweek ``origin``. ``clubs``: player_id -> club at origin."""
    h = b.history(gw, origin)
    now = h[h["gameweek_number"] == origin].set_index("player_id")
    out = pd.DataFrame(index=now.index)
    out["position"] = now["position"].map(POSITION_CODE)
    g_all = h.groupby("player_id")
    recent = h[h["gameweek_number"] > origin - b.RECENT].groupby("player_id")
    last3 = h[h["gameweek_number"] > origin - 3].groupby("player_id")
    out["minutes_last"] = now["minutes"]
    out["minutes_last3"] = last3["minutes"].mean()
    out["minutes_last5"] = recent["minutes"].mean()
    out["minutes_season"] = g_all["minutes"].mean()
    out["played_share_last5"] = recent["minutes"].apply(lambda m: float((m > 0).mean()))
    out["full_share_last5"] = recent["minutes"].apply(lambda m: float((m >= 60).mean()))
    out["starts_last5"] = recent["starts"].sum()
    out["starts_share_season"] = g_all["starts"].sum() / g_all.size()
    out["gameweeks_in_league"] = g_all.size()
    for name, grp in (("last5", recent), ("season", g_all)):
        mins = grp["minutes"].sum()
        for s in b.ALL_STATS:
            out[f"{s}_p90_{name}"] = (grp[s].sum(min_count=1) / mins * 90).where(mins > 0)
    window = sched[(sched["gameweek_number"] > origin) & (sched["gameweek_number"] <= origin + b.HORIZON)]
    per_club = window.groupby("club_id").agg(window_fixtures=("fixture_id", "size"), window_home=("home", "sum"),
                                             window_difficulty=("difficulty", "mean"))
    club = clubs.reindex(out.index)
    for col in per_club.columns:
        out[col] = club.map(per_club[col])
    out["window_fixtures"] = out["window_fixtures"].fillna(0)
    out["window_home"] = out["window_home"].fillna(0)
    return out.reindex(sorted(out.columns), axis=1)


def clubs_at(matches: pd.DataFrame, origin: int) -> pd.Series:
    """Each player's club in his latest match up to ``origin``."""
    m = matches[matches["gameweek_number"] <= origin].sort_values(["gameweek_number", "fixture_id"])
    return m.groupby("player_id")["club_id"].last()


def regular(features: pd.DataFrame) -> pd.Series:
    """Plays regularly, judged at the origin: 60+ minutes in at least 3 of his last 5 gameweeks."""
    return features["full_share_last5"] >= 0.6
