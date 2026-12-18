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
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock", resolve=lambda: True)
    assert code == 0
    assert query("SELECT source_run_id, outcome FROM ingestion_run") == [(RUN_1, "succeeded")]
    lines = log_lines(tmp_path)
    assert [(l["event"], l["outcome"]) for l in lines] == [("update", "succeeded"), ("ingestion", "succeeded")]


def test_failed_capture_is_not_ingested(archive, db, tmp_path, query):
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1, "fail"), lock=tmp_path / "lock", resolve=lambda: True)
    assert code == 1 and query("SELECT count(*) FROM ingestion_run") == [(0,)]
    assert log_lines(tmp_path)[-1]["step"] == "capture" and log_lines(tmp_path)[-1]["outcome"] == "failed"


def test_capture_without_a_new_run_is_not_ingested(archive, db, tmp_path, query):
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1, "none"), lock=tmp_path / "lock", resolve=lambda: True)
    assert code == 1 and query("SELECT count(*) FROM ingestion_run") == [(0,)]


def test_rejected_ingestion_keeps_the_last_dataset(archive, db, tmp_path, query):
    update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock", resolve=lambda: True)
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_0), lock=tmp_path / "lock", resolve=lambda: True)
    assert code == 1
    assert query("SELECT outcome, failure_category FROM ingestion_run ORDER BY run_id") == [
        ("succeeded", None), ("failed", "run_order")]
    assert query("SELECT dataset_version FROM current_dataset") == [(1,)]


def test_overlapping_update_is_refused(archive, db, tmp_path, query):
    lock = tmp_path / "lock"
    with open(lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=lock, resolve=lambda: True)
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


# --- network at wake (ML_DATA.md 3.1) ---------------------------------------------------------------

ABORT_ONCE = """
import json, sys
from pathlib import Path
from tests.ingestion.archive_builder import base_data, write_run
archive, run_id, counter = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
calls = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(calls))
if calls == 1:  # what S1 writes when DNS fails: an aborted manifest, no files
    runs = archive / "unknown-season" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "20261218T003002.676061Z.json").write_text(json.dumps({"status": "aborted", "files": []}))
    sys.exit(1)
write_run(archive, run_id, base_data())
"""


class Clock:
    def __init__(self):
        self.t, self.slept = 0.0, []

    def sleep(self, s):
        self.slept.append(s)
        self.t += s

    def now(self):
        return self.t


def test_waits_for_the_network_then_runs(archive, db, tmp_path, query):
    answers, clock = iter([False, False, True]), Clock()
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock",
                  resolve=lambda: next(answers), sleep=clock.sleep, clock=clock.now)
    assert code == 0 and clock.slept == [15, 15]
    assert query("SELECT outcome FROM ingestion_run") == [("succeeded",)]


def test_no_network_means_no_capture(archive, db, tmp_path, query):
    clock = Clock()
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1), lock=tmp_path / "lock",
                  resolve=lambda: False, sleep=clock.sleep, clock=clock.now)
    assert code == 1 and not list(archive.glob("*/runs/*.json"))
    assert sum(clock.slept) >= 600 and len(clock.slept) == 40
    assert "network_unavailable" in log_lines(tmp_path)[-1]["message"]


def test_a_capture_that_got_nothing_is_retried_once(archive, db, tmp_path, query):
    clock = Clock()
    command = [sys.executable, "-c", ABORT_ONCE, str(archive), RUN_1, str(tmp_path / "calls")]
    code = update(archive, db, tmp_path / "ingestion.log", capture=command, lock=tmp_path / "lock",
                  resolve=lambda: True, sleep=clock.sleep, clock=clock.now)
    assert code == 0 and clock.slept == [300]
    assert (tmp_path / "calls").read_text() == "2"
    assert query("SELECT source_run_id, outcome FROM ingestion_run") == [(RUN_1, "succeeded")]
    assert [l["outcome"] for l in log_lines(tmp_path) if l.get("step") == "capture"] == ["retrying", "succeeded"]


def test_a_partial_capture_is_not_retried(archive, db, tmp_path, query):
    clock = Clock()
    code = update(archive, db, tmp_path / "ingestion.log", capture=capture(archive, RUN_1, "fail"),
                  lock=tmp_path / "lock", resolve=lambda: True, sleep=clock.sleep, clock=clock.now)
    assert code == 1 and clock.slept == []
