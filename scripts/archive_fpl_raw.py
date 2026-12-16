#!/usr/bin/env python3
"""
scripts/archive_fpl_raw.py - Raw FPL API response archive (ROADMAP Phase 1, task 11).

Implements docs/data/DATA_SOURCE_ANALYSIS.md section 8. Saves raw Fantasy Premier
League API responses, unchanged, under data/raw/fpl/ (git-ignored, private use
only, BR-11).

One capture run:
  1. Fetches bootstrap-static/ and fixtures/.
  2. Fetches event/{gw}/live/ for every gameweek that FPL has confirmed final
     (finished and data_checked). Gameweeks that are not yet final are skipped
     and listed in the run manifest.
  3. Fetches element-summary/{id}/ for every player listed in bootstrap-static.
  4. Verifies every file it wrote (hash, gzip, JSON parse, expected counts).

Layout:
  data/raw/fpl/<season>/<endpoint>[/<key>]/<retrieved_at_utc>.json.gz
  data/raw/fpl/<season>/<endpoint>[/<key>]/<retrieved_at_utc>.meta.json   (sidecar)
  data/raw/fpl/<season>/runs/<run_id>.json                                (manifest)

Each response body is stored byte-for-byte as received, gzip-compressed. The
SHA-256 hash is calculated over the uncompressed response body. Files are created
in exclusive mode, so an existing snapshot is never overwritten.

Requests are paced at one per second, including retries. Retry-After is honoured
on 429 and 503 responses. The run aborts after repeated consecutive failures.

Usage (from the repository root):
  python3 scripts/archive_fpl_raw.py                 # full capture + verification
  python3 scripts/archive_fpl_raw.py --verify <run>  # re-verify an earlier run
"""

from __future__ import annotations

import argparse
import datetime
import email.utils
import gzip
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

ARCHIVE_DIR_DEFAULT = Path("data/raw/fpl")
API_BASE_URL = "https://fantasy.premierleague.com/api/"
USER_AGENT = "pl-dashboard-archiver/1.0 (personal research; python-urllib)"
SCRIPT_VERSION = "1.0"

MIN_INTERVAL_SECONDS_DEFAULT = 1.0
MAX_ATTEMPTS_PER_REQUEST = 3
MAX_CONSECUTIVE_FAILURES_DEFAULT = 5
REQUEST_TIMEOUT_SECONDS = 30
MAX_RETRY_AFTER_SECONDS = 300
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}

HASH_INFO = {
    "algorithm": "SHA-256",
    "computed_over": "uncompressed response body, exactly as received from the server",
}

# Endpoint folder names match the API path so they stay recognizable.
ENDPOINT_BOOTSTRAP = "bootstrap-static"
ENDPOINT_FIXTURES = "fixtures"
ENDPOINT_EVENT_LIVE = "event-live"          # API path: event/{gw}/live/
ENDPOINT_ELEMENT_SUMMARY = "element-summary"  # API path: element-summary/{id}/


class AbortCapture(Exception):
    """Raised when too many consecutive requests fail."""


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def compact_timestamp(moment: datetime.datetime) -> str:
    """Formats a UTC time for file names, e.g. 20261216T203001Z."""
    return moment.strftime("%Y%m%dT%H%M%SZ")


def iso_timestamp(moment: datetime.datetime) -> str:
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PacedClient:
    """
    HTTP GET client that keeps at least min_interval seconds between any two
    requests, including retries, and honours Retry-After.
    """

    def __init__(self, min_interval: float, max_consecutive_failures: int) -> None:
        self.min_interval = min_interval
        self.max_consecutive_failures = max_consecutive_failures
        self.consecutive_failures = 0
        self.request_count = 0
        self._last_request_at = 0.0

    def _wait_turn(self, extra_delay: float = 0.0) -> None:
        earliest = self._last_request_at + max(self.min_interval, extra_delay)
        delay = earliest - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    @staticmethod
    def _retry_after_seconds(header_value: Optional[str]) -> Optional[float]:
        """Parses Retry-After as delta-seconds or an HTTP date."""
        if not header_value:
            return None
        value = header_value.strip()
        if value.isdigit():
            return float(value)
        try:
            when = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=datetime.timezone.utc)
        return max(0.0, (when - utc_now()).total_seconds())

    def get(self, url: str) -> dict[str, Any]:
        """
        Fetches url. Returns a dict with status, body, headers, retrieved_at, attempts
        and error. Raises AbortCapture after too many consecutive failures.
        """
        extra_delay = 0.0
        last: dict[str, Any] = {}
        for attempt in range(1, MAX_ATTEMPTS_PER_REQUEST + 1):
            self._wait_turn(extra_delay)
            self._last_request_at = time.monotonic()
            self.request_count += 1
            retrieved_at = utc_now()
            request = urllib.request.Request(
                url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
            )
            retry_after: Optional[float] = None
            try:
                with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                    body = response.read()
                    last = {
                        "status": response.status,
                        "body": body,
                        "content_type": response.headers.get("Content-Type"),
                        "content_encoding": response.headers.get("Content-Encoding"),
                        "retrieved_at": retrieved_at,
                        "attempts": attempt,
                        "error": None,
                    }
            except urllib.error.HTTPError as exc:
                retry_after = self._retry_after_seconds(exc.headers.get("Retry-After"))
                last = {
                    "status": exc.code,
                    "body": None,
                    "retrieved_at": retrieved_at,
                    "attempts": attempt,
                    "error": f"HTTP {exc.code} {exc.reason}",
                    "retry_after": retry_after,
                }
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last = {
                    "status": None,
                    "body": None,
                    "retrieved_at": retrieved_at,
                    "attempts": attempt,
                    "error": f"{type(exc).__name__}: {exc}",
                }

            if last["status"] == 200:
                self.consecutive_failures = 0
                return last
            if last["status"] is not None and last["status"] not in RETRYABLE_STATUSES:
                break  # e.g. 404: retrying will not help

            # Back off: honour Retry-After, otherwise 2s, 4s; never below min_interval.
            backoff = 2.0 ** attempt
            if retry_after is not None:
                backoff = min(max(retry_after, self.min_interval), MAX_RETRY_AFTER_SECONDS)
            extra_delay = backoff
            if attempt < MAX_ATTEMPTS_PER_REQUEST:
                print(f"    ! {last['error']} for {url}; retrying in {backoff:.0f}s")

        self.consecutive_failures += 1
        if self.consecutive_failures >= self.max_consecutive_failures:
            raise AbortCapture(
                f"{self.consecutive_failures} consecutive failed requests; last: {last.get('error')}"
            )
        return last


def derive_season(bootstrap: dict[str, Any]) -> tuple[str, str]:
    """
    The API has no explicit season field. Derives it from the year of gameweek 1's
    deadline, e.g. 2026 -> '2026-27'. Returns (season, how it was derived).
    """
    first = min(bootstrap["events"], key=lambda e: e["id"])
    year = int(str(first["deadline_time"])[:4])
    season = f"{year}-{(year + 1) % 100:02d}"
    method = f"year of gameweek {first['id']} deadline_time ({first['deadline_time']})"
    return season, method


class ArchiveRun:
    """Holds the state of one capture run and writes files and the manifest."""

    def __init__(self, archive_dir: Path, client: PacedClient) -> None:
        self.archive_dir = archive_dir
        self.client = client
        self.started_at = utc_now()
        self.run_id = compact_timestamp(self.started_at)
        self.season: Optional[str] = None
        self.season_method: Optional[str] = None
        self.current_gameweek: Optional[int] = None
        self.files: list[dict[str, Any]] = []
        self.failures: list[dict[str, Any]] = []

    def season_dir(self) -> Path:
        return self.archive_dir / (self.season or "unknown-season")

    def capture(
        self, endpoint: str, api_path: str, key: Optional[str], gameweek: Optional[int]
    ) -> Optional[bytes]:
        """Fetches one endpoint and stores the body plus its sidecar. Returns the body."""
        result = self.client.get(API_BASE_URL + api_path)
        return self.store(endpoint, api_path, key, gameweek, result)

    def store(
        self, endpoint: str, api_path: str, key: Optional[str], gameweek: Optional[int],
        result: dict[str, Any],
    ) -> Optional[bytes]:
        """Stores a fetched response and its sidecar, or records the failure."""
        url = API_BASE_URL + api_path
        if result["status"] != 200 or result["body"] is None:
            self.failures.append({
                "endpoint": endpoint,
                "key": key,
                "source_url": url,
                "http_status": result["status"],
                "error": result["error"],
                "attempts": result["attempts"],
                "attempted_at_utc": iso_timestamp(result["retrieved_at"]),
            })
            print(f"    x FAILED {url}: {result['error']}")
            return None

        body: bytes = result["body"]
        folder = self.season_dir() / endpoint
        if key is not None:
            folder = folder / key
        folder.mkdir(parents=True, exist_ok=True)
        stamp = compact_timestamp(result["retrieved_at"])
        data_path = folder / f"{stamp}.json.gz"
        meta_path = folder / f"{stamp}.meta.json"
        digest = sha256_hex(body)

        # Exclusive create ('xb'/'x'): an existing snapshot is never overwritten.
        with open(data_path, "xb") as raw_file:
            with gzip.GzipFile(fileobj=raw_file, mode="wb", mtime=0) as gz:
                gz.write(body)

        sidecar = {
            "source_url": url,
            "endpoint": endpoint,
            "api_path": api_path,
            "key": key,
            "retrieved_at_utc": iso_timestamp(result["retrieved_at"]),
            "season": self.season,
            "season_derivation": self.season_method,
            "gameweek": gameweek,
            "current_gameweek_at_capture": self.current_gameweek,
            "http_status": result["status"],
            "content_type": result.get("content_type"),
            "content_encoding": result.get("content_encoding"),
            "attempts": result["attempts"],
            "hash": {**HASH_INFO, "value": digest},
            "body_bytes": len(body),
            "stored_file": data_path.name,
            "storage": "gzip of the unmodified response body",
            "run_id": self.run_id,
            "script": f"scripts/archive_fpl_raw.py v{SCRIPT_VERSION}",
        }
        with open(meta_path, "x", encoding="utf-8") as meta_file:
            json.dump(sidecar, meta_file, indent=2)
            meta_file.write("\n")

        self.files.append({
            "endpoint": endpoint,
            "key": key,
            "gameweek": gameweek,
            "path": str(data_path.relative_to(self.archive_dir)),
            "sidecar": str(meta_path.relative_to(self.archive_dir)),
            "sha256": digest,
            "body_bytes": len(body),
        })
        return body


def run_capture(
    archive_dir: Path, client: PacedClient, limit_players: Optional[int]
) -> tuple[Path, dict[str, Any]]:
    """Runs one full capture and returns (manifest path, manifest)."""
    run = ArchiveRun(archive_dir, client)
    status = "complete"
    abort_reason: Optional[str] = None
    expected: dict[str, Any] = {}
    gameweeks_captured: list[int] = []
    gameweeks_skipped: list[dict[str, Any]] = []
    current_data_checked: Optional[bool] = None
    print(f"Run {run.run_id}: capturing into {archive_dir.resolve()}")

    try:
        # 1. bootstrap-static. Fetched first because season and gameweek come from it.
        print("\n[1/4] bootstrap-static/")
        bootstrap_result = client.get(API_BASE_URL + "bootstrap-static/")
        if bootstrap_result["status"] != 200:
            raise AbortCapture(f"bootstrap-static/ failed: {bootstrap_result['error']}")
        bootstrap = json.loads(bootstrap_result["body"])
        run.season, run.season_method = derive_season(bootstrap)
        current = next((e for e in bootstrap["events"] if e.get("is_current")), None)
        run.current_gameweek = current["id"] if current else None
        current_data_checked = bool(current.get("data_checked")) if current else None
        print(f"    season {run.season}, current gameweek {run.current_gameweek}, "
              f"data_checked={current_data_checked}")
        run.store(ENDPOINT_BOOTSTRAP, "bootstrap-static/", None, run.current_gameweek,
                  bootstrap_result)

        # 2. fixtures
        print("\n[2/4] fixtures/")
        run.capture(ENDPOINT_FIXTURES, "fixtures/", None, run.current_gameweek)

        # 3. event/{gw}/live/ for confirmed-final gameweeks only
        print("\n[3/4] event/{gw}/live/ (final gameweeks only)")
        now = utc_now()
        for event in sorted(bootstrap["events"], key=lambda e: e["id"]):
            gw = event["id"]
            if event.get("finished") and event.get("data_checked"):
                gameweeks_captured.append(gw)
            else:
                deadline = datetime.datetime.fromisoformat(
                    str(event["deadline_time"]).replace("Z", "+00:00")
                )
                if deadline <= now:
                    gameweeks_skipped.append({
                        "gameweek": gw,
                        "finished": event.get("finished"),
                        "data_checked": event.get("data_checked"),
                        "reason": "deadline passed but FPL has not confirmed the data as final",
                    })
        expected["event_live"] = len(gameweeks_captured)
        for gw in gameweeks_captured:
            run.capture(ENDPOINT_EVENT_LIVE, f"event/{gw}/live/", str(gw), gw)
        print(f"    captured gameweeks {gameweeks_captured[0] if gameweeks_captured else '-'}"
              f"–{gameweeks_captured[-1] if gameweeks_captured else '-'}; "
              f"skipped {[s['gameweek'] for s in gameweeks_skipped] or 'none'}")

        # 4. element-summary/{id}/ for every player
        player_ids = sorted(e["id"] for e in bootstrap["elements"])
        if limit_players is not None:
            player_ids = player_ids[:limit_players]
            status_note = f" (limited to {limit_players} for testing)"
        else:
            status_note = ""
        expected["element_summary"] = len(player_ids)
        print(f"\n[4/4] element-summary/{{id}}/ for {len(player_ids)} players{status_note}")
        for index, player_id in enumerate(player_ids, start=1):
            run.capture(ENDPOINT_ELEMENT_SUMMARY, f"element-summary/{player_id}/",
                        str(player_id), run.current_gameweek)
            if index % 50 == 0 or index == len(player_ids):
                print(f"    {index}/{len(player_ids)} players")
        if limit_players is not None:
            status = "partial"
            abort_reason = f"--limit-players {limit_players} (test run)"
    except AbortCapture as exc:
        status = "aborted"
        abort_reason = str(exc)
        print(f"\nABORTED: {exc}")
    except KeyboardInterrupt:
        status = "aborted"
        abort_reason = "interrupted by user"
        print("\nABORTED: interrupted by user")

    if status == "complete" and run.failures:
        status = "partial"

    finished_at = utc_now()
    manifest: dict[str, Any] = {
        "run_id": run.run_id,
        "status": status,
        "abort_reason": abort_reason,
        "source": "Fantasy Premier League API",
        "api_base_url": API_BASE_URL,
        "season": run.season,
        "season_derivation": run.season_method,
        "started_at_utc": iso_timestamp(run.started_at),
        "finished_at_utc": iso_timestamp(finished_at),
        "duration_seconds": round((finished_at - run.started_at).total_seconds()),
        "current_gameweek": run.current_gameweek,
        "current_gameweek_data_checked": current_data_checked,
        "gameweeks_live_captured": gameweeks_captured,
        "gameweeks_live_skipped": gameweeks_skipped,
        "expected_counts": {
            "bootstrap_static": 1,
            "fixtures": 1,
            **expected,
        },
        "captured_counts": count_by_endpoint(run.files),
        "requests_made": client.request_count,
        "hash": HASH_INFO,
        "total_body_bytes": sum(f["body_bytes"] for f in run.files),
        "failures": run.failures,
        "files": run.files,
        "script": f"scripts/archive_fpl_raw.py v{SCRIPT_VERSION}",
        "user_agent": USER_AGENT,
        "min_request_interval_seconds": client.min_interval,
    }
    runs_dir = run.season_dir() / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = runs_dir / f"{run.run_id}.json"
    write_json_exclusive(manifest_path, manifest)
    return manifest_path, manifest


def count_by_endpoint(files: list[dict[str, Any]]) -> dict[str, int]:
    names = {
        ENDPOINT_BOOTSTRAP: "bootstrap_static",
        ENDPOINT_FIXTURES: "fixtures",
        ENDPOINT_EVENT_LIVE: "event_live",
        ENDPOINT_ELEMENT_SUMMARY: "element_summary",
    }
    counts = {name: 0 for name in names.values()}
    for entry in files:
        counts[names[entry["endpoint"]]] += 1
    return counts


def write_json_exclusive(path: Path, payload: dict[str, Any]) -> None:
    with open(path, "x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def verify_run(manifest_path: Path, archive_dir: Path) -> dict[str, Any]:
    """
    Re-reads every file listed in a run manifest and checks: file and sidecar exist,
    gzip decompresses, SHA-256 of the body matches the sidecar and manifest, body
    parses as JSON, sidecar keeps the source URL, and counts match expectations.
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems: list[str] = []
    checked = 0
    bootstrap_players: Optional[int] = None

    for entry in manifest["files"]:
        data_path = archive_dir / entry["path"]
        meta_path = archive_dir / entry["sidecar"]
        if not data_path.exists() or not meta_path.exists():
            problems.append(f"missing file or sidecar: {entry['path']}")
            continue
        try:
            body = gzip.decompress(data_path.read_bytes())
        except OSError as exc:
            problems.append(f"gzip error in {entry['path']}: {exc}")
            continue
        sidecar = json.loads(meta_path.read_text(encoding="utf-8"))
        digest = sha256_hex(body)
        if digest != entry["sha256"] or digest != sidecar["hash"]["value"]:
            problems.append(f"hash mismatch: {entry['path']}")
        if sidecar["hash"].get("algorithm") != "SHA-256":
            problems.append(f"sidecar hash algorithm not recorded: {entry['sidecar']}")
        if len(body) != sidecar["body_bytes"]:
            problems.append(f"size mismatch: {entry['path']}")
        if not sidecar.get("source_url", "").startswith(API_BASE_URL):
            problems.append(f"source_url missing in sidecar: {entry['sidecar']}")
        try:
            parsed = json.loads(body)
        except ValueError as exc:
            problems.append(f"invalid JSON in {entry['path']}: {exc}")
            continue
        if entry["endpoint"] == ENDPOINT_BOOTSTRAP:
            bootstrap_players = len(parsed.get("elements", []))
        checked += 1

    expected = manifest["expected_counts"]
    captured = count_by_endpoint(manifest["files"])
    for name, count in expected.items():
        if captured.get(name, 0) != count:
            problems.append(f"{name}: expected {count}, captured {captured.get(name, 0)}")
    if bootstrap_players is not None and manifest["status"] == "complete":
        if captured["element_summary"] != bootstrap_players:
            problems.append(
                f"element_summary files ({captured['element_summary']}) != "
                f"players in bootstrap ({bootstrap_players})"
            )
    live_keys = sorted(int(f["key"]) for f in manifest["files"]
                       if f["endpoint"] == ENDPOINT_EVENT_LIVE)
    if live_keys != manifest["gameweeks_live_captured"]:
        problems.append(f"event-live gameweeks {live_keys} != planned "
                        f"{manifest['gameweeks_live_captured']}")
    if manifest["failures"]:
        problems.append(f"{len(manifest['failures'])} request(s) failed during capture")

    return {
        "run_id": manifest["run_id"],
        "run_status": manifest["status"],
        "files_listed": len(manifest["files"]),
        "files_verified": checked,
        "bootstrap_players": bootstrap_players,
        "captured_counts": captured,
        "expected_counts": expected,
        "passed": not problems,
        "problems": problems,
        "verified_at_utc": iso_timestamp(utc_now()),
    }


def find_manifest(archive_dir: Path, run_id: str) -> Path:
    matches = sorted(archive_dir.glob(f"*/runs/{run_id}.json"))
    if not matches:
        raise FileNotFoundError(f"No manifest for run '{run_id}' under {archive_dir}")
    return matches[0]


def print_report(manifest_path: Path, manifest: Optional[dict[str, Any]],
                 verification: dict[str, Any]) -> None:
    print("\n" + "=" * 70)
    print("FPL RAW ARCHIVE REPORT")
    print("=" * 70)
    if manifest is not None:
        print(f"Run id            : {manifest['run_id']}  (status: {manifest['status']})")
        if manifest["abort_reason"]:
            print(f"Note              : {manifest['abort_reason']}")
        print(f"Season            : {manifest['season']}")
        print(f"Started / finished: {manifest['started_at_utc']} / {manifest['finished_at_utc']}"
              f" ({manifest['duration_seconds']}s, {manifest['requests_made']} requests)")
        print(f"Current gameweek  : {manifest['current_gameweek']} "
              f"(data_checked={manifest['current_gameweek_data_checked']})")
        print(f"Live gameweeks    : {manifest['gameweeks_live_captured']}")
        print(f"Skipped gameweeks : {[s['gameweek'] for s in manifest['gameweeks_live_skipped']]}")
        print(f"Raw body bytes    : {manifest['total_body_bytes']:,}")
        print(f"Failures          : {len(manifest['failures'])}")
    print(f"Manifest          : {manifest_path}")
    print(f"Counts (captured/expected): ", end="")
    print(", ".join(f"{k} {verification['captured_counts'].get(k, 0)}/{v}"
                    for k, v in verification["expected_counts"].items()))
    print(f"Verification      : {'PASSED' if verification['passed'] else 'FAILED'} "
          f"({verification['files_verified']}/{verification['files_listed']} files verified)")
    for problem in verification["problems"]:
        print(f"  - {problem}")
    print("=" * 70 + "\n")


def parse_arguments() -> argparse.Namespace:
    """Parses command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Archive raw FPL API responses under data/raw/fpl/ (private use only)."
    )
    parser.add_argument(
        "--archive-dir",
        type=Path,
        default=ARCHIVE_DIR_DEFAULT,
        help="Archive root (default: 'data/raw/fpl').",
    )
    parser.add_argument(
        "--verify",
        metavar="RUN_ID",
        help="Verify an existing run instead of capturing, e.g. 20261216T203000Z.",
    )
    parser.add_argument(
        "--min-interval",
        type=float,
        default=MIN_INTERVAL_SECONDS_DEFAULT,
        help="Minimum seconds between requests, including retries (default: 1.0).",
    )
    parser.add_argument(
        "--max-consecutive-failures",
        type=int,
        default=MAX_CONSECUTIVE_FAILURES_DEFAULT,
        help="Abort after this many consecutive failed requests (default: 5).",
    )
    parser.add_argument(
        "--limit-players",
        type=int,
        default=None,
        help="Testing only: capture just the first N players. The run is marked partial.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    archive_dir: Path = args.archive_dir

    if args.verify:
        manifest_path = find_manifest(archive_dir, args.verify)
        verification = verify_run(manifest_path, archive_dir)
        print_report(manifest_path, None, verification)
        sys.exit(0 if verification["passed"] else 1)

    if args.min_interval < MIN_INTERVAL_SECONDS_DEFAULT:
        sys.exit("--min-interval below 1.0s is not allowed (DATA_SOURCE_ANALYSIS.md section 8).")

    client = PacedClient(args.min_interval, args.max_consecutive_failures)
    manifest_path, manifest = run_capture(archive_dir, client, args.limit_players)

    print("\nVerifying captured files...")
    verification = verify_run(manifest_path, archive_dir)
    verification_path = manifest_path.with_name(f"{manifest['run_id']}.verification.json")
    write_json_exclusive(verification_path, verification)
    print_report(manifest_path, manifest, verification)
    sys.exit(0 if verification["passed"] and manifest["status"] == "complete" else 1)


if __name__ == "__main__":
    main()
