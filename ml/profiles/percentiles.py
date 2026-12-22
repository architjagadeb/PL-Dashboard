"""Position percentiles (ML_ROADMAP Stage 3 step 4): where a player sits, per statistic, within his position.

For one statistic s and one position pool P (players of that position with at least the current
threshold's minutes, V1's ``SimilaritySettings.min_minutes``, 900 today), a player's percentile is

    100 × (number in P with a lower per-90 value + ½ × number with the same value) / |P|

(the "mid-rank" percentile; the player counts himself among the equal values, so the lowest unique
value is above 0 and the highest unique value below 100, and tied players share one number).

Rules (owner, 2026-12-19):
- per statistic only: one number per (player, statistic), computed from that statistic alone;
- within the player's own position pool at the current threshold; players below it get none;
- never averaged, summed or otherwise combined across statistics. This module has no such function,
  and the tests check that changing one statistic changes no other statistic's percentiles;
- labelled as where a player sits ("higher per-90 tackles than 72% of the 61 midfielders with 900+
  minutes"), never as quality: no colours, no "good"/"poor", no "top", no ranks.

Statistics: player-level per-90 rates only. Excluded, with reasons (see STAT_EXCLUSIONS):
FPL scoring composites (a percentile of a rating is a rating), team-level outcomes (they describe
the team), sums of other statistics (they would combine statistics), starts (not a per-90 quantity).
A statistic is also withheld for a position when fewer than MIN_NONZERO_SHARE of its pool have any:
then most of the pool shares one tied value and the number says little (e.g. red cards).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

POSITIONS = ("GKP", "DEF", "MID", "FWD")
POSITION_PLURAL = {"GKP": "goalkeepers", "DEF": "defenders", "MID": "midfielders", "FWD": "forwards"}

CANDIDATES = ("goals_scored", "assists", "expected_goals", "expected_assists", "clearances_blocks_interceptions",
              "recoveries", "tackles", "saves", "penalties_saved", "yellow_cards", "red_cards", "own_goals",
              "penalties_missed")
STAT_EXCLUSIONS = {
    "bonus": "FPL scoring composite", "bps": "FPL scoring composite", "influence": "FPL scoring composite",
    "creativity": "FPL scoring composite", "threat": "FPL scoring composite", "ict_index": "FPL scoring composite",
    "clean_sheets": "team-level outcome", "goals_conceded": "team-level outcome",
    "expected_goals_conceded": "team-level outcome",
    "defensive_contribution": "sum of other statistics", "expected_goal_involvements": "sum of other statistics",
    "starts": "not a per-90 quantity",
}
MIN_NONZERO_SHARE = 0.5
SMALL_POOL = 20     # below this, one place is more than 5 points: say so in the label

LABELS = {"goals_scored": "goals", "assists": "assists", "expected_goals": "xG", "expected_assists": "xA",
          "clearances_blocks_interceptions": "clearances, blocks and interceptions", "recoveries": "recoveries",
          "tackles": "tackles", "saves": "saves", "penalties_saved": "penalties saved",
          "yellow_cards": "yellow cards", "red_cards": "red cards", "own_goals": "own goals",
          "penalties_missed": "penalties missed"}


def percentile_ranks(values: np.ndarray) -> np.ndarray:
    """Mid-rank percentile of each value within ``values`` (NaN-free)."""
    v = np.asarray(values, dtype=float)
    s = np.sort(v)
    lower = np.searchsorted(s, v, side="left")
    equal = np.searchsorted(s, v, side="right") - lower
    return 100.0 * (lower + 0.5 * equal) / len(v)


@dataclass(frozen=True)
class Pool:
    position: str
    min_minutes: int
    players: int
    stats: tuple[str, ...]           # statistics given for this position
    withheld: dict                   # statistic -> reason


def pools(rates: pd.DataFrame, min_minutes: int, candidates=CANDIDATES) -> dict[str, Pool]:
    """Which players and statistics each position's percentiles use."""
    out = {}
    for pos in POSITIONS:
        pool = rates[(rates["position"] == pos) & (rates["minutes"] >= min_minutes)]
        stats, withheld = [], {}
        for s in candidates:
            if s not in pool.columns or pool[s].isna().all():
                withheld[s] = "not recorded"
            elif len(pool) and (pool[s] > 0).mean() < MIN_NONZERO_SHARE:
                withheld[s] = f"fewer than {MIN_NONZERO_SHARE:.0%} of the pool have any"
            else:
                stats.append(s)
        out[pos] = Pool(pos, min_minutes, len(pool), tuple(stats), withheld)
    return out


def percentiles(rates: pd.DataFrame, min_minutes: int, candidates=CANDIDATES) -> pd.DataFrame:
    """Long table: one row per (player, statistic) for players in a pool; columns player_id, position,
    statistic, per90, percentile, pool_size, lower, equal. No row combines statistics."""
    rows = []
    for pos, pool in pools(rates, min_minutes, candidates).items():
        members = rates[(rates["position"] == pos) & (rates["minutes"] >= min_minutes)]
        for s in pool.stats:
            v = members[s].to_numpy(dtype=float)
            srt = np.sort(v)
            lower = np.searchsorted(srt, v, side="left")
            equal = np.searchsorted(srt, v, side="right") - lower
            rows.append(pd.DataFrame({"player_id": members.index, "position": pos, "statistic": s, "per90": v,
                                      "percentile": percentile_ranks(v), "pool_size": len(v),
                                      "lower": lower, "equal": equal}))
    cols = ["player_id", "position", "statistic", "per90", "percentile", "pool_size", "lower", "equal"]
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=cols)


def label(row: pd.Series | dict, min_minutes: int, context: str = "") -> str:
    """Plain words for one (player, statistic): where he sits, not how good he is."""
    stat, pos = LABELS[row["statistic"]], POSITION_PLURAL[row["position"]]
    n, lower, equal = int(row["pool_size"]), int(row["lower"]), int(row["equal"])
    others = n - 1
    group = f"the {others} other {pos} with {min_minutes}+ minutes{context}"
    if row["per90"] == 0:
        text = f"No {stat} so far; {equal - 1} of {group} also have none."
    else:
        text = f"{row['per90']:.2f} {stat} per 90: more than {lower} of {group}"
        text += f", the same as {equal - 1}" if equal > 1 else ""
        text += f" (percentile {int(row['percentile'] + 0.5)} in this group)."  # half up, as the web shows it
    if n < SMALL_POOL:
        text += f" Small group ({n} players): one place moves the percentile by {100 / n:.0f} points."
    return text
