"""Stage 7 read-only ML views: per-player percentiles and forecasts from the insight artifact, and the
V1.1 opt-in threshold. No ML code or library is imported here: the artifact is plain JSON."""

from __future__ import annotations

from backend.insights.store import Artifact

POSITION_PLURAL = {"GKP": "goalkeepers", "DEF": "defenders", "MID": "midfielders", "FWD": "forwards"}
AUTO_SHARE = 0.3

UNAVAILABLE = ("These have not been built yet. They are built after each successful daily update.")
RANGE_NOTE = {"code": "forecast_ranges",
              "message": "Each range is calibrated to hold about 8 in 10 outcomes in past gameweeks. It is a "
                         "forecast of output, not a judgement of the player."}
PERCENTILE_NOTE = {"code": "percentile_meaning",
                   "message": "A percentile says where a player sits among players of his position for one "
                              "statistic. It is not a rating, and percentiles are never combined."}
FORECAST_NAME, PERCENTILE_NAME = "forecast", "position-percentiles"
# Only forecasts that beat the baselines are served (owner rule, 2026-12-19), whatever an artifact holds.
SERVED_PER90 = ("expected_goals", "expected_assists")


def opt_in_minutes(final_gameweeks: int, floor: int, cap: int, share: float = AUTO_SHARE) -> int:
    """PROPOSAL_FEWER_MINUTES_TOGGLE section 2: min(cap, max(floor, round(share × 90 × final gameweeks)))."""
    return min(cap, max(floor, round(share * 90 * final_gameweeks)))


def model_info(artifact: Artifact, section: str, name: str, serving_version) -> dict:
    return {"name": name, "model_version": artifact.body[section]["model_version"],
            **artifact.status(serving_version)}


def staleness_notice(info: dict) -> list[dict]:
    if not info["stale"]:
        return []
    return [{"code": "insights_stale",
             "message": f"Built from gameweek {info['data_gameweek']} data {info['age_hours'] / 24:.0f} days ago; "
                        "the latest daily build did not finish, so the previous one is shown."}]


def percentiles(artifact: Artifact | None, pid: int, position: str, minutes: float, labels: dict,
                serving_version) -> dict:
    out = {"player_id": str(pid), "position": position, "items": [], "withheld": [], "model": None,
           "min_minutes": None, "pool_size": None, "notices": [PERCENTILE_NOTE]}
    if artifact is None:
        return {**out, "status": "unavailable", "reason": UNAVAILABLE}
    sec = artifact.body["percentiles"]
    info = model_info(artifact, "percentiles", PERCENTILE_NAME, serving_version)
    pos = sec["positions"].get(position, {})
    threshold = sec["min_minutes"]
    out.update(model=info, min_minutes=threshold, pool_size=pos.get("pool_size"),
               notices=[PERCENTILE_NOTE, *staleness_notice(info)])
    rows = sec["players"].get(str(pid))
    if rows is None:
        if minutes < threshold:
            reason = (f"Percentiles compare {POSITION_PLURAL.get(position, 'players')} with {threshold}+ minutes; "
                      f"he has {int(minutes)}.")
        else:
            reason = (f"He was not in the {threshold}+ minute pool when these were built "
                      f"(gameweek {info['data_gameweek']} data).")
        return {**out, "status": "not_in_pool", "reason": reason}
    items = [{"metric_id": r["statistic"], "label": labels.get(r["statistic"], r["statistic"]),
              "per_90": r["per90"], "percentile": r["percentile"], "pool_size": r["pool_size"],
              "others": r["pool_size"] - 1, "lower": r["lower"], "equal": r["equal"] - 1,
              "small_pool": r["pool_size"] < sec["small_pool"], "text": r["label"]} for r in rows]
    withheld = [{"metric_id": s, "label": labels.get(s, s), "reason": why} for s, why in pos.get("withheld", {}).items()
                if not why.startswith("not recorded")]
    return {**out, "status": "ok", "reason": None, "items": items, "withheld": withheld}


TYPES_NAME = "player-types"
TYPES_NOTE = {"code": "types_meaning",
              "message": "Types group players with similar numbers. They are not tactical roles, and no type is better "
                         "than another."}


def types(artifact: Artifact | None, position: str, labels: dict, serving_version) -> dict:
    """One position's player types, or why it has none."""
    out = {"position": position, "status": "unavailable", "reason": UNAVAILABLE, "model": None, "min_minutes": None,
           "pool_size": None, "checks": None, "types": [], "members": {}, "notices": [TYPES_NOTE]}
    sec = artifact.body.get("types") if artifact else None
    if sec is None:
        return out
    info = model_info(artifact, "types", TYPES_NAME, serving_version)
    pos = sec["positions"][position]
    found = [{"id": t["id"], "players": t["players"],
              "statistics": [{"metric_id": s, "label": labels.get(s, s), "per_90": v, "group_per_90": pos["pool_per_90"][s],
                              "difference": t["difference"][s]} for s, v in t["per_90"].items()]} for t in pos["types"]]
    return {**out, "status": pos["status"], "reason": pos["reason"], "model": info, "min_minutes": sec["min_minutes"],
            "pool_size": pos["pool_size"], "checks": pos["checks"], "types": found, "members": pos["members"],
            "notices": [TYPES_NOTE, *staleness_notice(info)]}


def forecast(artifact: Artifact | None, pid: int, position: str, active: bool, labels: dict,
             serving_version) -> dict:
    out = {"player_id": str(pid), "position": position, "model": None, "origin_gameweek": None, "gameweeks": [],
           "coverage": None, "minutes": None, "per_90": [], "plays": [], "notices": []}
    if artifact is None:
        return {**out, "status": "unavailable", "reason": UNAVAILABLE}
    sec = artifact.body["forecast"]
    info = model_info(artifact, "forecast", FORECAST_NAME, serving_version)
    out.update(model=info, origin_gameweek=sec["origin_gameweek"], gameweeks=sec["gameweeks"],
               coverage=sec["coverage"], notices=[RANGE_NOTE, *staleness_notice(info)])
    entry = sec["players"].get(str(pid))
    if not active:
        return {**out, "status": "not_forecast", "reason": "He has left the league, so there is nothing to forecast."}
    if entry is None or "minutes" not in entry:
        return {**out, "status": "not_forecast",
                "reason": f"He had not played in the league by gameweek {sec['origin_gameweek']}, so there is "
                          "no history to forecast from."}
    per90 = [{"metric_id": t, "label": labels.get(t, t), **entry[t]}
             for t in SERVED_PER90 if t in entry]
    plays = [{"gameweek": g, "probability": p} for g, p in zip(sec["gameweeks"], entry.get("plays", []))
             if p is not None]
    return {**out, "status": "ok", "reason": None, "minutes": entry["minutes"], "per_90": per90, "plays": plays}
