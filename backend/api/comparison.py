"""Compare 2–4 players side by side (API_DESIGN 5.9; FR-38–FR-44, AC-063–AC-074).

Descriptive, not evaluative (owner decision, 2026-12-18): the response gives each player's values and
says where they cannot be compared. It never declares a winner, computes a rating, orders players by
quality or adds a similarity score; interpreting differences is left to the scout (and highlighting to
the client, FR-43).

Values come from profile.season_stats, so a comparison shows exactly what each player's profile shows:
same dataset, same period, same states (`recorded`, `missing`, `not_recorded`, `undefined`; never 0 for
an unavailable value).
"""

from __future__ import annotations

from backend.api import profile
from backend.similarity.read_model import ReadModel

MIN_PLAYERS, MAX_PLAYERS = 2, 4   # A-7
UNAVAILABLE = {"value": None, "state": "undefined"}


def dedupe(ids: list[str]) -> tuple[list[str], bool]:
    """First occurrence of each ID, in request order (AC-065)."""
    seen = list(dict.fromkeys(ids))
    return seen, len(seen) < len(ids)


def compare(model: ReadModel, pids: list[int], metric_ids: list[str] | None) -> dict:
    stats = {pid: {s["metric_id"]: s for s in profile.season_stats(model, pid)} for pid in pids}
    catalogue = list(stats[pids[0]])
    chosen = catalogue if metric_ids is None else metric_ids
    metrics = []
    for code in chosen:
        first = stats[pids[0]][code]
        metrics.append({"metric_id": code, "label": first["label"], "unit": first["unit"],
                        "values": [{"player_id": str(pid), "total": stats[pid][code]["total"],
                                    "per_90": stats[pid][code]["per_90"], "percentile": UNAVAILABLE}
                                   for pid in pids]})
    return {"metrics": metrics, "comparability": flags(model, pids), "notices": notices(model, pids, metrics)}


def flags(model: ReadModel, pids: list[int]) -> list[dict]:
    p = model.players
    out = []
    positions = {pid: p.at[pid, "position"] for pid in pids}
    if len(set(positions.values())) > 1:
        out.append({"code": "different_position_groups", "player_ids": [str(x) for x in pids],
                    "message": "The players are in different position groups ("
                               + ", ".join(sorted(set(positions.values()))) + "). Their statistics reflect "
                               "different roles, and position-relative percentiles would not be comparable."})
    by_flag = {}
    for pid in pids:
        f = profile.minutes_flag(model, pid)
        if f:
            by_flag.setdefault(f, []).append(str(pid))
    if "low_minutes" in by_flag:
        out.append({"code": "low_minutes", "player_ids": by_flag["low_minutes"],
                    "message": f"Fewer than {profile.LOW_MINUTES} minutes this season: per-90 values can change a "
                               "lot with a few matches."})
    if "no_minutes" in by_flag:
        out.append({"code": "no_minutes", "player_ids": by_flag["no_minutes"],
                    "message": "No recorded minutes this season: per-90 values are unavailable."})
    inactive = [str(pid) for pid in pids if p.at[pid, "lifecycle_status"] == "inactive"]
    if inactive:
        out.append({"code": "inactive_player", "player_ids": inactive,
                    "message": "No longer listed in the league data; statistics cover the time they were listed."})
    return out


def notices(model: ReadModel, pids: list[int], metrics: list[dict]) -> list[dict]:
    out = [{"code": "descriptive_comparison",
            "message": "This comparison shows each player's values side by side. It does not rate the players "
                       "or say which is better; how the differences matter is for you to judge."}]
    # Per-90 values are unavailable only when the total is, or with no minutes (flagged in comparability).
    unavailable = [m["label"] for m in metrics if any(v["total"]["state"] != "recorded" for v in m["values"])]
    if unavailable:
        out.append({"code": "unavailable_values",
                    "message": "Some values are unavailable and are shown as such, never as zero: "
                               + ", ".join(unavailable) + "."})
    out.append({"code": "percentiles_not_available",
                "message": "Position-relative percentiles are not available yet: their method has not been approved."})
    return out
