"""What players can be sorted, filtered and ranked by: the 26 statistics plus goals minus xG.

A missing value stays missing (NaN), never zero. Per-90 values need minutes, so players without any have none.
"""

from __future__ import annotations

import pandas as pd

from backend.api.profile import NOT_PER_90
from backend.api.schemas import StatValue
from backend.similarity.read_model import ReadModel

GOALS_MINUS_XG = "goals_minus_expected"
_PARTS = ("goals_scored", "expected_goals")


def options(model: ReadModel) -> list[dict]:
    out = [{"metric_id": r.statistic_code, "label": r.label, "unit": r.unit, "per_90": r.statistic_code not in NOT_PER_90}
           for r in model.statistics.sort_values("sort_order").itertuples() if r.statistic_code not in model.not_recorded]
    if not model.not_recorded.intersection(_PARTS):
        out.append({"metric_id": GOALS_MINUS_XG, "label": "Goals minus xG", "unit": "xG", "per_90": True})
    return out


def known(model: ReadModel) -> dict[str, dict]:
    return {o["metric_id"]: o for o in options(model)}


def values(model: ReadModel, code: str, basis: str, totals: pd.DataFrame | None = None) -> pd.Series:
    """One value per player; ``totals`` defaults to the season (pass window_totals for recent form)."""
    t = model.totals if totals is None else totals
    v = t[_PARTS[0]] - t[_PARTS[1]] if code == GOALS_MINUS_XG else t[code]
    v = v.astype(float)
    if basis == "per_90":
        if code in NOT_PER_90:
            return pd.Series(float("nan"), index=t.index)
        minutes = t["minutes"].astype(float)
        v = v / minutes.where(minutes > 0) * 90
    return v.round(4)


def stat(model: ReadModel, code: str, basis: str, value: float) -> StatValue:
    return StatValue.of(value, "undefined" if basis == "per_90" else "missing")
