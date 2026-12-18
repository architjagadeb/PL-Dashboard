"""Per-gameweek availability (status and chance of playing), read-only, from the raw archive's
bootstrap snapshots (ML_ROADMAP Stage 4 inputs).

FPL's bootstrap gives, for every player at the moment it is fetched: ``status`` (a available, d doubtful,
i injured, s suspended, u unavailable, n not in the squad; DATA_DICTIONARY 7.1),
``chance_of_playing_next_round`` (0–100, or null when there is no flag) and a news text. It is a
snapshot of NOW: the archive keeps one per capture run, and FPL publishes no history of it.

The rule for gameweek g: the LATEST snapshot taken BEFORE g's deadline, and no more than MAX_HOURS
before it. A snapshot after the deadline would carry news written after the matches started (leakage),
so "nearest" is always "nearest before". With no such snapshot, the gameweek has no availability rows
and the reason is reported. The news text itself is not kept: only whether there was any.

Deadlines come from the newest snapshot's event list. Player IDs are mapped through
``player_provider_mapping`` (provider 'FPL', the dataset's season), as everywhere else in ml/.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from backend.transformations.fpl_archive import load_manifest, parse_run_id, read_run
from ml.data.frames import _read_only

MAX_HOURS = 48.0
COLUMNS = ["player_id", "gameweek_number", "deadline_utc", "snapshot_utc", "hours_before", "status",
           "chance_next", "has_news"]


def snapshots(archive: Path, season_label: str) -> list[tuple[dt.datetime, dict]]:
    """(fetch time, bootstrap body) for every run of the season that holds a bootstrap file, oldest first."""
    runs = sorted(p.stem for p in (archive / season_label / "runs").glob("*.json") if not p.stem.endswith(".verification"))
    out = []
    for run_id in runs:
        entries = [e for e in load_manifest(archive, run_id).get("files", []) if e.get("endpoint") == "bootstrap-static"]
        if not entries:
            continue
        body = read_run(archive, run_id, only_keys=set()).of("bootstrap-static")[0].body
        fetched = parse_run_id(Path(entries[0]["path"]).name.removesuffix(".json.gz"))
        out.append((fetched, body))
    return sorted(out, key=lambda x: x[0])


def deadlines(snaps: list[tuple[dt.datetime, dict]]) -> dict[int, dt.datetime]:
    events = snaps[-1][1]["events"]
    return {int(e["id"]): dt.datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00")) for e in events}


def frame(snaps: list[tuple[dt.datetime, dict]], mapping: dict[int, int],
          gameweeks: list[int] | None = None) -> tuple[pd.DataFrame, dict[int, str]]:
    """Availability rows per (player, gameweek), and for every gameweek without rows, why."""
    if not snaps:
        return pd.DataFrame(columns=COLUMNS), {}
    dl = deadlines(snaps)
    rows, missing = [], {}
    for g in gameweeks or sorted(dl):
        before = [(t, b) for t, b in snaps if t < dl[g]]
        if not before:
            missing[g] = "no snapshot before the deadline"
            continue
        t, body = before[-1]
        hours = (dl[g] - t).total_seconds() / 3600
        if hours > MAX_HOURS:
            missing[g] = f"latest snapshot before the deadline is {hours:.0f} hours earlier (limit {MAX_HOURS:.0f})"
            continue
        for e in body["elements"]:
            pid = mapping.get(int(e["id"]))
            if pid is None:
                continue
            chance = e.get("chance_of_playing_next_round")
            rows.append({"player_id": pid, "gameweek_number": g, "deadline_utc": dl[g], "snapshot_utc": t,
                         "hours_before": hours, "status": e.get("status"),
                         "chance_next": float(chance) if chance is not None else float("nan"),
                         "has_news": bool(e.get("news"))})
    return pd.DataFrame(rows, columns=COLUMNS), missing


def load(database: Path, archive: Path, season_label: str, season_id: str) -> tuple[pd.DataFrame, dict[int, str]]:
    conn = _read_only(database)
    try:
        mapping = {fpl: pid for pid, fpl in conn.execute(
            "SELECT player_id, CAST(provider_player_id AS INTEGER) FROM player_provider_mapping "
            "WHERE provider_code = 'FPL' AND season_id = ?", (season_id,))}
    finally:
        conn.close()
    return frame(snapshots(archive, season_label), mapping)
