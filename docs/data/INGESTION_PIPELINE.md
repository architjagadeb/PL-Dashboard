# PL-Dashboard
## Ingestion Pipeline

**Version:** 0.2  
**Status:** Draft, for review. Describes the implemented and verified behaviour.  
**Related Documents:** DATA_FLOW.md (the design this implements), VALIDATION_RULES.md, RELATIONAL_SCHEMA.md (section 9), SYSTEM_ARCHITECTURE.md, TECH_STACK_DECISIONS.md (T-3, T-5, T-9)  
**Phase:** 4 — Data Engineering and Ingestion Pipeline (ROADMAP.md section 6)

---

# 1. Scope

This loads **one archived FPL capture run** into the V1 database. It never calls the FPL API, and it opens the archive read-only (I-7). DATA_FLOW.md is the design. This document records how the code implements it, what was decided while building it, and what the first load produced.

It also runs the daily scheduled update: capture, then ingestion (section 8). **Not covered yet:** per-90 diagnostics (deferred to C5).

---

# 2. Running it

```sh
uv sync                                                   # once
uv run python -m backend.database.migrate data/pl_dashboard.sqlite
uv run python -m backend.ingestion 20261216T154842Z --preview 20   # first 20 players; no writes
uv run python -m backend.ingestion 20261216T154842Z --dry-run      # everything, then rolled back
uv run python -m backend.ingestion 20261216T154842Z                # the real load
```

| Option | Default |
|---|---|
| `--archive` | `data/raw/fpl` |
| `--database` | `data/pl_dashboard.sqlite`. Git-ignored (`*.sqlite*`; BR-11). |
| `--log` | `data/logs/ingestion.log`. Git-ignored (`*.log`). |

- **Exit code:** 0 for `succeeded` and `dry_run`; 1 for `failed` or `refused`.
- **The database must be migrated first.** Ingestion refuses a schema that isn't up to date. It never migrates on its own.
- **`--preview N`** reads and validates the first N players only. It skips the run-level completeness gates, so it is a quick check, never a substitute for `--dry-run`.
- **`--dry-run`** runs every gate and check and performs every write, then rolls back. Nothing is recorded in C4, not even a failure.

---

# 3. Code layout

| Path | Component | Contents |
|---|---|---|
| `backend/transformations/` | C1 | `fpl_archive.py` reads a run (manifest, sidecars, gzip, SHA-256) and parses run IDs. `fpl_models.py` holds strict Pydantic shape checks (T-5). `fpl_adapter.py` normalises to the batch. `canonical.py` defines the batch (frozen dataclasses, no FPL names). |
| `backend/validation/` | C3 | `gates.py` (completeness, finality), `rules.py` (identity, structure, totals, warnings), `diagnostics.py` |
| `backend/ingestion/` | C3 | `pipeline.py` (gates, stage, commit), `staging.py` (diff against C4, then writes in order), `run_log.py` (S4), CLI in `__main__.py`; `update.py` (capture, then ingest) and `schedule.py` (launchd), section 8 |
| `backend/database/` | C4 | `connection.py`, `migrate.py`, `migrations/0001–0003`, and `store.py`, which holds **all** ingestion SQL (ADR-0002 requirement 7) |

---

# 4. The pipeline as built

```
ingest RUN_ID
  schema up to date?                               no → stop (error, nothing recorded)
  gate 0  BEGIN IMMEDIATE, busy_timeout 0          locked → refused (S4 only)
  gate 1  run order (store: V-01)                  older → reject
  gate 2  read every file: present, gzip, JSON, SHA-256 (read-only)
  gate 3  completeness from the manifest (D2)
  C1      strict shape checks; normalise; not-recorded values → NULL (statistic_availability)
          finality (D1.6, D4 or v2 labels); event-live, element-summary coverage
          season exists; availability coverage for the batch's seasons (V-04)
  gate 4  identity, structure and venue, season totals → errors reject; warnings kept
  stage   compare with C4 → plan; I-1 and the OQ-04 interim rules → reject
  write   section 9 order: run row → gameweeks → clubs → club seasons → club mappings → players
          → player mappings → player seasons → fixtures → fixture mappings → transitions
          → match rows → past seasons → warnings → finish run row
  COMMIT  (or ROLLBACK for --dry-run)
reject → ROLLBACK; then a separate transaction records the failed run and all its diagnostics;
         if that fails too, S4 is the only record (I-4)
every outcome → one JSON line in the S4 log
```

**Single writer (I-3):** the write lock is taken **at the start** and held to the commit. Two ingestions can't interleave, and every check reads one consistent state of C4. Readers keep reading the last commit throughout (WAL).

**Unchanged data is not rewritten (FR-64):**
- Staging writes a row only if it is new or its values differ.
- Re-ingesting the same run creates a new successful run and dataset version, and changes no data rows (RELATIONAL_SCHEMA 9.1).
- That rule was verified on the real archive after a fix (section 6).

---

# 5. Decisions made for Phase 4 (approved 2026-12-17)

| Decision | Effect |
|---|---|
| **Availability seed adopted as provisional** (migration `0003_statistic_availability.sql`) | 546 rows: the ANALYTICAL_FEASIBILITY 4.5 boundaries, each row's evidence marked "Inferred, provisional". Changing a boundary is a new migration. |
| **OQ-04 interim rule** | A changed past-season total, a changed stored fixture result, or a stored match row missing for a player still present **rejects the run**, like I-1. OQ-04 stays open. |
| **Per-90 diagnostics deferred** | Added when C5 defines the metrics and tolerances (SYSTEM_ARCHITECTURE 13) |
| **"Not recorded" values from `statistic_availability`** | C3 passes the table to C1, which stores NULL where a statistic wasn't recorded. **OQ-07 stays formally open.** |
| **No lifecycle transition for a player's first stored state** | 106 players first stored as `inactive` (FPL status `u`) have no transition row. `created_by_run` records when. |
| **Database location** | `data/pl_dashboard.sqlite`, git-ignored |

Four implementation choices (not-recorded conflicts, birth dates, club matching, the G-0 lock) were approved on the same day, with clarifications. They are recorded in VALIDATION_RULES section 4.

---

# 6. First load of the archived run (2026-12-17)

| Step | Result |
|---|---|
| Preview, 20 players | 300 match rows and 93 past-season rows; no diagnostics |
| Dry run | All gates and checks passed. Writes performed, then rolled back. The database was still empty afterwards. |
| **Ingestion** | **Succeeded in 0.46 s**: 38 gameweeks, 20 clubs, 683 players (106 inactive, `unavailable_to_league`), 380 fixtures (150 accepted results, gameweeks 1–15), 9,950 match rows, 2,117 past-season rows, 0 warnings |
| Checks after loading | `integrity_check` ok; `foreign_key_check` empty; audits V-04 and V-06 to V-09 find no problems; no past-season expected-goals value before 2022/23 |
| Re-ingestion | New run 2 and dataset version 2; **0 data rows changed** |
| Forced failure (scratch copy) | A simulated disk error after 9,950 match rows were written inside the transaction. Result: **nothing remained**. A `failed` run was recorded with `commit_failure` and its `failure` diagnostic, and the S4 log line was written. A retry succeeded. |

**Bug found and fixed during the first re-ingestion:** staging rewrote all 683 player-season rows although nothing had changed, so `last_updated_by_run` moved without a change. Staging now compares each player season with the stored row. The database was rebuilt from scratch afterwards, so its history contains only correct runs.

Query timings on the real data (SQL_QUERIES.md): the directory population (Q-03) took 2.8 ms; profile, history, lookup and comparison 0.1–0.2 ms.

---

# 7. Tests

`uv run pytest` runs the database and ingestion suites (203 tests).

- **`tests/ingestion/`** builds small **synthetic** archives in temporary folders, with valid checksums and no FPL data (BR-11). Each validation rule in VALIDATION_RULES.md names its test. It covers:
  - every gate, including the lock and parsed-time run order;
  - tampering and missing files;
  - v1 and v2 finality;
  - identity, structure and the venue contract;
  - exact decimal totals;
  - I-1 and the three OQ-04 interim rejections;
  - lifecycle transitions, idempotent re-ingestion and dry runs;
  - commit-failure rollback, and the S4 log.
- **`tests/database/`** covers migrations, constraints, transactions and the SQL_QUERIES statements (RELATIONAL_SCHEMA 11).

---

# 8. Scheduled update (Phase 4 task 12)

**Decision (2026-12-17), resolving OQ-02:** a **macOS launchd user agent** runs **capture, then ingestion**, **once a day at 06:00** local time. This meets FR-65 and AC-130 ("no manual step") and the provisional 24-hour target of NFR-40.

```sh
uv run python -m backend.ingestion.update               # one update now: capture, then ingest
uv run python -m backend.ingestion.schedule show        # the launchd plist; changes nothing
uv run python -m backend.ingestion.schedule install     # ~/Library/LaunchAgents/local.pl-dashboard.update.plist
uv run python -m backend.ingestion.schedule status      # loaded? last exit code
uv run python -m backend.ingestion.schedule uninstall
```

**What one update does:**
1. Takes a lock (`data/logs/update.lock`), so two updates never overlap. A second one is refused and logged.
2. Runs S1, `scripts/archive_fpl_raw.py`, **unchanged** and **never with `--include-provisional`**. S1 stays the only thing that calls the FPL API, with its own pacing (at least 1 s between requests).
3. If S1 exits 0 and wrote exactly one new run, ingests that run. Otherwise nothing is ingested.
4. Logs each step to S4. Ingestion logs its own line, as in section 4. launchd's own output goes to `data/logs/update.out.log` and `update.err.log`.

**Expected rejections:** between a gameweek's deadline and FPL's confirmation (`data_checked`), S1 skips the player summaries (about 20 requests instead of about 700) and still exits 0. Ingestion then rejects the run as `incomplete_run` (G-6) and records it as failed, and **the last valid dataset stays live**. Expect a few such failed runs each gameweek.

**launchd behaviour:** if the Mac is asleep at 06:00, launchd runs the job once on wake. If the Mac is shut down, that day's run is skipped.

**Verified without calling the API:** `tests/ingestion/test_update.py` replaces S1 with a stand-in that writes a synthetic run. The tests cover:
- a capture followed by a successful ingestion;
- a failed capture, and a capture that writes no new run, both not ingested;
- a rejected ingestion that keeps the last dataset;
- an overlapping update refused;
- the real command is S1 without `--include-provisional`;
- the generated plist passes `plutil -lint`.

**Not yet verified:** a scheduled run under launchd. `install` has not been run, and no live capture has been made.

**Note:** the repository is under `~/Desktop`, which macOS protects. A launchd job may be refused access there ("Operation not permitted") until the `.venv` Python is allowed in System Settings → Privacy & Security, or the project lives outside a protected folder. After installing, check `schedule status` and `update.err.log`.

---

# 9. Open items

| Item | Status |
|---|---|
| OQ-04 Correction policy | Open; the interim rejections apply |
| OQ-07 Where "not recorded" boundaries are held | Open; implemented from `statistic_availability` |
| OQ-09 Season rollover | Open; a new season needs a migration (gate G-14) |
| Per-90 diagnostics | Deferred to C5 |
| OQ-02 Triggering and scheduling | **Resolved 2026-12-17**: launchd, daily, capture then ingest (section 8) |

---

# 10. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First version, after the first verified load of the archive |
| 0.1.1 | 2026-12-17 | Approved implementation choices referenced; test count |
| 0.2 | 2026-12-17 | Section 8: scheduled update (OQ-02 resolved: launchd, daily at 06:00, capture then ingest) |

---

**End of INGESTION_PIPELINE v0.2**
