# PL-Dashboard
## Entity–Relationship Model

**Version:** 0.2  
**Status:** Draft, for review  
**Related Documents:** SYSTEM_ARCHITECTURE.md (D1–D6), DATA_FLOW.md, TECH_STACK_DECISIONS.md (T-2, T-3), ADR-0001, ADR-0002, API_DESIGN.md, DATA_DICTIONARY.md, DATA_SOURCE_ANALYSIS.md, REQUIREMENTS.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Phase:** 3 — Database Design and Implementation (ROADMAP.md section 5)

---

# 1. Purpose and scope

This document defines the **conceptual and logical data model** of the store of record (C4): its entities, attributes, relationships, cardinalities, keys and constraints.

**It does not cover:**
- physical tables, SQL types and DDL (RELATIONAL_SCHEMA.md);
- functional dependencies and normal forms (NORMALIZATION.md);
- indexes (INDEXING_STRATEGY.md);
- queries (SQL_QUERIES.md);
- migrations or code.

**Labels:**

| Label | Meaning |
|---|---|
| **[Approved: ID]** | Decided. Q-1 to Q-12 were approved on 2026-12-17 (section 11.1); D1–D6 are in SYSTEM_ARCHITECTURE 11. |
| **[Assumption]** | A modelling choice made here that follows from approved decisions but has not been separately approved. Open to change in review. |
| **[Open: ID]** | Not decided by this model |
| **[Observed]** | A fact from the archived run `20261216T154842Z` |

---

# 2. Modelling principles

1. **Provider-neutral.** Entities describe football data, not FPL responses. Provider identifiers appear only in mapping entities (D5, NFR-17, NFR-19).
2. **Internal keys for provider-identified things.** Player, Club and Fixture have integer internal keys. Provider IDs are mapped per provider and season, never used as internal keys **[Approved: Q-3, Q-10, D5]**.
3. **History is kept.** Match rows and past-season totals are added, never overwritten (FR-50, BR-07, DATA_FLOW 7.1). Lifecycle changes are recorded as transitions.
4. **Missing, zero and not recorded stay distinct** (NFR-12, BR-06; section 7).
5. **Current values only for reference data**, plus lifecycle history and the club for each match, derived **[Approved: Q-6]**.
6. **Nothing derived is stored.** No per-90 values, percentiles, trends, similarity results or C5 metrics. These belong to C5 and C6, and their storage depends on OQ-03 and OQ-08.
7. **No event-live data is stored** **[Approved: D6]**.

---

# 3. Conceptual model

## 3.1 Entities

| # | Entity | Meaning |
|---|---|---|
| E1 | **Provider** | A data provider. FPL in V1. |
| E2 | **Competition** | A league. One record (EPL) in V1 **[Approved: Q-8]**. |
| E3 | **Season** | A season of a competition, for example 2026/27 |
| E4 | **Gameweek** | A numbered round within a season, with its finality state |
| E5 | **Position** | GKP, DEF, MID or FWD (FR-22) |
| E6 | **Club** | A football club, with an internal key |
| E7 | **Club provider mapping** | Links a provider's club ID in one season to a Club **[Approved: Q-3]** |
| E8 | **Club season** | A club taking part in a season |
| E9 | **Player** | A footballer, with an internal key **[Approved: D5]** |
| E10 | **Player provider mapping** | Links a provider's player ID in one season to a Player **[Approved: D5]** |
| E11 | **Player season** | A player registered in a season: current club, position, availability, original provider status and lifecycle status |
| E12 | **Lifecycle transition** | A change between active and inactive, with its cause and run (AC-125, AC-131) |
| E13 | **Fixture** | A match between two clubs in a season |
| E14 | **Fixture provider mapping** | Links a provider's fixture ID in one season to a Fixture **[Approved: Q-10]** |
| E15 | **Player match** | One player's statistics in one fixture (current season onwards) |
| E16 | **Player past season** | One player's season totals for 2025/26 and earlier |
| E17 | **Statistic** | The catalogue of stored statistics (the 26) |
| E18 | **Statistic availability** | Whether a provider recorded a statistic in a season **[Approved: Q-1]** |
| E19 | **Ingestion run** | One ingestion attempt and its outcome (FR-61, FR-62, FR-68) |
| E20 | **Run diagnostic** | One structured warning, error or failure detail of a run **[Approved: Q-11]** |

## 3.2 Conceptual diagram

Notation: `1` exactly one, `0..1` zero or one, `*` zero or more, `1..*` one or more.

```
Provider 1 ──── * Club provider mapping * ──── 1 Club 1 ──── * Club season * ──── 1 Season
   │  1                                          │                                 │ 1   │ 1
   │                                             │ 1                               │     │
   ├──── * Player provider mapping * ── 1 Player │                       *  Gameweek     │
   │                                     │ 1     │                          │ 0..1       │
   ├──── * Fixture provider mapping      │       │                          │            │
   │            * │                      │       │ (home 1, away 1)         │ *          │
   │              1                      │       └──────────── * Fixture ───┘            │
   │           Fixture ◄─────────────────┼──────────────────────────┘ * ─────────────── 1┘
   │              │ 1                    │
   │              *                      │ 1
   │        Player match * ──────────────┤
   │                                     ├──── * Player season * ──── 1 Season
   │                                     │          │ 1    * ──── 1 Club season (current club)
   │                                     │          │      * ──── 1 Position
   │                                     │          *
   │                                     │   Lifecycle transition
   │                                     └──── * Player past season * ──── 1 Season
   │
   └──── * Statistic availability * ──── 1 Statistic ;  * ──── 1 Season

Competition 1 ──── * Season

Ingestion run 1 ──── * Run diagnostic
Ingestion run 1 ──── * (created_by_run / last_updated_by_run on data rows; run on Lifecycle transition)
```

## 3.3 Not modelled

| Excluded | Reason |
|---|---|
| Event-live data | D6 |
| FPL game fields: `total_points` (match, season to date and past season), `event_points`, prices, costs, transfers, `selected`, form, ranks, chips, phases, game settings, `modified` | D1 ("FPL game fields are not ingested"), Q-9 |
| A player's upcoming fixtures from element-summary | The schedule comes from Fixture (D1) |
| `fixtures[].stats` | Not authoritative (D1) |
| Per-90 values, percentiles, trends, C5 metrics | Computed by C5 (principle 6) |
| Similarity results, configuration versions | OQ-03, OQ-08 |
| Earlier snapshots of reference values | Q-6; recoverable from the raw archive |
| Shortlists | Browser only (BR-10, NFR-34) |
| The schema-version table | Technical table for migrations (ADR-0002), not part of the domain model |

**Q-9 check [Observed]:** bootstrap `total_points` (season to date) equals the sum of match-level `total_points` for all 683 players, and `history_past.total_points` is a season total. **All three are FPL scoring outputs and are not among the 26 statistics, so none of them is stored.** `bonus` and `bps` are among the 26 and are stored as provider statistics (Q-9).

---

# 4. Logical model: entities and attributes

Logical types: `integer`, `decimal`, `text`, `boolean`, `utc_datetime`, `date`. Physical SQLite types are chosen in RELATIONAL_SCHEMA.md.

**Columns used throughout:**
- **PK** primary key; **FK** foreign key; **UQ** unique; **NN** not null.
- `created_by_run` (FK → Ingestion run, NN): the run that inserted the row **[Approved: Q-4]**.
- `last_updated_by_run` (FK → Ingestion run, NN): the run that last changed the row. **Only on mutable rows** (Q-4). Equal to `created_by_run` until the row first changes.

## E1 Provider

| Attribute | Type | Rules |
|---|---|---|
| `provider_code` | text | **PK**, natural key, for example `FPL` **[Approved: Q-10]** |
| `name` | text | NN |

## E2 Competition

| Attribute | Type | Rules |
|---|---|---|
| `competition_code` | text | **PK**, natural key, `EPL` in V1 |
| `name` | text | NN |

## E3 Season

| Attribute | Type | Rules |
|---|---|---|
| `season_id` | text | **PK**, natural label in the form `YYYY/YY`, for example `2026/27` **[Approved: Q-10]** |
| `competition_code` | text | FK → Competition, NN |
| `start_year` | integer | NN; UQ with `competition_code`; must match the label |
| `granularity` | text | NN; `match` (2026/27 onwards) or `season` (2025/26 and earlier; REQUIREMENTS 6.3) |

- **[Assumption]** A season label identifies one season of one competition, which is sufficient while V1 has one competition. If a second competition is added (NFR-21), the season key would need to include the competition. That would be a migration.
- **[Assumption]** Earlier seasons that appear only in past-season totals also get Season records (granularity `season`).

## E4 Gameweek

| Attribute | Type | Rules |
|---|---|---|
| `season_id` | text | **PK part**, FK → Season |
| `gameweek_number` | integer | **PK part**, 1–38 for the EPL |
| `deadline_utc` | utc_datetime | NN |
| `is_finished` | boolean | NN |
| `is_data_checked` | boolean | NN |
| `created_by_run`, `last_updated_by_run` | | Mutable (state changes over the season) |

**Finality [Approved: D1]:** statistics and results are accepted for a gameweek only when **both** `is_finished` and `is_data_checked` are true. The model does **not** assume that `is_data_checked` implies `is_finished`: no document establishes this as a provider rule, so there is no database constraint linking the two. [Observed] No gameweek in the archived run is `data_checked` without being `finished`, but that is one run, not proof.

## E5 Position

| Attribute | Type | Rules |
|---|---|---|
| `position_code` | text | **PK**: `GKP`, `DEF`, `MID`, `FWD` |
| `label` | text | NN |
| `sort_order` | integer | NN, UQ |

## E6 Club

| Attribute | Type | Rules |
|---|---|---|
| `club_id` | integer | **PK**, internal surrogate, never reused **[Approved: Q-3, Q-10]** |
| `name`, `short_name` | text | NN. Current values only (Q-6). |
| `created_by_run`, `last_updated_by_run` | | Mutable |

## E7 Club provider mapping **[Approved: Q-3]**

| Attribute | Type | Rules |
|---|---|---|
| `provider_code` | text | **PK part**, FK → Provider |
| `season_id` | text | **PK part**, FK → Season |
| `provider_club_id` | text | **PK part**. For FPL, `teams.id`. |
| `club_id` | integer | NN. **FK (`club_id`, `season_id`) → Club season**: a club is mapped for a season only if it takes part in that season. **UQ (`provider_code`, `season_id`, `club_id`)**: a club maps once per provider and season. |
| `provider_club_code` | text | The matching attribute. For FPL, `teams.code`. **Not guaranteed identity.** **UQ (`provider_code`, `season_id`, `provider_club_code`)**. |
| `created_by_run` | | Immutable |

**Matching rule (mirrors D5):** a provider club ID seen for the first time in a season links to an existing Club only on a **unique, uncontradicted** `provider_club_code` match. Otherwise a new Club is created. **Ambiguous matches are not merged**: they are identity failures and reject the run (I-2).

## E8 Club season

| Attribute | Type | Rules |
|---|---|---|
| `club_id` | integer | **PK part**, FK → Club |
| `season_id` | text | **PK part**, FK → Season |
| `created_by_run` | | Immutable |

## E9 Player **[Approved: D5]**

| Attribute | Type | Rules |
|---|---|---|
| `player_id` | integer | **PK**, internal surrogate, never reused, never derived from provider values |
| `first_name`, `last_name` | text | NN |
| `display_name` | text | NN |
| `birth_date` | date | **Nullable**: missing for 14 of 683 players [Observed]. Shown as `missing` (FR-18). |
| `created_by_run`, `last_updated_by_run` | | Mutable (current values, Q-6) |

## E10 Player provider mapping **[Approved: D5]**

| Attribute | Type | Rules |
|---|---|---|
| `provider_code` | text | **PK part**, FK → Provider |
| `season_id` | text | **PK part**, FK → Season |
| `provider_player_id` | text | **PK part**. For FPL, `elements.id`. |
| `player_id` | integer | FK → Player, NN. **UQ (`provider_code`, `season_id`, `player_id`)**. |
| `provider_player_code` | text | The cross-season matching attribute. For FPL, `code`. NN for FPL. **UQ (`provider_code`, `season_id`, `provider_player_code`)**: two players in one season sharing a code is an ambiguity (D5.4). |
| `created_by_run` | | Immutable |

Mappings are never deleted (D5.6).

## E11 Player season

| Attribute | Type | Rules |
|---|---|---|
| `player_id` | integer | **PK part**, FK → Player |
| `season_id` | text | **PK part**, FK → Season. **Uniqueness is (`player_id`, `season_id`)** |
| `club_id` | integer | NN; **FK (`club_id`, `season_id`) → Club season**, so the current club must be in that season |
| `position_code` | text | FK → Position, NN |
| `lifecycle_status` | text | NN; `active` or `inactive` (FR-69) |
| `availability` | text | **Nullable**: `unavailable_to_league` or NULL (API_DESIGN 4.3) |
| `provider_status` | text | The original provider status as received, kept beside the lifecycle status (DATA_SOURCE_ANALYSIS 14.1). Not exposed by the API. |
| `created_by_run`, `last_updated_by_run` | | Mutable |

- Exists for seasons with match-level data (2026/27 onwards). Past-season totals have no club or position in the source.
- **[Open: OQ-09]** What happens to Player season records at rollover.

## E12 Lifecycle transition

| Attribute | Type | Rules |
|---|---|---|
| `transition_id` | integer | **PK** |
| `player_id`, `season_id` | | NN; **FK → Player season** |
| `from_status`, `to_status` | text | NN; `active` or `inactive`; must differ |
| `cause` | text | NN: `absent_from_complete_run`, `provider_unavailable` (AC-125) or `returned` (AC-131) |
| `provider_status` | text | The provider status that applied at the time, if any |
| `run_id` | integer | FK → Ingestion run, NN: the run that caused it |

Append-only. Never updated or deleted (AC-126, AC-131).

## E13 Fixture

| Attribute | Type | Rules |
|---|---|---|
| `fixture_id` | integer | **PK**, internal surrogate **[Approved: Q-10]** |
| `season_id` | text | FK → Season, NN |
| `gameweek_number` | integer | **Nullable** **[Approved: Q-7]**. When set, **FK (`season_id`, `gameweek_number`) → Gameweek**. |
| `kickoff_utc` | utc_datetime | **Nullable** **[Assumption]**: every fixture has one today [Observed], but a postponed match may not |
| `home_club_id`, `away_club_id` | integer | NN; each **FK (club, `season_id`) → Club season**; home ≠ away |
| `home_score`, `away_score` | integer | **Both NULL or both set** **[Approved: Q-7]**; ≥ 0. Set only when the result is accepted for a confirmed gameweek (D1.5). |
| `created_by_run`, `last_updated_by_run` | | Mutable (rescheduling; scores set once accepted) |

- Fixture finished flags are not stored. Whether a match has an accepted result is shown by its scores, and finality by its Gameweek **[Assumption]**.
- **[Open: OQ-04]** What happens if an accepted result later changes.

## E14 Fixture provider mapping **[Approved: Q-10]**

| Attribute | Type | Rules |
|---|---|---|
| `provider_code` | text | **PK part**, FK → Provider |
| `season_id` | text | **PK part**, FK → Season |
| `provider_fixture_id` | text | **PK part**. For FPL, `fixtures.id`. |
| `fixture_id` | integer | FK → Fixture, NN. **UQ (`provider_code`, `season_id`, `fixture_id`)**. |
| `provider_fixture_code` | text | Nullable. For FPL, `fixtures.code`. Informational. |
| `created_by_run` | | Immutable |

The mapping's `season_id` must equal the Fixture's `season_id`.

## E15 Player match

| Attribute | Type | Rules |
|---|---|---|
| `player_id` | integer | **PK part**, FK → Player |
| `fixture_id` | integer | **PK part**, FK → Fixture. **Uniqueness is (`player_id`, `fixture_id`)**, never (player, gameweek). |
| `venue` | text | NN; `home` or `away` **[Approved: Q-5]**. The player's club in the match is **derived**: the Fixture's home club if `home`, its away club if `away`. |
| 26 statistic columns | | Section 7 |
| `created_by_run` | | **Immutable** (a changed final match record rejects the run, I-1) |

- **Venue [Approved: Q-5]:**
  - **The database** constrains `venue` to `home` or `away`. That guarantees the derived club is one of the fixture's two clubs, and nothing more.
  - **C3** determines the venue from the provider data (for FPL, `was_home`) and validates that the provider's opponent is the fixture's other club (I-2, DATA_FLOW 6.2).
  - The `venue` check does **not** verify that the player belonged to that club. Player-club membership is not modelled per match; the club is derived.
- **Season membership [C3 validation]:** a Player match is stored only if the player has a Player season record for the fixture's season (C-15). The database cannot enforce this with a foreign key, because Player match holds no `season_id`; whether a trigger also enforces it is for RELATIONAL_SCHEMA.md.
- **[Assumption]** A Player match is stored only for a Fixture with an accepted result. This is enforced by C3 validation, because it crosses tables; whether a database trigger also enforces it is for RELATIONAL_SCHEMA.md.
- Zero-minute rows are stored (5,324 observed). They are real recorded zeros.

## E16 Player past season

| Attribute | Type | Rules |
|---|---|---|
| `player_id` | integer | **PK part**, FK → Player |
| `season_id` | text | **PK part**, FK → Season (granularity `season`) |
| 26 statistic columns | | Section 7. NULL where the statistic was not recorded for that season. |
| `created_by_run` | | **Immutable**: changed existing totals are not overwritten (DATA_FLOW 7.1); policy **[Open: OQ-04]** |

Attached to the player through the current season's mapping (D5.5). Never split into matches (REQUIREMENTS 6.3).

## E17 Statistic

| Attribute | Type | Rules |
|---|---|---|
| `statistic_code` | text | **PK**, internal name, for example `goals_scored` |
| `label`, `unit` | text | NN |
| `value_type` | text | NN: `integer` or `decimal` |
| `allows_negative` | boolean | NN. True only for `bps` [Observed minimum: −23 per match, −3 per season]. |
| `is_additive` | boolean | NN. Used by the D1.7 additive check. |

Holds the 26 stored statistics. C5's derived metrics are not listed here.

**The Statistic entity is metadata.** It documents each statistic's type, unit and allowed range for C1, C3, C5 and `/reference`. **Its rows do not control database constraints**: SQLite `CHECK` constraints cannot read another table. The physical schema states each statistic column's type and range explicitly (C-9).

## E18 Statistic availability **[Approved: Q-1]**

| Attribute | Type | Rules |
|---|---|---|
| `provider_code` | text | **PK part**, FK → Provider |
| `season_id` | text | **PK part**, FK → Season |
| `statistic_code` | text | **PK part**, FK → Statistic |
| `is_recorded` | boolean | NN. Whether the provider recorded this statistic **for that season**. Says nothing about whether an individual player has a value. |
| `evidence` | text | NN. A reference to the documented evidence (for example, ANALYTICAL_FEASIBILITY 4.5). |

**Provenance [Assumption]:** Statistic availability is **seeded reference data**, not ingested data. Its rows are written by versioned migrations (ADR-0002), each with its `evidence`, and **carry no run provenance** (no `created_by_run` or `last_updated_by_run`). The Q-4 provenance rule applies to rows written by ingestion runs, so it does not apply here. C1 applies the same documented boundaries when it reads the archive, and C3 checks that stored values agree with these rows (C-10). Changing a row means a new migration. This does not decide how analytics configuration is versioned **[Open: OQ-08]**.

**Required coverage (rule):**
- For **every (provider, season)** for which any Player match or Player past season row is stored from that provider, **all 26 statistics** must have an availability row. A row's provider is the provider of the ingestion run that created it.
- Coverage is checked before data is committed. **A missing availability row is an ingestion error that rejects the run.** It is never read as `not_recorded`, or as anything else.
- Availability describes **the season**, not a player. A `NULL` for one player in a season where the statistic **was** recorded is that player's `missing` value (section 7).

## E19 Ingestion run

| Attribute | Type | Rules |
|---|---|---|
| `run_id` | integer | **PK**. Identifies one ingestion **attempt**, successful or failed. |
| `provider_code` | text | FK → Provider, NN |
| `source_run_id` | text | NN. The archive's run ID. **Not unique**: re-ingesting the latest run is allowed (D3). |
| `source_run_time_utc` | utc_datetime | NN. The source run ID **parsed** as a UTC time, used for ordering (I-6). |
| `started_at_utc`, `finished_at_utc` | utc_datetime | `finished_at_utc` nullable while running |
| `outcome` | text | NN: `succeeded` or `failed` |
| `failure_category` | text | NN when `failed`, NULL when `succeeded`. One user-safe summary category for the run (API_DESIGN 5.1). When a run records more than one `failure` diagnostic, it is the category of the first one recorded **[Assumption]**. |
| `latest_final_season_id`, `latest_final_gameweek_number` | text, integer | **Both NULL or both set.** When set, **composite FK (`latest_final_season_id`, `latest_final_gameweek_number`) → Gameweek (`season_id`, `gameweek_number`)**. |

- Successful run records are written in the data commit. Failed run records are written outside it (SYSTEM_ARCHITECTURE 9).
- A failure when C4 is unavailable exists only in S4 logs (I-4).

**Dataset version and re-ingestion [Assumption]:**
- **`dataset_version` (API_DESIGN 4.1) is the `run_id` of the most recent `succeeded` run.** Only successful runs commit data, so only they become dataset versions.
- **Failed runs never become dataset versions.** Their `run_id` identifies an attempt, recorded for diagnostics and `/status`, and the committed dataset and its version are unchanged (AC-103).
- **Re-ingesting the latest successfully ingested archive run** (allowed by D3) creates a new `succeeded` run record with a new `run_id`. Every data row is unchanged, so **no row's `created_by_run` or `last_updated_by_run` changes**. The new `run_id` becomes the `dataset_version`, with identical data content. Clients that compare versions will simply refresh. The same applies to a newer run with identical data.
- This does not change D3 (older runs are refused) and does not decide OQ-04.

## E20 Run diagnostic **[Approved: Q-11]**

| Attribute | Type | Rules |
|---|---|---|
| `diagnostic_id` | integer | **PK** |
| `run_id` | integer | FK → Ingestion run, NN |
| `severity` | text | NN; one of: <br>• **`warning`**: recorded, does not block (per-90 mismatch, event-live difference, other consistency checks; D1.7, I-2, D6); <br>• **`error`**: one item-level finding that requires rejection (for example, an additive mismatch for one player, a changed final match record, an identity conflict); <br>• **`failure`**: a run-level reason the run stopped or was rejected (for example, incomplete run, integrity failure, commit failure). A failed run may have **several independent** `failure` diagnostics, and has **at least one**. |
| `kind` | text | NN, for example `per_90_mismatch`, `event_live_difference`, `additive_mismatch`, `changed_final_match`, `identity_conflict`, `incomplete_run` |
| `player_id` | integer | **Nullable** FK → Player |
| `fixture_id` | integer | **Nullable** FK → Fixture |
| `season_id` | text | **Nullable** FK → Season |
| `statistic_code` | text | **Nullable** FK → Statistic |
| `provider_reference` | text | Nullable. The provider's own ID, for entities that aren't in C4 (for example, a new player in a rejected run). |
| `expected_value`, `observed_value`, `difference` | decimal | Nullable (D1.7) |
| `message` | text | NN. A short description. No stack traces or paths. |

A successful run may have warnings only. A failed run has at least one failure, and may also have warnings and errors.

---

# 5. Relationships and cardinalities

| # | Relationship | Cardinality | Participation |
|---|---|---|---|
| R1 | Competition has Seasons | 1 : * | A season belongs to exactly one competition |
| R2 | Season has Gameweeks | 1 : * | |
| R3 | Club takes part in Seasons (Club season) | * : * | |
| R4 | Provider maps clubs per season (Club provider mapping) | Provider 1 : *; Club season 1 : * | One mapping per club, provider and season; the club must take part in that season (C-16) |
| R5 | Provider maps players per season (Player provider mapping) | Provider 1 : *; Player 1 : * | One mapping per player, provider and season |
| R6 | Provider maps fixtures per season (Fixture provider mapping) | Provider 1 : *; Fixture 1 : * | One mapping per fixture and provider |
| R7 | Player is registered in Seasons (Player season) | * : *, unique per (player, season) | A Player season has exactly one current Club season and one Position |
| R8 | Player season has Lifecycle transitions | 1 : * | Append-only |
| R9 | Fixture is in a Season | * : 1 | |
| R10 | Fixture is in a Gameweek | * : 0..1 | Nullable (Q-7) |
| R11 | Fixture has a home Club season and an away Club season | * : 1, twice | Home ≠ away |
| R12 | Player plays in Fixtures (Player match) | * : *, unique per (player, fixture) | The club is derived from venue (Q-5) |
| R13 | Player has Past seasons | * : *, unique per (player, season) | |
| R14 | Statistic availability, per Provider, Season and Statistic | Unique per triple | Season-level, not player-level (Q-1) |
| R15 | Ingestion run has Run diagnostics | 1 : * | |
| R16 | Ingestion run created or last updated data rows; caused Lifecycle transitions | 1 : * | Q-4 |

---

# 6. Key rules

| Rule | Source |
|---|---|
| Player, Club and Fixture use integer internal keys that are never reused and never derived from provider values | Q-10, D5, Q-3 |
| Provider IDs are unique per (provider, season, provider ID), held only in mapping entities | D5, Q-3, Q-10 |
| A matching attribute (`code`) is unique per (provider, season), so two entities sharing one in a season cannot both be stored. That case is an ambiguity, which rejects the run. | D5.4, Q-3 |
| An entity maps at most once per provider and season | D5, Q-3 |
| Small fixed reference data uses natural keys: provider code, competition code, season label, position code, statistic code | Q-10 |
| Gameweek is identified by (season, number) | Assumption |
| Player season: unique (`player_id`, `season_id`) | Approved |
| Player match: unique (`player_id`, `fixture_id`) | Approved |
| Player past season: unique (`player_id`, `season_id`) | Approved (Q-2) |
| Statistic availability: unique (`provider_code`, `season_id`, `statistic_code`) | Q-1 |
| Keys and mappings are never deleted | D5.6 |

---

# 7. Statistic representation (Q-1, Q-2, Q-9)

**[Approved: Q-2]** Player match and Player past season each hold **one typed column per statistic**, in separate tables.

**The 26 stored statistics [Approved: Q-9]:**

| Value type | Statistics |
|---|---|
| integer, ≥ 0 | `minutes`, `goals_scored`, `assists`, `clean_sheets`, `goals_conceded`, `own_goals`, `penalties_saved`, `penalties_missed`, `yellow_cards`, `red_cards`, `saves`, `bonus`, `clearances_blocks_interceptions`, `recoveries`, `tackles`, `defensive_contribution`, `starts` |
| integer, can be negative | `bps` |
| decimal, ≥ 0 (sent by FPL as text, converted by C1) | `influence`, `creativity`, `threat`, `ict_index`, `expected_goals`, `expected_assists`, `expected_goal_involvements`, `expected_goals_conceded` |

- **Per match:** `starts` is 0 or 1 **[Assumption, from observed values]**.
- **How each API state is stored [Approved: Q-1]:**

| API state (API_DESIGN 4.2) | Stored as |
|---|---|
| `recorded` (including 0) | A value |
| `not_recorded` | `NULL`, **and** Statistic availability says `is_recorded = false` for that provider and season |
| `missing` | `NULL`, **and** Statistic availability says `is_recorded = true` |
| `undefined` | Never stored. Computed by C5 (for example, per-90 with 0 minutes). |

- C1 sets past-season values to `NULL` where the statistic was not recorded, based on documented evidence (DATA_FLOW 4.5). It doesn't use FPL's zeros.
- Statistic names in C4 are internal names. They currently match FPL's field names, but the API never exposes provider names, and a future provider maps to these names in its own adapter.

---

# 8. Cross-entity constraints

| # | Constraint | Enforced by |
|---|---|---|
| C-1 | Player season's club is in that season (composite FK to Club season) | Database |
| C-2 | Fixture's clubs are in its season and differ | Database (composite FKs, check) |
| C-3 | Fixture's gameweek, when set, is in its season (composite FK) | Database |
| C-4 | Fixture scores: both NULL or both set; ≥ 0 | Database (check) |
| C-5 | Player match `venue` is `home` or `away`. This only ensures the derived club is one of the fixture's two clubs. | Database (check) |
| C-6 | C3 determines the venue from provider data and validates that the provider's opponent is the fixture's other club. It does not imply player-club membership. | C3 validation (I-2) |
| C-7 | Player match only for a fixture with an accepted result | C3 validation; trigger to be decided in RELATIONAL_SCHEMA.md |
| C-8 | Fixture provider mapping season = Fixture season | C3 validation; enforced in the database if practical |
| C-9 | Each statistic column's type and allowed range (for example, ≥ 0, and `starts` 0 or 1 per match) is **written explicitly** for that column in the physical schema. The Statistic catalogue documents the same rules but does not drive the checks. Triggers or C3 validation are used only where a column-level check is not enough. Tests check that the catalogue and the schema agree. | Database (explicit column checks); triggers or C3 only where necessary |
| C-10 | `NULL` statistic values only where availability or source data justify it; availability coverage is complete (E18) | C3 validation (rejects the run) |
| C-11 | Lifecycle transition changes status, and its cause matches the transition | Database (check) + C3 |
| C-12 | Run `failure_category` is set exactly when the outcome is `failed` | Database (check) |
| C-13 | A failed run has **at least one** `failure` diagnostic; a successful run has none | C3 |
| C-14 | Statistics and results are accepted only for gameweeks with both `is_finished` and `is_data_checked` true. No database constraint links the two flags. | C3 validation (D1) |
| C-15 | A Player match's player has a Player season for the fixture's season | C3 validation; trigger to be decided in RELATIONAL_SCHEMA.md |
| C-16 | A Club provider mapping's club takes part in that season (composite FK to Club season) | Database |
| C-17 | Run `latest_final_season_id` and `latest_final_gameweek_number` are both NULL or both set, and refer to a Gameweek (composite FK) | Database |

Which constraints SQLite can enforce directly (`CHECK`, composite foreign keys), and which need triggers or C3 validation, is settled in RELATIONAL_SCHEMA.md.

---

# 9. Run provenance (Q-4)

| Entity | `created_by_run` | `last_updated_by_run` | Why |
|---|---|---|---|
| Gameweek, Club, Player, Player season, Fixture | ✓ | ✓ | Mutable current values |
| Player match, Player past season | ✓ | — | Not overwritten (I-1, DATA_FLOW 7.1) |
| Mappings, Club season | ✓ | — | Immutable |
| Lifecycle transition | `run_id` | — | Append-only |
| Statistic availability | — | — | Seeded reference data written by migrations, outside ingestion provenance (E18). Versioning of analytics configuration stays **[Open: OQ-08]**. |

**This records which run did what. It does not decide OQ-04's correction policy.**

---

# 10. SQLite implications (Q-12)

- **`STRICT` tables** need **SQLite 3.37.0 or later** (released 2021-11-27). [Observed] The local Python links SQLite 3.50.4. The migration runner should check the version and stop with a clear message if it is older.
- **Foreign keys** are off by default in SQLite. Every connection must enable them, and this must be tested (ADR-0002).
- **WAL mode:**
  - lets readers (C8, C5, T1) keep seeing the last commit while ingestion writes (DATA_FLOW D-5);
  - the database file must be on a **local disk**, never a network share, because WAL relies on shared memory between processes on the same machine. This fits ADR-0005 (local only).
  - WAL creates `-wal` and `-shm` files beside the database. They belong with it: kept together when copying, and kept out of git with the database (BR-11).
- `STRICT` tables don't allow logical types such as `date` or `boolean` directly. How these are physically represented, with checks, is set in RELATIONAL_SCHEMA.md.

---

# 11. Decisions, assumptions and open questions

## 11.1 Approved (2026-12-17)

| ID | Decision |
|---|---|
| Q-1 | Statistic availability keyed by (provider, season, statistic): whether the statistic was recorded that season, based on documented evidence. NULL + not recorded = `not_recorded`; NULL otherwise = `missing`. |
| Q-2 | Wide typed columns; separate Player match and Player past season |
| Q-3 | Internal club key with a provider mapping; FPL `teams.code` is a matching attribute only; ambiguous matches are not merged |
| Q-4 | `created_by_run` on all data rows; `last_updated_by_run` on mutable rows. Doesn't settle OQ-04. |
| Q-5 | Store `venue`; the club is derived from the fixture |
| Q-6 | Current reference values only, plus lifecycle history and the derived club for each match |
| Q-7 | Fixture gameweek nullable; scores both NULL or both set |
| Q-8 | Competition included, one EPL record |
| Q-9 | The 26 shared statistics stored; FPL points and game-management fields not stored |
| Q-10 | Integer internal keys for Player, Club and Fixture; provider and season-scoped mappings for all three |
| Q-11 | Diagnostics as structured child rows of Ingestion run, with nullable references and `warning` / `error` / `failure` severities |
| Q-12 | `STRICT` tables, foreign keys on every connection, WAL mode |

## 11.2 Assumptions made here (for review)

1. The season label is the Season key while V1 has one competition (E3).
2. Past seasons get Season records with granularity `season` (E3).
3. Gameweek is keyed by (season, number) (E4). There is no assumption that `is_data_checked` implies `is_finished`; acceptance requires both (C-14).
4. Fixture `kickoff_utc` is nullable; fixture finished flags are not stored (E13).
5. Player match exists only for fixtures with an accepted result (E15, C-7).
6. Per match, `starts` is 0 or 1 (section 7).
7. Statistic availability is seeded reference data written by migrations, without run provenance (E18).
8. With several `failure` diagnostics, the run's `failure_category` is the first one recorded (E19).
9. `dataset_version` is the `run_id` of the most recent successful run; re-ingesting the latest run creates a new version with identical data (E19).

## 11.3 Open questions (not resolved by this model)

| ID | Question | Effect on the model |
|---|---|---|
| OQ-03 | Precomputed or on-request similarity | No similarity tables. Precomputing would add tables by migration. |
| OQ-04 | Correction policy | Match rows and past totals are immutable for now; provenance (Q-4) keeps options open |
| OQ-08 | Configuration and metric versioning | No version tables; Statistic availability versioning also falls here |
| OQ-09 | Season rollover | How Player season, mappings and lifecycle carry over is not modelled |
| — | A second competition (NFR-21) | Would change the Season key (assumption 1) |
| — | Physical types, triggers, enforcement split | RELATIONAL_SCHEMA.md |

---

# 12. Traceability

| Requirement | Entities |
|---|---|
| FR-01–FR-10, FR-29 | Player, Player season, Club, Position, Player match |
| FR-11–FR-19, NFR-12, BR-06 | Player, Player season, Player match, Statistic, Statistic availability |
| FR-22, BR-05 | Position |
| FR-45–FR-50, BR-07 | Player match, Player past season, Season |
| FR-59, FR-69, AC-125, AC-126, AC-131 | Player season, Lifecycle transition |
| FR-61, FR-62, FR-68, AC-104, AC-107–AC-109, AC-123, AC-124 | Ingestion run, Run diagnostic |
| FR-64, AC-098 | Keys and uniqueness rules (section 6) |
| NFR-09, NFR-10, NFR-11 | Keys, foreign keys, sections 6 and 8 |
| NFR-17, NFR-19, AC-110, AC-111 | Provider, mapping entities |
| NFR-20 | Wide statistics columns; additions by migration |
| NFR-21 | Competition (assumption 1) |

---

# 13. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft, applying Q-1 to Q-12 |
| 0.2 | 2026-12-17 | Review revisions: several failure diagnostics allowed, at least one required (E20, C-13); explicit statistic column checks, catalogue as metadata (E17, C-9); availability as seeded reference data with required coverage (E18, C-10); dataset version and re-ingestion (E19); no `data_checked` ⇒ `finished` constraint (E4, C-14); venue vs C3 validation (E15, C-5, C-6); club mapping requires a Club season (E7, C-16); Player match season membership (C-15); explicit composite FK for the latest final gameweek (E19, C-17). |

---

**End of ER_DIAGRAM v0.2**
