"""The insight batch step after the daily update (Stage 7). A stand-in command replaces ml.serve."""

from __future__ import annotations

import sys

from backend.ingestion.update import insights_command, update

from .conftest import RUN_1
from .test_update import capture, log_lines


def stand_in(code: int, marker):
    return [sys.executable, "-c", f"open({str(marker)!r}, 'w').write('ran'); raise SystemExit({code})"]


def test_insights_run_after_a_successful_ingestion(archive, db, tmp_path):
    marker = tmp_path / "ran"
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock",
                  resolve=lambda: True, insights=stand_in(0, marker))
    assert code == 0 and marker.exists()
    assert [(l.get("step"), l["outcome"]) for l in log_lines(tmp_path)][-1] == ("insights", "succeeded")


def test_a_failed_insight_build_is_logged_and_does_not_fail_the_update(archive, db, tmp_path):
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock",
                  resolve=lambda: True, insights=stand_in(3, tmp_path / "ran"))
    last = log_lines(tmp_path)[-1]
    assert code == 0 and last["step"] == "insights" and last["outcome"] == "failed"
    assert "previous artifact stays in service" in last["message"]


def test_no_insight_build_when_ingestion_did_not_succeed(archive, db, tmp_path):
    marker = tmp_path / "ran"
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1, "fail"),
                  lock=tmp_path / "lock", resolve=lambda: True, insights=stand_in(0, marker))
    assert code == 1 and not marker.exists()


def test_the_scheduled_command_builds_from_the_same_database_and_archive(tmp_path):
    cmd = insights_command(tmp_path / "db.sqlite", tmp_path / "raw")
    assert cmd[1:3] == ["-m", "ml.serve"] and str(tmp_path / "db.sqlite") in cmd and str(tmp_path / "raw") in cmd
