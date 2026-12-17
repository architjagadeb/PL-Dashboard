# PL-Dashboard
## SQL Queries

**Version:** 0.1.1  
**Status:** Draft, for review  
**Related Documents:** RELATIONAL_SCHEMA.md (v0.2.1), INDEXING_STRATEGY.md (v0.1), API_DESIGN.md, DATA_FLOW.md, SYSTEM_ARCHITECTURE.md (D1–D6, I-1 to I-7), ANALYTICAL_FEASIBILITY.md (4.3)  
**Phase:** 3 — Database Design and Implementation (ROADMAP.md section 5)

---

# 1. Purpose and rules

These are the representative queries C8 (API) and C3 (ingestion) run against C4. They fix the shape of each read. They aren't application code.

- **Parameters** are named (`:season_id`) and always bound, never formatted into SQL (TECH_STACK_DECISIONS T-3: hand-written SQL with parameters).
- **`:season_id`** is the current match season, taken from `current_dataset` (Q-01). **`:provider_code`** is `FPL` in V1.
- **SQL returns stored values and totals. C5 does the analysis:** per-90 values, age, percentiles, metric filters, sorting, ranking, similarity and paging (API_DESIGN 11). SQL never sorts by a metric.
- **Missing values are never summed as zero** (NFR-12, BR-06). Each total comes with a count of NULL rows. A total is `recorded` only when its missing count is 0. A player with no match rows has `match_rows = 0` and NULL totals; C5 decides what that means.
- Every query was run against the schema in RELATIONAL_SCHEMA.md on SQLite 3.50.4, with synthetic data (no FPL data). Plans and timings are in INDEXING_STRATEGY.md.
- Queries marked "… every total" are shown for three statistics. The full query repeats the same two columns for all 26.

| ID | Used by | Purpose |
|---|---|---|
| Q-01 | `/status`, every dataset-backed endpoint | Current dataset and latest run |
| Q-02 | `/reference` | Clubs, positions, seasons, statistics |
| Q-03 | `/players`, `/players/{id}/similar`, `/discovery/search` | Directory rows and the analytical population |
| Q-04 | `/players/{id}` | Profile |
| Q-05, Q-06 | `/players/{id}/history` | Match history; past seasons |
| Q-07 | `/lookup/players`, `/comparison` | Several players by ID |
| V-01 to V-05 | C3, during a run | Ingestion validation |
| V-06 to V-09 | Integrity tests | Audits after commit |

---

# 2. API queries

## Q-01 Status and current dataset

```sql
SELECT dataset_version, finished_at_utc,
       latest_final_season_id, latest_final_gameweek_number
FROM current_dataset;

SELECT run_id, outcome, failure_category, finished_at_utc, started_at_utc
FROM ingestion_run
ORDER BY run_id DESC
LIMIT 1;
```

- The first statement returns no row before the first successful run. C8 then returns 503 `no_dataset`, and `/status` reports `null` fields (API_DESIGN 5.1, 6).
- The second gives `latest_run_outcome` (or `not_run` if no row exists) and, if it failed, `latest_failure`. `failure_category` is mapped to a user-safe reason by C8 (AC-112).
- **Why `run_id` decides "latest":** API_DESIGN 5.1 defines the latest run as the most recently **recorded** one.
  - `run_id` is `AUTOINCREMENT`, so each recorded run gets an ID above every committed one before it.
  - Only one ingestion runs at a time (I-3), so ID order is recording order.
  - The time columns don't give that order:
    - `source_run_time_utc` is the **archive** run's time. A re-ingestion, or a refused older run (`run_order`), is recorded later but carries the same or an earlier source time.
    - `started_at_utc` comes from the machine clock, which can be adjusted.
  - A rolled-back `run_id` reused by the failed-run record (RELATIONAL_SCHEMA 9.1, TX-8) is still the highest committed ID, so it is correctly the latest.
- C8 reads Q-01 **in the same read transaction** as the data it serves, so `meta.dataset_version` always matches the rows returned (WAL reader isolation, RELATIONAL_SCHEMA test TX-7).

## Q-02 Reference data

```sql
SELECT c.club_id, c.name, c.short_name
FROM club_season AS cs
JOIN club AS c ON c.club_id = cs.club_id
WHERE cs.season_id = :season_id
ORDER BY c.name;

SELECT position_code, label FROM position ORDER BY sort_order;

SELECT season_id, granularity FROM season ORDER BY start_year DESC;

SELECT statistic_code, label, unit, value_type, allows_negative
FROM statistic ORDER BY sort_order;
```

- The metric catalogue in `/reference` comes from C5. `statistic` supplies only the stored statistics' labels and units.

## Q-03 Directory and analytical population

```sql
WITH match_totals AS (
    SELECT pm.player_id,
           COUNT(*)                                  AS match_rows,
           COUNT(CASE WHEN pm.minutes > 0 THEN 1 END) AS appearances,
           SUM(pm.minutes) AS minutes_total, COUNT(*) - COUNT(pm.minutes) AS minutes_missing,
           SUM(pm.goals_scored) AS goals_scored_total, COUNT(*) - COUNT(pm.goals_scored) AS goals_scored_missing,
           SUM(pm.expected_goals) AS expected_goals_total, COUNT(*) - COUNT(pm.expected_goals) AS expected_goals_missing
           -- … the same two columns for each of the 26 statistics
    FROM player_match AS pm
    WHERE pm.season_id = :season_id
    GROUP BY pm.player_id
)
SELECT p.player_id, p.display_name, p.first_name, p.last_name, p.birth_date,
       ps.club_id, c.name AS club_name, c.short_name AS club_short_name,
       ps.position_code, ps.lifecycle_status, ps.availability,
       COALESCE(mt.match_rows, 0)  AS match_rows,
       COALESCE(mt.appearances, 0) AS appearances,
       mt.minutes_total, mt.minutes_missing,
       mt.goals_scored_total, mt.goals_scored_missing,
       mt.expected_goals_total, mt.expected_goals_missing
       -- … every total and missing count
FROM player_season AS ps
JOIN player AS p ON p.player_id = ps.player_id
JOIN club   AS c ON c.club_id   = ps.club_id
LEFT JOIN match_totals AS mt ON mt.player_id = ps.player_id
WHERE ps.season_id = :season_id
  AND (:include_inactive = 1 OR ps.lifecycle_status = 'active')
  -- optional, when the request has them:
  -- AND ps.club_id IN (…)  AND ps.position_code IN (…);
```

- **One query serves the directory, discovery and similarity.** C5 then applies metric filters (`filter`, `minutes_min`, age), per-90 values, sorting, A-3 handling of non-recorded values, and paging.
- `:include_inactive` (A-4):
  - **directory:** 0 by default, 1 with `include_inactive=true` **or when `q` is given**;
  - **discovery:** 0 unless the request sets it (AC-127);
  - **similarity:** set to 0 for candidates. C5 adds the query player separately if it is inactive.
- Club and position filters may be added in SQL, as shown, because they are plain columns.
- **Appearances** are match rows with `minutes > 0` (ANALYTICAL_FEASIBILITY 4.3). A row with NULL minutes is not counted as an appearance, and it raises `minutes_missing`.
- **Name search (`q`) is done in C8 or C5, not in SQL [Assumption]:** SQLite's `LIKE` ignores case for ASCII letters only, so `ø` would not match `Ø`. C8 matches with Unicode case-folding on `display_name`, `first_name` and `last_name` (AC-004, AC-005). Whether accents should also be ignored (`o` matching `ø`) is not specified by the requirements; that is left to implementation review.

## Q-04 Profile

```sql
WITH match_totals AS (
    SELECT pm.player_id,
           COUNT(*)                                  AS match_rows,
           COUNT(CASE WHEN pm.minutes > 0 THEN 1 END) AS appearances,
           SUM(pm.minutes) AS minutes_total, COUNT(*) - COUNT(pm.minutes) AS minutes_missing,
           SUM(pm.goals_scored) AS goals_scored_total, COUNT(*) - COUNT(pm.goals_scored) AS goals_scored_missing,
           SUM(pm.expected_goals) AS expected_goals_total, COUNT(*) - COUNT(pm.expected_goals) AS expected_goals_missing
           -- … the same two columns for each of the 26 statistics
    FROM player_match AS pm
    WHERE pm.season_id = :season_id
      AND pm.player_id = :player_id
    GROUP BY pm.player_id
)
SELECT p.player_id, p.display_name, p.first_name, p.last_name, p.birth_date,
       ps.club_id, c.name AS club_name, c.short_name AS club_short_name,
       ps.position_code, ps.lifecycle_status, ps.availability,
       COALESCE(mt.match_rows, 0)  AS match_rows,
       COALESCE(mt.appearances, 0) AS appearances,
       mt.minutes_total, mt.minutes_missing,
       mt.goals_scored_total, mt.goals_scored_missing,
       mt.expected_goals_total, mt.expected_goals_missing
       -- … every total and missing count
FROM player_season AS ps
JOIN player AS p ON p.player_id = ps.player_id
JOIN club   AS c ON c.club_id   = ps.club_id
LEFT JOIN match_totals AS mt ON mt.player_id = ps.player_id
WHERE ps.season_id = :season_id
  AND ps.player_id = :player_id;
```

- The player filter is repeated **inside** the aggregate, so only this player's rows are read (`player_match` PK prefix).
- No row means the player has no season record for the current season. C8 then checks `player` directly: no player at all gives 404 (AC-026).
- **Percentiles** need the population: Q-03 for the same position group (FR-17), computed by C5 once per dataset version.

## Q-05 History: current-season matches

```sql
SELECT f.gameweek_number, f.kickoff_utc, pmc.venue,
       pmc.opponent_club_id, o.name AS opponent_name, o.short_name AS opponent_short_name,
       f.home_score, f.away_score,
       pm.*                                    -- all 26 statistics
FROM player_match_club AS pmc
JOIN player_match AS pm ON pm.player_id = pmc.player_id AND pm.fixture_id = pmc.fixture_id
JOIN fixture      AS f  ON f.fixture_id  = pmc.fixture_id
JOIN club         AS o  ON o.club_id     = pmc.opponent_club_id
WHERE pmc.player_id = :player_id
  AND pmc.season_id = :season_id
ORDER BY f.gameweek_number, f.kickoff_utc, f.fixture_id;
```

- Opponent and venue come from the `player_match_club` view (ER decision Q-5). Only accepted gameweeks are stored, so no finality filter is needed (D1).
- Ordered by gameweek, then kickoff, then fixture, so a double gameweek is listed in kickoff order. `fixture_id` makes the order reproducible (AC-118).
- `minutes = 0` rows are included. They are matches the player didn't play in, and the client shows them as such (ANALYTICAL_FEASIBILITY 4.3).

## Q-06 History: past seasons

```sql
SELECT pps.*                             -- season_id and all 26 statistics
FROM player_past_season AS pps
WHERE pps.player_id = :player_id
ORDER BY pps.season_id DESC;

SELECT sa.season_id, sa.statistic_code, sa.is_recorded
FROM statistic_availability AS sa
JOIN player_past_season AS pps ON pps.season_id = sa.season_id
WHERE pps.player_id = :player_id
  AND sa.provider_code = :provider_code;
```

- **NULL** with `is_recorded = 0` → `not_recorded`. **NULL** with `is_recorded = 1` → `missing`. A value → `recorded` (ER decision Q-1).
- No availability row can't happen for a stored season, because coverage is checked before commit (V-04, C-10).
- Seasons with no row are absent from the result. C8 reports the gaps with notices (AC-077, AC-080).

## Q-07 Lookup and comparison

```sql
WITH match_totals AS (
    SELECT pm.player_id,
           COUNT(*)                                  AS match_rows,
           COUNT(CASE WHEN pm.minutes > 0 THEN 1 END) AS appearances,
           SUM(pm.minutes) AS minutes_total, COUNT(*) - COUNT(pm.minutes) AS minutes_missing,
           SUM(pm.goals_scored) AS goals_scored_total, COUNT(*) - COUNT(pm.goals_scored) AS goals_scored_missing,
           SUM(pm.expected_goals) AS expected_goals_total, COUNT(*) - COUNT(pm.expected_goals) AS expected_goals_missing
           -- … the same two columns for each of the 26 statistics
    FROM player_match AS pm
    WHERE pm.season_id = :season_id
      AND pm.player_id IN (:id_1, :id_2, :id_3, :id_4)
    GROUP BY pm.player_id
)
SELECT p.player_id, p.display_name, p.first_name, p.last_name, p.birth_date,
       ps.club_id, c.name AS club_name, c.short_name AS club_short_name,
       ps.position_code, ps.lifecycle_status, ps.availability,
       COALESCE(mt.match_rows, 0)  AS match_rows,
       COALESCE(mt.appearances, 0) AS appearances,
       mt.minutes_total, mt.minutes_missing,
       mt.goals_scored_total, mt.goals_scored_missing,
       mt.expected_goals_total, mt.expected_goals_missing
       -- … every total and missing count
FROM player_season AS ps
JOIN player AS p ON p.player_id = ps.player_id
JOIN club   AS c ON c.club_id   = ps.club_id
LEFT JOIN match_totals AS mt ON mt.player_id = ps.player_id
WHERE ps.season_id = :season_id
  AND ps.player_id IN (:id_1, :id_2, :id_3, :id_4)   -- one placeholder per ID;
```

- One placeholder per ID; never a string-built list. Lookup allows up to the configured maximum, and comparison 2 to 4 IDs after deduplication (API_DESIGN 5.5, 5.9).
- IDs with no row go into `not_found` (lookup), or give 404 or 422 under the comparison rules (API_DESIGN 5.9).
- Comparison percentiles use the Q-03 population, as in Q-04.

---

# 3. Ingestion validation (C3)

These run inside the ingestion's `BEGIN IMMEDIATE` transaction (RELATIONAL_SCHEMA 9), before C3 writes. The canonical batch from C1 is held in memory, and C3 compares it with these results.

## V-01 Run order (D3, I-6)

```sql
SELECT source_run_time_utc
FROM ingestion_run
WHERE outcome = 'succeeded' AND provider_code = :provider_code
ORDER BY source_run_time_utc DESC
LIMIT 1;
```

- An incoming run whose parsed time is **earlier** than this is refused (`run_order`). An **equal** time is a re-ingestion and is allowed (RELATIONAL_SCHEMA 9.1).
- Times are stored fixed-width, so text order is time order (R-3).

## V-02 Identity matching (D5)

```sql
SELECT player_id, provider_player_code
FROM player_provider_mapping
WHERE provider_code = :provider_code AND season_id = :season_id
  AND provider_player_id = :provider_player_id;

SELECT m.player_id, p.birth_date
FROM player_provider_mapping AS m
JOIN player AS p ON p.player_id = m.player_id
WHERE m.provider_code = :provider_code AND m.season_id = :season_id
  AND m.provider_player_code = :provider_player_code;
```

- The first statement finds an existing mapping by provider ID.
- The second checks the FPL `code`. A code already mapped to a **different** provider ID in the same season, or a conflicting recorded birth date, is an `identity_conflict` that rejects the run (D5.4). A missing birth date is not a conflict.
- In practice C3 can load the whole season's mappings once with V-05 and match in memory. The single-row form shows which index each check uses.

## V-03 Stored final match rows (I-1)

```sql
SELECT ppm.provider_player_id, fpm.provider_fixture_id, pm.*
FROM player_match AS pm
JOIN player_provider_mapping  AS ppm
  ON ppm.player_id = pm.player_id AND ppm.season_id = pm.season_id
 AND ppm.provider_code = :provider_code
JOIN fixture_provider_mapping AS fpm
  ON fpm.fixture_id = pm.fixture_id AND fpm.season_id = pm.season_id
 AND fpm.provider_code = :provider_code
WHERE pm.season_id = :season_id;
```

- Returns every stored match row with its provider IDs. If an incoming row for the same player and fixture differs in any column, that's a `changed_final_match` and **the run is rejected**. This is the interim rule I-1.
- **[Open: OQ-04]** How provider corrections to final matches should be handled is not decided. This query only detects changes. It neither accepts nor applies them, and the write-once triggers (RELATIONAL_SCHEMA 7.2) would refuse an overwrite anyway.
- Rows that are identical are skipped, not rewritten (RELATIONAL_SCHEMA 9.1).

## V-04 Availability coverage (C-10)

```sql
WITH batch_season (season_id) AS (
    VALUES (:batch_season_1), (:batch_season_2), (:batch_season_3)   -- one row per season in the batch
)
SELECT b.season_id, st.statistic_code
FROM batch_season AS b
CROSS JOIN statistic AS st
LEFT JOIN statistic_availability AS sa
  ON sa.provider_code = :provider_code
 AND sa.season_id = b.season_id
 AND sa.statistic_code = st.statistic_code
WHERE sa.provider_code IS NULL;
```

- **Only the seasons the batch stores statistics for are checked:** the current match season, plus each past season in the batch's season totals. A season already in the database but not in this batch is not checked.
- One `VALUES` row per batch season, bound like the IDs in Q-07; never a string-built list.
- The query starts from the batch's seasons, not from `season`, so a batch season with no availability rows at all is reported too.
- Any row returned is a `missing_availability` error and rejects the run (C-10).

## V-05 Stored players for lifecycle (AC-125, AC-131)

```sql
SELECT m.provider_player_id, ps.player_id, ps.lifecycle_status, ps.provider_status
FROM player_season AS ps
JOIN player_provider_mapping AS m
  ON m.player_id = ps.player_id AND m.season_id = ps.season_id
 AND m.provider_code = :provider_code
WHERE ps.season_id = :season_id;
```

- C3 compares these with the batch:
  - an **active** player absent from a **complete** run becomes `inactive` (`absent_from_complete_run`);
  - FPL status `u` gives `inactive` (`provider_unavailable`);
  - an inactive player who is present and not `u` returns to `active` (`returned`).
- Each change writes a `lifecycle_transition` row (FR-69).

---

# 4. Integrity audits

These run in the Phase 3 integrity tests and on demand. They change nothing, and each should return no problem rows.

## V-06 Database integrity

```sql
PRAGMA integrity_check;
PRAGMA foreign_key_check;
```

- `integrity_check` must return `ok`; `foreign_key_check` must return no rows.

## V-07 Run outcomes and diagnostics (C-13)

```sql
SELECT r.run_id, r.outcome
FROM ingestion_run AS r
LEFT JOIN (SELECT run_id, MAX(severity = 'failure') AS has_failure
           FROM run_diagnostic
           GROUP BY run_id) AS d ON d.run_id = r.run_id
WHERE (r.outcome = 'failed') <> COALESCE(d.has_failure, 0);
```

- Lists failed runs without a `failure` diagnostic, and successful runs with one. One grouped pass over `run_diagnostic`; no index needed (INDEXING_STRATEGY 5).

## V-08 Statistics only from final gameweeks (C-14, D1)

```sql
SELECT DISTINCT f.season_id, f.gameweek_number
FROM player_match AS pm
JOIN fixture AS f ON f.fixture_id = pm.fixture_id
LEFT JOIN gameweek AS g
  ON g.season_id = f.season_id AND g.gameweek_number = f.gameweek_number
WHERE g.gameweek_number IS NULL
   OR g.is_finished = 0 OR g.is_data_checked = 0;
```

## V-09 Statistic catalogue matches the columns (C-9)

```sql
SELECT st.statistic_code
FROM statistic AS st
WHERE st.statistic_code NOT IN (SELECT name FROM pragma_table_info('player_match'))
   OR st.statistic_code NOT IN (SELECT name FROM pragma_table_info('player_past_season'));
```

- Confirms each seeded statistic has a column in both statistic tables. A test also compares `value_type` and `allows_negative` with each column's type and `CHECK` (RELATIONAL_SCHEMA 5.1).

---

# 5. Assumptions and open items

| Item | Status |
|---|---|
| Name search matched in C8 or C5 with Unicode case-folding; accent handling not decided | **[Assumption]** |
| Percentile populations computed by C5 once per dataset version | Follows from C5's role; caching is an implementation detail |
| Correction of changed final match rows | **[Open: OQ-04]**; V-03 rejects for now (I-1) |
| Precomputed similarity | **[Open: OQ-03]**; Q-03 serves on-demand similarity |
| Queries across several match seasons | **[Open: OQ-09]**; all queries take `:season_id` |

---

# 6. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft |
| 0.1.1 | 2026-12-17 | Review corrections: V-04 checks only the batch's seasons; Q-01 explains why `run_id` orders runs; V-03 restates the interim I-1 rejection with OQ-04 open |

---

**End of SQL_QUERIES v0.1.1**
