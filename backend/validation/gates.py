"""Run-level gates: completeness (D2) and finality (D1, D4). DATA_FLOW 5.3–5.4."""

from __future__ import annotations

from backend.transformations.canonical import CanonicalBatch
from backend.transformations.fpl_archive import ArchivedRun
from backend.validation.diagnostics import Diagnostic, failure

CATEGORIES = {"bootstrap_static": "bootstrap-static", "fixtures": "fixtures",
              "event_live": "event-live", "element_summary": "element-summary"}


def completeness(run: ArchivedRun) -> list[Diagnostic]:
    """D2.1, D2.3, D2.4, D2.5 (file counts), D2.8. Checked before the adapter runs."""
    found: list[Diagnostic] = []
    mf = run.manifest
    if mf.get("status") != "complete" or mf.get("failures"):
        found.append(failure("incomplete_run", f"manifest status is {mf.get('status')!r} with {len(mf.get('failures') or [])} failure(s) (D2.1)"))
    expected, captured = mf.get("expected_counts") or {}, mf.get("captured_counts") or {}
    for category, endpoint in CATEGORIES.items():
        files = len(run.of(endpoint))
        if expected.get(category) != captured.get(category) or captured.get(category) != files:
            found.append(failure("incomplete_run",
                                 f"{category}: expected {expected.get(category)}, captured {captured.get(category)}, files {files} (D2.3)"))
    for endpoint in ("bootstrap-static", "fixtures"):
        if len(run.of(endpoint)) != 1:
            found.append(failure("incomplete_run", f"exactly one {endpoint} file required, found {len(run.of(endpoint))} (D2.4–D2.5)"))
    if any(f.label == "provisional" for f in run.files) or mf.get("contains_provisional_data"):
        found.append(failure("provisional_data", "the run contains provisional data (D1.9)"))
    if any(s.get("category") == "element_summary" for s in mf.get("skipped") or []) or \
            (mf.get("data_finality") or {}).get("element_summary") == "skipped":
        found.append(failure("incomplete_run", "element-summary capture was skipped (D2.8)"))
    return found


def coverage_and_finality(run: ArchivedRun, batch: CanonicalBatch) -> list[Diagnostic]:
    """D2.3 accounted skips, D2.6, D2.7, D1.6, D4 (v1) / labels (v2). Needs the normalised batch."""
    found: list[Diagnostic] = []
    mf = run.manifest
    final_gws = {g.number for g in batch.gameweeks if g.is_final}
    for gw in mf.get("gameweeks_live_skipped") or []:
        number = gw.get("gameweek") if isinstance(gw, dict) else gw
        if number in final_gws:
            found.append(failure("incomplete_run", f"event-live for final gameweek {number} was skipped (D2.3)"))
    live_keys = {f.key for f in run.of("event-live")}
    missing_live = sorted(g for g in final_gws if str(g) not in live_keys)
    if missing_live:
        found.append(failure("incomplete_run", f"no event-live file for final gameweeks {missing_live} (D2.6)"))
    summary_keys = {f.key for f in run.of("element-summary")}
    player_ids = {p.provider_player_id for p in batch.players}
    if summary_keys != player_ids:
        found.append(failure("incomplete_run",
                             f"element-summary files do not match bootstrap players: {len(player_ids - summary_keys)} missing, "
                             f"{len(summary_keys - player_ids)} unexpected (D2.7)"))

    if run.manifest_version >= 2:
        bad = [f"{f.endpoint}/{f.key}" for f in run.files
               if f.endpoint in ("event-live", "element-summary") and f.label != "final"]
        if bad:
            found.append(failure("finality_failure", f"{len(bad)} file(s) not labelled final, e.g. {bad[0]}"))
    else:  # D4: v1 finality from archive evidence only; missing or contradictory evidence fails
        current = next((g for g in batch.gameweeks if g.number == batch.current_gameweek), None)
        if mf.get("current_gameweek_data_checked") is not True:
            found.append(failure("finality_failure", "v1 manifest does not confirm current_gameweek_data_checked (D4)"))
        if current is None or not current.is_final:
            found.append(failure("finality_failure", f"current gameweek {batch.current_gameweek} is not finished and data_checked in bootstrap (D4)"))
        if mf.get("current_gameweek") != batch.current_gameweek:
            found.append(failure("finality_failure",
                                 f"manifest current gameweek {mf.get('current_gameweek')} contradicts bootstrap {batch.current_gameweek} (D4)"))
        for f in run.of("event-live"):
            if int(f.key) not in final_gws:
                found.append(failure("finality_failure", f"event-live for gameweek {f.key}, which is not final (D4)"))

    unconfirmed = sorted({r.gameweek_number for r in batch.match_rows if r.gameweek_number not in final_gws})
    if unconfirmed:
        found.append(failure("finality_failure", f"history rows in unconfirmed gameweeks {unconfirmed} (D1.6)"))
    return found
