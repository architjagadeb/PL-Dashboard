"""Builds small synthetic FPL capture runs on disk, in the archive layout of DATA_FLOW 3.3,
with valid SHA-256 hashes. No real FPL data (BR-11)."""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from backend.transformations.canonical import DECIMAL_STATISTICS, STATISTICS

SEASON_LABEL = "2026-27"


def stats(**values) -> dict:
    out = {}
    for s in STATISTICS:
        v = values.get(s, 0)
        out[s] = (f"{Decimal(str(v)):.2f}" if s.startswith("expected") else f"{Decimal(str(v)):.1f}") if s in DECIMAL_STATISTICS else v
    return out


def base_data() -> dict:
    """Two clubs, three players (one with status 'u'), gameweeks 1–2 final, 3 in the future."""
    data = {
        "teams": [{"id": 1, "code": 3, "name": "Alpha", "short_name": "ALP"},
                  {"id": 2, "code": 8, "name": "Beta", "short_name": "BET"}],
        "element_types": [{"id": i + 1, "singular_name_short": s} for i, s in enumerate(["GKP", "DEF", "MID", "FWD"])],
        "events": [
            {"id": 1, "deadline_time": "2026-08-21T17:30:00Z", "finished": True, "data_checked": True, "is_current": False},
            {"id": 2, "deadline_time": "2026-08-28T17:30:00Z", "finished": True, "data_checked": True, "is_current": True},
            {"id": 3, "deadline_time": "2026-09-04T17:30:00Z", "finished": False, "data_checked": False, "is_current": False},
        ],
        "fixtures": [
            {"id": 1, "code": 101, "event": 1, "kickoff_time": "2026-08-22T14:00:00Z", "team_h": 1, "team_a": 2, "team_h_score": 2, "team_a_score": 1},
            {"id": 2, "code": 102, "event": 2, "kickoff_time": "2026-08-29T14:00:00Z", "team_h": 2, "team_a": 1, "team_h_score": 1, "team_a_score": 1},
            {"id": 3, "code": 103, "event": 3, "kickoff_time": "2026-09-05T14:00:00Z", "team_h": 1, "team_a": 2, "team_h_score": None, "team_a_score": None},
        ],
        "players": {
            1: {"code": 1001, "first_name": "Ada", "second_name": "One", "web_name": "One", "team": 1, "element_type": 3, "status": "a", "birth_date": "1998-01-01"},
            2: {"code": 1002, "first_name": "Bo", "second_name": "Two", "web_name": "Two", "team": 2, "element_type": 2, "status": "a", "birth_date": None},
            3: {"code": 1003, "first_name": "Cy", "second_name": "Three", "web_name": "Three", "team": 1, "element_type": 4, "status": "u", "birth_date": "1995-05-05"},
        },
        "history": {
            1: [(1, stats(minutes=90, goals_scored=1, bps=30, influence=40.2, expected_goals=0.61, starts=1)),
                (2, stats(minutes=75, assists=1, bps=-2, creativity=12.5, expected_goals=0.05, starts=1))],
            2: [(1, stats(minutes=90, goals_conceded=2, bps=10, starts=1)),
                (2, stats(minutes=0))],
            3: [(1, stats(minutes=0)), (2, stats(minutes=0))],
        },
        "history_past": {
            1: [("2025/26", stats(minutes=2000, goals_scored=5, starts=22, expected_goals=4.10, tackles=11)),
                ("2020/21", stats(minutes=1500, goals_scored=3))],
        },
        "total_overrides": {},
        "live_overrides": {},
        "history_overrides": {},  # (player, fixture) → fields replaced in that history row
    }
    return data


def _venue(data, fixture_id, team):
    f = next(f for f in data["fixtures"] if f["id"] == fixture_id)
    home = f["team_h"] == team
    return f, home, (f["team_a"] if home else f["team_h"])


def write_run(root: Path, run_id: str, data: dict, *, manifest: dict | None = None, version: int = 1,
              labels: dict[str, str] | None = None) -> None:
    data = copy.deepcopy(data)
    season_dir = root / SEASON_LABEL
    entries = []

    def put(endpoint: str, key: str | None, body, label: str | None) -> None:
        raw = json.dumps(body).encode()
        digest = hashlib.sha256(raw).hexdigest()
        folder = season_dir / endpoint / (key or "")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{run_id}.json.gz").write_bytes(gzip.compress(raw))
        sidecar = {"hash": {"value": digest}, "run_id": run_id}
        if label is not None:
            sidecar["data_finality"] = label
        (folder / f"{run_id}.meta.json").write_text(json.dumps(sidecar))
        rel = f"{SEASON_LABEL}/{endpoint}/" + (f"{key}/" if key else "")
        entry = {"endpoint": endpoint, "key": key, "path": rel + f"{run_id}.json.gz",
                 "sidecar": rel + f"{run_id}.meta.json", "sha256": digest}
        if label is not None:
            entry["data_finality"] = label
        entries.append(entry)

    labels = labels or {}
    final_gws = [e["id"] for e in data["events"] if e["finished"] and e["data_checked"]]
    elements = []
    for pid, p in data["players"].items():
        totals = {s: Decimal(0) if s in DECIMAL_STATISTICS else 0 for s in STATISTICS}
        for _, st in data["history"].get(pid, []):
            for s in STATISTICS:
                totals[s] += Decimal(st[s]) if s in DECIMAL_STATISTICS else st[s]
        totals = {s: (str(v) if s in DECIMAL_STATISTICS else v) for s, v in totals.items()}
        totals.update(data["total_overrides"].get(pid, {}))
        elements.append({"id": pid, **p, **totals})
    put("bootstrap-static", None, {"elements": elements, "teams": data["teams"],
                                   "element_types": data["element_types"], "events": data["events"]},
        "snapshot" if version >= 2 else None)
    put("fixtures", None, data["fixtures"], "snapshot" if version >= 2 else None)
    for gw in final_gws:
        live = []
        for pid in data["players"]:
            for fid, st in data["history"].get(pid, []):
                f = next(f for f in data["fixtures"] if f["id"] == fid)
                if f["event"] == gw:
                    live.append({"id": pid, "stats": {**st, **data["live_overrides"].get((pid, gw), {})}})
        put("event-live", str(gw), {"elements": live}, labels.get(f"event-live/{gw}", "final" if version >= 2 else None))
    for pid, p in data["players"].items():
        history = []
        for fid, st in data["history"].get(pid, []):
            f, home, opponent = _venue(data, fid, p["team"])
            history.append({"element": pid, "fixture": fid, "opponent_team": opponent, "was_home": home,
                            "kickoff_time": f["kickoff_time"], "team_h_score": f["team_h_score"],
                            "team_a_score": f["team_a_score"], "round": f["event"], **st,
                            **data["history_overrides"].get((pid, fid), {})})
        past = [{"season_name": season, "element_code": p["code"], **st} for season, st in data["history_past"].get(pid, [])]
        put("element-summary", str(pid), {"history": history, "history_past": past, "fixtures": []},
            labels.get(f"element-summary/{pid}", "final" if version >= 2 else None))

    counts = {"bootstrap_static": 1, "fixtures": 1, "event_live": len(final_gws), "element_summary": len(data["players"])}
    body = {"run_id": run_id, "status": "complete", "failures": [], "season": SEASON_LABEL,
            "current_gameweek": next(e["id"] for e in data["events"] if e["is_current"]),
            "current_gameweek_data_checked": True, "gameweeks_live_captured": final_gws, "gameweeks_live_skipped": [],
            "expected_counts": counts, "captured_counts": dict(counts), "files": entries}
    if version >= 2:
        body["manifest_version"] = version
    body.update(manifest or {})
    (season_dir / "runs").mkdir(parents=True, exist_ok=True)
    (season_dir / "runs" / f"{run_id}.json").write_text(json.dumps(body))
