"""Incremental capture: a complete, ingestible run that fetches only what changed (ML_ROADMAP 3).

Writes in S1's archive layout and manifest format (version 2), so the existing ingestion pipeline
reads the run unchanged:

    <archive>/<season>/<endpoint>[/<key>]/<retrieved_at_utc>.json.gz   gzip of the body as received
    <archive>/<season>/<endpoint>[/<key>]/<retrieved_at_utc>.meta.json  sidecar: SHA-256, finality
    <archive>/<season>/runs/<run_id>.json                               manifest

Every file is created in exclusive mode, so an older snapshot is never overwritten. A reused file is
not copied: the manifest lists the previous run's entry, marked ``reused_from``. The run is then
read back in full (every hash checked) before the capture reports success.

Finality follows S1: summaries are captured only when the current gameweek is finished and
data_checked; otherwise nothing is written and the result says why.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from backend.collect.http import MIN_INTERVAL_SECONDS, USER_AGENT, Client, FetchError
from backend.collect.plan import Plan, final_gameweeks, make_plan
from backend.transformations.fpl_archive import ArchiveError, parse_run_id, read_run

API = "https://fantasy.premierleague.com/api/"
SCRIPT = "backend/collect v1"
SNAPSHOT, FINAL = "snapshot", "final"


@dataclass
class CaptureResult:
    status: str                       # complete | incomplete | not_final | aborted
    message: str
    run_id: str | None = None
    season: str | None = None
    previous_run: str | None = None
    fetched: int = 0                  # element-summary files fetched
    reused: int = 0                   # element-summary files reused
    reasons: dict[str, int] = field(default_factory=dict)
    live_fetched: list[int] = field(default_factory=list)
    requests: int = 0


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def stamp(moment: dt.datetime) -> str:
    return moment.astimezone(dt.UTC).strftime("%Y%m%dT%H%M%S.%fZ")


def season_label(bootstrap: dict) -> str:
    """The year of gameweek 1's deadline, as S1 derives it: 2026 -> 2026-27."""
    first = min(bootstrap["events"], key=lambda e: e["id"])
    year = int(first["deadline_time"][:4])
    return f"{year}-{(year + 1) % 100:02d}"


def latest_complete_run(archive: Path, season: str) -> dict | None:
    best = None
    for path in (archive / season / "runs").glob("*.json"):
        if path.name.endswith(".verification.json"):
            continue
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
            when = parse_run_id(manifest["run_id"])
        except (OSError, ValueError, KeyError, ArchiveError):
            continue
        complete = (manifest.get("status") == "complete" and not manifest.get("failures")
                    and manifest.get("captured_counts") == manifest.get("expected_counts"))
        if complete and (best is None or when > best[0]):
            best = (when, manifest)
    return best[1] if best else None


class _Writer:
    def __init__(self, archive: Path, season: str, run_id: str, gameweek: int, now):
        self.archive, self.season, self.run_id, self.gameweek, self.now = archive, season, run_id, gameweek, now
        self.entries: list[dict] = []

    def store(self, endpoint: str, api_path: str, key: str | None, body: bytes, label: str, attempts: int) -> None:
        retrieved = self.now()
        name = stamp(retrieved)
        folder = Path(self.season) / endpoint / (key or "")
        (self.archive / folder).mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(body).hexdigest()
        with open(self.archive / folder / f"{name}.json.gz", "xb") as handle:
            handle.write(gzip.compress(body))
        sidecar = {"source_url": API + api_path, "endpoint": endpoint, "api_path": api_path, "key": key,
                   "retrieved_at_utc": retrieved.strftime("%Y-%m-%dT%H:%M:%S.%fZ"), "season": self.season,
                   "gameweek": self.gameweek, "data_finality": label, "http_status": 200, "attempts": attempts,
                   "hash": {"algorithm": "SHA-256", "computed_over": "uncompressed response body, exactly as received",
                            "value": digest},
                   "body_bytes": len(body), "stored_file": f"{name}.json.gz",
                   "storage": "gzip of the unmodified response body", "run_id": self.run_id, "script": SCRIPT}
        with open(self.archive / folder / f"{name}.meta.json", "x", encoding="utf-8") as handle:
            json.dump(sidecar, handle, indent=2)
        self.entries.append({"endpoint": endpoint, "key": key, "gameweek": self.gameweek, "data_finality": label,
                             "path": f"{folder.as_posix()}/{name}.json.gz",
                             "sidecar": f"{folder.as_posix()}/{name}.meta.json", "sha256": digest,
                             "body_bytes": len(body)})


def capture(archive: Path, client: Client | None = None, *, max_age_days: float = 7, now=utc_now,
            log=print) -> CaptureResult:
    client = client or Client()
    started = now()
    try:
        boot_raw = client.get(API + "bootstrap-static/")
        fix_raw = client.get(API + "fixtures/")
    except FetchError as exc:
        return CaptureResult("aborted", f"nothing written: {exc}", requests=client.requests_made)
    bootstrap, fixtures = json.loads(boot_raw.body), json.loads(fix_raw.body)
    season = season_label(bootstrap)
    current = next((e for e in bootstrap["events"] if e.get("is_current")), None)
    if current is None or not (current.get("finished") and current.get("data_checked")):
        return CaptureResult("not_final", "nothing written: the current gameweek is not yet finished and "
                             "data_checked, so player summaries would not be final", season=season,
                             requests=client.requests_made)

    previous = latest_complete_run(archive, season)
    prev_boot = prev_fix = None
    if previous is not None:
        try:
            prev = read_run(archive, previous["run_id"], only_keys=set())
            prev_boot, prev_fix = prev.of("bootstrap-static")[0].body, prev.of("fixtures")[0].body
        except (ArchiveError, IndexError):
            previous = None  # unreadable: fetch everything
    plan: Plan = make_plan(previous, prev_boot, prev_fix, bootstrap, fixtures, started, max_age_days)
    log(f"previous run: {previous['run_id'] if previous else 'none'}; fetching {len(plan.fetch)} summaries "
        f"({plan.reasons()}), reusing {len(plan.reuse)}; event-live to fetch: {plan.live_fetch}")

    run_id = stamp(started)
    writer = _Writer(archive, season, run_id, current["id"], now)
    writer.store("bootstrap-static", "bootstrap-static/", None, boot_raw.body, SNAPSHOT, boot_raw.attempts)
    writer.store("fixtures", "fixtures/", None, fix_raw.body, SNAPSHOT, fix_raw.attempts)
    failures = []
    for gw in final_gameweeks(bootstrap):
        if gw in plan.live_reuse:
            writer.entries.append({**plan.live_reuse[gw], "reused_from": plan.live_reuse[gw].get("reused_from",
                                                                                              previous["run_id"])})
            continue
        try:
            got = client.get(API + f"event/{gw}/live/")
            writer.store("event-live", f"event/{gw}/live/", str(gw), got.body, FINAL, got.attempts)
        except FetchError as exc:
            failures.append({"endpoint": "event-live", "key": str(gw), "error": str(exc)})
    for done, element in enumerate(bootstrap["elements"], start=1):
        key = str(element["id"])
        if key in plan.reuse:
            writer.entries.append({**plan.reuse[key], "reused_from": plan.reuse[key].get("reused_from",
                                                                                         previous["run_id"])})
            continue
        try:
            got = client.get(API + f"element-summary/{key}/")
            writer.store("element-summary", f"element-summary/{key}/", key, got.body, FINAL, got.attempts)
        except FetchError as exc:
            failures.append({"endpoint": "element-summary", "key": key, "error": str(exc)})
        if done % 100 == 0:
            log(f"  {done}/{len(bootstrap['elements'])} players")

    finals = final_gameweeks(bootstrap)
    expected = {"bootstrap_static": 1, "fixtures": 1, "event_live": len(finals),
                "element_summary": len(bootstrap["elements"])}
    captured = {"bootstrap_static": 1, "fixtures": 1,
                "event_live": sum(e["endpoint"] == "event-live" for e in writer.entries),
                "element_summary": sum(e["endpoint"] == "element-summary" for e in writer.entries)}
    status = "complete" if not failures and captured == expected else "incomplete"
    finished = now()
    manifest = {
        "manifest_version": 2, "run_id": run_id, "status": status, "abort_reason": None,
        "source": "Fantasy Premier League API", "api_base_url": API, "season": season,
        "season_derivation": "year of gameweek 1 deadline_time", "started_at_utc": started.isoformat(),
        "finished_at_utc": finished.isoformat(), "current_gameweek": current["id"],
        "current_gameweek_data_checked": True, "include_provisional": False,
        "data_finality": {"bootstrap_static": SNAPSHOT, "fixtures": SNAPSHOT, "event_live": FINAL,
                          "element_summary": FINAL},
        "contains_provisional_data": False, "provisional_categories": [], "skipped": [],
        "gameweeks_live_captured": finals, "gameweeks_live_skipped": [],
        "expected_counts": expected, "captured_counts": captured, "failures": failures,
        "requests_made": client.requests_made, "files": writer.entries, "script": SCRIPT, "user_agent": USER_AGENT,
        "min_request_interval_seconds": MIN_INTERVAL_SECONDS,
        "incremental": {"previous_run": previous["run_id"] if previous else None, "max_age_days": max_age_days,
                        "summaries_fetched": len(plan.fetch), "summaries_reused": len(plan.reuse),
                        "fetch_reasons": plan.reasons(), "event_live_fetched": plan.live_fetch},
    }
    runs = archive / season / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with open(runs / f"{run_id}.json", "x", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)

    result = CaptureResult(status, "", run_id, season, previous["run_id"] if previous else None, len(plan.fetch),
                           len(plan.reuse), plan.reasons(), plan.live_fetch, client.requests_made)
    if failures:
        result.message = f"{len(failures)} request(s) failed; the run is marked incomplete and will not be ingested"
        return result
    try:
        read_run(archive, run_id)  # every listed file present, hash matching, JSON parsing
    except ArchiveError as exc:
        result.status, result.message = "incomplete", f"verification failed: {exc}"
        return result
    result.message = "verified: every listed file present with a matching SHA-256"
    return result
