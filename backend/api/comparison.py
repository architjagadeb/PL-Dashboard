"""Compare 2–4 players side by side (API_DESIGN 5.9; FR-38–FR-44, AC-063–AC-074).

Each statistic names the player who leads on it (owner decision, 2026-12-22), and the response says where
the players cannot fairly be compared. Statistics are never combined into an overall rating or winner.

Values come from profile.season_stats, so a comparison shows exactly what each player's profile shows:
same dataset, same period, same states (`recorded`, `missing`, `not_recorded`, `undefined`; never 0 for
an unavailable value).
"""

from __future__ import annotations

from backend.api import profile
from backend.insights.store import Artifact
from backend.similarity.read_model import ReadModel

MIN_PLAYERS, MAX_PLAYERS = 2, 4   # A-7
UNAVAILABLE = {"value": None, "state": "undefined"}
# The lower per-90 value leads. Their totals have no leader: playing less would be enough to lead.
LOWER_LEADS = frozenset({"goals_conceded", "expected_goals_conceded", "own_goals", "penalties_missed",
                         "yellow_cards", "red_cards"})
# No leader: playing time, FPL's own scoring composites, and sums of statistics already in the table.
NO_LEADER = frozenset({"minutes", "starts", "bonus", "bps", "influence", "creativity", "threat", "ict_index",
                       "defensive_contribution", "expected_goal_involvements"})


def leader(code: str, values: list[dict], basis: str) -> str | None:
    """The one player ahead on a statistic; None for ties, unavailable values or statistics with no leader."""
    if code in NO_LEADER or (basis == "total" and code in LOWER_LEADS):
        return None
    if any(v[basis]["state"] != "recorded" for v in values):
        return None
    figures = [v[basis]["value"] for v in values]
    top = min(figures) if code in LOWER_LEADS else max(figures)
    return values[figures.index(top)]["player_id"] if figures.count(top) == 1 else None


def pool_percentiles(artifact: Artifact | None, pids: list[int]) -> dict[int, dict[str, float]]:
    if artifact is None:
        return {}
    rows = artifact.body["percentiles"]["players"]
    return {pid: {r["statistic"]: r["percentile"] for r in rows.get(str(pid), [])} for pid in pids}


def dedupe(ids: list[str]) -> tuple[list[str], bool]:
    """First occurrence of each ID, in request order (AC-065)."""
    seen = list(dict.fromkeys(ids))
    return seen, len(seen) < len(ids)


def compare(model: ReadModel, pids: list[int], metric_ids: list[str] | None, artifact: Artifact | None = None) -> dict:
    ranks = pool_percentiles(artifact, pids)
    stats = {pid: {s["metric_id"]: s for s in profile.season_stats(model, pid)} for pid in pids}
    catalogue = list(stats[pids[0]])
    chosen = catalogue if metric_ids is None else metric_ids
    metrics = []
    for code in chosen:
        first = stats[pids[0]][code]
        values = []
        for pid in pids:
            rank = ranks.get(pid, {}).get(code)
            values.append({"player_id": str(pid), "total": stats[pid][code]["total"], "per_90": stats[pid][code]["per_90"],
                           "percentile": UNAVAILABLE if rank is None else {"value": rank, "state": "recorded"}})
        metrics.append({"metric_id": code, "label": first["label"], "unit": first["unit"], "values": values,
                        "lower_leads": code in LOWER_LEADS, "leader_total": leader(code, values, "total"),
                        "leader_per_90": leader(code, values, "per_90")})
    return {"metrics": metrics, "comparability": flags(model, pids),
            "notices": notices(metrics, any(ranks.values()))}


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


def notices(metrics: list[dict], with_percentiles: bool) -> list[dict]:
    out = [{"code": "descriptive_comparison",
            "message": "A lead means being ahead on that one statistic (for cards and goals conceded, the lower "
                       "value per 90). It does not rate the players overall."}]
    # Per-90 values are unavailable only when the total is, or with no minutes (flagged in comparability).
    unavailable = [m["label"] for m in metrics if any(v["total"]["state"] != "recorded" for v in m["values"])]
    if unavailable:
        out.append({"code": "unavailable_values",
                    "message": "Some values are unavailable and are shown as such, never as zero: "
                               + ", ".join(unavailable) + "."})
    if with_percentiles:
        out.append({"code": "percentiles_by_position",
                    "message": "Percentiles compare each player with others in the same position, so they are not "
                               "comparable between positions."})
    else:
        out.append({"code": "percentiles_not_available",
                    "message": "Percentiles are not available for these players."})
    return out
