# PL-Dashboard
## Validation Rules

**Version:** 0.2  
**Status:** Draft. Describes the implemented and tested behaviour. The implementation choices in section 4 were approved on 2026-12-17.  
**Related Documents:** DATA_FLOW.md (sections 5–7), SYSTEM_ARCHITECTURE.md (D1–D6, I-1 to I-7), RELATIONAL_SCHEMA.md (5.2, 8.1), INGESTION_PIPELINE.md  
**Phase:** 4 — Data Engineering and Ingestion Pipeline (ROADMAP.md section 6)

---

# 1. How to read this

Each rule is checked by C3 before anything is committed. This document adds **no new rules**: every row comes from DATA_FLOW or an approved decision, except those marked **[Implementation]**, which are listed in section 4 with their approval.

- **Reject:** the run is rolled back and recorded as `failed`. Item-level findings are `error` diagnostics, and the run also gets one run-level `failure` diagnostic (ER E20). The run's `failure_category` is the kind of its first `failure` (ER assumption 9).
- **Warning:** recorded in the run's diagnostics. Never blocks.
- **Test:** the test in `tests/ingestion/test_pipeline.py` (or `tests/database/`) that covers the rule.

---

# 2. Rules

## 2.1 Run gates

| ID | Rule | Severity | Kind | Source | Test |
|---|---|---|---|---|---|
| G-0 | Only one ingestion at a time. The write lock is taken with `BEGIN IMMEDIATE` at the start and held to the commit, with `busy_timeout` 0, so a competing ingestion gets `SQLITE_BUSY` at once and never waits to proceed afterwards **[Implementation]** | **Refused**: nothing recorded in C4, logged to S4 | — | I-3 | `test_gate0_refused_while_another_ingestion_runs` (including that it is refused in under a second) |
| G-1 | Run is not older than the latest successful run; run IDs compared as parsed UTC times | Reject | `run_order` | D3, I-6 | `test_gate1_older_run_rejected`, `test_run_ids_compared_as_times_not_text` |
| G-2 | Every manifest file present, decompresses and parses; SHA-256 of the body matches manifest and sidecar; v2 labels agree | Reject | `integrity_failure` | I-7, D2.2 | `test_gate2_checksum_mismatch`, `test_gate2_missing_file` |
| G-3 | Manifest `status` is `complete` and `failures` is empty | Reject | `incomplete_run` | D2.1 | `test_gate3_incomplete_run` |
| G-4 | Expected = captured = files present, for each category | Reject | `incomplete_run` | D2.3 | `test_gate3_incomplete_run` |
| G-5 | Exactly one `bootstrap-static` and one `fixtures` file | Reject | `incomplete_run` | D2.4, D2.5 | — (covered by G-4) |
| G-6 | No `provisional` file; `element_summary` not skipped | Reject | `provisional_data` / `incomplete_run` | D1.9, D2.8 | `test_gate3_provisional_file` |
| G-7 | An `event_live` skip only for a gameweek that is not both finished and data-checked | Reject | `incomplete_run` | D2.3 | — |
| G-8 | One event-live file for every final gameweek | Reject | `incomplete_run` | D2.6 | — |
| G-9 | One element-summary file for every bootstrap player | Reject | `incomplete_run` | D2.7 | — |
| G-10 | **v1 finality (D4):** manifest confirms `current_gameweek_data_checked`; bootstrap's current gameweek is finished and data-checked; manifest and bootstrap agree on the current gameweek | Reject | `finality_failure` | D4 | `test_d4_v1_finality_evidence_missing`, `test_d4_v1_finality_contradicted` |
| G-11 | **v2 finality:** every event-live and element-summary file labelled `final` | Reject | `finality_failure` | D1, DATA_FLOW 4.3 | `test_version_2_manifest_with_final_labels` |
| G-12 | Every history row's gameweek is finished and data-checked | Reject | `finality_failure` | D1.6 | `test_d1_6_history_row_in_unconfirmed_gameweek` |
| G-13 | Every response has the expected fields and types (strict) | Reject | `unexpected_structure` | SYSTEM_ARCHITECTURE 10 | `test_unexpected_structure` |
| G-14 | The run's season exists in C4 | Reject | `unexpected_structure` | OQ-09 (new seasons need a migration) | — |
| G-15 | An availability row exists for every statistic in every season the batch stores | Reject (`error`) | `missing_availability` | C-10, V-04 | `tests/database/test_queries.py::test_v04_reports_only_gaps_in_batch_seasons` |

## 2.2 Identity (DATA_FLOW 6.1)

| ID | Rule | Severity | Kind | Source | Test |
|---|---|---|---|---|---|
| I-a | Player IDs unique in bootstrap; club IDs and club codes unique in `teams` | Reject | `identity_conflict` | I-2 | `test_two_clubs_with_one_code_is_an_identity_conflict` |
| I-b | A player code used by only one ID in a run | Reject | `identity_conflict` | D5.4 | `test_duplicate_code_is_an_identity_conflict` |
| I-c | `history.element` equals the requested ID | Reject | `identity_conflict` | I-2 | — |
| I-d | Every event-live player exists in bootstrap | Reject | `identity_conflict` | I-2 | — |
| I-e | A mapped ID keeps its code | Reject | `identity_conflict` | D5 | — |
| I-f | A new ID links to an existing player only on a unique code match, and not if that player is already mapped this season | Reject if ambiguous | `identity_conflict` | D5 | — |
| I-g | A recorded birth date never changes to a different date. A missing birth date is not a conflict, and the stored one is kept. **[Implementation]** | Reject | `identity_conflict` | D5 | `test_conflicting_birth_date_rejected`, `test_missing_birth_date_is_not_a_conflict` |
| I-h | A new provider club ID links to an existing club only on a **unique** match of its code among the same provider's club mappings, and not if that club is already mapped in the run's season under another provider ID. Codes are identity evidence, not guaranteed identity: an ambiguous match is rejected, never merged. A mapped club ID keeps its code. **[Implementation]** | Reject if ambiguous | `identity_conflict` | D5 pattern, Q-10 | `test_club_code_already_mapped_this_season_is_not_merged` |

## 2.3 Structure and the venue contract (DATA_FLOW 6.2, RELATIONAL_SCHEMA 8.1)

| ID | Rule | Severity | Kind | Source | Test |
|---|---|---|---|---|---|
| S-a | Player's club is in `teams`; position is one of the four | Reject | `structural_failure` | I-2 | — |
| S-b | Fixture clubs are in `teams` and differ; fixture gameweek is in `events` | Reject | `structural_failure` | I-2, D2.5 | `test_fixture_with_the_same_club_twice_is_structural` |
| S-c | Every history fixture exists; `round` equals the fixture's gameweek | Reject | `structural_failure` | I-2 | `test_venue_contract[…round…]`, `[…fixture…]` |
| S-d | Opponent is the fixture's other club, by `was_home`; venue stored from `was_home` | Reject | `structural_failure` | I-2, C-6 | `test_venue_contract[…opponent_team…]` |
| S-e | History scores equal the fixture's accepted result | Reject | `structural_failure` | I-2 | `test_venue_contract[…team_h_score…]` |
| S-f | One history row per player and fixture | Reject | `structural_failure` | I-2 | — |
| S-g | A past-season value is 0 where `statistic_availability` says "not recorded" (it is then stored as NULL). The `error` diagnostic names the player (`provider_reference`), season (`season_id`), statistic (`statistic_code`) and supplied value (`observed_value`; expected 0). **[Implementation]** | Reject if non-zero | `structural_failure` | DATA_FLOW 4.5; migration 0003 | `test_not_recorded_values_stored_as_null`, `test_nonzero_value_where_not_recorded_rejects` |

## 2.4 Season totals (DATA_FLOW 6.4)

| ID | Rule | Severity | Kind | Source | Test |
|---|---|---|---|---|---|
| TOT-1 | For each player and each of the 26 statistics, the sum over match rows equals the bootstrap total. Decimal statistics are summed exactly from the source text. | Reject | `additive_mismatch` | D1.7, R-4 | `test_additive_mismatch`, `test_decimal_additive_check_is_exact` |

## 2.5 Changes to stored data (DATA_FLOW 7.1)

| ID | Rule | Severity | Kind | Source | Test |
|---|---|---|---|---|---|
| C-a | A stored final match row (venue or any statistic) changes | Reject | `changed_final_match` | **I-1** | `test_changed_final_match_row_rejected` |
| C-b | A stored past-season total changes | Reject | `changed_final_match` | **Interim, until OQ-04** (approved 2026-12-17) | `test_changed_past_season_total_rejected` |
| C-c | A stored fixture result (or the clubs of a fixture with a result) changes | Reject | `changed_final_match` | **Interim, until OQ-04** | `test_changed_fixture_result_rejected` |
| C-d | A stored match row is missing for a player still present | Reject | `changed_final_match` | **Interim, until OQ-04** | `test_missing_stored_match_row_rejected` |

OQ-04 stays open. These rules only detect and reject. They never apply a change, and the write-once triggers would refuse one anyway.

## 2.6 Diagnostics (warnings only; DATA_FLOW 6.7–6.8)

| ID | Rule | Kind | Source | Test |
|---|---|---|---|---|
| W-1 | Event-live statistics equal the player's history for that gameweek (history summed over the gameweek's fixtures) | `event_live_difference` | I-2, D6 | `test_event_live_difference_is_a_warning` |
| W-2 | `history_past[].element_code` equals the player's `code` (Unverified) | `consistency_difference` | DATA_FLOW 6.1 | — |
| W-3 | History kick-off time equals the fixture's | `consistency_difference` | DATA_FLOW 6.8 | — |
| — | **Not yet implemented:** per-90 comparison with FPL's `*_per_90` fields | `per_90_mismatch` | D1.7 | Deferred to C5 metric design (approved 2026-12-17) |
| W-4 | Each `fixtures[].stats` entry equals the player's history value for that fixture (FPL omits zero values, so only listed entries are compared) | `consistency_difference` | DATA_FLOW 6.8 | `test_fixture_stats_compared_with_history` |

## 2.7 Commit

| ID | Rule | Severity | Kind | Source | Test |
|---|---|---|---|---|---|
| T-a | Any database error while staging or writing rolls back the whole run | Reject | `commit_failure` | SYSTEM_ARCHITECTURE 10 | `test_commit_failure_rolls_back_everything` |
| T-b | A failed run has at least one `failure` diagnostic | — | — | C-13 | `test_every_failed_run_has_a_failure_diagnostic` |

---

# 3. Result on the archived run

The archived run `20261216T154842Z` passed every rule, with **no errors and no warnings**. This matches the Phase 1 observations: totals equal for all 683 players, event-live identical in all 9,950 pairs, and `element_code` equal in all 2,117 past-season rows, and all 10,570 `fixtures[].stats` entries equal to history.

---

# 4. Implementation choices (approved 2026-12-17)

| # | Choice | Approval |
|---|---|---|
| 1 | **S-g:** a non-zero past-season value where the provisional boundary says "not recorded" **rejects** the run, instead of being dropped or stored. Dropping it would lose data; storing it would contradict `statistic_availability`. | Approved. The diagnostic identifies the player, season, statistic and supplied value. A wrong boundary is corrected later through a migration. |
| 2 | **I-g:** a changed recorded birth date for an already-mapped player rejects, like a code match with a conflicting birth date (D5) | Approved. A missing incoming birth date keeps the stored value. |
| 3 | **Club matching (I-h):** follows the D5 pattern used for players (Q-10: clubs have season-scoped mappings) | Approved, with the clarification in I-h: codes are identity evidence, not guaranteed identity, and ambiguous matches are rejected rather than merged. |
| 4 | **G-0:** held by SQLite's write lock (`BEGIN IMMEDIATE`) from the first gate to the commit. One mechanism for I-3 and a consistent read of C4; readers are unaffected (WAL). | Approved, with the clarification that a competing ingestion is refused promptly: lock wait 0, `SQLITE_BUSY` becomes the refusal, logged to S4 only. |

---

# 5. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First version, written from the implemented and tested rules; W-4 (`fixtures[].stats`) added |
| 0.2 | 2026-12-17 | Section 4 choices approved. Clarifications reflected: S-g diagnostic fields; club IDs and codes unique in a run (I-a); club matching rule I-h; prompt G-0 refusal on `SQLITE_BUSY` |

---

**End of VALIDATION_RULES v0.2**
