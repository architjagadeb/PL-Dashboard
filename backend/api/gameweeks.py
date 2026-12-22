"""One player's season, gameweek by gameweek (scout mode's Trends tab).

A gameweek is `played`, `did_not_play` (in the squad list with no minutes) or `no_match` (no row: a blank
gameweek, or before he joined). Double gameweeks are added up. A statistic missing from a match he
played makes the gameweek's value missing, never zero: the rule of the season totals.
"""

from __future__ import annotations

from backend.api import metrics
from backend.api.profile import _number
from backend.similarity.read_model import ReadModel


def season(model: ReadModel, pid: int) -> list[dict]:
    codes = [o["metric_id"] for o in metrics.options(model) if o["metric_id"] != metrics.GOALS_MINUS_XG]
    m = model.snapshot.matches
    m = m[m["player_id"] == pid]
    opponents = model.opponents.loc[pid] if pid in model.opponents.index.get_level_values(0) else {}
    out = []
    for gw in range(1, int(model.dataset["latest_final_gameweek_number"]) + 1):
        rows = m[m["gameweek_number"] == gw]
        played = rows[rows["minutes"].isna() | (rows["minutes"] > 0)]
        matches = [{"opponent": str(opponents.get(r.fixture_id, "")), "venue": r.venue}
                   for r in rows.itertuples()]
        values = {}
        if len(played):
            values = {c: _number(played[c].sum(skipna=False)) for c in codes}
            goals, xg = values.get("goals_scored"), values.get("expected_goals")
            if "goals_scored" in values and "expected_goals" in values:
                values[metrics.GOALS_MINUS_XG] = None if goals is None or xg is None else round(goals - xg, 4)
        out.append({"gameweek": gw, "status": "played" if len(played) else "did_not_play" if len(rows) else "no_match",
                    "matches": matches, "values": values})
    return out
