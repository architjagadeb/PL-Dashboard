# PL-Dashboard
## Indexing Strategy

**Version:** 0.1.1  
**Status:** Draft, for review  
**Related Documents:** RELATIONAL_SCHEMA.md (v0.2.1), SQL_QUERIES.md (v0.1), NORMALIZATION.md, API_DESIGN.md (sections 5, 9 and 11)  
**Phase:** 3 — Database Design and Implementation (ROADMAP.md section 5)

---

# 1. Summary

**V1 adds no secondary indexes.** Every query in SQL_QUERIES.md is served by the indexes SQLite already creates for primary keys and `UNIQUE` constraints, or it runs well inside the response targets without one.

| Decision | Status |
|---|---|
| IX-1 Rely on the 23 automatic key indexes and the 7 integer primary keys (section 3) | **[Proposed]** |
| IX-2 No secondary indexes in V1. Five candidates were measured and rejected; each has a revisit trigger (section 5). | **[Proposed]** |
| IX-3 **R-14:** no `WITHOUT ROWID` tables in V1 (section 6) | **[Proposed]**, closing the item R-14 deferred here |
| IX-4 Adding an index later is a numbered migration (ADR-0002), justified by a measured query | **[Proposed]** |

**Why so few:** the dataset is small (about 700 players; about 26,000 match rows per full season) and the API reads mostly by key. Directory, discovery, similarity and comparison filtering and sorting run in C5 and C6 on per-90 values, not in SQL (API_DESIGN 11). SQL fetches one season's rows, and C5 does the rest.

---

# 2. How this was measured

- The schema DDL was rebuilt from the `CREATE` statements in RELATIONAL_SCHEMA.md, with SQLite 3.50.4, in memory, on the development machine.
- **The data is synthetic, not FPL data** (BR-11). It is generated at realistic volume:
  - **one match season:** 683 players, 20 clubs, 38 gameweeks, 380 fixtures, 25,954 match rows, past seasons for 2006/07 to 2025/26, and 201 runs with 10,090 diagnostics;
  - **five match seasons:** 129,770 match rows and 1,163 players, as a headroom check.
- Every query in SQL_QUERIES.md was run with `EXPLAIN QUERY PLAN` and timed, averaged over 3 runs.
- Timings are indicative, not benchmarks. They are compared with the provisional targets in API_DESIGN 9: directory under 1 s (NFR-01); similarity under 3 s (NFR-39).

---

# 3. Indexes that already exist

SQLite creates these from the schema. No migration is needed.

| Table | Index from | Serves |
|---|---|---|
| `player`, `club`, `fixture`, `ingestion_run`, `run_diagnostic`, `lifecycle_transition`, `schema_migration` | `INTEGER PRIMARY KEY` (the row ID; no separate index) | Every lookup by internal ID: profile, lookup, comparison, club and opponent names. For `ingestion_run`, the newest run is found by reading the row-ID B-tree **backwards** (`ORDER BY run_id DESC LIMIT 1`; Q-01), not by an ID lookup. |
| `player_match` | PK (`player_id`, `fixture_id`) | **History** and **profile** (`player_id = ?`); one player's matches. Also checks C3 does row by row. |
| `player_past_season` | PK (`player_id`, `season_id`) | History: past seasons |
| `player_season` | PK (`player_id`, `season_id`) | Profile, lookup and comparison; the composite FK targets C-1 and C-15 |
| `club_season` | PK (`club_id`, `season_id`) | Clubs in a season (`/reference`); the composite FK targets C-2 and C-16 |
| `gameweek` | PK (`season_id`, `gameweek_number`) | Fixture gameweek FK (C-3); latest final gameweek (C-17) |
| `fixture` | `UNIQUE (fixture_id, season_id)` | Composite FK target for C-8 and C-15 (R-8). SQLite requires a parent key to be unique, so this index is mandatory. |
| `player_provider_mapping` | PK (`provider_code`, `season_id`, `provider_player_id`); `UNIQUE` (…, `player_id`); `UNIQUE` (…, `provider_player_code`) | D5 matching by provider ID and by code (V-02); joining provider IDs to stored rows (V-03, V-05). The uniques also enforce D5.4. |
| `club_provider_mapping`, `fixture_provider_mapping` | The same patterns | Mapping lookups by provider ID and by internal ID |
| `statistic_availability` | PK (`provider_code`, `season_id`, `statistic_code`) | `not_recorded` versus `missing` (Q-06); coverage check (V-04) |
| `season`, `position`, `statistic` | PKs; `UNIQUE (competition_code, start_year)`; `UNIQUE (sort_order)` | Reference lists, in display order without sorting |
| `provider`, `competition` | PKs | FK targets |

**Foreign keys:** every parent key referenced by a foreign key is a primary key or `UNIQUE`, so each child insert is checked with an index lookup.

---

# 4. API access patterns

| Endpoint | Query | Plan (one match season) | Time: 1 season / 5 seasons |
|---|---|---|---|
| `/status` | Q-01 | `SCAN ingestion_run` in reverse row-ID order, stopping at the first matching row: the newest run, or for `current_dataset` the newest `succeeded` run. No sort step. | < 0.1 ms / < 0.1 ms |
| `/reference` | Q-02 | Small scans of reference tables | < 0.1 ms / 0.1 ms |
| `/players` (directory); population for `/similar` and `/discovery/search` | Q-03 | **Full scan of `player_match`** (`SCAN pm USING INDEX sqlite_autoindex_player_match_1`), filtered to the season and grouped by player; then key lookups | 22 ms / 45 ms |
| `/players/{id}` | Q-04 | `player_match` PK prefix (`player_id`) | 0.1 ms / 0.1 ms |
| `/players/{id}/history` | Q-05, Q-06 | PK prefix on `player_match` and `player_past_season`; key lookups for fixtures and clubs | 0.2 ms / 0.1 ms |
| `/lookup/players`, `/comparison` | Q-07 | PK prefix, for 1 to 4 players | 0.2 ms / 0.2 ms |

**Q-03 is a full scan of `player_match`, the only full scan of a large table in the API path.** It reads every match row in the database, in primary-key order, and keeps the rows of `:season_id`.
- **Measured:** 22 ms with one match season (25,954 rows, all in that season) and 45 ms with five (129,770 rows).
- 45 ms is about 5% of the 1 s directory target (NFR-01), before C5 runs.
- **Revisit when** Q-03, measured on real data, takes a meaningful share of the NFR-01 budget, or several match seasons are stored (OQ-09). The remedy is the `player_match (season_id, player_id)` index in section 5.

**Name search (`q`)** is a substring match (AC-004, AC-005). A B-tree index can't help with `%text%` matching, and about 700 names are checked in microseconds.

---

# 5. Candidates considered and rejected

| Candidate | Would help | Measured | Decision | Revisit when |
|---|---|---|---|---|
| `player_match (season_id, player_id)` | Q-03 once several match seasons exist | 5 seasons: 48 ms → 22 ms. 1 season: no gain (all rows belong to it). | **Not in V1.** Saving about 26 ms against a 1 s target isn't worth an index on the largest table. | Q-03, measured on real data, uses a meaningful share of the NFR-01 budget, or several match seasons are stored (OQ-09) |
| `player_match (fixture_id)` | FK child of `fixture`; the `fixture_result_kept_while_matches_exist` trigger; per-fixture reads | Trigger: 73 ms for 200 fixture updates that set scores to NULL. Without that, updates to other columns in `fixture` cost nothing extra. | **Not in V1.** C3 updates only rows that change (RELATIONAL_SCHEMA 9.1, test TX-3), so that statement only runs when a real result is removed, which is rejected anyway. Parents are never deleted or re-keyed (`RESTRICT`, write-once), so the FK never needs to search children. No API endpoint reads by fixture. | A per-fixture endpoint is added, or C3 must re-write unchanged rows |
| `run_diagnostic (run_id)` | Diagnostics for one run; the C-13 audit | A correlated audit query took 23 ms. Rewritten as one grouped pass (V-07), it takes 0.9 ms. | **Not in V1.** Rewrite the query instead. No endpoint shows diagnostics (API_DESIGN 5.1). | An endpoint or tool lists one run's diagnostics |
| `player_provider_mapping (provider_code, provider_player_code)` | Matching a player by FPL `code` **across** seasons | Not measurable: V1 has one match season. Matching within a season already uses a `UNIQUE` index (V-02). | **Not in V1** | Cross-season matching is designed with the season rollover procedure (**[Open: OQ-09]**) |
| `ingestion_run (outcome, run_id)` or by `source_run_time_utc` | `/status`, `current_dataset`, the D3 run-order check | < 0.1 ms with 201 runs (about one run a week) | **Not in V1** | Never at this rate |

**General rule:** SQLite's advice to index foreign key child columns applies when parent rows are deleted or their keys change. Here both are prevented. **C3 must not include key columns in `UPDATE … SET`**, so that SQLite's FK checks on parent updates are skipped **[Assumption]**.

---

# 6. `WITHOUT ROWID` (closes the R-14 deferral)

**Proposal: no `WITHOUT ROWID` tables in V1.**

- The four `AUTOINCREMENT` tables (`player`, `club`, `fixture`, `ingestion_run`) can't use it.
- For the largest candidate, `player_match`, it was measured. The database was 1.8% smaller (1,201 against 1,223 pages). Q-03 was 19 ms against 22 ms, Q-05 was unchanged, and V-03 was slower (111 ms against 92 ms).
- Its rows (30 columns, mostly numbers) are near the size where SQLite's documentation stops recommending `WITHOUT ROWID`.
- The other composite-key tables are small.
- Changing later means rebuilding the table, which a migration can do. Nothing in the API or C3 depends on the choice.

---

# 7. Rules for the migration files

1. The initial schema migration creates no `CREATE INDEX` statements.
2. A later index needs a numbered migration, the query it serves, and a before-and-after measurement on the integrity-test dataset (IX-4).
3. `ANALYZE` and `PRAGMA optimize` are **not** adopted. The plans above are already right without statistics. Adopting them would be a later, measured decision.
4. The integrity tests should check the key plans: profile and history use `player_match` PK prefix lookups, not a full scan. A schema change that breaks a plan is then caught (NFR-02).

---

# 8. Open items

| Item | Effect |
|---|---|
| OQ-03 Precomputed similarity | A precomputed store would need its own access paths. None are designed here. |
| OQ-09 Season rollover | Decides when the season index and cross-season code matching are revisited |
| Real-data timings | Timings use synthetic data. They should be rechecked once C3 has loaded the archive (Phase 3 integrity tests). |

---

# 9. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft |
| 0.1.1 | 2026-12-17 | Review clarifications: Q-03 is a full scan of `player_match`, with measurements and revisit condition (4); the newest run is read by reverse row-ID scan, not an ID lookup (3, 4) |

---

**End of INDEXING_STRATEGY v0.1.1**
