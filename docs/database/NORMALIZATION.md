# PL-Dashboard
## Normalization

**Version:** 0.1.2  
**Status:** Draft, for review  
**Related Documents:** RELATIONAL_SCHEMA.md (v0.2.1), ER_DIAGRAM.md (v0.2), SYSTEM_ARCHITECTURE.md (D5), DATA_SOURCE_ANALYSIS.md (14.1)  
**Phase:** 3 — Database Design and Implementation (ROADMAP.md section 5)

---

# 1. Purpose and method

This document lists each table's functional dependencies (FDs) and candidate keys, assesses each table against 1NF, 2NF, 3NF and BCNF, and justifies every deliberate redundancy.

- FDs come from the ER model, the approved decisions and the schema's constraints, not from sample data alone.
- `created_by_run` and `last_updated_by_run` depend on the whole primary key of their row. They are left out of the FD lists below.
- Notation: `A → B` means A determines B. **Bold** keys are primary keys.
- Deliberate redundancies are numbered **N-1 to N-8** (section 5). R-1 to R-14 still refer to the schema decisions in RELATIONAL_SCHEMA.md.

---

# 2. Summary

| Table | Candidate keys | Normal form | Deliberate exception |
|---|---|---|---|
| `provider`, `competition`, `club`, `player`, `schema_migration` | **The single key** | BCNF | — |
| `season` | **`season_id`**; (`competition_code`, `start_year`) | BCNF | `start_year` is derivable from the label (N-6 below) |
| `gameweek` | **(`season_id`, `gameweek_number`)** | BCNF | — |
| `position` | **`position_code`**; `sort_order` | BCNF | — |
| `statistic` | **`statistic_code`**; `sort_order` | BCNF | — |
| `statistic_availability` | **(`provider_code`, `season_id`, `statistic_code`)** | BCNF | — |
| `club_season` | **(`club_id`, `season_id`)** (all-key) | BCNF | Overlaps the club mapping (N-8) |
| `club_provider_mapping` | **(`provider_code`, `season_id`, `provider_club_id`)**; (`provider_code`, `season_id`, `club_id`); (`provider_code`, `season_id`, `provider_club_code`) | BCNF | — |
| `player_provider_mapping` | The same three patterns, for players | BCNF | — |
| `fixture` | **`fixture_id`** | BCNF | `UNIQUE (fixture_id, season_id)` is a superkey kept as an FK target (N-2) |
| `fixture_provider_mapping` | **(`provider_code`, `season_id`, `provider_fixture_id`)**; (`provider_code`, `fixture_id`), implied by the declared `UNIQUE (provider_code, season_id, fixture_id)` (section 3.2) | **3NF** (not BCNF) | `season_id` (N-2) |
| `player_season` | **(`player_id`, `season_id`)** | **2NF** (not 3NF), under the current FPL mapping | `availability` (N-4) |
| `lifecycle_transition` | **`transition_id`** | **2NF** (not 3NF) | `to_status` and `from_status` (N-3) |
| `player_match` | **(`player_id`, `fixture_id`)** | **1NF** (not 2NF) | `season_id` (N-1) |
| `player_past_season` | **(`player_id`, `season_id`)** | BCNF | — |
| `ingestion_run` | **`run_id`** | **2NF** (not 3NF) | `source_run_time_utc` (N-5) |
| `run_diagnostic` | **`diagnostic_id`** | **2NF** (not 3NF) | `difference` (N-7) |

Every exception is intentional, listed in section 5, and protected by a constraint or by the table being write-once.

---

# 3. Functional dependencies

## 3.1 Reference tables

| Table | FDs |
|---|---|
| `provider` | `provider_code → name` |
| `competition` | `competition_code → name` |
| `season` | `season_id → competition_code, start_year, granularity`; `competition_code, start_year → season_id` |
| `gameweek` | `season_id, gameweek_number → deadline_utc, is_finished, is_data_checked` |
| `position` | `position_code → label, sort_order`; `sort_order → position_code` |
| `statistic` | `statistic_code → label, unit, value_type, allows_negative, is_additive, sort_order`; `sort_order → statistic_code` |
| `statistic_availability` | `provider_code, season_id, statistic_code → is_recorded, evidence` |
| `schema_migration` | `version → name, applied_at_utc` |

## 3.2 Identity and mappings

| Table | FDs |
|---|---|
| `club` | `club_id → name, short_name` |
| `club_season` | None beyond the key (all-key table) |
| `club_provider_mapping` | `provider_code, season_id, provider_club_id → club_id, provider_club_code`; `provider_code, season_id, club_id → provider_club_id, provider_club_code`; `provider_code, season_id, provider_club_code → provider_club_id, club_id` |
| `player` | `player_id → first_name, last_name, display_name, birth_date` |
| `player_provider_mapping` | The same three patterns, with player columns |
| `fixture_provider_mapping` | `provider_code, season_id, provider_fixture_id → fixture_id, provider_fixture_code`; `provider_code, fixture_id → season_id, provider_fixture_id, provider_fixture_code`; **`fixture_id → season_id`** (from `fixture`, enforced by FK) |

`display_name` is not determined by the first and last names: FPL's display names are chosen separately (for example, a nickname).

**Why (`provider_code`, `fixture_id`) is a candidate key of `fixture_provider_mapping`:**
- The schema declares `UNIQUE (provider_code, season_id, fixture_id)`.
- `fixture_id` is the primary key of `fixture`, so it determines `season_id`, and the composite foreign key to `fixture (fixture_id, season_id)` makes every mapping row agree with it.
- So two rows with the same `provider_code` and `fixture_id` must also have the same `season_id`, and the declared constraint already forbids that. (`provider_code`, `fixture_id`) is therefore unique.
- It is minimal: `provider_code` alone repeats on every row, and `fixture_id` alone may repeat once another provider maps the same fixture.
- The declared three-column constraint is a superkey that contains it. It is declared with `season_id` to follow the (provider, season, …) pattern of the other mappings.


## 3.3 Players, fixtures and statistics

| Table | FDs |
|---|---|
| `player_season` | `player_id, season_id → club_id, position_code, lifecycle_status, availability, provider_status`; **`provider_status → availability`** only under the current provisional FPL mapping (`u` → `unavailable_to_league`, otherwise NULL), not as a provider-independent rule (see below) |
| `lifecycle_transition` | `transition_id → player_id, season_id, from_status, to_status, cause, provider_status, run_id`; **`cause → to_status`**; **`to_status → from_status`** (two values, and they must differ) |
| `fixture` | `fixture_id → season_id, gameweek_number, kickoff_utc, home_club_id, away_club_id, home_score, away_score` |
| `player_match` | `player_id, fixture_id → venue, the 26 statistics`; **`fixture_id → season_id`** (from `fixture`, enforced by FK) |
| `player_past_season` | `player_id, season_id → the 26 statistics` |

**Where `provider_status → availability` holds:**
- It is **not a provider-independent rule.** It holds for the stored data only because, in V1, every `provider_status` comes from FPL and is mapped by the current **provisional** FPL mapping (DATA_SOURCE_ANALYSIS 14.1).
- `player_season` has no provider column. Another provider could use the same status code with a different meaning, or the FPL mapping could be revised. In either case the FD would no longer hold.
- The 3NF assessment of `player_season` (section 4) therefore depends on that mapping.

## 3.4 Ingestion

| Table | FDs |
|---|---|
| `ingestion_run` | `run_id → every other column`; **`source_run_id → source_run_time_utc`** (the time is parsed from the ID) |
| `run_diagnostic` | `diagnostic_id → every other column`; **`expected_value, observed_value → difference`**, if `difference` is defined as observed minus expected |

---

# 4. Normal-form assessment

**1NF: all tables.**
- Every column holds one atomic value. There are no lists, embedded JSON or repeating groups.
- The 26 statistic columns are **not** a repeating group. Each is a different attribute with its own type and range (Q-2). The alternative, one row per statistic value, was rejected in the ER model because it loses typing.

**2NF: all tables except `player_match`.**
- Every table with a single-column key is in 2NF automatically.
- For composite keys, every non-key attribute depends on the whole key, with one exception: in `player_match`, `season_id` depends on `fixture_id` alone (N-1).

**3NF: all tables except `player_season`, `lifecycle_transition`, `ingestion_run`, `run_diagnostic` and `player_match`.**
- Each has a non-key attribute that depends on another non-key attribute: N-4, N-3, N-5 and N-7 in section 5. For `player_season` (N-4) this depends on the current FPL mapping (section 3.3).
- `fixture_provider_mapping` is in 3NF despite `fixture_id → season_id`, because `season_id` is part of a candidate key (a prime attribute).

**BCNF: every 3NF table except `fixture_provider_mapping`.**
- Its `fixture_id → season_id` has a determinant that is not a superkey (N-2).
- The mapping tables with three candidate keys are in BCNF, because each of their FDs has a candidate key on the left.

---

# 5. Deliberate redundancy

| # | Redundancy | Why it is kept | Why it can't become inconsistent |
|---|---|---|---|
| **N-1** | **`player_match.season_id`** (`fixture_id → season_id`; violates 2NF) | **Enforces C-15 declaratively:** the composite FK (`player_id`, `season_id`) → `player_season` means a match row can only exist for a player registered in the fixture's season. Without the column this would need a trigger or C3 only. It also lets per-season queries filter without a join to `fixture` (INDEXING_STRATEGY.md). Approved as schema decision R-8 in RELATIONAL_SCHEMA. | The composite FK (`fixture_id`, `season_id`) → `fixture` forces it to equal the fixture's season. The table is write-once, so it can't drift after insert (schema decision R-10). A fixture's season can't change while rows reference it (`RESTRICT`). The season granularity trigger also checks it. |
| **N-2** | **`fixture_provider_mapping.season_id`** (`fixture_id → season_id`; 3NF, not BCNF), and the superkey `fixture (fixture_id, season_id)` that it references | Keeps every provider mapping keyed the same way, by (provider, season, provider ID) (D5, Q-10). Enforces C-8 declaratively. The superkey exists only so composite FKs can reference a fixture together with its season. | Composite FK to `fixture (fixture_id, season_id)`; write-once table |
| **N-3** | **`lifecycle_transition.from_status` and `to_status`** (`cause → to_status → from_status`) | Each transition row reads on its own for audit (AC-126, AC-131) without a lookup table for two values | Table `CHECK`s tie `to_status` to `cause` and require `from_status ≠ to_status` (C-11); write-once |
| **N-4** | **`player_season.availability`** beside `provider_status` (`provider_status → availability` under the current provisional FPL mapping only; section 3.3) | **Provider-neutral access:** C8 and the API read `availability` without knowing FPL status codes (NFR-17, API_DESIGN 4.3). `provider_status` must be kept as received (DATA_SOURCE_ANALYSIS 14.1). The mapping is **provisional and provider-specific**, so the stored value records the interpretation applied at ingestion time. Deriving it at read time would put FPL knowledge in C8. | Both are written together by C3 from the same mapping in C1. `CHECK`: availability is NULL or the single approved value, and requires `inactive`. If the mapping changes, re-deriving stored rows would be an explicit migration. |
| **N-5** | **`ingestion_run.source_run_time_utc`** (parsed from `source_run_id`) | Run ordering must compare parsed times, not ID strings (I-6). Storing the normalised fixed-width time makes ordering a plain comparison. | Written once per run, by the same code path that parses the ID. `source_run_id` is kept for traceability to the archive. |
| **N-6** | **`season.start_year`** (derivable from `season_id`) | Supports the unique key (`competition_code`, `start_year`) and numeric ordering | `CHECK`s require it to match the label. Not a normal-form violation, because `season_id` is a key. |
| **N-7** | **`run_diagnostic.difference`** | Records the difference exactly as C3 computed it when it raised the diagnostic (D1.7), so the audit doesn't depend on recalculation | Append-only diagnostic rows. Whether `difference` is always observed minus expected is settled with the C5 per-90 tolerances (SYSTEM_ARCHITECTURE 13). |
| **N-8** | **`club_season` and `club_provider_mapping`** both contain (club, season) pairs | **They record different facts.**<ul><li>`club_season` records **participation**: the club takes part in the competition that season, whatever the source. It is what player seasons and fixtures reference (C-1, C-2).</li><li>`club_provider_mapping` records **identification**: how one provider refers to that club in that season.</li><li>A participating club has zero or more mappings, at most one per provider. A mapping requires participation (C-16), not the other way round.</li><li>In V1 both come from FPL, so every `club_season` row has exactly one mapping and the pairs coincide. With a second provider, or a club one provider doesn't cover, they would differ.</li></ul>The overlap is an inclusion dependency (every mapped pair participates), not a functional dependency inside either table. | Composite FK from the mapping to `club_season` (C-16); both write-once |

---

# 6. Redundancy avoided on purpose

| Not stored | Reason |
|---|---|
| The player's club in each match | Derived from the fixture and `venue` (Q-5, `player_match_club` view). Storing it would add `fixture_id, venue → club_id` inside `player_match`. |
| Fixture result flags (`finished`) | Implied by the scores and the gameweek's finality (ER E13) |
| Per-90 values, percentiles, trends, similarity results | Derived by C5 and C6 (ER principle 6) |
| Event-live statistics | Duplicates of match rows (D6) |
| Earlier snapshots of names, clubs and statuses | Current values only (Q-6) |
| FPL season-to-date totals | Equal to the sum of match rows (DATA_SOURCE_ANALYSIS 14); used only for the D1.7 check before storage |

---

# 7. Notes

- **A possible extra key, not declared:** in a league season, each ordered pair of clubs meets once, so (`season_id`, `home_club_id`, `away_club_id`) would be unique in `fixture`. It isn't declared, because no requirement depends on it and it wouldn't hold for other competition formats (NFR-21). It can be reconsidered in INDEXING_STRATEGY.md.
- **Season key for future competitions:** with a second competition, `season_id` alone would no longer be a key (ER assumption 1). That would be a schema migration, not a normal-form issue today.
- No open question is affected. OQ-03, OQ-04, OQ-08 and OQ-09 stay open.

---

# 8. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft |
| 0.1.1 | 2026-12-17 | Restored `position.sort_order` as a candidate key (it is declared `UNIQUE` inline) |
| 0.1.2 | 2026-12-17 | Review clarifications: `provider_status → availability` holds only under the current FPL mapping (3.3, 4, N-4); why (`provider_code`, `fixture_id`) is a candidate key (3.2); participation versus identification in N-8 |

---

**End of NORMALIZATION v0.1.2**
