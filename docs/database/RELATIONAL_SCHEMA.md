# PL-Dashboard
## Relational Schema

**Version:** 0.2.1  
**Status:** Draft, for review  
**Related Documents:** ER_DIAGRAM.md (v0.2), SYSTEM_ARCHITECTURE.md (D1–D6), DATA_FLOW.md, TECH_STACK_DECISIONS.md (T-2, T-3), ADR-0001, ADR-0002, API_DESIGN.md, ANALYTICAL_FEASIBILITY.md, REQUIREMENTS.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Phase:** 3 — Database Design and Implementation (ROADMAP.md section 5)

---

# 1. Purpose and scope

This document turns the logical model in ER_DIAGRAM.md into SQLite tables, columns, types, keys, constraints, views and triggers.

- The `CREATE` statements here are **documentation**. The migration files are written later (ADR-0002), when approved. They must match this document.
- **Not covered here:**
  - functional dependencies and normal forms (NORMALIZATION.md);
  - indexes beyond those implied by keys, and `WITHOUT ROWID` (INDEXING_STRATEGY.md, R-14);
  - queries (SQL_QUERIES.md);
  - the migration runner and test code.
- **No tables for:** event-live data (D6), derived C5 metrics, similarity results (OQ-03), configuration versions (OQ-08).

**Labels:** **[Approved: ID]** decided (R-1 to R-14 and the three ER assumptions were approved on 2026-12-17; section 12); **[Assumption]** a detail specified here for review; **[Open: ID]** not decided.

---

# 2. Conventions

| Topic | Rule | Source |
|---|---|---|
| Names | Singular `snake_case` tables; keys named `<table>_id` | R-1 |
| Table type | Every table is `STRICT` | Q-12 |
| True/false | `INTEGER` with `CHECK (x IN (0, 1))` | R-2 |
| Dates | `TEXT`, `YYYY-MM-DD`, checked by pattern and by `date(x) IS x` | R-3 |
| Times | `TEXT`, **fixed width** `YYYY-MM-DDTHH:MM:SS.ffffffZ` (always 6 fractional digits, UTC), checked by pattern and by a `strftime` round trip compared with `IS`, which rejects impossible dates such as 30 February, month 13 or hour 25 | R-3 |
| Time order | Because times are fixed width, **text order equals time order**. C3 parses both archive run-ID formats (`20261216T154842Z` and `…T101500.123456Z`) and normalises them before storing (I-6). | R-3, I-6 |
| Decimal statistics | `REAL`. The D1.7 additive check is done by C3 in exact decimal arithmetic on the source text, before storage. | R-4 |
| Small value sets | `CHECK (x IN (…))`; extended only by migration | R-5 |
| Internal keys never reused | `INTEGER PRIMARY KEY AUTOINCREMENT` on `player`, `club`, `fixture` **and `ingestion_run`** | R-6 (see note) |
| Foreign keys | `ON DELETE RESTRICT ON UPDATE RESTRICT`; not deferred | R-7 |
| Statistic checks | One explicit `CHECK` per column | R-12, C-9 |

**Why `IS`, not `=` (corrected in v0.2):** a `CHECK` passes when its expression is NULL. SQLite's `date()` and `strftime()` return **NULL** for some invalid input (month 13, month 00, hour 25), and `NULL = x` is NULL, so v0.1's checks **accepted** those values. They rejected only inputs that SQLite normalises instead (30 February becomes 2 March). With `IS`, a NULL result compares as false, so every failed conversion is rejected. The pattern part can't be NULL, because each column is either `NOT NULL` or guarded by `x IS NULL OR (…)`. Tested on SQLite 3.50.4 (section 11).

**Note on `ingestion_run`:** R-6 named player, club and fixture. `ingestion_run.run_id` is also exposed, as the API's `dataset_version` (ER E19), so reusing it would be just as harmful. It also uses `AUTOINCREMENT` **[Assumption]**.

---

# 3. Connection and database settings

| Setting | When | Why |
|---|---|---|
| `PRAGMA foreign_keys = ON` | **Every connection**, checked after opening (`PRAGMA foreign_keys` must return 1) | Off by default in SQLite (ADR-0002) |
| `PRAGMA journal_mode = WAL` | Once, when the database is created (it persists in the file) | Readers keep seeing the last commit during ingestion (DATA_FLOW D-5) |
| SQLite version ≥ **3.37.0** | Checked by the migration runner before anything else | Needed for `STRICT` tables (ER section 10) |
| Explicit transactions | Ingestion and migrations use `BEGIN IMMEDIATE … COMMIT` / `ROLLBACK`; never the `sqlite3` module's implicit handling | ADR-0002 |

**WAL, local only:** the database file must be on a local disk, never a network share. The `-wal` and `-shm` files stay beside it, are copied with it, and are kept out of git with it (BR-11, ADR-0005).

---

# 4. Tables and views

| # | Table | ER entity | Rows written by | Provenance |
|---|---|---|---|---|
| 1 | `schema_migration` | — (ADR-0002) | Migration runner | — |
| 2 | `provider` | E1 | Seed migration | — |
| 3 | `competition` | E2 | Seed migration | — |
| 4 | `season` | E3 | Seed migration **[Assumption]** | — |
| 5 | `position` | E5 | Seed migration | — |
| 6 | `statistic` | E17 | Seed migration | — |
| 7 | `statistic_availability` | E18 | Seed migration (ER assumption 7) | — |
| 8 | `ingestion_run` | E19 | C3 | — |
| 9 | `gameweek` | E4 | C3 | created + last updated |
| 10 | `club` | E6 | C3 | created + last updated |
| 11 | `club_season` | E8 | C3 | created; write-once |
| 12 | `club_provider_mapping` | E7 | C3 | created; write-once |
| 13 | `player` | E9 | C3 | created + last updated |
| 14 | `player_provider_mapping` | E10 | C3 | created; write-once |
| 15 | `player_season` | E11 | C3 | created + last updated |
| 16 | `lifecycle_transition` | E12 | C3 | `run_id`; write-once |
| 17 | `fixture` | E13 | C3 | created + last updated |
| 18 | `fixture_provider_mapping` | E14 | C3 | created; write-once |
| 19 | `player_match` | E15 | C3 | created; write-once |
| 20 | `player_past_season` | E16 | C3 | created; write-once |
| 21 | `run_diagnostic` | E20 | C3 | `run_id` |
| V1 | `player_match_club` (view) | Q-5 derivation | — | — |
| V2 | `current_dataset` (view) | ER E19 | — | — |

**Seasons are seeded [Assumption]:** Season has no run provenance in the ER model, and Statistic availability (seeded) needs its seasons to exist. So the 21 seasons 2006/07 to 2026/27 are seeded by migration. Adding a later season is a migration. How that fits the season rollover procedure is **[Open: OQ-09]**.

---

# 5. Table definitions

## 5.1 Reference data

```sql
CREATE TABLE schema_migration (
    version        INTEGER PRIMARY KEY CHECK (version >= 1),
    name           TEXT    NOT NULL CHECK (length(name) > 0),
    applied_at_utc TEXT    NOT NULL CHECK (applied_at_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(applied_at_utc, 1, 19)) IS substr(applied_at_utc, 1, 19))
) STRICT;
```

```sql
CREATE TABLE provider (
    provider_code TEXT PRIMARY KEY CHECK (length(provider_code) > 0),
    name          TEXT NOT NULL
) STRICT;
```

```sql
CREATE TABLE competition (
    competition_code TEXT PRIMARY KEY CHECK (length(competition_code) > 0),
    name             TEXT NOT NULL
) STRICT;
```

```sql
CREATE TABLE season (
    season_id        TEXT    PRIMARY KEY CHECK (season_id GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]'),
    competition_code TEXT    NOT NULL REFERENCES competition (competition_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    start_year       INTEGER NOT NULL,
    granularity      TEXT    NOT NULL CHECK (granularity IN ('match', 'season')),
    UNIQUE (competition_code, start_year),
    CHECK (CAST(substr(season_id, 1, 4) AS INTEGER) = start_year),
    CHECK (CAST(substr(season_id, 6, 2) AS INTEGER) = (start_year + 1) % 100)
) STRICT;
```

- The label must match `start_year`: `2026/27` needs `start_year = 2026` and ends in `27`.

```sql
CREATE TABLE position (
    position_code TEXT    PRIMARY KEY CHECK (position_code IN ('GKP', 'DEF', 'MID', 'FWD')),
    label         TEXT    NOT NULL,
    sort_order    INTEGER NOT NULL UNIQUE
) STRICT;
```

```sql
CREATE TABLE statistic (
    statistic_code  TEXT    PRIMARY KEY CHECK (length(statistic_code) > 0),
    label           TEXT    NOT NULL,
    unit            TEXT    NOT NULL,
    value_type      TEXT    NOT NULL CHECK (value_type IN ('integer', 'decimal')),
    allows_negative INTEGER NOT NULL CHECK (allows_negative IN (0, 1)),
    is_additive     INTEGER NOT NULL CHECK (is_additive IN (0, 1)),
    sort_order      INTEGER NOT NULL UNIQUE
) STRICT;
```

- Metadata only (ER E17). Its rows don't drive any `CHECK`; tests confirm they agree with the column checks in section 5.4 (C-9).

```sql
CREATE TABLE statistic_availability (
    provider_code  TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id      TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    statistic_code TEXT    NOT NULL REFERENCES statistic (statistic_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    is_recorded    INTEGER NOT NULL CHECK (is_recorded IN (0, 1)),
    evidence       TEXT    NOT NULL CHECK (length(evidence) > 0),
    PRIMARY KEY (provider_code, season_id, statistic_code)
) STRICT;
```

- Seeded reference data with no run provenance (ER E18). Coverage is checked by C3 before commit; a missing row rejects the run (C-10).

## 5.2 Ingestion runs

```sql
CREATE TABLE ingestion_run (
    run_id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_code                TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    source_run_id                TEXT    NOT NULL CHECK (length(source_run_id) > 0),
    source_run_time_utc          TEXT    NOT NULL CHECK (source_run_time_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(source_run_time_utc, 1, 19)) IS substr(source_run_time_utc, 1, 19)),
    started_at_utc               TEXT    NOT NULL CHECK (started_at_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(started_at_utc, 1, 19)) IS substr(started_at_utc, 1, 19)),
    finished_at_utc              TEXT             CHECK (finished_at_utc IS NULL OR (finished_at_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(finished_at_utc, 1, 19)) IS substr(finished_at_utc, 1, 19))),
    outcome                      TEXT    NOT NULL CHECK (outcome IN ('succeeded', 'failed')),
    failure_category             TEXT,
    latest_final_season_id       TEXT,
    latest_final_gameweek_number INTEGER,
    CHECK ((outcome = 'failed') = (failure_category IS NOT NULL)),
    CHECK ((latest_final_season_id IS NULL) = (latest_final_gameweek_number IS NULL)),
    FOREIGN KEY (latest_final_season_id, latest_final_gameweek_number)
        REFERENCES gameweek (season_id, gameweek_number) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- `ingestion_run` is created before `gameweek` in the migration, but SQLite resolves foreign keys when rows are written, so the reference to `gameweek` is valid.
- Rows are written at the end of a run (succeeded, in the commit) or after a failure (outside the commit). `finished_at_utc` and the latest final gameweek are set in the same transaction (section 9).
- `source_run_id` is not unique: re-ingesting the latest run creates a new row (ER E19).

```sql
CREATE TABLE run_diagnostic (
    diagnostic_id      INTEGER PRIMARY KEY,
    run_id             INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    severity           TEXT    NOT NULL CHECK (severity IN ('warning', 'error', 'failure')),
    kind               TEXT    NOT NULL CHECK (kind IN ('integrity_failure', 'incomplete_run', 'provisional_data', 'finality_failure', 'run_order', 'unexpected_structure', 'identity_conflict', 'structural_failure', 'additive_mismatch', 'changed_final_match', 'missing_availability', 'commit_failure', 'store_unavailable', 'per_90_mismatch', 'event_live_difference', 'consistency_difference')),
    player_id          INTEGER REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    fixture_id         INTEGER REFERENCES fixture (fixture_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id          TEXT    REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    statistic_code     TEXT    REFERENCES statistic (statistic_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    provider_reference TEXT,
    expected_value     REAL,
    observed_value     REAL,
    difference         REAL,
    message            TEXT    NOT NULL CHECK (length(message) > 0)
) STRICT;
```

- Every reference is nullable. `provider_reference` holds a provider ID for entities that aren't stored (for example, a new player in a rejected run).
- `kind` values **[Assumption]**: failures (`integrity_failure`, `incomplete_run`, `provisional_data`, `finality_failure`, `run_order`, `unexpected_structure`, `commit_failure`, `store_unavailable`), errors (`identity_conflict`, `structural_failure`, `additive_mismatch`, `changed_final_match`, `missing_availability`), and warnings (`per_90_mismatch`, `event_live_difference`, `consistency_difference`). The list is extended by migration. `severity` is checked separately, so a kind is not tied to one severity in the schema.
- `store_unavailable` exists for completeness, but a failure caused by C4 being unavailable usually can't be written here (I-4).

## 5.3 Seasons, clubs and players

```sql
CREATE TABLE gameweek (
    season_id           TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    gameweek_number     INTEGER NOT NULL CHECK (gameweek_number BETWEEN 1 AND 38),
    deadline_utc        TEXT    NOT NULL CHECK (deadline_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(deadline_utc, 1, 19)) IS substr(deadline_utc, 1, 19)),
    is_finished         INTEGER NOT NULL CHECK (is_finished IN (0, 1)),
    is_data_checked     INTEGER NOT NULL CHECK (is_data_checked IN (0, 1)),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (season_id, gameweek_number)
) STRICT;
```

- No constraint links `is_finished` and `is_data_checked` (ER C-14). C3 accepts statistics only when both are 1.
- `gameweek_number` 1–38 fits the EPL; another competition would need a migration (ER assumption 1).

```sql
CREATE TABLE club (
    club_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL CHECK (length(name) > 0),
    short_name          TEXT    NOT NULL CHECK (length(short_name) > 0),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

```sql
CREATE TABLE club_season (
    club_id        INTEGER NOT NULL REFERENCES club (club_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id      TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    created_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (club_id, season_id)
) STRICT;
```

```sql
CREATE TABLE club_provider_mapping (
    provider_code      TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id          TEXT    NOT NULL,
    provider_club_id   TEXT    NOT NULL CHECK (length(provider_club_id) > 0),
    club_id            INTEGER NOT NULL,
    provider_club_code TEXT,
    created_by_run     INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (provider_code, season_id, provider_club_id),
    UNIQUE (provider_code, season_id, club_id),
    UNIQUE (provider_code, season_id, provider_club_code),
    FOREIGN KEY (club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- The composite foreign key to `club_season` enforces C-16.
- `provider_club_code` is nullable for providers without a matching code. SQLite allows several NULLs under `UNIQUE`.

```sql
CREATE TABLE player (
    player_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name          TEXT    NOT NULL,
    last_name           TEXT    NOT NULL,
    display_name        TEXT    NOT NULL CHECK (length(display_name) > 0),
    birth_date          TEXT    CHECK (birth_date IS NULL OR (birth_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' AND date(birth_date) IS birth_date)),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

```sql
CREATE TABLE player_provider_mapping (
    provider_code        TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id            TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    provider_player_id   TEXT    NOT NULL CHECK (length(provider_player_id) > 0),
    player_id            INTEGER NOT NULL REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    provider_player_code TEXT,
    created_by_run       INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (provider_code, season_id, provider_player_id),
    UNIQUE (provider_code, season_id, player_id),
    UNIQUE (provider_code, season_id, provider_player_code),
    CHECK (provider_code <> 'FPL' OR provider_player_code IS NOT NULL)
) STRICT;
```

- FPL mappings must have a `code` (D5.2). A second player with the same code in one season is rejected by `UNIQUE` (D5.4).

```sql
CREATE TABLE player_season (
    player_id           INTEGER NOT NULL REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id           TEXT    NOT NULL,
    club_id             INTEGER NOT NULL,
    position_code       TEXT    NOT NULL REFERENCES position (position_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    lifecycle_status    TEXT    NOT NULL CHECK (lifecycle_status IN ('active', 'inactive')),
    availability        TEXT    CHECK (availability IS NULL OR availability IN ('unavailable_to_league')),
    provider_status     TEXT,
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (player_id, season_id),
    CHECK (availability IS NULL OR lifecycle_status = 'inactive'),
    FOREIGN KEY (club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- **Price and ownership (migration 0004, 2026-12-22):** two nullable columns are added after the ones above: `price_tenths` (`INTEGER`, 0 or more, tenths of a million pounds) and `selected_by_percent` (`REAL`, 0 to 100). They hold the values of the last run that wrote the row, for display and filtering only. No model reads them.
- **`availability` (reconciled with API_DESIGN 4.3):**
  - Allowed values are the approved provider-neutral states, which today is only `unavailable_to_league` (DATA_SOURCE_ANALYSIS 14.1), or NULL.
  - **NULL means "no approved provider-neutral state applies". It does not mean available.** The API passes NULL through as `null` with the same meaning; nothing in C4 or C8 converts NULL to "available".
  - New values need an approved mapping and a migration that extends the `CHECK` (an additive `v1` change in the API).
  - **`CHECK (availability IS NULL OR lifecycle_status = 'inactive')`:** under AC-125, a player the provider reports as unavailable is marked inactive, so `unavailable_to_league` can't sit beside `active` **[Assumption, follows AC-125]**. An inactive player can still have NULL availability (inactive because absent from a complete run).
  - **No mismatch with API_DESIGN found.** The two known false positives (elements 171 and 527) are stored as `unavailable_to_league` and `inactive`, as the provisional mapping intends.

```sql
CREATE TABLE lifecycle_transition (
    transition_id   INTEGER PRIMARY KEY,
    player_id       INTEGER NOT NULL,
    season_id       TEXT    NOT NULL,
    from_status     TEXT    NOT NULL CHECK (from_status IN ('active', 'inactive')),
    to_status       TEXT    NOT NULL CHECK (to_status IN ('active', 'inactive')),
    cause           TEXT    NOT NULL CHECK (cause IN ('absent_from_complete_run', 'provider_unavailable', 'returned')),
    provider_status TEXT,
    run_id          INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (from_status <> to_status),
    CHECK ((cause = 'returned' AND to_status = 'active')
        OR (cause IN ('absent_from_complete_run', 'provider_unavailable') AND to_status = 'inactive')),
    FOREIGN KEY (player_id, season_id) REFERENCES player_season (player_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- The second `CHECK` enforces C-11: `returned` leads to `active`; the other two causes lead to `inactive`.

## 5.4 Fixtures and statistics

```sql
CREATE TABLE fixture (
    fixture_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    season_id           TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    gameweek_number     INTEGER,
    kickoff_utc         TEXT    CHECK (kickoff_utc IS NULL OR (kickoff_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(kickoff_utc, 1, 19)) IS substr(kickoff_utc, 1, 19))),
    home_club_id        INTEGER NOT NULL,
    away_club_id        INTEGER NOT NULL,
    home_score          INTEGER CHECK (home_score IS NULL OR home_score >= 0),
    away_score          INTEGER CHECK (away_score IS NULL OR away_score >= 0),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    UNIQUE (fixture_id, season_id),
    CHECK (home_club_id <> away_club_id),
    CHECK ((home_score IS NULL) = (away_score IS NULL)),
    FOREIGN KEY (season_id, gameweek_number) REFERENCES gameweek (season_id, gameweek_number) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (home_club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (away_club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- `UNIQUE (fixture_id, season_id)` exists so that other tables can reference a fixture **together with its season** (R-8).
- A NULL `gameweek_number` skips the gameweek foreign key, as SQLite does for any composite foreign key with a NULL column (Q-7).

```sql
CREATE TABLE fixture_provider_mapping (
    provider_code         TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id             TEXT    NOT NULL,
    provider_fixture_id   TEXT    NOT NULL CHECK (length(provider_fixture_id) > 0),
    fixture_id            INTEGER NOT NULL,
    provider_fixture_code TEXT,
    created_by_run        INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (provider_code, season_id, provider_fixture_id),
    UNIQUE (provider_code, season_id, fixture_id),
    FOREIGN KEY (fixture_id, season_id) REFERENCES fixture (fixture_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- The composite foreign key enforces C-8: the mapping's season is the fixture's season (R-8).

```sql
CREATE TABLE player_match (
    player_id                        INTEGER NOT NULL,
    fixture_id                       INTEGER NOT NULL,
    season_id                        TEXT    NOT NULL,
    venue                            TEXT    NOT NULL CHECK (venue IN ('home', 'away')),
    minutes                          INTEGER CHECK (minutes IS NULL OR minutes >= 0),
    goals_scored                     INTEGER CHECK (goals_scored IS NULL OR goals_scored >= 0),
    assists                          INTEGER CHECK (assists IS NULL OR assists >= 0),
    clean_sheets                     INTEGER CHECK (clean_sheets IS NULL OR clean_sheets >= 0),
    goals_conceded                   INTEGER CHECK (goals_conceded IS NULL OR goals_conceded >= 0),
    own_goals                        INTEGER CHECK (own_goals IS NULL OR own_goals >= 0),
    penalties_saved                  INTEGER CHECK (penalties_saved IS NULL OR penalties_saved >= 0),
    penalties_missed                 INTEGER CHECK (penalties_missed IS NULL OR penalties_missed >= 0),
    yellow_cards                     INTEGER CHECK (yellow_cards IS NULL OR yellow_cards >= 0),
    red_cards                        INTEGER CHECK (red_cards IS NULL OR red_cards >= 0),
    saves                            INTEGER CHECK (saves IS NULL OR saves >= 0),
    bonus                            INTEGER CHECK (bonus IS NULL OR bonus >= 0),
    bps                              INTEGER,
    influence                        REAL CHECK (influence IS NULL OR influence >= 0),
    creativity                       REAL CHECK (creativity IS NULL OR creativity >= 0),
    threat                           REAL CHECK (threat IS NULL OR threat >= 0),
    ict_index                        REAL CHECK (ict_index IS NULL OR ict_index >= 0),
    clearances_blocks_interceptions  INTEGER CHECK (clearances_blocks_interceptions IS NULL OR clearances_blocks_interceptions >= 0),
    recoveries                       INTEGER CHECK (recoveries IS NULL OR recoveries >= 0),
    tackles                          INTEGER CHECK (tackles IS NULL OR tackles >= 0),
    defensive_contribution           INTEGER CHECK (defensive_contribution IS NULL OR defensive_contribution >= 0),
    starts                           INTEGER CHECK (starts IS NULL OR starts IN (0, 1)),
    expected_goals                   REAL CHECK (expected_goals IS NULL OR expected_goals >= 0),
    expected_assists                 REAL CHECK (expected_assists IS NULL OR expected_assists >= 0),
    expected_goal_involvements       REAL CHECK (expected_goal_involvements IS NULL OR expected_goal_involvements >= 0),
    expected_goals_conceded          REAL CHECK (expected_goals_conceded IS NULL OR expected_goals_conceded >= 0),
    created_by_run                   INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (player_id, fixture_id),
    FOREIGN KEY (fixture_id, season_id) REFERENCES fixture (fixture_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (player_id, season_id) REFERENCES player_season (player_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;
```

- `season_id` is derivable from the fixture. It is stored so that composite foreign keys can enforce:
  - **C-15:** `(player_id, season_id)` → `player_season`: the player is registered in the fixture's season;
  - agreement with the fixture: `(fixture_id, season_id)` → `fixture`.

  The foreign keys force it to agree, so it can't introduce an anomaly. NORMALIZATION.md records this as a justified redundancy (R-8).
- `bps` has no lower bound. `starts` is 0 or 1 per match. Every other statistic is ≥ 0.
- `NULL` statistic values mean `missing` (current-season statistics are all recorded; ER section 7).

```sql
CREATE TABLE player_past_season (
    player_id                        INTEGER NOT NULL REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id                        TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    minutes                          INTEGER CHECK (minutes IS NULL OR minutes >= 0),
    goals_scored                     INTEGER CHECK (goals_scored IS NULL OR goals_scored >= 0),
    assists                          INTEGER CHECK (assists IS NULL OR assists >= 0),
    clean_sheets                     INTEGER CHECK (clean_sheets IS NULL OR clean_sheets >= 0),
    goals_conceded                   INTEGER CHECK (goals_conceded IS NULL OR goals_conceded >= 0),
    own_goals                        INTEGER CHECK (own_goals IS NULL OR own_goals >= 0),
    penalties_saved                  INTEGER CHECK (penalties_saved IS NULL OR penalties_saved >= 0),
    penalties_missed                 INTEGER CHECK (penalties_missed IS NULL OR penalties_missed >= 0),
    yellow_cards                     INTEGER CHECK (yellow_cards IS NULL OR yellow_cards >= 0),
    red_cards                        INTEGER CHECK (red_cards IS NULL OR red_cards >= 0),
    saves                            INTEGER CHECK (saves IS NULL OR saves >= 0),
    bonus                            INTEGER CHECK (bonus IS NULL OR bonus >= 0),
    bps                              INTEGER,
    influence                        REAL CHECK (influence IS NULL OR influence >= 0),
    creativity                       REAL CHECK (creativity IS NULL OR creativity >= 0),
    threat                           REAL CHECK (threat IS NULL OR threat >= 0),
    ict_index                        REAL CHECK (ict_index IS NULL OR ict_index >= 0),
    clearances_blocks_interceptions  INTEGER CHECK (clearances_blocks_interceptions IS NULL OR clearances_blocks_interceptions >= 0),
    recoveries                       INTEGER CHECK (recoveries IS NULL OR recoveries >= 0),
    tackles                          INTEGER CHECK (tackles IS NULL OR tackles >= 0),
    defensive_contribution           INTEGER CHECK (defensive_contribution IS NULL OR defensive_contribution >= 0),
    starts                           INTEGER CHECK (starts IS NULL OR starts >= 0),
    expected_goals                   REAL CHECK (expected_goals IS NULL OR expected_goals >= 0),
    expected_assists                 REAL CHECK (expected_assists IS NULL OR expected_assists >= 0),
    expected_goal_involvements       REAL CHECK (expected_goal_involvements IS NULL OR expected_goal_involvements >= 0),
    expected_goals_conceded          REAL CHECK (expected_goals_conceded IS NULL OR expected_goals_conceded >= 0),
    created_by_run                   INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (player_id, season_id)
) STRICT;
```

- Same 26 columns, except `starts` is a season count (≥ 0).
- `NULL` means `not_recorded` or `missing`, depending on `statistic_availability` (ER section 7).

---

# 6. Views

```sql
CREATE VIEW player_match_club AS
SELECT pm.player_id,
       pm.fixture_id,
       pm.season_id,
       pm.venue,
       CASE pm.venue WHEN 'home' THEN f.home_club_id ELSE f.away_club_id END AS club_id,
       CASE pm.venue WHEN 'home' THEN f.away_club_id ELSE f.home_club_id END AS opponent_club_id
FROM player_match AS pm
JOIN fixture AS f ON f.fixture_id = pm.fixture_id;

CREATE VIEW current_dataset AS
SELECT run_id AS dataset_version, finished_at_utc, latest_final_season_id, latest_final_gameweek_number
FROM ingestion_run
WHERE outcome = 'succeeded'
ORDER BY run_id DESC
LIMIT 1;
```

- **`player_match_club`** derives each player's club and opponent for each match from the fixture and `venue` (Q-5).
- **`current_dataset`** returns the API's `dataset_version`: the most recent successful run (ER E19). It returns no row before the first successful ingestion, which the API reports as 503 `no_dataset` (API_DESIGN 6).

---

# 7. Triggers

## 7.1 Fixture results

```sql
CREATE TRIGGER player_match_requires_result
BEFORE INSERT ON player_match
WHEN (SELECT home_score FROM fixture WHERE fixture_id = NEW.fixture_id) IS NULL
BEGIN
    SELECT RAISE(ABORT, 'player_match requires a fixture with an accepted result');
END;

CREATE TRIGGER fixture_result_kept_while_matches_exist
BEFORE UPDATE OF home_score, away_score ON fixture
WHEN NEW.home_score IS NULL
 AND EXISTS (SELECT 1 FROM player_match WHERE fixture_id = NEW.fixture_id)
BEGIN
    SELECT RAISE(ABORT, 'fixture result cannot be removed while player_match rows exist');
END;
```

- **`player_match_requires_result`** enforces C-7 (R-9).
- **`fixture_result_kept_while_matches_exist`** stops a result being removed once match rows depend on it **[Assumption]**. It does not stop a result from **changing**; how changed results are handled is **[Open: OQ-04]**.

## 7.2 Write-once tables (R-10)

Each of these tables has a `BEFORE UPDATE` and a `BEFORE DELETE` trigger that rejects the change: `player_match`, `player_past_season`, `club_provider_mapping`, `player_provider_mapping`, `fixture_provider_mapping`, `club_season`, `lifecycle_transition`. Example:

```sql
CREATE TRIGGER player_match_no_update
BEFORE UPDATE ON player_match
BEGIN
    SELECT RAISE(ABORT, 'player_match is write-once');
END;

CREATE TRIGGER player_match_no_delete
BEFORE DELETE ON player_match
BEGIN
    SELECT RAISE(ABORT, 'player_match is write-once');
END;
```

The other twelve follow the same pattern, named `<table>_no_update` and `<table>_no_delete`.

**OQ-04:** these triggers make the current interim policy (I-1: no overwriting) hold in the database. A future correction policy would change them in an explicit migration. They don't decide that policy.

---

## 7.3 Season granularity (added in v0.2)

**Rule:** `gameweek`, `fixture`, `player_season` and `player_match` rows belong to **match-granularity** seasons (2026/27 onwards). `player_past_season` rows belong to **season-granularity** seasons (2025/26 and earlier). A season's granularity never changes.

**Enforcement owner:** **C3 is the primary owner.** It checks the season of every row before staging and rejects the run with a `structural_failure` diagnostic. **The database enforces the same rule as a safeguard**, with these triggers:

```sql
CREATE TRIGGER gameweek_requires_match_season
BEFORE INSERT ON gameweek
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'gameweek requires a match-granularity season');
END;

CREATE TRIGGER fixture_requires_match_season
BEFORE INSERT ON fixture
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'fixture requires a match-granularity season');
END;

CREATE TRIGGER player_season_requires_match_season
BEFORE INSERT ON player_season
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'player_season requires a match-granularity season');
END;

CREATE TRIGGER player_match_requires_match_season
BEFORE INSERT ON player_match
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'player_match requires a match-granularity season');
END;

CREATE TRIGGER player_past_season_requires_season_season
BEFORE INSERT ON player_past_season
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'season'
BEGIN
    SELECT RAISE(ABORT, 'player_past_season requires a season-granularity season');
END;

CREATE TRIGGER season_granularity_fixed
BEFORE UPDATE OF granularity ON season
WHEN NEW.granularity IS NOT OLD.granularity
BEGIN
    SELECT RAISE(ABORT, 'season granularity cannot change');
END;
```

- `player_season` is included because ER E11 says it exists only for match-granularity seasons.
- The triggers fire on `INSERT`. `season_id` is never updated on these rows: `player_match` and `player_past_season` are write-once, the season is part of the primary key of `gameweek` and `player_season`, and changing a fixture's season is blocked by the `RESTRICT` composite foreign keys that reference `(fixture_id, season_id)`.
- `club_season` and the provider mappings are not constrained by granularity. In practice they only occur in match-granularity seasons, which C3 checks.

---

# 8. Where each constraint is enforced

| ER constraint | Enforced by |
|---|---|
| C-1 Player season club is in that season | FK `(club_id, season_id)` → `club_season` |
| C-2 Fixture clubs in season, and differ | FKs to `club_season`; `CHECK (home_club_id <> away_club_id)` |
| C-3 Fixture gameweek in its season | FK `(season_id, gameweek_number)` → `gameweek` |
| C-4 Scores both NULL or both set, ≥ 0 | `CHECK`s on `fixture` |
| C-5 Venue is `home` or `away` | `CHECK` on `player_match` |
| C-6 Opponent is the fixture's other club; venue from provider data | **C3** validation contract (section 8.1) |
| C-7 Match rows only for fixtures with a result | Trigger `player_match_requires_result` + C3 |
| C-8 Fixture mapping season = fixture season | FK `(fixture_id, season_id)` → `fixture` (R-8) |
| C-9 Statistic types and ranges | Explicit column `CHECK`s; `STRICT` types |
| C-10 NULLs justified; availability coverage complete | C3 validation (rejects the run) |
| C-11 Lifecycle cause matches transition | `CHECK`s on `lifecycle_transition` |
| C-12 Failure category set exactly when failed | `CHECK` on `ingestion_run` |
| C-13 At least one `failure` diagnostic for a failed run, none for a successful run | C3 (crosses rows; not a column check) |
| C-14 Acceptance needs finished and data-checked | C3 validation (D1) |
| C-15 Match player registered in the fixture's season | FK `(player_id, season_id)` → `player_season` (R-8) |
| C-16 Club mapping's club takes part in that season | FK `(club_id, season_id)` → `club_season` |
| C-17 Latest final gameweek: both or neither, and exists | `CHECK` + composite FK on `ingestion_run` |
| D5.4 Ambiguous codes not stored | `UNIQUE (provider_code, season_id, provider_player_code)` and the club equivalent; C3 rejects the run first |
| D5.1 Keys never reused | `AUTOINCREMENT` |
| D5.6, I-1 No deletion or overwriting | Write-once triggers (section 7.2) and `RESTRICT` foreign keys |
| Season granularity (section 7.3) | **C3** (primary) + granularity triggers (safeguard) |
| Availability only with an inactive lifecycle status | `CHECK` on `player_season` + C3 |
| Valid dates and times | Column `CHECK`s using `IS` (section 2) |

## 8.1 C3 venue validation contract

For every provider match row, before staging, C3 must:

1. **Resolve the fixture** through `fixture_provider_mapping` (provider, season, provider fixture ID). An unknown fixture is a `structural_failure` (I-2).
2. **Derive the venue** from the provider's own home/away indicator. For FPL, `was_home = true` gives `home` and `false` gives `away`. The venue is never inferred from the player's current club.
3. **Verify the opponent.** Map the provider's opponent club ID through `club_provider_mapping` for that season. It must equal the fixture's **other** club: the away club when the venue is `home`, the home club when it is `away`. A mismatch is a `structural_failure` and rejects the run (I-2, DATA_FLOW 6.2).
4. **Verify the scores** in the row against the fixture's result (I-2, DATA_FLOW 6.2).
5. **Store the derived venue.** The stored `venue` is always the value from step 2, and steps 3 and 4 must have passed. The database's `CHECK` only guarantees that `venue` is `home` or `away`, so the derived club is one of the fixture's two clubs.

**Not checked:** whether the player was registered with that club at the time. Players can move during a season, and Player season holds only the current club (Q-6). The club for each match is derived from the fixture and venue (`player_match_club`).

---

---

# 9. Write sequence for one ingestion

`ingestion_run` and `gameweek` reference each other (the run's latest final gameweek; each gameweek's `created_by_run`). Foreign keys are not deferred (R-7), so one successful ingestion writes in this order, **inside one `BEGIN IMMEDIATE` transaction**:

1. Insert the `ingestion_run` row with `outcome = 'succeeded'`, `finished_at_utc` and the latest final gameweek left NULL.
2. Insert or update reference rows in dependency order: `gameweek`, `club`, `club_season`, `club_provider_mapping`, `player`, `player_provider_mapping`, `player_season`, `fixture`, `fixture_provider_mapping`.
3. Insert `lifecycle_transition`, `player_match` and `player_past_season` rows.
4. Insert `run_diagnostic` warnings.
5. Update the `ingestion_run` row with `finished_at_utc` and the latest final gameweek.
6. `COMMIT`. On any error, `ROLLBACK`: nothing from the run remains (SYSTEM_ARCHITECTURE 10).

**A failed run** is then recorded in a **separate** transaction: one `ingestion_run` row with `outcome = 'failed'` and its `failure_category`, plus its `run_diagnostic` rows (at least one `failure`). If C4 can't be written, the failure goes to S4 only (I-4).

**Only one ingestion at a time (I-3):** `BEGIN IMMEDIATE` takes SQLite's write lock at the start, so a second writer waits or fails. This is one available mechanism; how I-3 is enforced remains an implementation choice (TECH_STACK_DECISIONS 4).

---

## 9.1 Dataset versions and re-ingestion

- **A committed dataset version** is the `run_id` of a `succeeded` ingestion run. `current_dataset` returns the most recent one.
- **A failed attempt** is an `ingestion_run` row with `outcome = 'failed'`. It never becomes a dataset version, and `current_dataset` ignores it. `/status` reports it as the latest outcome (API_DESIGN 5.1) while the committed dataset is unchanged (AC-103).
- **Re-ingesting the latest archive run** (allowed by D3) creates a **new `succeeded` run and therefore a new `dataset_version`, even though the data is identical** (ER E19, approved):
  - no data row is inserted or changed, so no `created_by_run` or `last_updated_by_run` changes;
  - API responses carry the new `dataset_version` in `meta`, and `/status` shows the new successful update time, with the same latest final gameweek;
  - a client comparing versions (API_DESIGN 4.1) refreshes and gets identical content. That is safe, and the only cost.
- **A rolled-back run's `run_id` may be reused.** SQLite rolls back the `AUTOINCREMENT` counter with the transaction, so the next row (typically the failed-run record for the same attempt) can get the same `run_id` [tested: TX-8]. That ID was never committed or exposed, so D5.1 and the API are unaffected. **S4 logs should therefore identify an attempt by its source run ID and start time**, not only by `run_id` **[Assumption]**.

---

# 10. Seed data

Seed rows are written by migrations, not by ingestion. The exact rows are written into the migration files later and need approval then. This section defines their content.

| Table | Seed |
|---|---|
| `provider` | `FPL`, "Fantasy Premier League" |
| `competition` | `EPL`, "Premier League" |
| `season` | 2006/07 to 2025/26 with granularity `season`; 2026/27 with granularity `match` (2006/07 is the earliest season in the archived `history_past` [Observed]) |
| `position` | `GKP` 1, `DEF` 2, `MID` 3, `FWD` 4 |
| `statistic` | The 26 statistics (ER section 7): `value_type` as listed there; `allows_negative = 1` only for `bps`; `is_additive = 1` for all 26 (each equals the sum of its match rows for all 683 players; DATA_SOURCE_ANALYSIS 14) |
| `statistic_availability` | One row for every (FPL, season, statistic): 21 × 26 = 546 rows |

**Proposed availability content: provisional, not approved.** The table below restates the boundaries in ANALYTICAL_FEASIBILITY 4.5. They are **Inferred** from when each statistic first becomes non-zero in the archived `history_past` data. **They are not documented by FPL and are not established facts.**

| Proposed `is_recorded = 0` for seasons | Statistics |
|---|---|
| Before 2025/26 | `tackles`, `clearances_blocks_interceptions`, `recoveries` |
| Before 2024/25 | `defensive_contribution` |
| Before 2022/23 | `expected_goals`, `expected_assists`, `expected_goal_involvements`, `expected_goals_conceded`, `starts` |
| Before 2016/17 | `influence`, `creativity`, `threat`, `ict_index` |

Under this proposal, every other combination, including all of 2026/27, would be `is_recorded = 1`.

**Status (2026-12-17):** adopted **as provisional** in migration `0003_statistic_availability.sql`, exactly as proposed above. The boundaries remain Inferred. Changing one is a new migration. Where the boundaries are held is still **[Open: OQ-07]**.

**[Open — at the time of v0.2, exact seed contents were not approved here]:**
- The boundaries are provisional evidence. Their exact rows are approved, or changed, together with the seed migration.
- Each seeded row's `evidence` must say the boundary is **inferred** and cite ANALYTICAL_FEASIBILITY 4.5. It must not present it as an FPL definition.
- ANALYTICAL_FEASIBILITY also notes that rare statistics (own goals, penalties, red cards) appear late only because few players have older seasons. Those late first appearances are **not** treated as recording boundaries in this proposal.
- Changing a boundary later is a new migration. How that relates to analytics configuration versioning stays **[Open: OQ-08]**.

---

# 11. Validation and integrity tests

All tests below were run on **SQLite 3.50.4** with foreign keys on, in scratch databases outside the repository. They become the start of the Phase 3 integrity tests (ROADMAP: "Database integrity tests pass"). The migration files and test code are written later.

## 11.1 Constraint tests

- A full valid write sequence succeeded. It included the circular reference between `ingestion_run` and `gameweek`, a fixture with no gameweek, a negative `bps`, a NULL past-season statistic and both views.
- **67 invalid writes were all rejected.** That's v0.1's 55 plus 12 added in v0.2:
  - timestamps with month 13, month 00, hour 25, minute 61 and day 32, including in nullable columns;
  - birth dates with month 13 and month 00;
  - `unavailable_to_league` beside `active`;
  - a gameweek, a fixture and a past-season row in a season of the wrong granularity, each rejected by its trigger alone;
  - changing a season's granularity.
- **The v0.1 DDL accepted all 12 of the new cases.** That includes the timestamp and date cases fixed in section 2, which confirms the NULL-passing defect.
- `AUTOINCREMENT` does not reuse a deleted, committed maximum key.

## 11.2 Transaction tests

These were run on a **file database in WAL mode, with separate connections** for the writer, a second writer and a reader.

| Test | What it checks | Expected and observed result |
|---|---|---|
| **TX-1 First ingestion** | Empty store; one `BEGIN IMMEDIATE` transaction in the section 9 order: run row, gameweek, clubs, mappings, player, player season, fixture with result, match row, past-season row, then update the run row; `COMMIT` | Committed. `dataset_version` = 1. **Pass** |
| **TX-2 Subsequent ingestion** | New run adds gameweek 16, a fixture and a match row, and updates mutable rows | `dataset_version` = 2. Updated rows show `created_by_run` 1 and `last_updated_by_run` 2. Existing match rows unchanged. **Pass** |
| **TX-3 Re-ingesting the latest run** | Same data again | New run 3 and `dataset_version` = 3. All data rows and their provenance identical to before. **Pass** |
| **TX-4 Mid-sequence failure** | Run 4 inserts its run row, gameweek 17 and a fixture, then a match row for a fixture without a result (the C-7 trigger fires) → `ROLLBACK` | **Nothing remains**: no run row, gameweek or fixture. `dataset_version` still 3. **Pass** |
| **TX-4b Failed-run record** | After the rollback, a separate transaction writes a `failed` run with a `failure` diagnostic | Recorded. `dataset_version` still 3; latest attempt `failed`. **Pass** |
| **TX-5 Circular reference order** | Insert a run row whose latest final gameweek doesn't exist yet | Rejected by the foreign key, which confirms why the run row is inserted with NULLs and updated at the end (section 9). **Pass** |
| **TX-6 One writer at a time (I-3)** | A second connection runs `BEGIN IMMEDIATE` while a write is in progress | Fails immediately with "database is locked" (timeout 0). **Pass** |
| **TX-7 Reader isolation (WAL)** | A reader during an uncommitted write, and again after the commit | During: previous dataset (version 1, old row counts). After: version 2. **Pass** |
| **TX-8 Rolled-back key** | `run_id` after the TX-4 rollback | The failed-run record received `run_id` 4, the rolled-back value. It was never committed (section 9.1). **Pass** |

---

# 12. Decisions, assumptions and open questions

## 12.1 Approved (2026-12-17)

| ID | Decision |
|---|---|
| R-1 | Singular `snake_case` names; `<table>_id` keys |
| R-2 | Booleans as `INTEGER` 0/1 |
| R-3 | Fixed-width text dates and times; text order equals time order |
| R-4 | `REAL` for decimal statistics; exact additive check in C3 |
| R-5 | `CHECK` lists for small value sets |
| R-6 | `AUTOINCREMENT` for keys that must never be reused |
| R-7 | `RESTRICT` foreign keys, not deferred |
| R-8 | Composite foreign keys for C-8 and C-15, with `season_id` on `player_match` |
| R-9 | Trigger for C-7 |
| R-10 | Write-once triggers on match, past-season, mapping, club-season and lifecycle tables |
| R-11 | `CHECK` for lifecycle cause |
| R-12 | Explicit per-column statistic checks |
| R-13 | `schema_migration` table |
| R-14 | `WITHOUT ROWID` deferred to INDEXING_STRATEGY.md |
| ER assumptions 7–9 | Availability seeded without run provenance; re-ingestion creates a new dataset version; first failure gives the run's category |

## 12.2 Assumptions made here (for review)

1. `ingestion_run` also uses `AUTOINCREMENT` (section 2).
2. Seasons are seeded by migration, not created by ingestion (section 4).
3. The `run_diagnostic.kind` list (section 5.2).
4. A fixture result can't be removed while match rows depend on it (section 7.1).
5. `unavailable_to_league` requires `lifecycle_status = 'inactive'` (section 5.3; follows AC-125).
6. Season granularity is enforced by C3, with triggers as a safeguard, and a season's granularity can't change (section 7.3).
7. S4 logs identify attempts by source run ID and start time, because a rolled-back `run_id` can be reused (section 9.1).

## 12.3 Open

| ID | Question | Effect here |
|---|---|---|
| OQ-03 | Precomputed similarity | No tables |
| OQ-04 | Correction policy | Write-once triggers hold the interim policy; changing results are not blocked or handled |
| OQ-08 | Configuration versioning | No tables |
| OQ-09 | Season rollover | New seasons by migration; carry-over of player seasons not handled |
| — | Availability seed content | Inferred boundaries; approve with the seed migration (section 10) |
| — | Indexes and `WITHOUT ROWID` | INDEXING_STRATEGY.md |

---

# 13. Traceability

| Requirement | Where |
|---|---|
| NFR-05, NFR-07, FR-63, AC-102, AC-103, AC-106 | Section 9 (one transaction; rollback) |
| NFR-09, NFR-10, NFR-11 | Keys and foreign keys (section 5); section 8 |
| NFR-12, BR-06, FR-18 | Nullable statistic columns; `statistic_availability` |
| NFR-14 | Section 8 |
| FR-50, BR-07 | Write-once triggers (section 7.2) |
| FR-59, FR-69, AC-125, AC-126, AC-131 | `player_season`, `lifecycle_transition` |
| FR-61, FR-62, FR-68, AC-104, AC-107–AC-109, AC-123, AC-124 | `ingestion_run`, `run_diagnostic`, `current_dataset` |
| FR-64, AC-098 | Primary and unique keys |
| NFR-17, NFR-19 | Provider mapping tables |
| NFR-27, AC-118 | Fixed-width timestamps; deterministic keys |

---

# 14. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft, applying R-1 to R-14 |
| 0.2 | 2026-12-17 | Review revisions: date and time checks use `IS`, so NULL-returning conversions are rejected (defect in v0.1); availability semantics reconciled with API_DESIGN, plus an inactive-status check (5.3); season granularity rule and owner, with triggers (7.3); C3 venue validation contract (8.1); dataset versions and re-ingestion (9.1); seed boundaries marked provisional (10); transaction tests TX-1 to TX-8 (11) |
| 0.2.1 | 2026-12-17 | Section 10: availability seed adopted as provisional (migration 0003); OQ-07 still open |
| 0.2.2 | 2026-12-22 | `player_season`: price and ownership (migration 0004) |

---

**End of RELATIONAL_SCHEMA v0.2.2**
