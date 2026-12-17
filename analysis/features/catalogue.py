"""Classification of the 26 statistics (ANALYTICAL_FEASIBILITY 2.1 and 2.2), with data checks by position.

Source and role are transcribed from ANALYTICAL_FEASIBILITY v0.2; "rare in position" is measured here.
"""

from __future__ import annotations

import pandas as pd

from analysis.eda.frames import POSITIONS, season_totals
from analysis.eda.source import Snapshot
from analysis.features.config import FeatureConfig

# ANALYTICAL_FEASIBILITY 2.1 "Source": Measured, Model (expected-goals model), FPL (unpublished formula), FPL rule.
SOURCE = {
    "minutes": "Measured", "starts": "Measured", "goals_scored": "Measured", "expected_goals": "Model",
    "assists": "FPL rule", "expected_assists": "Model", "expected_goal_involvements": "Model",
    "threat": "FPL", "creativity": "FPL", "influence": "FPL", "ict_index": "FPL", "tackles": "Measured",
    "clearances_blocks_interceptions": "Measured", "recoveries": "Measured", "defensive_contribution": "FPL rule",
    "saves": "Measured", "penalties_saved": "Measured", "goals_conceded": "Measured",
    "expected_goals_conceded": "Model", "clean_sheets": "FPL rule", "own_goals": "Measured",
    "penalties_missed": "Measured", "yellow_cards": "Measured", "red_cards": "Measured", "bonus": "FPL", "bps": "FPL"}
# ANALYTICAL_FEASIBILITY 2.2 categories, reduced to the role a statistic can play.
ROLE = {
    "minutes": "playing_time", "starts": "playing_time",
    "goals_conceded": "team_defence", "expected_goals_conceded": "team_defence", "clean_sheets": "team_defence",
    "yellow_cards": "discipline", "red_cards": "discipline", "own_goals": "discipline",
    "bonus": "fpl_scoring", "bps": "fpl_scoring", "influence": "fpl_scoring", "ict_index": "fpl_scoring",
    "threat": "fpl_index", "creativity": "fpl_index",
    "expected_goal_involvements": "derived", "defensive_contribution": "derived"}


def role(code: str) -> str:
    return ROLE.get(code, "individual_output")


def run(snapshot: Snapshot, config: FeatureConfig) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    first = (snapshot.availability[snapshot.availability["is_recorded"] == 1]
             .groupby("statistic_code")["season_id"].min())
    rows = []
    for code in snapshot.stat_codes:
        for pos in POSITIONS:
            for level in config.levels:
                t = totals[(totals["position_code"] == pos) & (totals["minutes"] >= level)]
                zero = float((t[code] == 0).mean()) if len(t) else float("nan")
                rows.append({"statistic": code, "position": pos, "level": level, "source": SOURCE[code],
                             "role": role(code), "first_recorded_season": first.get(code),
                             "af_exclusion": code in config.af_exclusions, "players": len(t),
                             "share_zero_total": zero, "rare_in_position": bool(zero > config.rare_zero_share)})
    return {"catalogue": pd.DataFrame(rows)}
