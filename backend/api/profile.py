"""Player profile: identity, season totals and per-90 values (API_DESIGN 5.4; FR-11–FR-19, AC-023–AC-034).

States (API_DESIGN 4.2): a total the provider did not record this season is `not_recorded`; a total that is
NULL in the store is `missing`; a per-90 value with no minutes (or missing minutes) is `undefined` (AC-028,
AC-029); minutes have no per-90 value (`undefined`). A recorded zero stays a recorded 0 (AC-033).
Percentiles are not produced yet: their methodology is not designed (FR-17, P1), so the list is empty and a
notice says so rather than presenting an unvalidated number.
"""

from __future__ import annotations

import math

from backend.similarity.read_model import ReadModel

# Provisional: per-90 values from fewer minutes are flagged. 900 is the only threshold with evidence so far
# (the validated similarity threshold, MODEL_EVALUATION); profile-specific calibration is not done.
LOW_MINUTES = 900
NOT_PER_90 = ("minutes",)


def _number(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    f = float(x)
    return int(f) if f.is_integer() else round(f, 4)


def _stat(value, state_if_null: str) -> dict:
    v = _number(value)
    return {"value": None, "state": state_if_null} if v is None else {"value": v, "state": "recorded"}


def season_stats(model: ReadModel, player_id: int) -> list[dict]:
    totals = model.totals.loc[player_id]
    minutes = _number(totals["minutes"])
    out = []
    for row in model.statistics.sort_values("sort_order").itertuples():
        code = row.statistic_code
        if code in model.not_recorded:
            total = {"value": None, "state": "not_recorded"}
        else:
            total = _stat(totals[code], "missing")
        if code in NOT_PER_90 or total["state"] != "recorded" or not minutes:
            per = {"value": None, "state": "undefined" if total["state"] == "recorded" or code in NOT_PER_90
                   else total["state"]}
        else:
            per = {"value": round(total["value"] / minutes * 90, 4), "state": "recorded"}   # AC-027
        out.append({"metric_id": code, "label": row.label, "unit": row.unit, "total": total, "per_90": per})
    return out


def notices(model: ReadModel, player_id: int, stats: list[dict]) -> list[dict]:
    p = model.players.loc[player_id]
    minutes = _number(model.totals.at[player_id, "minutes"])
    out = []
    if not minutes:
        out.append({"code": "no_minutes", "message": "The player has no recorded minutes this season, so per-90 "
                                                     "values are unavailable."})
    elif minutes < LOW_MINUTES:
        out.append({"code": "low_minutes", "message": f"Per-90 values are based on {minutes} minutes (fewer than "
                                                      f"{LOW_MINUTES}) and can change a lot with a few matches."})
    if any(s["total"]["state"] == "missing" for s in stats):
        out.append({"code": "missing_values", "message": "Some statistics are missing for this player; they are "
                                                         "shown as missing, not as zero."})
    if model.not_recorded:
        out.append({"code": "not_recorded", "message": "Some statistics were not recorded by the data provider "
                                                       "this season."})
    if p["lifecycle_status"] == "inactive":
        out.append({"code": "inactive_player", "message": "This player is no longer listed in the league data; the "
                                                          "statistics cover the time they were listed."})
    out.append({"code": "percentiles_not_available", "message": "Position-relative percentiles are not available "
                                                                "yet: their method has not been approved."})
    return out


def period(model: ReadModel) -> dict:
    """The current season up to the latest final gameweek: the period of every profile and comparison."""
    return {"kind": "current_season", "season": model.dataset["latest_final_season_id"], "from_gameweek": 1,
            "to_gameweek": model.dataset.get("latest_final_gameweek_number")}


def minutes_flag(model: ReadModel, player_id: int) -> str | None:
    """'no_minutes', 'low_minutes' (provisional LOW_MINUTES) or None. Shared by profile and comparison."""
    minutes = _number(model.totals.at[player_id, "minutes"])
    if not minutes:
        return "no_minutes"
    return "low_minutes" if minutes < LOW_MINUTES else None
