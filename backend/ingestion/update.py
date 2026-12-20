"""Scheduled update (Phase 4 task 12; OQ-02 decided 2026-12-17): capture with S1, then ingest.

1. Run S1 (`scripts/archive_fpl_raw.py`) unchanged. It is the only thing that calls the FPL API.
   It is never given --include-provisional.
2. If S1 exits 0, find the one manifest it wrote and ingest that run (pipeline.ingest).
   If the current gameweek is not yet confirmed, S1 skips the player summaries and ingestion
   rejects the run (G-6, `incomplete_run`); the last valid dataset stays live.
3. Log each step to S4.

Network at wake (approved 2026-12-18, ML_DATA.md 3.1): launchd may start the job before the Mac's
network is back. Before S1 runs, the update waits until the FPL host resolves (every 15 s, up to
10 minutes); if it never does, it logs `network_unavailable` and stops without running S1. If S1 then
fails having captured nothing (every manifest it wrote is `aborted` with no files), the update waits
5 minutes and runs S1 once more. A partial capture is never retried.

A lock file stops two updates overlapping (for example a manual update during the scheduled one).

Insights (Stage 7, owner request 2026-12-19): after an ingestion that succeeded, the batch step
`python -m ml.serve` builds the percentile and forecast artifact the app serves (data/insights/). It runs
as a separate process with a time limit and its own S4 line. If it fails, nothing is written, the app
keeps serving the previous artifact, and the update's own result is unchanged: the data was ingested.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from backend.ingestion import run_log
from backend.ingestion.pipeline import ingest

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ARCHIVE = REPO / "data/raw/fpl"
DEFAULT_DATABASE = REPO / "data/pl_dashboard.sqlite"
DEFAULT_LOG = REPO / "data/logs/ingestion.log"
LOCK = REPO / "data/logs/update.lock"
CAPTURE_TIMEOUT_SECONDS = 3 * 60 * 60
FPL_HOST = "fantasy.premierleague.com"
NETWORK_WAIT_SECONDS = 10 * 60
NETWORK_CHECK_INTERVAL_SECONDS = 15
RETRY_DELAY_SECONDS = 5 * 60
INSIGHTS_TIMEOUT_SECONDS = 30 * 60


def resolves(host: str = FPL_HOST) -> bool:
    try:
        socket.getaddrinfo(host, 443)
        return True
    except OSError:
        return False


def wait_for_network(resolve=resolves, sleep=time.sleep, clock=time.monotonic,
                     timeout: float = NETWORK_WAIT_SECONDS, interval: float = NETWORK_CHECK_INTERVAL_SECONDS) -> bool:
    """True as soon as the FPL host resolves; False if it still does not after ``timeout`` seconds."""
    deadline = clock() + timeout
    while True:
        if resolve():
            return True
        if clock() >= deadline:
            return False
        sleep(interval)


def capture_command(archive: Path) -> list[str]:
    return [sys.executable, str(REPO / "scripts/archive_fpl_raw.py"), "--archive-dir", str(archive)]


def insights_command(database: Path, archive: Path) -> list[str]:
    return [sys.executable, "-m", "ml.serve", "--database", str(database), "--archive", str(archive)]


def run_insights(command: list[str]) -> bool:
    """The batch step; logs one S4 line and never raises."""
    started = time.monotonic()
    try:
        code = subprocess.run(command, cwd=REPO, timeout=INSIGHTS_TIMEOUT_SECONDS).returncode
    except (subprocess.TimeoutExpired, OSError) as exc:
        code, why = None, exc.__class__.__name__
    else:
        why = f"exit code {code}"
    seconds = round(time.monotonic() - started, 1)
    if code == 0:
        run_log.record(event="update", step="insights", outcome="succeeded", seconds=seconds)
        return True
    run_log.record(event="update", step="insights", outcome="failed", seconds=seconds,
                   message=f"insight build failed ({why}); the previous artifact stays in service")
    return False


def _manifests(archive: Path) -> set[Path]:
    return {p for p in archive.glob("*/runs/*.json") if not p.name.endswith(".verification.json")}


def update(archive: Path = DEFAULT_ARCHIVE, database: Path = DEFAULT_DATABASE, log: Path = DEFAULT_LOG,
           *, capture: list[str] | None = None, lock: Path = LOCK, resolve=resolves, sleep=time.sleep,
           clock=time.monotonic, insights: list[str] | None = None) -> int:
    """``insights``: the batch command to run after a successful ingestion (None: skip it)."""
    run_log.configure(log)
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            run_log.record(event="update", step="lock", outcome="refused", message="another update is running")
            return 1
        if not wait_for_network(resolve, sleep, clock):
            run_log.record(event="update", step="network", outcome="failed",
                           message=f"network_unavailable: {FPL_HOST} did not resolve within "
                                   f"{NETWORK_WAIT_SECONDS // 60} minutes; S1 not run, nothing ingested")
            return 1
        code = _update(archive, database, capture or capture_command(archive), sleep)
        if code == 0 and insights is not None:
            run_insights(insights)
        return code


def _run_capture(capture: list[str]) -> int | None:
    try:
        return subprocess.run(capture, cwd=REPO, timeout=CAPTURE_TIMEOUT_SECONDS).returncode
    except subprocess.TimeoutExpired:
        return None


def _captured_nothing(manifests: list[Path]) -> bool:
    """Every manifest S1 wrote says it aborted with no files (or it wrote none)."""
    for path in manifests:
        try:
            m = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if m.get("status") != "aborted" or m.get("files"):
            return False
    return True


def _update(archive: Path, database: Path, capture: list[str], sleep=time.sleep) -> int:
    before, started = _manifests(archive), time.monotonic()
    code = _run_capture(capture)
    new = sorted(_manifests(archive) - before)
    if code != 0 and _captured_nothing(new):
        run_log.record(event="update", step="capture", outcome="retrying", exit_code=code,
                       new_runs=[p.stem for p in new],
                       message=f"capture got nothing; retrying once in {RETRY_DELAY_SECONDS // 60} minutes")
        sleep(RETRY_DELAY_SECONDS)
        before = _manifests(archive)
        code = _run_capture(capture)
        new = sorted(_manifests(archive) - before)
    seconds = round(time.monotonic() - started, 1)
    if code != 0:
        run_log.record(event="update", step="capture", outcome="failed", exit_code=code, seconds=seconds,
                       new_runs=[p.stem for p in new], message="capture failed or timed out; nothing ingested")
        return 1
    if len(new) != 1:
        run_log.record(event="update", step="capture", outcome="failed", exit_code=code, seconds=seconds,
                       new_runs=[p.stem for p in new], message="expected exactly one new capture run; nothing ingested")
        return 1
    run_id = new[0].stem
    run_log.record(event="update", step="capture", outcome="succeeded", source_run_id=run_id, seconds=seconds)
    result = ingest(archive, database, run_id)  # logs its own S4 line
    print(f"update: captured {run_id}; ingestion {result.outcome}"
          + (f" ({result.failure_category})" if result.failure_category else ""))
    return 0 if result.outcome == "succeeded" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.ingestion.update", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    args = parser.parse_args(argv)
    return update(args.archive, args.database, args.log,
                  insights=insights_command(args.database.resolve(), args.archive.resolve()))


if __name__ == "__main__":
    sys.exit(main())
