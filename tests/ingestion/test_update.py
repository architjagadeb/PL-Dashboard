"""Scheduled update: capture, then ingest (Phase 4 task 12). S1 is replaced by a stand-in that writes a
synthetic run, so no FPL API call is made."""

from __future__ import annotations

import fcntl
import json
import plistlib
import subprocess
import sys

from backend.ingestion import schedule
from backend.ingestion.update import update

from .conftest import RUN_0, RUN_1

STAND_IN = """
import sys
from pathlib import Path
from tests.ingestion.archive_builder import base_data, write_run
archive, run_id, mode = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
if mode != "none":
    write_run(archive, run_id, base_data())
sys.exit(1 if mode == "fail" else 0)
"""


def capture(archive, run_id, mode="ok"):
    return [sys.executable, "-c", STAND_IN, str(archive), run_id, mode]


def log_lines(tmp_path):
    return [json.loads(line) for line in (tmp_path / "ingestion.log").read_text().splitlines()]


def test_capture_then_ingest(archive, db, tmp_path, query):
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock")
    assert code == 0
    assert query("SELECT source_run_id, outcome FROM ingestion_run") == [(RUN_1, "succeeded")]
    lines = log_lines(tmp_path)
    assert [(l["event"], l["outcome"]) for l in lines] == [("update", "succeeded"), ("ingestion", "succeeded")]


def test_failed_capture_is_not_ingested(archive, db, tmp_path, query):
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1, "fail"), lock=tmp_path / "lock")
    assert code == 1 and query("SELECT count(*) FROM ingestion_run") == [(0,)]
    assert log_lines(tmp_path)[-1]["step"] == "capture" and log_lines(tmp_path)[-1]["outcome"] == "failed"


def test_capture_without_a_new_run_is_not_ingested(archive, db, tmp_path, query):
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1, "none"), lock=tmp_path / "lock")
    assert code == 1 and query("SELECT count(*) FROM ingestion_run") == [(0,)]


def test_rejected_ingestion_keeps_the_last_dataset(archive, db, tmp_path, query):
    update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock")
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_0), lock=tmp_path / "lock")
    assert code == 1
    assert query("SELECT outcome, failure_category FROM ingestion_run ORDER BY run_id") == [
        ("succeeded", None), ("failed", "run_order")]
    assert query("SELECT dataset_version FROM current_dataset") == [(1,)]


def test_overlapping_update_is_refused(archive, db, tmp_path, query):
    lock = tmp_path / "lock"
    with open(lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=lock)
    assert code == 1 and not list(archive.glob("*/runs/*.json"))  # capture never started
    assert log_lines(tmp_path)[-1]["outcome"] == "refused"


def test_real_capture_command_is_s1_without_provisional(archive):
    from backend.ingestion.update import capture_command
    command = capture_command(archive)
    assert command[1].endswith("scripts/archive_fpl_raw.py") and "--include-provisional" not in command


def test_launchd_plist(tmp_path):
    agent = schedule.plist()
    assert agent["StartCalendarInterval"] == {"Hour": 6, "Minute": 0}
    assert agent["ProgramArguments"][1:] == ["-m", "backend.ingestion.update"]
    path = tmp_path / "agent.plist"
    path.write_bytes(plistlib.dumps(agent))
    assert subprocess.run(["plutil", "-lint", str(path)], capture_output=True).returncode == 0
