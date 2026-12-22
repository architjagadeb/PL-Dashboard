"""Leaderboards: active players in order of one named statistic (owner decision, 2026-12-22).

Per-90 boards need a minimum of minutes, or a substitute with one good cameo would top them: 900 for the
season (the validated similarity threshold) and half the minutes possible for a recent window. Players
with nothing recorded are not ranked, so "most saves" does not list outfielders on zero.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from backend.api import metrics, profile
from backend.api.directory import fold
from backend.similarity.read_model import ReadModel

SEASON_MINUTES = profile.LOW_MINUTES


@dataclass(frozen=True)
class Board:
    rows: pd.DataFrame     # index player_id: value, minutes, place
    ranked: int
    min_minutes: int
    period: dict


def default_minutes(model: ReadModel, basis: str, window: int | None) -> int:
    if basis == "total":
        return 0
    return SEASON_MINUTES if window is None else 45 * window


def board(model: ReadModel, metric: str, *, basis: str = "total", order: str = "desc", positions: tuple[str, ...] = (),
          window: int | None = None, min_minutes: int | None = None, limit: int = 10) -> Board:
    last = int(model.dataset["latest_final_gameweek_number"])
    if window is not None:
        window = min(window, last)
    totals = model.totals if window is None else model.window_totals(window)
    floor = default_minutes(model, basis, window) if min_minutes is None else min_minutes
    p = model.players
    t = pd.DataFrame({"value": metrics.values(model, metric, basis, totals), "minutes": totals["minutes"],
                      "name": p["name"].map(fold)})
    keep = (p["lifecycle_status"] == "active") & t["value"].notna() & (t["minutes"] > 0) & (t["minutes"] >= floor)
    if positions:
        keep &= p["position"].isin(positions)
    if order == "desc":
        keep &= t["value"] > 0
    elif metric == metrics.GOALS_MINUS_XG:
        keep &= t["value"] < 0
    t = t[keep]
    ascending = order == "asc"
    t = t.assign(place=t["value"].rank(method="min", ascending=ascending), id=t.index)
    t = t.sort_values(["place", "name", "id"], kind="stable")
    period = profile.period(model)
    if window is not None:
        period = {**period, "kind": "gameweek_range", "from_gameweek": last - window + 1}
    return Board(t.head(limit)[["value", "minutes", "place"]], len(t), floor, period)
