"""Per-gameweek availability from bootstrap snapshots, on synthetic data only."""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import math

from ml.data import availability as av

UTC = dt.timezone.utc


def body(deadlines: dict[int, str], players: list[dict]) -> dict:
    return {"events": [{"id": g, "deadline_time": t} for g, t in deadlines.items()], "elements": players}


DL = {1: "2026-08-15T10:00:00Z", 2: "2026-08-22T10:00:00Z", 3: "2026-08-29T10:00:00Z"}


def snap(when: str, status: str, chance, news: str = "") -> tuple[dt.datetime, dict]:
    t = dt.datetime.fromisoformat(when).replace(tzinfo=UTC)
    return t, body(DL, [{"id": 101, "status": status, "chance_of_playing_next_round": chance, "news": news},
                        {"id": 999, "status": "a", "chance_of_playing_next_round": None, "news": ""}])


def test_latest_snapshot_before_the_deadline_never_after():
    snaps = [snap("2026-08-14T06:00", "a", None),            # 28 h before GW1
             snap("2026-08-15T06:00", "d", 75, "Knock"),     # 4 h before GW1: the one to use
             snap("2026-08-15T12:00", "i", 0, "Injured")]    # after GW1's deadline: must not be used
    f, missing = av.frame(snaps, {101: 7}, [1])
    row = f.iloc[0]
    assert len(f) == 1 and row.player_id == 7                 # unmapped FPL id 999 is skipped
    assert row.status == "d" and row.chance_next == 75 and row.has_news and row.hours_before == 4
    assert missing == {}


def test_gameweeks_without_a_recent_snapshot_are_reported_not_filled():
    snaps = [snap("2026-08-15T06:00", "a", None), snap("2026-08-28T06:00", "a", None)]
    f, missing = av.frame(snaps, {101: 7}, [1, 2, 3])
    assert sorted(f.gameweek_number) == [1, 3]
    assert "hours earlier" in missing[2]                      # 7 days before GW2: over the 48-hour limit
    f, missing = av.frame([snap("2026-08-16T06:00", "a", None)], {101: 7}, [1])
    assert f.empty and missing[1] == "no snapshot before the deadline"


def test_no_flag_is_nan_and_news_text_is_not_kept():
    f, _ = av.frame([snap("2026-08-15T06:00", "a", None, "Secret text")], {101: 7}, [1])
    assert math.isnan(f.iloc[0].chance_next) and "news" not in f.columns and f.iloc[0].has_news


def test_snapshots_are_read_from_the_archive_by_fetch_time(tmp_path):
    def write(run_id: str, fetched: str, content: dict) -> None:
        raw = json.dumps(content).encode()
        digest = hashlib.sha256(raw).hexdigest()
        folder = tmp_path / "2026-27" / "bootstrap-static"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{fetched}.json.gz").write_bytes(gzip.compress(raw))
        (folder / f"{fetched}.meta.json").write_text(json.dumps({"hash": {"value": digest}, "run_id": run_id}))
        runs = tmp_path / "2026-27" / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        rel = "2026-27/bootstrap-static/"
        (runs / f"{run_id}.json").write_text(json.dumps({"manifest_version": 2, "files": [
            {"endpoint": "bootstrap-static", "key": None, "path": rel + f"{fetched}.json.gz",
             "sidecar": rel + f"{fetched}.meta.json", "sha256": digest}]}))
    write("20260815T060000Z", "20260815T060001Z", snap("2026-08-15T06:00", "d", 50)[1])
    write("20260814T060000Z", "20260814T060002Z", snap("2026-08-14T06:00", "a", None)[1])
    snaps = av.snapshots(tmp_path, "2026-27")
    assert [t.day for t, _ in snaps] == [14, 15]
    f, _ = av.frame(snaps, {101: 7}, [1])
    assert f.iloc[0].status == "d"
