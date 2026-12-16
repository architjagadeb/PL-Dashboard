# PL-Dashboard
## Data Dictionary — Fantasy Premier League API

**Version:** 0.1  
**Status:** Initial Draft  
**Related Documents:** DATA_SOURCE_ANALYSIS.md, ANALYTICAL_FEASIBILITY.md, REQUIREMENTS.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Observed:** 2026-12-16, season 2026/27, after gameweek 15

---

# 1. Conventions

This dictionary lists every field returned by the four FPL endpoints that V1 may use. Field names, types and row counts were read from live responses on the date above. FPL publishes no schema or changelog, so fields may be added, renamed or removed without notice (see DATA_SOURCE_ANALYSIS.md, section 6).

**Type.** The JSON type observed. "string (decimal)" means a number sent as a string, such as `"0.43"`. Ingestion must convert these to numbers. "(nullable)" means at least one row held `null`.

**Unit.**
- *count:* whole events.
- *minutes:* playing minutes.
- *xG / xA:* expected-goals units.
- *index:* a unitless FPL score.
- *FPL £0.1m:* fantasy price in tenths of a million pounds.
- *FPL points:* fantasy-game points.

**Used in V1.**
- *Y:* stored and used.
- *Display only:* stored and shown, never used in similarity or percentiles.
- *N:* not stored.
- *Optional:* may be stored for context.

## 1.1 Keys and identifiers

| Entity | Key to use | Why |
|---|---|---|
| Player | `elements.code` (also `history_past.element_code`) | `elements.id` is reassigned every season. `code` stays the same across seasons. |
| Player, cross-reference | `elements.opta_code` | Present for all 683 players. Allows a later join to other Opta-based providers (FR-66). |
| Club | `teams.code` | `teams.id` runs 1–20 and is reassigned each season as clubs are promoted and relegated. |
| Match | `fixtures.code` | `fixtures.id` is a per-season sequence. |
| Gameweek | (season, `events.id`) | Gameweek numbers repeat every season. |

## 1.2 Fields shared across endpoints

The 26 statistics in `bootstrap-static.element_stats` appear with the same names in `elements` (season to date), `history` (per match), `history_past` (per season) and `event/{gw}/live` (per gameweek). Their definitions are the same in every endpoint.

---

# 2. bootstrap-static/

One call returns the whole current-season snapshot (about 1.8 MB).


### 2.1 `elements` (bootstrap-static) — one row per player, season-to-date totals

683 rows on 2026-12-16 (GW15).

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `can_transact` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `can_select` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `chance_of_playing_next_round` | integer (nullable) | percent | Percent chance of playing next round (null if no news) | Optional |
| `chance_of_playing_this_round` | integer (nullable) | percent | Percent chance of playing (null if no news) | Optional |
| `code` | integer | id | Stable player code across seasons; use as the primary player key | Y (primary key) |
| `cost_change_event` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `cost_change_event_fall` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `cost_change_start` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `cost_change_start_fall` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `price_change_percent` | string (decimal) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `price_change_hourly_rate` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `price_change_projections` | array | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `price_change_locked_until` | string (nullable) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `price_change_calibrating` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `dreamteam_count` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `element_type` | integer | enum | Position: 1 GKP, 2 DEF, 3 MID, 4 FWD. Fixed for the season; no sub-positions | Y |
| `ep_next` | string (decimal) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `ep_this` | string (decimal) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `event_points` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `first_name` | string | text | First name | Y |
| `form` | string (decimal) | FPL points | FPL points per match over recent 30 days | N |
| `id` | integer | id | FPL player id for the current season. Not stable across seasons | Y |
| `in_dreamteam` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `news` | string | text | Injury or availability news text | Optional |
| `news_added` | string (nullable) | datetime | Timestamp of news | Optional |
| `now_cost` | integer | FPL £0.1m | FPL price in tenths of £m | N |
| `photo` | string | text | Photo file name (image rights not covered by data use) | N |
| `points_per_game` | string (decimal) | FPL points | FPL points per game | N |
| `removed` | boolean | boolean | Player removed from the game | Y (inactive flag) |
| `second_name` | string | text | Surname | Y |
| `selected_by_percent` | string (decimal) | percent | Share of FPL managers owning the player | N |
| `special` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `squad_number` | null | integer | Shirt number, often null | N |
| `status` | string | enum | Availability: a available, d doubtful, i injured, s suspended, u unavailable (often left club), n not available (e.g. on loan) | Y |
| `team` | integer | id | Current club, FK to teams.id | Y |
| `team_code` | integer | id | Stable club code, FK to teams.code | Y |
| `total_points` | integer | FPL points | FPL points | N |
| `transfers_in` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `transfers_in_event` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `transfers_out` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `transfers_out_event` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `value_form` | string (decimal) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `value_season` | string (decimal) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `web_name` | string | text | Display name. Not unique (21 duplicates observed) | Y |
| `known_name` | string | text | Known-as name, often empty | Y |
| `region` | integer (nullable) | id | Nationality as an FPL region id (lookup not published in bootstrap) | N |
| `team_join_date` | string (nullable) | date | Date the player joined the current club | Y |
| `birth_date` | string (nullable) | date | Date of birth (YYYY-MM-DD). Missing for 14 of 683 players | Y (age) |
| `has_temporary_code` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `opta_code` | string | id | Opta player identifier, e.g. "p154561" | Y (cross-reference) |
| `minutes` | integer | minutes | Minutes played | Y |
| `goals_scored` | integer | count | Goals scored | Y |
| `assists` | integer | count | Assists (FPL definition, includes some non-Opta assists such as won penalties) | Y |
| `clean_sheets` | integer | count | Clean sheets credited by FPL (player on pitch 60+ minutes, team conceded 0) | Y |
| `goals_conceded` | integer | count | Goals conceded by team while player on pitch | Y |
| `own_goals` | integer | count | Own goals | Y |
| `penalties_saved` | integer | count | Penalties saved | Y |
| `penalties_missed` | integer | count | Penalties missed | Y |
| `yellow_cards` | integer | count | Yellow cards | Y |
| `red_cards` | integer | count | Red cards | Y |
| `saves` | integer | count | Saves (goalkeepers) | Y |
| `bonus` | integer | FPL points | FPL bonus points awarded | N |
| `bps` | integer | index | FPL Bonus Points System score (proprietary composite) | Display only |
| `influence` | string (decimal) | index | FPL ICT Influence (proprietary composite) | Display only |
| `creativity` | string (decimal) | index | FPL ICT Creativity (proprietary composite) | Y, labelled as FPL index |
| `threat` | string (decimal) | index | FPL ICT Threat (proprietary composite) | Y, labelled as FPL index |
| `ict_index` | string (decimal) | index | FPL ICT Index (proprietary composite) | Baseline only (FR-67) |
| `clearances_blocks_interceptions` | integer | count | Clearances, blocks and interceptions (combined; not separable) | Y |
| `recoveries` | integer | count | Ball recoveries | Y |
| `tackles` | integer | count | Tackles | Y |
| `defensive_contribution` | integer | count | FPL defensive contribution. Definition differs by position: DEF = CBI + tackles; MID/FWD = CBI + tackles + recoveries; GKP = 0 | N (use components) |
| `starts` | integer | count | Matches started | Y |
| `expected_goals` | string (decimal) | xG | Expected goals (xG) | Y |
| `expected_assists` | string (decimal) | xA | Expected assists (xA) | Y |
| `expected_goal_involvements` | string (decimal) | xG | xG + xA | N (derivable) |
| `expected_goals_conceded` | string (decimal) | xG | Expected goals conceded by team while player on pitch | Y (GKP, DEF) |
| `corners_and_indirect_freekicks_order` | integer (nullable) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `corners_and_indirect_freekicks_text` | string | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `direct_freekicks_order` | integer (nullable) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `direct_freekicks_text` | string | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `penalties_order` | integer (nullable) | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `penalties_text` | string | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `scout_risks` | array | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `scout_news_link` | string | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `influence_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `influence_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `creativity_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `creativity_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `threat_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `threat_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `ict_index_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `ict_index_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `expected_goals_per_90` | integer/number | per 90 | FPL-supplied per-90 value of expected_goals | N (recompute; verified equal) |
| `saves_per_90` | integer/number | per 90 | FPL-supplied per-90 value of saves | N (recompute; verified equal) |
| `expected_assists_per_90` | integer/number | per 90 | FPL-supplied per-90 value of expected_assists | N (recompute; verified equal) |
| `expected_goal_involvements_per_90` | integer/number | per 90 | FPL-supplied per-90 value of expected_goal_involvements | N (recompute; verified equal) |
| `expected_goals_conceded_per_90` | integer/number | per 90 | FPL-supplied per-90 value of expected_goals_conceded | N (recompute; verified equal) |
| `goals_conceded_per_90` | integer/number | per 90 | FPL-supplied per-90 value of goals_conceded | N (recompute; verified equal) |
| `now_cost_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `now_cost_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `form_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `form_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `points_per_game_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `points_per_game_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `selected_rank` | integer | rank | FPL rank across all players (_type: within position) | N |
| `selected_rank_type` | integer | rank | FPL rank across all players (_type: within position) | N |
| `starts_per_90` | integer/number | per 90 | FPL-supplied per-90 value of starts | N (recompute; verified equal) |
| `clean_sheets_per_90` | integer/number | per 90 | FPL-supplied per-90 value of clean_sheets | N (recompute; verified equal) |
| `defensive_contribution_per_90` | integer/number | per 90 | FPL-supplied per-90 value of defensive_contribution | N (recompute; verified equal) |

### 2.2 `teams` (bootstrap-static)

20 rows.

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `code` | integer | id | Stable player code across seasons; use as the primary player key | Y (primary key) |
| `draw` | integer | count | Draws | N |
| `form` | null | FPL points | FPL points per match over recent 30 days | N |
| `id` | integer | id | FPL player id for the current season. Not stable across seasons | Y |
| `loss` | integer | count | Losses | N |
| `name` | string | text | Name | Y |
| `played` | integer | count | Matches played (may be 0 in bootstrap) | N (derive from fixtures) |
| `points` | integer | count | League points (may be 0) | N |
| `position` | integer | rank | League position | Display only |
| `short_name` | string | text | Three-letter code | Y |
| `strength` | null | index | FPL difficulty rating 1–5 | N |
| `team_division` | null | — | Division (null) | N |
| `unavailable` | boolean | boolean | Team flag | N |
| `win` | integer | count | Wins (may be 0 in bootstrap) | N |
| `link_url` | string | text | Club link | N |
| `strength_overall_home` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `strength_overall_away` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `strength_attack_home` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `strength_attack_away` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `strength_defence_home` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `strength_defence_away` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `pulse_id` | integer | id | Premier League "Pulse" id (cross-reference) | Optional |

### 2.3 `element_types` (bootstrap-static)

4 rows. Fields used: `id`, `singular_name_short`.

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `id` | integer | id | FPL player id for the current season. Not stable across seasons | Y |
| `plural_name` | string | text | Plural position name | Y |
| `plural_name_short` | string | text | Short plural | Y |
| `singular_name` | string | text | Position name | Y |
| `singular_name_short` | string | text | GKP/DEF/MID/FWD | Y |
| `squad_select` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `squad_min_select` | null | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `squad_max_select` | null | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `squad_min_play` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `squad_max_play` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `ui_shirt_specific` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `sub_positions_locked` | array | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `element_count` | integer | count | Players in position | Y (check) |

### 2.4 `events` (bootstrap-static) — gameweeks, selected fields

38 rows. The remaining fields describe the fantasy game (average scores, chip plays, most captained) and are not used.

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `id` | integer | id | FPL player id for the current season. Not stable across seasons | Y |
| `name` | string | text | Name | Y |
| `deadline_time` | string | datetime | FPL transfer deadline, UTC | Y (gameweek dates) |
| `finished` | boolean | boolean | Final result confirmed | Y |
| `data_checked` | boolean | boolean | FPL has confirmed final data for the gameweek | Y (ingest trigger) |
| `is_previous` | boolean | boolean | Previous gameweek | Y |
| `is_current` | boolean | boolean | Current gameweek | Y |
| `is_next` | boolean | boolean | Next gameweek | Y |
| `released` | boolean | boolean | Gameweek released | N |

---

# 3. element-summary/{id}/

One call per player (about 20 KB). It also returns `fixtures`, the player's remaining matches, which V1 does not need because `fixtures/` covers them.

### 3.1 `history` (element-summary/{id}) — one row per player per match, current season only

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `element` | integer | id | Player id (FK to elements.id) | Y |
| `fixture` | integer | id | Fixture id (FK to fixtures.id) | Y |
| `opponent_team` | integer | id | Opponent team id | Y |
| `total_points` | integer | FPL points | FPL points | N |
| `was_home` | boolean | boolean | Player's team at home | Y |
| `kickoff_time` | string | datetime | Kick-off time, UTC | Y |
| `team_h_score` | integer | count | Home score | Y |
| `team_a_score` | integer | count | Away score | Y |
| `round` | integer | gameweek | Gameweek number | Y |
| `modified` | boolean | boolean | Record changed after initial publication | Y (audit) |
| `minutes` | integer | minutes | Minutes played | Y |
| `goals_scored` | integer | count | Goals scored | Y |
| `assists` | integer | count | Assists (FPL definition, includes some non-Opta assists such as won penalties) | Y |
| `clean_sheets` | integer | count | Clean sheets credited by FPL (player on pitch 60+ minutes, team conceded 0) | Y |
| `goals_conceded` | integer | count | Goals conceded by team while player on pitch | Y |
| `own_goals` | integer | count | Own goals | Y |
| `penalties_saved` | integer | count | Penalties saved | Y |
| `penalties_missed` | integer | count | Penalties missed | Y |
| `yellow_cards` | integer | count | Yellow cards | Y |
| `red_cards` | integer | count | Red cards | Y |
| `saves` | integer | count | Saves (goalkeepers) | Y |
| `bonus` | integer | FPL points | FPL bonus points awarded | N |
| `bps` | integer | index | FPL Bonus Points System score (proprietary composite) | Display only |
| `influence` | string (decimal) | index | FPL ICT Influence (proprietary composite) | Display only |
| `creativity` | string (decimal) | index | FPL ICT Creativity (proprietary composite) | Y, labelled as FPL index |
| `threat` | string (decimal) | index | FPL ICT Threat (proprietary composite) | Y, labelled as FPL index |
| `ict_index` | string (decimal) | index | FPL ICT Index (proprietary composite) | Baseline only (FR-67) |
| `clearances_blocks_interceptions` | integer | count | Clearances, blocks and interceptions (combined; not separable) | Y |
| `recoveries` | integer | count | Ball recoveries | Y |
| `tackles` | integer | count | Tackles | Y |
| `defensive_contribution` | integer | count | FPL defensive contribution. Definition differs by position: DEF = CBI + tackles; MID/FWD = CBI + tackles + recoveries; GKP = 0 | N (use components) |
| `starts` | integer | count | Matches started | Y |
| `expected_goals` | string (decimal) | xG | Expected goals (xG) | Y |
| `expected_assists` | string (decimal) | xA | Expected assists (xA) | Y |
| `expected_goal_involvements` | string (decimal) | xG | xG + xA | N (derivable) |
| `expected_goals_conceded` | string (decimal) | xG | Expected goals conceded by team while player on pitch | Y (GKP, DEF) |
| `value` | integer | FPL £0.1m | FPL price at that gameweek | N |
| `transfers_balance` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `selected` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `transfers_in` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `transfers_out` | integer | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |

### 3.2 `history_past` (element-summary/{id}) — one row per player per past season, totals only

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `season_name` | string | season | Season, e.g. "2024/25" | Y |
| `element_code` | integer | id | Stable player code (FK to elements.code) | Y |
| `start_cost` | integer | FPL £0.1m | FPL price at season start | N |
| `end_cost` | integer | FPL £0.1m | FPL price at season end | N |
| `total_points` | integer | FPL points | FPL points | N |
| `minutes` | integer | minutes | Minutes played | Y |
| `goals_scored` | integer | count | Goals scored | Y |
| `assists` | integer | count | Assists (FPL definition, includes some non-Opta assists such as won penalties) | Y |
| `clean_sheets` | integer | count | Clean sheets credited by FPL (player on pitch 60+ minutes, team conceded 0) | Y |
| `goals_conceded` | integer | count | Goals conceded by team while player on pitch | Y |
| `own_goals` | integer | count | Own goals | Y |
| `penalties_saved` | integer | count | Penalties saved | Y |
| `penalties_missed` | integer | count | Penalties missed | Y |
| `yellow_cards` | integer | count | Yellow cards | Y |
| `red_cards` | integer | count | Red cards | Y |
| `saves` | integer | count | Saves (goalkeepers) | Y |
| `bonus` | integer | FPL points | FPL bonus points awarded | N |
| `bps` | integer | index | FPL Bonus Points System score (proprietary composite) | Display only |
| `influence` | string (decimal) | index | FPL ICT Influence (proprietary composite) | Display only |
| `creativity` | string (decimal) | index | FPL ICT Creativity (proprietary composite) | Y, labelled as FPL index |
| `threat` | string (decimal) | index | FPL ICT Threat (proprietary composite) | Y, labelled as FPL index |
| `ict_index` | string (decimal) | index | FPL ICT Index (proprietary composite) | Baseline only (FR-67) |
| `clearances_blocks_interceptions` | integer | count | Clearances, blocks and interceptions (combined; not separable) | Y |
| `recoveries` | integer | count | Ball recoveries | Y |
| `tackles` | integer | count | Tackles | Y |
| `defensive_contribution` | integer | count | FPL defensive contribution. Definition differs by position: DEF = CBI + tackles; MID/FWD = CBI + tackles + recoveries; GKP = 0 | N (use components) |
| `starts` | integer | count | Matches started | Y |
| `expected_goals` | string (decimal) | xG | Expected goals (xG) | Y |
| `expected_assists` | string (decimal) | xA | Expected assists (xA) | Y |
| `expected_goal_involvements` | string (decimal) | xG | xG + xA | N (derivable) |
| `expected_goals_conceded` | string (decimal) | xG | Expected goals conceded by team while player on pitch | Y (GKP, DEF) |

---

# 4. Other endpoints

### 4.1 `fixtures/` — one row per match, whole season

380 rows.

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `code` | integer | id | Stable player code across seasons; use as the primary player key | Y (primary key) |
| `event` | integer | gameweek | Gameweek (null if unscheduled) | Y |
| `finished` | boolean | boolean | Final result confirmed | Y |
| `finished_provisional` | boolean | boolean | Match over, stats provisional | Y |
| `id` | integer | id | FPL player id for the current season. Not stable across seasons | Y |
| `kickoff_time` | string | datetime | Kick-off time, UTC | Y |
| `minutes` | integer | minutes | Minutes played | Y |
| `provisional_start_time` | boolean | boolean | Kick-off not confirmed | Y |
| `started` | boolean | boolean | Match has started | Y |
| `team_a` | integer | id | Away team id | Y |
| `team_a_score` | integer (nullable) | count | Away score | Y |
| `team_h` | integer | id | Home team id | Y |
| `team_h_score` | integer (nullable) | count | Home score | Y |
| `stats` | array | array | Per-fixture event lists by identifier (goals, assists, cards, saves, bonus, bps, defensive_contribution) | Y |
| `team_h_difficulty` | integer | index | FPL fixture difficulty | N |
| `team_a_difficulty` | integer | index | FPL fixture difficulty | N |
| `pulse_id` | integer | id | Premier League "Pulse" id (cross-reference) | Optional |

### 4.2 `event/{gw}/live/` — one row per player for one gameweek

`stats` holds the per-gameweek totals shown here; a double gameweek is summed. Use `element-summary` history for per-match rows.

| Field | Type | Unit | Description | Used in V1 |
|---|---|---|---|---|
| `id` | integer | id | FPL player id for the current season. Not stable across seasons | Y |
| `minutes` | integer | minutes | Minutes played | Y |
| `goals_scored` | integer | count | Goals scored | Y |
| `assists` | integer | count | Assists (FPL definition, includes some non-Opta assists such as won penalties) | Y |
| `clean_sheets` | integer | count | Clean sheets credited by FPL (player on pitch 60+ minutes, team conceded 0) | Y |
| `goals_conceded` | integer | count | Goals conceded by team while player on pitch | Y |
| `own_goals` | integer | count | Own goals | Y |
| `penalties_saved` | integer | count | Penalties saved | Y |
| `penalties_missed` | integer | count | Penalties missed | Y |
| `yellow_cards` | integer | count | Yellow cards | Y |
| `red_cards` | integer | count | Red cards | Y |
| `saves` | integer | count | Saves (goalkeepers) | Y |
| `bonus` | integer | FPL points | FPL bonus points awarded | N |
| `bps` | integer | index | FPL Bonus Points System score (proprietary composite) | Display only |
| `influence` | string (decimal) | index | FPL ICT Influence (proprietary composite) | Display only |
| `creativity` | string (decimal) | index | FPL ICT Creativity (proprietary composite) | Y, labelled as FPL index |
| `threat` | string (decimal) | index | FPL ICT Threat (proprietary composite) | Y, labelled as FPL index |
| `ict_index` | string (decimal) | index | FPL ICT Index (proprietary composite) | Baseline only (FR-67) |
| `clearances_blocks_interceptions` | integer | count | Clearances, blocks and interceptions (combined; not separable) | Y |
| `recoveries` | integer | count | Ball recoveries | Y |
| `tackles` | integer | count | Tackles | Y |
| `defensive_contribution` | integer | count | FPL defensive contribution. Definition differs by position: DEF = CBI + tackles; MID/FWD = CBI + tackles + recoveries; GKP = 0 | N (use components) |
| `starts` | integer | count | Matches started | Y |
| `expected_goals` | string (decimal) | xG | Expected goals (xG) | Y |
| `expected_assists` | string (decimal) | xA | Expected assists (xA) | Y |
| `expected_goal_involvements` | string (decimal) | xG | xG + xA | N (derivable) |
| `expected_goals_conceded` | string (decimal) | xG | Expected goals conceded by team while player on pitch | Y (GKP, DEF) |
| `total_points` | integer | FPL points | FPL points | N |
| `in_dreamteam` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `played` | boolean | count | Matches played (may be 0 in bootstrap) | N (derive from fixtures) |
| `can_auto_sub_out` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `can_auto_sub_in` | boolean | — | Fantasy-game field (prices, transfers, ratings, set-piece order or game settings) | N |
| `explain` | array | array | FPL points breakdown per fixture | N |
| `modified` | boolean | boolean | Record changed after initial publication | Y (audit) |

---

# 5. Derived fields (calculated by PL-Dashboard, not supplied)

| Field | Formula | Notes |
|---|---|---|
| `age` | Whole years between `birth_date` and the data date | Null when `birth_date` is missing (14 of 683 players). |
| `<stat>_per90` | `<stat>` ÷ `minutes` × 90 | Only when `minutes` > 0. Shown only above the minimum-minutes threshold (FR-28). Checked against FPL's own `*_per_90` fields: 0 differences in 276 players with 450+ minutes. |
| `appearances` | Count of `history` rows with `minutes` > 0 | The FPL snapshot has `starts` but no appearance count. |
| `non_penalty_goals` | Not derivable | FPL does not split penalty goals from open-play goals. |
| `position_percentile` | Rank of `<stat>_per90` within the same `element_type` and minimum-minutes pool | See ANALYTICAL_FEASIBILITY.md, section 4. |

---

**End of DATA_DICTIONARY v0.1**
