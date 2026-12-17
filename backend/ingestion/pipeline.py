"""Ingest one archived run (DATA_FLOW D-4).

gate 0  single ingestion (I-3): BEGIN IMMEDIATE at the start; the lock is held throughout
gate 1  run order (D3, I-6)
gate 2  integrity, read-only (I-7)
gate 3  completeness (D2)
C1      normalise; finality (D1, D4); availability coverage (C-10)
gate 4  validation: errors reject, warnings are recorded
stage   diff against C4: I-1 and the OQ-04 interim rejections
commit  section 9 write order; the run record and warnings in the same commit
A rejected run is rolled back and recorded in a separate transaction (DATA_FLOW 7.4),
and every outcome is logged to S4.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from backend.database.connection import connect
from backend.database.migrate import applied, discover
from backend.database.store import IngestionStore, StoreBusy
from backend.ingestion import run_log
from backend.ingestion.staging import apply, stage
from backend.transformations.fpl_adapter import adapt
from backend.transformations.fpl_archive import ArchiveError, fixed_width, parse_run_id, read_run
from backend.validation import gates, rules
from backend.validation.diagnostics import ERROR, WARNING, Diagnostic, RunRejected, failure, reject_if_errors


@dataclass
class Outcome:
    source_run_id: str
    outcome: str                      # succeeded | failed | refused | dry_run
    run_id: int | None = None
    failure_category: str | None = None
    message: str = ""
    counts: dict[str, int] = field(default_factory=dict)
    warnings: int = 0
    errors: int = 0
    diagnostics: list[Diagnostic] = field(default_factory=list)


def _now() -> str:
    return fixed_width(dt.datetime.now(dt.UTC))


def _check_schema(conn: sqlite3.Connection) -> None:
    files = {m.version: m.name for m in discover()}
    if applied(conn) != files:
        raise RuntimeError("the database schema is not up to date: run `python -m backend.database.migrate` first")


def ingest(archive_root: Path, db_path: Path, source_run_id: str, *, dry_run: bool = False,
           log_path: Path | None = None) -> Outcome:
    if log_path is not None:
        run_log.configure(log_path)
    started_clock, started = time.monotonic(), _now()
    conn = connect(db_path)
    store = IngestionStore(conn)
    try:
        _check_schema(conn)
        try:
            store.begin()  # gate 0
        except StoreBusy as exc:
            result = Outcome(source_run_id, "refused", message=f"another ingestion is running ({exc})")
            run_log.record(event="ingestion", **_log_fields(result, started_clock))
            return result
        source_time: str | None = None
        try:
            result, source_time = _run(store, archive_root, source_run_id, started, dry_run)
        except RunRejected as rejected:
            store.rollback()
            result = _rejected(source_run_id, rejected.diagnostics, rejected.category, str(rejected))
        except sqlite3.Error as exc:  # a database failure during staging or commit
            store.rollback()
            diagnostics = [failure("commit_failure", f"{type(exc).__name__}: {exc}")]
            result = _rejected(source_run_id, diagnostics, "commit_failure", str(exc))
        if result.outcome == "failed" and not dry_run:
            try:
                result.run_id = store.record_failed_run(
                    source_run_id, source_time or _source_time_or_start(source_run_id, started), started, _now(),
                    result.failure_category, result.diagnostics)
            except sqlite3.Error as exc:  # I-4: C4 unavailable → S4 is the only record
                result.message += f" (failed run could not be recorded in C4: {exc})"
        run_log.record(event="ingestion", dry_run=dry_run, **_log_fields(result, started_clock))
        return result
    finally:
        store.rollback()
        conn.close()


def _run(store: IngestionStore, archive_root: Path, source_run_id: str, started: str, dry_run: bool):
    try:
        source_time = fixed_width(parse_run_id(source_run_id))
    except ArchiveError as exc:
        raise RunRejected([failure(exc.kind, str(exc))]) from exc
    latest = store.latest_succeeded_source_time()  # gate 1
    if latest is not None and source_time < latest:
        raise RunRejected([failure("run_order", f"run {source_run_id} is older than the latest ingested run ({latest}) (D3)")])
    try:
        run = read_run(archive_root, source_run_id)  # gate 2
    except ArchiveError as exc:
        raise RunRejected([failure(exc.kind, str(exc))]) from exc
    found = gates.completeness(run)  # gate 3
    if found:
        raise RunRejected(found)
    try:
        batch, conflicts = adapt(run, store.availability())
    except ArchiveError as exc:
        raise RunRejected([failure(exc.kind, str(exc))]) from exc
    found = gates.coverage_and_finality(run, batch)
    if found:
        raise RunRejected(found)
    if not store.season_exists(batch.season_id):
        raise RunRejected([failure("unexpected_structure", f"season {batch.season_id} is not in C4 (new seasons need a migration; OQ-09)")])

    diagnostics = rules.validate(batch, conflicts)  # gate 4
    for season_id, code in store.missing_availability([batch.season_id, *batch.past_season_ids]):
        diagnostics.append(Diagnostic(ERROR, "missing_availability", f"no availability row for {season_id} {code} (C-10)",
                                      statistic_code=code))
    reject_if_errors(diagnostics, "validation")

    plan = stage(batch, store.read_state(batch.season_id))
    diagnostics.extend(plan.errors)
    reject_if_errors(diagnostics, "staging")

    run_id = store.insert_run(source_run_id, source_time, started)  # section 9, step 1
    apply(store, batch, plan, run_id)
    warnings = [d for d in diagnostics if d.severity == WARNING]
    store.insert_diagnostics(run_id, warnings)
    final_gws = [g.number for g in batch.gameweeks if g.is_final]
    store.finish_run(run_id, _now(), batch.season_id, max(final_gws) if final_gws else None)
    if dry_run:
        store.rollback()
        return Outcome(source_run_id, "dry_run", counts=plan.counts(), warnings=len(warnings),
                       message="dry run: everything validated and written, then rolled back"), source_time
    store.commit()
    return Outcome(source_run_id, "succeeded", run_id=run_id, counts=plan.counts(), warnings=len(warnings),
                   diagnostics=warnings), source_time


def _source_time_or_start(source_run_id: str, started: str) -> str:
    try:
        return fixed_width(parse_run_id(source_run_id))
    except ArchiveError:
        return started  # unparseable ID: record the attempt time instead


def _rejected(source_run_id: str, diagnostics: list[Diagnostic], category: str, message: str) -> Outcome:
    return Outcome(source_run_id, "failed", failure_category=category, message=message, diagnostics=diagnostics,
                   warnings=sum(d.severity == WARNING for d in diagnostics),
                   errors=sum(d.severity == ERROR for d in diagnostics))


def _log_fields(result: Outcome, started_clock: float) -> dict:
    return {"source_run_id": result.source_run_id, "outcome": result.outcome, "run_id": result.run_id,
            "failure_category": result.failure_category, "message": result.message, "counts": result.counts,
            "warnings": result.warnings, "errors": result.errors,
            "seconds": round(time.monotonic() - started_clock, 2)}


def preview(archive_root: Path, source_run_id: str, player_limit: int, availability: dict | None = None):
    """Subset dry run: read and validate the first N players only. No database writes, and the
    run-level completeness gates are skipped, so this never replaces a real dry run."""
    manifest = json.loads(next(archive_root.glob(f"*/runs/{source_run_id}.json")).read_text(encoding="utf-8"))
    keys = sorted((f["key"] for f in manifest["files"] if f["endpoint"] == "element-summary"), key=int)
    manifest_keys = keys[:player_limit]
    run = read_run(archive_root, source_run_id, only_keys=set(manifest_keys))
    batch, conflicts = adapt(run, availability or {})
    keep = set(manifest_keys)
    batch = replace(
        batch,
        players=tuple(p for p in batch.players if p.provider_player_id in keep),
        season_totals=tuple(t for t in batch.season_totals if t[0] in keep),
        live_rows=tuple(r for r in batch.live_rows if r.provider_player_id in keep),
    )
    return batch, rules.validate(batch, conflicts)
