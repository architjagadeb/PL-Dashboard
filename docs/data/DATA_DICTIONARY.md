# PL-Dashboard
## Data Dictionary — Fantasy Premier League API

**Version:** 0.3  
**Status:** Draft, for review  
**Related Documents:** FPL_ENDPOINT_INVENTORY.md, DATA_SOURCE_ANALYSIS.md, ANALYTICAL_FEASIBILITY.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Source:** raw archive run `20261216T154842Z` (2026-12-16, season 2026-27, after gameweek 15)

---

# 1. Scope and methodology

## 1.1 Scope

This dictionary documents every field returned by the four archived FPL endpoints, including nested objects and arrays. FPL_ENDPOINT_INVENTORY.md describes the endpoints themselves; this document does not repeat that.

It does not cover:
- database design;
- ingestion code;
- which fields V1 will use;
- analytical or similarity methods.

Version 0.1 had a "Used in V1" column and a "Derived fields" section. Both were analytical decisions, so they have been removed (see section 9).

## 1.2 Method

- **Sources.** Only the archived responses were read:
  - 1 bootstrap-static response;
  - 1 fixtures response (380 fixtures);
  - all 15 event-live responses (9,950 player-gameweek rows);
  - all 683 element-summary responses (9,950 match rows, 2,117 past-season rows, 15,709 upcoming-fixture rows).
  
  No live API calls were made. The archive was not modified.
- **Every record profiled.** Each field's type, nulls, empty values, zeros, range and example come from all records in the archive, not a sample.
- **Cross-checks.** Meanings come from:
  - labels the API provides (`element_stats`);
  - checks between fields and between endpoints (section 2.2);
  - patterns in the data (section 7).

  A field name alone is never treated as evidence.

## 1.3 Column definitions

| Column | Meaning |
|---|---|
| Field | Exact API field name. Names are never changed. |
| Data type | The JSON type observed across all records:<ul><li>`string (numeric)`: a number sent as a string, such as `"0.43"`.</li><li>`number`: integers and decimals both occur.</li></ul> |
| Nullable | <ul><li>**No:** never null.</li><li>**Yes (always):** null in every record.</li><li>**Conditional (k/n):** null in k of n records.</li></ul>Empty strings and empty arrays are not null; they are reported in Notes. |
| Example | A real value from the archive. Where one exists, it is non-null, non-empty and non-zero. |
| Confidence | See below. |

**Confidence levels:**
- **Observed:** the meaning is given by the API (an `element_stats` label) or proven from the data. For example, one field equals a calculation from other fields in every record.
- **Inferred:** supported by data patterns, but not proven.
- **Unverified:** suggested only by the field name or outside knowledge. Do not rely on it without checking.

---

# 2. Identifiers, relationships and shared statistics

## 2.1 Identifiers

| Entity | Field(s) | Observed behaviour | Confidence |
|---|---|---|---|
| Player, this season | `elements.id`; `history.element`; `event-live.id`; `fixtures.stats[].h/a[].element`; the `{id}` in `element-summary/{id}/` | 1–683, contiguous.<br>1–610 appear from round 1.<br>611–683 were added during the season, numbered in the order they first appear. | Observed |
| Player, across seasons | `elements.code` = `history_past.element_code` | Equal for every one of the 2,117 past rows. `photo` = code + ".jpg" and `opta_code` = "p" + code for all players. | Observed. Stability across seasons is Unverified (one season archived). Used as a matching attribute only (SYSTEM_ARCHITECTURE D5). |
| Club, this season | `teams.id`; `elements.team`; `fixtures.team_h/team_a`; `history.opponent_team` | 1–20, alphabetical by `name`. | Observed |
| Club code | `teams.code` = `elements.team_code` | Equal for every player. | Observed. Cross-season stability Unverified. |
| Fixture | `fixtures.id`; `history.fixture`; `explain.fixture`; `element-summary.fixtures.id` | 1–380. Not in kick-off order. | Observed |
| Fixture code | `fixtures.code` | Unique for all 380. | Observed |
| Pulse IDs | `teams.pulse_id`, `fixtures.pulse_id` | Club values are distinct. **Fixture values are 0 for all 380**, so they are not populated. | Observed |
| Gameweek | `events.id` = `fixtures.event` = `history.round` | 1–38. | Observed |
| Position | `element_types.id` = `elements.element_type` | 1 GKP, 2 DEF, 3 MID, 4 FWD. | Observed |
| Season | none | No season field anywhere. The archive derives "2026-27" from gameweek 1's deadline. `history_past.season_name` uses "YYYY/YY". | Observed |

**Do not confuse:**
- **Player IDs and player codes.** `elements.id` (and `history.element`) is not `elements.code` (and `history_past.element_code`).
- **Current club and match club.** `elements.team` is the club at capture time. A player's club in a given match is not stored. It is derived from `history.fixture` + `history.was_home` → `fixtures.team_h/team_a`.

**How PL-Dashboard uses these identifiers (SYSTEM_ARCHITECTURE D5, 2026-12-17):**
- `elements.id` is the **provider player ID for one season**. It is stored in the provider-ID mapping as (FPL, season, `id`).
- `elements.code` is the **cross-season matching attribute**. It is **not** PL-Dashboard's internal key. Its stability across seasons is Unverified (one season archived).
- PL-Dashboard's own player key is an internal surrogate. It is not an FPL field, so it is not listed in this dictionary.
- Ambiguous `code` matches (for example, two players with the same `code`, or a conflicting recorded birth date) reject the ingestion run. They are never merged.

## 2.2 Verified relationships

Each check below was run over every record in the archive.

| Relationship | Result |
|---|---|
| `history` ↔ `fixtures`: `round` = `event`; `kickoff_time`, both scores, and `opponent_team` against the side from `was_home` | All 9,950 rows consistent |
| `event/{gw}/live.stats` ↔ `history` row for the same round: all 26 statistics + `total_points` | Identical in all 9,950 pairs. This holds only while each gameweek has one fixture, which is true throughout this archive. |
| `bootstrap elements` season totals ↔ sum of `history`: 26 statistics + `total_points` | Equal for all 683 players |
| `fixtures.stats` entries ↔ `history` | All 10,570 entries equal the player's history value for that fixture |
| `fixtures.stats` completeness | **Zero values are omitted.** No entry has value 0. The `bps` lists hold 4,544 entries, but 4,626 player-matches had minutes > 0. |
| `event-live.played` ↔ `minutes > 0` | Identical for all 9,950 rows |
| `sum(explain[].stats[].points)` ↔ `event-live.stats.total_points` | Equal for all 9,950 rows |
| `element-summary.fixtures` ↔ `fixtures` and `elements.team` | `difficulty`, `event_name` and own club consistent for all 15,709 rows |
| Number of players per gameweek (event-live) ↔ number of history rows for that round | Equal for all 15 gameweeks |

## 2.3 The 26 shared statistics

The same 26 statistic names appear in:
- `elements` (season to date);
- `history` (per match);
- `history_past` (per past season);
- `event/{gw}/live.stats` (per gameweek).

The API defines them in `bootstrap-static.element_stats`. The per-endpoint tables below list each statistic again, with its scope.

| Field | API label (`element_stats`) | Unit | Confidence | Notes |
|---|---|---|---|---|
| `minutes` | Minutes played | minutes | Observed | Per-match maximum 90 in history: added time is not counted [Observed]. |
| `goals_scored` | Goals scored | count | Observed | Counting rules not published. |
| `assists` | Assists | count | Unverified | API label "Assists"; FPL's rule for what counts as an assist is not in the archive. |
| `clean_sheets` | Clean sheets | count | Inferred | Per match: every 1 had minutes ≥ 60 and goals_conceded 0; every player with ≥ 60 minutes in a match where the team conceded 0 had 1 [Observed]. |
| `goals_conceded` | Goals conceded | count | Inferred | Per player, not per team: teammates differ in 217 of 300 team-matches, never exceeding the team's conceded total [Observed]. Inferred: goals conceded while on the pitch. |
| `own_goals` | Own goals | count | Observed |  |
| `penalties_saved` | Penalties saved | count | Observed |  |
| `penalties_missed` | Penalties missed | count | Observed |  |
| `yellow_cards` | Yellow cards | count | Observed | Per-match maximum 1. |
| `red_cards` | Red cards | count | Observed | Per-match maximum 1. |
| `saves` | Saves | count | Observed |  |
| `bonus` | Bonus | FPL points | Observed | Per-match values 0–3. FPL scoring output. |
| `bps` | Bonus Points System | FPL index | Observed | Can be negative (minimum -23 per match). FPL's formula is not published. |
| `influence` | Influence | FPL index | Unverified | Numeric string, 1 decimal. Formula not published. |
| `creativity` | Creativity | FPL index | Unverified | Numeric string, 1 decimal. Formula not published. |
| `threat` | Threat | FPL index | Unverified | Numeric string, 1 decimal. Formula not published. |
| `ict_index` | ICT Index | FPL index | Unverified | Numeric string. Equals (influence+creativity+threat)/10 within ±0.05 in 9,540 of 9,950 match rows only, so the exact formula is unknown. |
| `clearances_blocks_interceptions` | Clearances, blocks and interceptions | count | Observed | Not separable into its three parts. |
| `recoveries` | Recoveries | count | Observed | Definition not published. |
| `tackles` | Tackles | count | Observed | Definition not published. |
| `defensive_contribution` | Defensive Contribution | count | Observed | Formula differs by position, verified on every match row: DEF = clearances_blocks_interceptions + tackles; MID and FWD = that + recoveries; GKP always 0. Not comparable across positions. |
| `starts` | Game(s) Started | count | Observed | 0 or 1 per match. 1,326 match rows have minutes > 0 and starts 0 (substitute appearances). |
| `expected_goals` | Expected Goals | xG | Observed | Numeric string, 2 decimals. Model not published. |
| `expected_assists` | Expected Assists | xG | Observed | Numeric string, 2 decimals. Model not published. |
| `expected_goal_involvements` | Expected Goal Involvements | xG | Observed | Equals expected_goals + expected_assists on all 9,950 match rows. |
| `expected_goals_conceded` | Expected Goals Conceded | xG | Inferred | Numeric string. Per player, like goals_conceded. |

**Types:** `influence`, `creativity`, `threat`, `ict_index`, `expected_goals`, `expected_assists`, `expected_goal_involvements` and `expected_goals_conceded` are numeric strings in every endpoint. The others are integers.

## 2.4 Null, zero, empty and missing

| Pattern | Where | Meaning in this archive |
|---|---|---|
| `null` | Optional values such as `birth_date`, `chance_of_playing_*`, `penalties_order`, scores of unplayed fixtures | Value not set |
| `0` | Statistics | A genuine zero in current-season data. In `history_past`, **0 also stands for "not recorded"** for some statistics in older seasons (section 8). |
| `""` (empty string) | `news`, `known_name`, `*_text`, `scout_news_link`, `teams.link_url` | No text |
| `[]` (empty array) | `scout_risks`, `chip_plays` (future gameweeks), `fixtures.stats` (unplayed), `sub_positions_locked` | No items |
| Omitted entry | `fixtures.stats[].h/a` | A player with a value of 0 is left out of the list |
| Missing key | none | Every record of a structure has the same keys |
| 0-minute rows | `history`, `event-live` | 5,324 rows. Present for every match while the player is in the game. Every statistic is 0 in these rows. |

---

# 3. `/api/bootstrap-static/`

## 3.1 Top level

An object with 11 keys:

| Key | Type | Records | Section |
|---|---|---|---|
| `elements` | array of objects | 683 | 3.2 |
| `teams` | array of objects | 20 | 3.4 |
| `events` | array of objects | 38 | 3.5 |
| `element_types` | array of objects | 4 | 3.6 |
| `element_stats` | array of objects | 26 | 3.7 |
| `phases` | array of objects | 12 | 3.8 |
| `chips` | array of objects | 8 | 3.9 |
| `contests` | array of objects | 1 | 3.10 |
| `game_settings` | object | 35 keys | 3.11 |
| `game_config` | object: `settings`, `rules`, `status`, `scoring` | — | 3.11 |
| `total_players` | integer | 11,430,170 | FPL teams registered **[Unverified]** |

## 3.2 `elements`: one record per player, season to date at capture time

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `can_transact` | boolean | No | Transfers allowed in the fantasy game | boolean | `true` | Unverified | True for all. Fantasy-game field; not football data. |
| `can_select` | boolean | No | Selectable in the fantasy game | boolean | `true` | Inferred | False for exactly the 106 status u players. Fantasy-game field; not football data. |
| `chance_of_playing_next_round` | integer | Conditional (261/683) | Chance of playing next round | percent | `100` | Inferred | Values null, 0, 25, 50, 75, 100. Null exactly when news is empty and status a. |
| `chance_of_playing_this_round` | integer | Conditional (267/683) | Chance of playing this round | percent | `100` | Inferred | Same value set; differs from the next-round value for 42 players. |
| `code` | integer | No | Player code | id | `154561` | Observed | Equals history_past.element_code for every row, so it links seasons. Also embedded in opta_code and photo. |
| `cost_change_event` | integer | No | Price change in the current gameweek | £0.1m | `1` | Unverified | Fantasy-game field; not football data. |
| `cost_change_event_fall` | integer | No | Negative of cost_change_event | £0.1m | `-1` | Observed | Equals -cost_change_event for all. Fantasy-game field; not football data. |
| `cost_change_start` | integer | No | Price change since the season start | £0.1m | `2` | Observed | Equals now_cost minus round-1 history value for all 610 round-1 players. Fantasy-game field; not football data. |
| `cost_change_start_fall` | integer | No | Negative of cost_change_start | £0.1m | `-2` | Observed | Equals -cost_change_start for all. Fantasy-game field; not football data. |
| `price_change_percent` | string (numeric) | No | Price-change progress | percent | `"-18.0"` | Unverified | Range -101.6 to 93.0. Fantasy-game field; not football data. |
| `price_change_hourly_rate` | integer | No | Price-change rate | — | `-9` | Unverified | Fantasy-game field; not football data. |
| `price_change_projections` | array | No | Projected price-change progress | array | `[{"offset": 0, "projected_percent": "-18.0…` | Unverified | Array of 3 objects; see 3.3. Fantasy-game field; not football data. |
| `price_change_locked_until` | string | Conditional (660/683) | Price change locked until | datetime | `"2026-12-19T14:30:05.621796Z"` | Unverified | Null for 660. Fantasy-game field; not football data. |
| `price_change_calibrating` | boolean | No | Price calibration flag | boolean | `false` | Unverified | False for all. Fantasy-game field; not football data. |
| `dreamteam_count` | integer | No | Number of gameweeks in the FPL dream team | count | `2` | Observed | Equals the count of event-live in_dreamteam = true for every player. Fantasy-game field; not football data. |
| `element_type` | integer | No | Position, element_types.id | enum 1–4 | `1` | Observed | 1 GKP, 2 DEF, 3 MID, 4 FWD. One value per player. |
| `ep_next` | string (numeric) | No | Expected FPL points next gameweek | FPL points | `"2.0"` | Unverified | Range -0.2 to 7.2. Fantasy-game field; not football data. |
| `ep_this` | string (numeric) | No | Expected FPL points this gameweek | FPL points | `"2.0"` | Unverified | Fantasy-game field; not football data. |
| `event_points` | integer | No | FPL points in the current gameweek | FPL points | `2` | Observed | Equals gameweek 15 live total_points for all. Fantasy-game field; not football data. |
| `first_name` | string | No | First name | text | `"David"` | Observed |  |
| `form` | string (numeric) | No | FPL form | FPL points | `"2.0"` | Observed | Equals the mean of total_points over gameweeks 11–15 (last 5) for all 683, although game settings say stats_form_days 30. Fantasy-game field; not football data. |
| `id` | integer | No | Player ID for this season; key for element-summary/{id}/ and event-live elements | id | `1` | Observed | 1–683, contiguous. 1–610 are in history from round 1; 611–683 were added later, in the order they first appear. Not used by history_past. Stability across seasons Unverified. |
| `in_dreamteam` | boolean | No | Dream-team flag | boolean | `false` | Unverified | Differs from gameweek 15 live in_dreamteam for 20 players; reference period unknown. Fantasy-game field; not football data. |
| `news` | string | No | Availability news text | text | `"Thigh injury - Expected back 27 Dec"` | Observed | Empty for all status a; present for every other status. |
| `news_added` | string | Conditional (261/683) | Time the news was added | datetime (UTC) | `"2026-11-21T19:00:05.753960Z"` | Observed | Null when news has never been set (261 players). |
| `now_cost` | integer | No | Current fantasy price | £0.1m | `62` | Inferred | Differs from the last history value for 37 players, consistent with price changes after the last match. Fantasy-game field; not football data. |
| `photo` | string | No | Photo file name | text | `"154561.jpg"` | Observed | Equals code + ".jpg" for every player. |
| `points_per_game` | string (numeric) | No | FPL points per appearance | FPL points | `"4.7"` | Observed | Equals total_points ÷ history rows with minutes > 0, for all 467 who played. Fantasy-game field; not football data. |
| `removed` | boolean | No | Removed flag | boolean | `false` | Unverified | False for all 683, including the 106 status u players. |
| `second_name` | string | No | Second name (surname) | text | `"Raya Martín"` | Observed | May contain several surnames, e.g. "Raya Martín". |
| `selected_by_percent` | string (numeric) | No | Share of FPL teams selecting the player | percent | `"42.5"` | Inferred | Within 0.15 of last history selected ÷ total_players for 617 of 683; timing differs. Fantasy-game field; not football data. |
| `special` | boolean | No | Special flag | boolean | `false` | Unverified | False for all. Fantasy-game field; not football data. |
| `squad_number` | null | Yes (always) | Squad (shirt) number | integer | null | Unverified | Null for all 683 players. |
| `status` | string | No | Availability status code | enum | `"a"` | Inferred | a, d, i, n, s, u. Meanings inferred from the news text in the same record; see section 7.1. |
| `team` | integer | No | Current club, teams.id | id | `1` | Observed | The club at capture time. A player's club in an earlier match can differ (17 players changed club in rounds 2–3). |
| `team_code` | integer | No | Current club, teams.code | id | `3` | Observed | Equals teams[team].code for every player. |
| `total_points` | integer | No | FPL points, season to date | FPL points | `70` | Observed | Equals the sum of history total_points for all. Fantasy-game field; not football data. |
| `transfers_in` | integer | No | Fantasy transfers in, season | count | `2017536` | Unverified | Not equal to the sum of history transfers_in for 577 players. Fantasy-game field; not football data. |
| `transfers_in_event` | integer | No | Fantasy transfers in, current gameweek | count | `24418` | Unverified | Fantasy-game field; not football data. |
| `transfers_out` | integer | No | Fantasy transfers out, season | count | `1674394` | Unverified | Fantasy-game field; not football data. |
| `transfers_out_event` | integer | No | Fantasy transfers out, current gameweek | count | `38096` | Unverified | Fantasy-game field; not football data. |
| `value_form` | string (numeric) | No | form per £1m | — | `"0.3"` | Observed | Equals form ÷ (now_cost/10) for all. Fantasy-game field; not football data. |
| `value_season` | string (numeric) | No | Points per £1m | — | `"11.3"` | Observed | Equals total_points ÷ (now_cost/10) for all. Fantasy-game field; not football data. |
| `web_name` | string | No | Short display name | text | `"Raya"` | Observed | Not unique: 21 duplicates. |
| `known_name` | string | No | Known-as name | text | `"Gabriel Magalhães"` | Observed | Empty string for 604 players. |
| `region` | integer | Conditional (14/683) | Region (nationality) ID | id | `200` | Unverified | 68 distinct values (2–244); no lookup table in the archive. Null for 14. |
| `team_join_date` | string | Conditional (14/683) | Date the player joined the current club | date | `"2024-07-04"` | Inferred | Not the date added to FPL: e.g. id 672 joined 2026-07-01 but first appears in round 10. Null for 14. |
| `birth_date` | string | Conditional (14/683) | Date of birth | date (YYYY-MM-DD) | `"1995-09-15"` | Inferred | Null for 14 players (the same 14 also lack region and team_join_date). |
| `has_temporary_code` | boolean | No | Temporary-code flag | boolean | `false` | Unverified | False for all. |
| `opta_code` | string | No | Player code with a "p" prefix | id | `"p154561"` | Observed | Equals "p" + code for all 683 players. Whether it is an Opta identifier is Unverified. |
| `minutes` | integer | No | Minutes played (API label "Minutes played") — season to date at capture time | minutes | `1329` | Observed | Per-match maximum 90 in history: added time is not counted [Observed]. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `goals_scored` | integer | No | Goals scored — season to date at capture time | count | `2` | Observed | Counting rules not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `assists` | integer | No | Assists — season to date at capture time | count | `3` | Unverified | API label "Assists"; FPL's rule for what counts as an assist is not in the archive. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `clean_sheets` | integer | No | Clean sheets — season to date at capture time | count | `7` | Inferred | Per match: every 1 had minutes ≥ 60 and goals_conceded 0; every player with ≥ 60 minutes in a match where the team conceded 0 had 1 [Observed]. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `goals_conceded` | integer | No | Goals conceded — season to date at capture time | count | `12` | Inferred | Per player, not per team: teammates differ in 217 of 300 team-matches, never exceeding the team's conceded total [Observed]. Inferred: goals conceded while on the pitch. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `own_goals` | integer | No | Own goals — season to date at capture time | count | `1` | Observed | Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `penalties_saved` | integer | No | Penalties saved — season to date at capture time | count | `1` | Observed | Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `penalties_missed` | integer | No | Penalties missed — season to date at capture time | count | `1` | Observed | Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `yellow_cards` | integer | No | Yellow cards — season to date at capture time | count | `1` | Observed | Per-match maximum 1. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `red_cards` | integer | No | Red cards — season to date at capture time | count | `1` | Observed | Per-match maximum 1. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `saves` | integer | No | Saves — season to date at capture time | count | `32` | Observed | Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `bonus` | integer | No | Bonus (FPL bonus points) — season to date at capture time | FPL points | `6` | Observed | Per-match values 0–3. FPL scoring output. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `bps` | integer | No | Bonus Points System score — season to date at capture time | FPL index | `284` | Observed | Can be negative (minimum -23 per match). FPL's formula is not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `influence` | string (numeric) | No | Influence (FPL ICT component) — season to date at capture time | FPL index | `"290.4"` | Unverified | Numeric string, 1 decimal. Formula not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `creativity` | string (numeric) | No | Creativity (FPL ICT component) — season to date at capture time | FPL index | `"0.2"` | Unverified | Numeric string, 1 decimal. Formula not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `threat` | string (numeric) | No | Threat (FPL ICT component) — season to date at capture time | FPL index | `"215.0"` | Unverified | Numeric string, 1 decimal. Formula not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `ict_index` | string (numeric) | No | ICT Index — season to date at capture time | FPL index | `"29.2"` | Unverified | Numeric string. Equals (influence+creativity+threat)/10 within ±0.05 in 9,540 of 9,950 match rows only, so the exact formula is unknown. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `clearances_blocks_interceptions` | integer | No | Clearances, blocks and interceptions (one combined count) — season to date at capture time | count | `21` | Observed | Not separable into its three parts. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `recoveries` | integer | No | Recoveries — season to date at capture time | count | `153` | Observed | Definition not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `tackles` | integer | No | Tackles — season to date at capture time | count | `1` | Observed | Definition not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `defensive_contribution` | integer | No | Defensive Contribution — season to date at capture time | count | `125` | Observed | Formula differs by position, verified on every match row: DEF = clearances_blocks_interceptions + tackles; MID and FWD = that + recoveries; GKP always 0. Not comparable across positions. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `starts` | integer | No | Game(s) Started — season to date at capture time | count | `15` | Observed | 0 or 1 per match. 1,326 match rows have minutes > 0 and starts 0 (substitute appearances). Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `expected_goals` | string (numeric) | No | Expected Goals (xG) — season to date at capture time | xG | `"2.07"` | Observed | Numeric string, 2 decimals. Model not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `expected_assists` | string (numeric) | No | Expected Assists (xA) — season to date at capture time | xG | `"0.01"` | Observed | Numeric string, 2 decimals. Model not published. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `expected_goal_involvements` | string (numeric) | No | Expected Goal Involvements — season to date at capture time | xG | `"0.01"` | Observed | Equals expected_goals + expected_assists on all 9,950 match rows. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `expected_goals_conceded` | string (numeric) | No | Expected Goals Conceded — season to date at capture time | xG | `"14.72"` | Inferred | Numeric string. Per player, like goals_conceded. Equals the sum of the player's element-summary history rows for every player [Observed]. |
| `corners_and_indirect_freekicks_order` | integer | Conditional (590/683) | Order on corners and indirect free kicks | rank | `2` | Unverified | 1–5 or null (590 null). Fantasy-game field; not football data. |
| `corners_and_indirect_freekicks_text` | string | No | Note on the above | text | `""` | Unverified | Fantasy-game field; not football data. Empty string in 683. |
| `direct_freekicks_order` | integer | Conditional (610/683) | Order on direct free kicks | rank | `2` | Unverified | Null for 610. |
| `direct_freekicks_text` | string | No | Note on the above | text | `""` | Unverified | Empty string in 683. |
| `penalties_order` | integer | Conditional (617/683) | Order on penalties | rank | `1` | Unverified | Null for 617. |
| `penalties_text` | string | No | Note on the above | text | `""` | Observed | Empty for all 683. |
| `scout_risks` | array | No | FPL scout risk notes | array | `[{"property": "suspension_risk", "notes": …` | Observed | Non-empty for 37 players; see 3.3. |
| `scout_news_link` | string | No | Link to club news | URL | `"https://www.arsenal.com/news/every-wo…"` | Observed | Empty for 607. |
| `influence_rank` | integer | No | Rank of influence among all players | rank | `65` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `influence_rank_type` | integer | No | Rank of influence within the player's position | rank | `16` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `creativity_rank` | integer | No | Rank of creativity among all players | rank | `443` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `creativity_rank_type` | integer | No | Rank of creativity within the player's position | rank | `12` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `threat_rank` | integer | No | Rank of threat among all players | rank | `679` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `threat_rank_type` | integer | No | Rank of threat within the player's position | rank | `77` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `ict_index_rank` | integer | No | Rank of ict_index among all players | rank | `238` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `ict_index_rank_type` | integer | No | Rank of ict_index within the player's position | rank | `17` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `expected_goals_per_90` | number | No | expected_goals per 90 minutes | per 90 | `0.14` | Observed | Equals expected_goals ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `saves_per_90` | number | No | saves per 90 minutes | per 90 | `2.17` | Observed | Equals saves ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `expected_assists_per_90` | number | No | expected_assists per 90 minutes | per 90 | `0.02` | Observed | Equals expected_assists ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `expected_goal_involvements_per_90` | number | No | expected_goal_involvements per 90 minutes | per 90 | `0.16` | Observed | Equals expected_goal_involvements ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `expected_goals_conceded_per_90` | number | No | expected_goals_conceded per 90 minutes | per 90 | `1.0` | Observed | Equals expected_goals_conceded ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `goals_conceded_per_90` | number | No | goals_conceded per 90 minutes | per 90 | `0.81` | Observed | Equals goals_conceded ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `now_cost_rank` | integer | No | Rank of now_cost among all players | rank | `55` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `now_cost_rank_type` | integer | No | Rank of now_cost within the player's position | rank | `1` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `form_rank` | integer | No | Rank of form among all players | rank | `209` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `form_rank_type` | integer | No | Rank of form within the player's position | rank | `17` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `points_per_game_rank` | integer | No | Rank of points_per_game among all players | rank | `47` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `points_per_game_rank_type` | integer | No | Rank of points_per_game within the player's position | rank | `4` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `selected_rank` | integer | No | Rank of selected among all players | rank | `4` | Unverified | Ranking method unverified: neither competition nor ordinal ranking reproduces it fully. Fantasy-game field; not football data. |
| `selected_rank_type` | integer | No | Rank of selected within the player's position | rank | `1` | Unverified | Same caveat as _rank. Fantasy-game field; not football data. |
| `starts_per_90` | number | No | starts per 90 minutes | per 90 | `1.02` | Observed | Equals starts ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `clean_sheets_per_90` | number | No | clean_sheets per 90 minutes | per 90 | `0.47` | Observed | Equals clean_sheets ÷ minutes × 90 (0 when minutes = 0) for all 683. |
| `defensive_contribution_per_90` | number | No | defensive_contribution per 90 minutes | per 90 | `8.33` | Observed | Equals defensive_contribution ÷ minutes × 90 (0 when minutes = 0) for all 683. |

## 3.3 Nested in `elements`

**`price_change_projections`** is an array of 3 objects for every player. It is a fantasy-game field.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `offset` | integer | No | Projection step | integer | `1` | Unverified | 0, 1, 2. |
| `projected_percent` | string (numeric) | No | Projected price-change progress | percent | `"-18.0"` | Unverified | Numeric string. |
| `likelihood` | integer | No | Likelihood score | integer | `-1` | Unverified | Values -5 to 5. |

**`scout_risks`** is an array of 0–n objects. It is empty for 646 players.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `property` | string | No | Risk type | enum | `"suspension_risk"` | Observed | suspension_risk (29) or loan_ineligible (10). |
| `notes` | string | No | Risk description | text | `"This player currently has 4 Premier L…"` | Observed |  |
| `gameweek` | integer | Conditional (29/39) | Gameweek the risk applies to | gameweek | `27` | Observed | Null for 29. |
| `url` | null | Yes (always) | Link | URL | null | Observed |  |

## 3.4 `teams`: one record per club

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `code` | integer | No | Club code | id | `3` | Observed | Referenced by elements.team_code. Cross-season stability Unverified. |
| `draw` | integer | No | Draws | count | `0` | Observed | 0 for every club: not populated. |
| `form` | null | Yes (always) | Form | — | null | Observed | Null for every club. |
| `id` | integer | No | Club ID for this season | id | `1` | Observed | 1–20; referenced by elements.team, fixtures.team_h/team_a, history.opponent_team. Stability across seasons Unverified. |
| `loss` | integer | No | Losses | count | `0` | Observed | 0 for every club: not populated. |
| `name` | string | No | Club name | text | `"Arsenal"` | Observed | e.g. "Man Utd", "Nott'm Forest". |
| `played` | integer | No | Played | count | `0` | Observed | 0 for every club: not populated. |
| `points` | integer | No | League points | count | `0` | Observed | 0 for every club: not populated. |
| `position` | integer | No | League position | rank | `1` | Inferred | Matches a table computed from finished fixtures (points, goal difference, goals scored) for all 20. |
| `short_name` | string | No | Three-letter club code | text | `"ARS"` | Observed |  |
| `strength` | null | Yes (always) | Strength | — | null | Observed | Null for every club. |
| `team_division` | null | Yes (always) | Division | — | null | Observed | Null for every club. |
| `unavailable` | boolean | No | Unavailable flag | boolean | `false` | Observed | False for every club. |
| `win` | integer | No | Wins | count | `0` | Observed | 0 for every club: not populated. |
| `link_url` | string | No | Link | URL | `""` | Observed | Empty for every club. |
| `strength_overall_home` | integer | No | Overall strength rating, home | rating | `4` | Unverified | Values 2–4. Fantasy-game field; not football data. |
| `strength_overall_away` | integer | No | Overall strength rating, away | rating | `5` | Unverified | Values 2–5. Fantasy-game field; not football data. |
| `strength_attack_home` | integer | No | Attack strength, home | rating | `0` | Observed | 0 for every club: not populated. |
| `strength_attack_away` | integer | No | Attack strength, away | rating | `0` | Observed | 0 for every club: not populated. |
| `strength_defence_home` | integer | No | Defence strength, home | rating | `0` | Observed | 0 for every club: not populated. |
| `strength_defence_away` | integer | No | Defence strength, away | rating | `0` | Observed | 0 for every club: not populated. |
| `pulse_id` | integer | No | Pulse ID | id | `1` | Unverified | Distinct per club; target system unknown. |

## 3.5 `events`: one record per gameweek

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Gameweek number | gameweek | `1` | Observed | 1–38. Referenced by fixtures.event and history.round. |
| `name` | string | No | Gameweek label | text | `"Gameweek 1"` | Observed | "Gameweek 1" … "Gameweek 38"; matches element-summary fixtures.event_name. |
| `deadline_time` | string | No | Gameweek deadline | datetime (UTC) | `"2026-08-21T17:30:00Z"` | Inferred |  |
| `release_time` | null | Yes (always) | Release time | — | null | Unverified | Null for all. |
| `average_entry_score` | integer | No | Average FPL team score | FPL points | `50` | Unverified | 0 for future gameweeks. Fantasy-game field; not football data. |
| `finished` | boolean | No | Gameweek finished | boolean | `true` | Observed | True for 1–15, false for 16–38. Not the same as a single fixture's finished. |
| `data_checked` | boolean | No | FPL has confirmed the gameweek's data | boolean | `true` | Inferred | True for 1–15. Used by the archive as the finality signal. Its exact meaning is not documented. |
| `highest_scoring_entry` | integer | Conditional (23/38) | FPL team with the highest score | id | `120245` | Unverified | Fantasy-game field; not football data. |
| `deadline_time_epoch` | integer | No | deadline_time as Unix seconds | seconds | `1787333400` | Observed | Equal to deadline_time for all 38. |
| `deadline_time_game_offset` | integer | No | Deadline offset | — | `0` | Unverified | 0 for all. |
| `highest_score` | integer | Conditional (23/38) | Highest FPL team score | FPL points | `131` | Unverified | Null for future. Fantasy-game field; not football data. |
| `is_previous` | boolean | No | Previous gameweek flag | boolean | `false` | Observed | True only for 14. |
| `is_current` | boolean | No | Current gameweek flag | boolean | `false` | Observed | True only for 15. |
| `is_next` | boolean | No | Next gameweek flag | boolean | `false` | Observed | True only for 16. |
| `cup_leagues_created` | boolean | No | Cup leagues created | boolean | `false` | Unverified | Fantasy-game field; not football data. |
| `h2h_ko_matches_created` | boolean | No | H2H knockout matches created | boolean | `false` | Unverified | Fantasy-game field; not football data. |
| `can_enter` | boolean | No | Can enter | boolean | `false` | Unverified | True only for 16. Fantasy-game field; not football data. |
| `can_manage` | boolean | No | Can manage | boolean | `false` | Unverified | True only for 16. Fantasy-game field; not football data. |
| `released` | boolean | No | Released flag | boolean | `true` | Unverified | True for all 38. |
| `ranked_count` | integer | No | Number of ranked FPL teams | count | `8903411` | Unverified | Fantasy-game field; not football data. |
| `overrides` | object | No | Rule overrides | object | `{"rules": {}, "scoring": {}, "element_type…` | Observed | Every value empty or null in all 38; see 3.5. |
| `chip_plays` | array | No | Chip usage | array | `[{"chip_name": "bboost", "num_played": 814…` | Observed | See 3.5. Empty for future gameweeks. |
| `most_selected` | integer | Conditional (23/38) | Most-selected player | elements.id | `411` | Unverified | Fantasy-game field; not football data. |
| `most_transferred_in` | integer | Conditional (23/38) | Most transferred-in player | elements.id | `1` | Unverified | Fantasy-game field; not football data. |
| `top_element` | integer | Conditional (23/38) | Player with the most FPL points | elements.id | `115` | Observed | Matches the maximum live total_points in all 15 finished gameweeks. Fantasy-game field; not football data. |
| `top_element_info` | object | Conditional (23/38) | Top player and points | object | `{"id": 115, "points": 17}` | Observed | See 3.5. Null for future gameweeks. |
| `transfers_made` | integer | No | Fantasy transfers made | count | `11562127` | Unverified | Fantasy-game field; not football data. |
| `most_captained` | integer | Conditional (23/38) | Most-captained player | elements.id | `411` | Unverified | Fantasy-game field; not football data. |
| `most_vice_captained` | integer | Conditional (23/38) | Most vice-captained player | elements.id | `1` | Unverified | Fantasy-game field; not football data. |

**`events[].chip_plays`** is an array of objects. It is empty for future gameweeks.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `chip_name` | string | No | Chip name | enum | `"bboost"` | Observed | bboost, 3xc, freehit, wildcard. |
| `num_played` | integer | No | Times played | count | `814606` | Unverified | Fantasy-game field; not football data. |

**`events[].top_element_info`** is an object, or null for future gameweeks.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Player ID | elements.id | `115` | Observed |  |
| `points` | integer | No | FPL points | FPL points | `17` | Observed |  |

**`events[].overrides`** is an object. It has the same structure as `chips[].overrides`.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `rules` | object | No | Rule overrides | object | `{}` | Observed | Empty in every record. |
| `scoring` | object | No | Scoring overrides | object | `{}` | Observed | Empty in every record. |
| `element_types` | array | No | Position overrides | array | `[]` | Observed | Empty in every record. |
| `pick_multiplier` | null | Yes (always) | Pick multiplier override | — | null | Observed | Null in every record. |

## 3.6 `element_types`: one record per position

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Position ID | id | `1` | Observed | Referenced by elements.element_type. |
| `plural_name` | string | No | Plural name | text | `"Goalkeepers"` | Observed |  |
| `plural_name_short` | string | No | Short plural | text | `"GKP"` | Observed |  |
| `singular_name` | string | No | Position name | text | `"Goalkeeper"` | Observed | Goalkeeper, Defender, Midfielder, Forward. |
| `singular_name_short` | string | No | Short name | text | `"GKP"` | Observed | GKP, DEF, MID, FWD. |
| `squad_select` | integer | No | Fantasy squad slots | count | `2` | Unverified | 2, 5, 5, 3 (sum 15 = squad size). Fantasy-game field; not football data. |
| `squad_min_select` | null | Yes (always) | — | — | null | Unverified | Null for all. |
| `squad_max_select` | null | Yes (always) | — | — | null | Unverified | Null for all. |
| `squad_min_play` | integer | No | Minimum in fantasy line-up | count | `1` | Unverified | Fantasy-game field; not football data. |
| `squad_max_play` | integer | No | Maximum in fantasy line-up | count | `1` | Unverified | Fantasy-game field; not football data. |
| `ui_shirt_specific` | boolean | No | Interface flag | boolean | `true` | Unverified | True only for GKP. Fantasy-game field; not football data. |
| `sub_positions_locked` | array | No | Locked substitute positions | array | `[12]` | Unverified | [12] for GKP, [] for others. 12 is not a position ID and elements.id 12 is a midfielder, so it is not a player. Meaning unknown; likely a fantasy setting, not a playing role. |
| `element_count` | integer | No | Players in this position | count | `77` | Observed | 77, 223, 303, 80; sums to 683. |

## 3.7 `element_stats`: the 26 statistic definitions

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `label` | string | No | Display label of a statistic | text | `"Minutes played"` | Observed |  |
| `name` | string | No | Field name of the statistic | text | `"minutes"` | Observed | The 26 names used in elements, history, history_past and event-live stats. |

## 3.8 `phases`: named gameweek ranges

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Phase ID | id | `1` | Observed |  |
| `name` | string | No | Phase name | text | `"Overall"` | Observed | Overall, monthly names, Festive Fixtures. |
| `start_event` | integer | No | First gameweek | gameweek | `1` | Observed |  |
| `stop_event` | integer | No | Last gameweek | gameweek | `38` | Observed |  |
| `highest_score` | integer | Conditional (6/12) | Highest FPL score in the phase | FPL points | `1100` | Unverified | Fantasy-game field; not football data. |

## 3.9 `chips`: fantasy chips

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Chip ID | id | `1` | Observed |  |
| `name` | string | No | Chip name | enum | `"wildcard"` | Observed | wildcard, freehit, bboost, 3xc. |
| `number` | integer | No | Number available | count | `1` | Unverified | Fantasy-game field; not football data. |
| `start_event` | integer | No | First gameweek it can be used | gameweek | `2` | Unverified | Fantasy-game field; not football data. |
| `stop_event` | integer | No | Last gameweek it can be used | gameweek | `19` | Unverified | Fantasy-game field; not football data. |
| `chip_type` | string | No | Chip type | enum | `"transfer"` | Unverified | Fantasy-game field; not football data. |
| `overrides` | object | No | Overrides | object | `{"rules": {}, "scoring": {}, "element_type…` | Observed | Empty; see 3.9. |

`chips[].overrides` is empty or null in all 8 records. Its structure is the same as `events[].overrides`.

## 3.10 `contests`

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Contest ID | id | `1` | Observed |  |
| `name` | string | No | Name | text | `"Festive Fixtures"` | Observed | "Festive Fixtures". |
| `slug` | string | No | Slug | text | `"festive-fixtures"` | Observed |  |
| `league` | integer | No | League ID | id | `314` | Unverified | Fantasy-game field; not football data. |
| `phase` | integer | No | phases.id | id | `12` | Observed | 12 = Festive Fixtures. |
| `show_from_event` | integer | No | First gameweek shown | gameweek | `14` | Unverified |  |
| `show_to_event` | integer | No | Last gameweek shown | gameweek | `20` | Unverified |  |
| `order` | integer | No | Order | integer | `0` | Unverified |  |

## 3.11 `game_settings` and `game_config`

These hold fantasy-game configuration, not football data.

`game_config.rules` has the same 34 keys and values as `game_settings`. `game_settings` also has `timezone` **[Observed]**. The keys are therefore listed once, under `game_settings`.

**`game_settings`** (one object):

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `league_join_private_max` | integer | No | Fantasy-game rule | — | `30` | Unverified | Fantasy-game field; not football data. |
| `league_join_public_max` | integer | No | Fantasy-game rule | — | `5` | Unverified | Fantasy-game field; not football data. |
| `league_max_size_public_classic` | integer | No | Fantasy-game rule | — | `20` | Unverified | Fantasy-game field; not football data. |
| `league_max_size_public_h2h` | integer | No | Fantasy-game rule | — | `20` | Unverified | Fantasy-game field; not football data. |
| `league_max_size_private_h2h` | integer | No | Fantasy-game rule | — | `16` | Unverified | Fantasy-game field; not football data. |
| `league_max_ko_rounds_private_h2h` | integer | No | Fantasy-game rule | — | `3` | Unverified | Fantasy-game field; not football data. |
| `league_prefix_public` | string | No | Fantasy-game rule | — | `"League"` | Unverified | Fantasy-game field; not football data. |
| `league_points_h2h_win` | integer | No | Fantasy-game rule | — | `3` | Unverified | Fantasy-game field; not football data. |
| `league_points_h2h_lose` | integer | No | Fantasy-game rule | — | `0` | Unverified | Fantasy-game field; not football data. |
| `league_points_h2h_draw` | integer | No | Fantasy-game rule | — | `1` | Unverified | Fantasy-game field; not football data. |
| `league_ko_first_instead_of_random` | boolean | No | Fantasy-game rule | — | `false` | Unverified | Fantasy-game field; not football data. |
| `cup_start_event_id` | null | Yes (always) | Fantasy-game rule | — | null | Unverified | Fantasy-game field; not football data. |
| `cup_stop_event_id` | null | Yes (always) | Fantasy-game rule | — | null | Unverified | Fantasy-game field; not football data. |
| `cup_qualifying_method` | null | Yes (always) | Fantasy-game rule | — | null | Unverified | Fantasy-game field; not football data. |
| `cup_type` | null | Yes (always) | Fantasy-game rule | — | null | Unverified | Fantasy-game field; not football data. |
| `featured_entries` | array | No | Fantasy-game rule | — | `[]` | Unverified | Fantasy-game field; not football data. |
| `element_sell_at_purchase_price` | boolean | No | Fantasy-game rule | — | `false` | Unverified | Fantasy-game field; not football data. |
| `percentile_ranks` | array | No | Percentile bands for fantasy ranks | array | `[1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50,…` | Unverified | Fantasy-game field; not football data. |
| `underdog_differential` | integer | No | Fantasy-game rule | — | `5` | Unverified | Fantasy-game field; not football data. |
| `squad_squadplay` | integer | No | Fantasy-game rule | — | `11` | Unverified | Fantasy-game field; not football data. |
| `squad_squadsize` | integer | No | Fantasy squad size | count | `15` | Unverified | 15. Fantasy-game field; not football data. |
| `squad_special_min` | null | Yes (always) | Fantasy-game rule | — | null | Unverified | Fantasy-game field; not football data. |
| `squad_special_max` | null | Yes (always) | Fantasy-game rule | — | null | Unverified | Fantasy-game field; not football data. |
| `squad_team_limit` | integer | No | Fantasy-game rule | — | `3` | Unverified | Fantasy-game field; not football data. |
| `squad_total_spend` | integer | No | Fantasy budget | £0.1m | `1000` | Unverified | 1000. Fantasy-game field; not football data. |
| `ui_currency_multiplier` | integer | No | Fantasy-game rule | — | `10` | Unverified | Fantasy-game field; not football data. |
| `ui_use_special_shirts` | boolean | No | Fantasy-game rule | — | `false` | Unverified | Fantasy-game field; not football data. |
| `ui_special_shirt_exclusions` | array | No | Fantasy-game rule | — | `[]` | Unverified | Fantasy-game field; not football data. |
| `stats_form_days` | integer | No | Form window setting | days | `30` | Unverified | 30, but elements.form matches the last 5 gameweeks instead (3.2). |
| `sys_vice_captain_enabled` | boolean | No | Fantasy-game rule | — | `true` | Unverified | Fantasy-game field; not football data. |
| `transfers_cap` | integer | No | Fantasy-game rule | — | `20` | Unverified | Fantasy-game field; not football data. |
| `transfers_sell_on_fee` | number | No | Fantasy-game rule | — | `0.5` | Unverified | Fantasy-game field; not football data. |
| `max_extra_free_transfers` | integer | No | Fantasy-game rule | — | `4` | Unverified | Fantasy-game field; not football data. |
| `league_h2h_tiebreak_stats` | array | No | Fantasy H2H tie-break order | array | `["+goals_scored", "-goals_conceded"]` | Unverified | Fantasy-game field; not football data. |
| `timezone` | string | No | Time zone of the game's times | text | `"UTC"` | Observed | "UTC". |

**`game_config.settings`:**

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `entry_per_event` | boolean | No | Fantasy-game rule | — | `false` | Unverified | Fantasy-game field; not football data. |
| `timezone` | string | No | Time zone of the game's times | text | `"UTC"` | Observed | "UTC". |
| `static_content_url` | string | No | Static content base URL | URL | `"https://fantasy.premierleague.com/gcs…"` | Observed | Contains "2026_27". |
| `price_change_deadlines` | array | No | Upcoming price-change times | array of datetimes | `["2026-12-17T00:00:00Z", "2026-12-18T00:00…` | Unverified | Fantasy-game field; not football data. |

**`game_config.status`:**

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `price_change_last_updated` | string | No | Last price update | datetime (UTC) | `"2026-12-16T15:35:12.002375Z"` | Unverified | 2026-12-16T15:35:12Z, 7 minutes before capture. Fantasy-game field; not football data. |

**`game_config.scoring`:** some values are objects keyed by position (`GKP`, `DEF`, `MID`, `FWD`). The Example column shows the value.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `long_play` | integer | No | FPL points for minutes (60 or more) | FPL points | `2` | Observed | explain minutes points: 2 when minutes ≥ 60, 1 below, 0 for no minutes. |
| `short_play` | integer | No | FPL points for minutes (1 to 59) | FPL points | `1` | Observed | explain minutes points: 2 when minutes ≥ 60, 1 below, 0 for no minutes. |
| `goals_conceded` | object | No | FPL points setting for goals_conceded | FPL points | `{"DEF": -1, "FWD": 0, "GKP": -1, "MID": 0}` | Unverified | Not value × points in explain: applied through thresholds not given here. Object by position. |
| `saves` | integer | No | FPL points setting for saves | FPL points | `1` | Unverified | Not value × points in explain: applied through thresholds not given here. |
| `goals_scored` | object | No | FPL points per unit of goals_scored | FPL points | `{"DEF": 6, "FWD": 4, "GKP": 10, "MID": 5}` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `assists` | integer | No | FPL points per unit of assists | FPL points | `3` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `clean_sheets` | object | No | FPL points per unit of clean_sheets | FPL points | `{"DEF": 4, "FWD": 0, "GKP": 4, "MID": 1}` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `penalties_saved` | integer | No | FPL points per unit of penalties_saved | FPL points | `5` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `penalties_missed` | integer | No | FPL points per unit of penalties_missed | FPL points | `-2` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `yellow_cards` | integer | No | FPL points per unit of yellow_cards | FPL points | `-1` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `red_cards` | integer | No | FPL points per unit of red_cards | FPL points | `-3` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `own_goals` | integer | No | FPL points per unit of own_goals | FPL points | `-2` | Observed | Points in explain equal value × this (per position where it is an object) in every row. |
| `bonus` | integer | No | FPL points setting for bonus | FPL points | `1` | Unverified | Not value × points in explain: applied through thresholds not given here. |
| `bps` | integer | No | FPL points setting for bps | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `influence` | integer | No | FPL points setting for influence | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `creativity` | integer | No | FPL points setting for creativity | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `threat` | integer | No | FPL points setting for threat | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `ict_index` | integer | No | FPL points setting for ict_index | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `special_multiplier` | integer | No | FPL points setting for special_multiplier | FPL points | `1` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `tackles` | integer | No | FPL points setting for tackles | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `clearances_blocks_interceptions` | integer | No | FPL points setting for clearances_blocks_interceptions | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `recoveries` | integer | No | FPL points setting for recoveries | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `defensive_contribution` | object | No | FPL points setting for defensive_contribution | FPL points | `{"DEF": 2, "FWD": 2, "GKP": 0, "MID": 2}` | Unverified | Not value × points in explain: applied through thresholds not given here. Object by position. |
| `starts` | integer | No | FPL points setting for starts | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `mng_goals_scored` | object | No | Manager-chip scoring setting mng_goals_scored | FPL points | `{"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `mng_clean_sheets` | object | No | Manager-chip scoring setting mng_clean_sheets | FPL points | `{"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `mng_win` | object | No | Manager-chip scoring setting mng_win | FPL points | `{"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `mng_draw` | object | No | Manager-chip scoring setting mng_draw | FPL points | `{"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `mng_loss` | integer | No | Manager-chip scoring setting mng_loss | FPL points | `0` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `mng_underdog_win` | object | No | Manager-chip scoring setting mng_underdog_win | FPL points | `{"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `mng_underdog_draw` | object | No | Manager-chip scoring setting mng_underdog_draw | FPL points | `{"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}` | Unverified | Object by position; all 0. Fantasy-game field; not football data. |
| `expected_assists` | integer | No | FPL points setting for expected_assists | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `expected_goal_involvements` | integer | No | FPL points setting for expected_goal_involvements | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `expected_goals_conceded` | integer | No | FPL points setting for expected_goals_conceded | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |
| `expected_goals` | integer | No | FPL points setting for expected_goals | FPL points | `0` | Unverified | 0 or not applied directly in explain. Fantasy-game field; not football data. |

---

# 4. `/api/fixtures/`

## 4.1 Fixture record

The response is an array of 380 fixtures.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `code` | integer | No | Fixture code | id | `2645195` | Observed | Unique per fixture. Cross-season meaning Unverified. |
| `event` | integer | No | Gameweek, events.id | gameweek | `1` | Observed | Never null in this archive; 10 fixtures per gameweek. |
| `finished` | boolean | No | Match finished | boolean | `true` | Inferred | True for 150. A finished match is not the same as a data_checked gameweek. |
| `finished_provisional` | boolean | No | Match finished, provisionally | boolean | `true` | Unverified | Equal to finished for all 380, so the difference cannot be seen in this archive. |
| `id` | integer | No | Fixture ID for this season | id | `1` | Observed | 1–380. Referenced by history.fixture and explain.fixture. Not in kick-off order. |
| `kickoff_time` | string | No | Kick-off time | datetime (UTC) | `"2026-08-21T19:00:00Z"` | Observed | Never null. Equals history.kickoff_time for every played row. |
| `minutes` | integer | No | Match minutes elapsed | minutes | `90` | Inferred | 90 for finished, 0 for not started. |
| `provisional_start_time` | boolean | No | Kick-off time not yet confirmed | boolean | `false` | Inferred | False for all 380. |
| `started` | boolean | No | Match started | boolean | `true` | Observed | True for 150. |
| `team_a` | integer | No | Away club, teams.id | id | `7` | Observed |  |
| `team_a_score` | integer | Conditional (230/380) | Away goals | count | `1` | Observed | Null until started. |
| `team_h` | integer | No | Home club, teams.id | id | `1` | Observed |  |
| `team_h_score` | integer | Conditional (230/380) | Home goals | count | `3` | Observed | Null until started (230 null). |
| `stats` | array | No | Per-match player events | array | `[{"identifier": "goals_scored", "a": [], "…` | Observed | Empty before kick-off; 11 entries after. See 4.2. |
| `team_h_difficulty` | integer | No | FPL difficulty for the home club | rating | `2` | Unverified | Values 2–4. Equals element-summary fixtures.difficulty for home players. Fantasy-game field; not football data. |
| `team_a_difficulty` | integer | No | FPL difficulty for the away club | rating | `5` | Unverified | As above. Fantasy-game field; not football data. |
| `pulse_id` | integer | No | Pulse ID | id | `0` | Observed | 0 for all 380: not populated. |

## 4.2 `fixtures[].stats`

An array of 11 objects once a match has started, and empty before.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `identifier` | string | No | Statistic name | text | `"goals_scored"` | Observed | Always the same 11, in the same order: goals_scored, assists, own_goals, penalties_saved, penalties_missed, yellow_cards, red_cards, saves, bonus, bps, defensive_contribution. |
| `a` | array | No | Away players' values | array | `[{"value": 1, "element": 575}]` | Observed | See 4.3. |
| `h` | array | No | Home players' values | array | `[{"value": 1, "element": 12}, {"value": 1,…` | Observed | See 4.3. |

## 4.3 `fixtures[].stats[].h` and `.a`

Arrays of player entries: `h` for home players, `a` for away players.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `value` | integer | No | Value of the statistic in this match | by identifier | `1` | Observed | Zero values are omitted: no entry has value 0. All 10,570 entries equal the player's history row for the fixture. |
| `element` | integer | No | Player, elements.id | id | `12` | Observed |  |

---

# 5. `/api/event/{gw}/live/`

The response is `{"elements": [...]}`: one entry per player in the game during that gameweek. Players added later in the season are not listed for earlier gameweeks.

PL-Dashboard validates this endpoint during ingestion but does not store it in V1 (SYSTEM_ARCHITECTURE D6).

## 5.1 Element

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Player, elements.id | id | `1` | Observed |  |
| `explain` | array | No | FPL points breakdown | array | `[{"fixture": 1, "stats": [{"identifier": "…` | Observed | See 5.3. |
| `modified` | boolean | No | Modified flag | boolean | `false` | Unverified | False for all 9,950 rows; trigger unknown. |

## 5.2 `elements[].stats`

There are 31 keys: the 26 shared statistics, plus `total_points`, `in_dreamteam`, `played`, `can_auto_sub_out` and `can_auto_sub_in`. Their scope is the whole gameweek.

**[Unverified]** How a double gameweek is combined. Every gameweek in this archive had one fixture.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `minutes` | integer | No | Minutes played (API label "Minutes played") — this gameweek | minutes | `90` | Observed | Per-match maximum 90 in history: added time is not counted [Observed]. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `goals_scored` | integer | No | Goals scored — this gameweek | count | `1` | Observed | Counting rules not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `assists` | integer | No | Assists — this gameweek | count | `1` | Unverified | API label "Assists"; FPL's rule for what counts as an assist is not in the archive. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `clean_sheets` | integer | No | Clean sheets — this gameweek | count | `1` | Inferred | Per match: every 1 had minutes ≥ 60 and goals_conceded 0; every player with ≥ 60 minutes in a match where the team conceded 0 had 1 [Observed]. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `goals_conceded` | integer | No | Goals conceded — this gameweek | count | `4` | Inferred | Per player, not per team: teammates differ in 217 of 300 team-matches, never exceeding the team's conceded total [Observed]. Inferred: goals conceded while on the pitch. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `own_goals` | integer | No | Own goals — this gameweek | count | `1` | Observed | Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `penalties_saved` | integer | No | Penalties saved — this gameweek | count | `1` | Observed | Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `penalties_missed` | integer | No | Penalties missed — this gameweek | count | `1` | Observed | Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `yellow_cards` | integer | No | Yellow cards — this gameweek | count | `1` | Observed | Per-match maximum 1. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `red_cards` | integer | No | Red cards — this gameweek | count | `1` | Observed | Per-match maximum 1. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `saves` | integer | No | Saves — this gameweek | count | `1` | Observed | Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `bonus` | integer | No | Bonus (FPL bonus points) — this gameweek | FPL points | `2` | Observed | Per-match values 0–3. FPL scoring output. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `bps` | integer | No | Bonus Points System score — this gameweek | FPL index | `24` | Observed | Can be negative (minimum -23 per match). FPL's formula is not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `influence` | string (numeric) | No | Influence (FPL ICT component) — this gameweek | FPL index | `"11.8"` | Unverified | Numeric string, 1 decimal. Formula not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `creativity` | string (numeric) | No | Creativity (FPL ICT component) — this gameweek | FPL index | `"1.8"` | Unverified | Numeric string, 1 decimal. Formula not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `threat` | string (numeric) | No | Threat (FPL ICT component) — this gameweek | FPL index | `"1.0"` | Unverified | Numeric string, 1 decimal. Formula not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `ict_index` | string (numeric) | No | ICT Index — this gameweek | FPL index | `"1.2"` | Unverified | Numeric string. Equals (influence+creativity+threat)/10 within ±0.05 in 9,540 of 9,950 match rows only, so the exact formula is unknown. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `clearances_blocks_interceptions` | integer | No | Clearances, blocks and interceptions (one combined count) — this gameweek | count | `1` | Observed | Not separable into its three parts. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `recoveries` | integer | No | Recoveries — this gameweek | count | `8` | Observed | Definition not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `tackles` | integer | No | Tackles — this gameweek | count | `1` | Observed | Definition not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `defensive_contribution` | integer | No | Defensive Contribution — this gameweek | count | `4` | Observed | Formula differs by position, verified on every match row: DEF = clearances_blocks_interceptions + tackles; MID and FWD = that + recoveries; GKP always 0. Not comparable across positions. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `starts` | integer | No | Game(s) Started — this gameweek | count | `1` | Observed | 0 or 1 per match. 1,326 match rows have minutes > 0 and starts 0 (substitute appearances). Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `expected_goals` | string (numeric) | No | Expected Goals (xG) — this gameweek | xG | `"0.05"` | Observed | Numeric string, 2 decimals. Model not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `expected_assists` | string (numeric) | No | Expected Assists (xA) — this gameweek | xG | `"0.01"` | Observed | Numeric string, 2 decimals. Model not published. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `expected_goal_involvements` | string (numeric) | No | Expected Goal Involvements — this gameweek | xG | `"0.06"` | Observed | Equals expected_goals + expected_assists on all 9,950 match rows. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `expected_goals_conceded` | string (numeric) | No | Expected Goals Conceded — this gameweek | xG | `"0.20"` | Inferred | Numeric string. Per player, like goals_conceded. Equal to the player's history row for that round in all 9,950 rows (each gameweek had one fixture). |
| `total_points` | integer | No | FPL points for the gameweek | FPL points | `6` | Observed | Equals the sum of explain points for all rows. Fantasy-game field; not football data. |
| `in_dreamteam` | boolean | No | In the gameweek dream team | boolean | `false` | Unverified | Fantasy-game field; not football data. |
| `played` | boolean | No | Player appeared | boolean | `true` | Observed | True exactly when minutes > 0 (4,626 rows). |
| `can_auto_sub_out` | boolean | No | Fantasy auto-sub flag | boolean | `false` | Unverified | Fantasy-game field; not football data. |
| `can_auto_sub_in` | boolean | No | Fantasy auto-sub flag | boolean | `true` | Unverified | Fantasy-game field; not football data. |

## 5.3 `elements[].explain`

An array with one entry per fixture in the gameweek. Every row in this archive has exactly one entry.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `fixture` | integer | No | Fixture, fixtures.id | id | `1` | Observed | One explain entry per row in this archive. |
| `stats` | array | No | Points by statistic | array | `[{"identifier": "minutes", "points": 2, "v…` | Observed | See 5.3. |

**`explain[].stats`** is the points breakdown. 0-minute players have a single entry: `minutes`, value 0, points 0.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `identifier` | string | No | Statistic name | text | `"minutes"` | Observed | 13 identifiers seen (minutes, goals, assists, clean_sheets, goals_conceded, saves, bonus, cards, own_goals, penalties, defensive_contribution). |
| `points` | integer | No | FPL points from this statistic | FPL points | `2` | Observed |  |
| `value` | integer | No | Statistic value | by identifier | `90` | Observed |  |
| `points_modification` | integer | No | Points adjustment | FPL points | `0` | Unverified | 0 in every row. |

---

# 6. `/api/element-summary/{id}/`

The response is an object with three arrays: `history`, `history_past` and `fixtures`.

## 6.1 `history`: one row per match in the current season

Rows run from the round the player was added to the game up to the current round. They include 0-minute matches. The player's own club is not a field.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `element` | integer | No | Player, elements.id | id | `1` | Observed | Equals the requested ID. |
| `fixture` | integer | No | Fixture, fixtures.id | id | `1` | Observed | Every value exists in fixtures. |
| `opponent_team` | integer | No | Opponent, teams.id | id | `7` | Observed | Matches fixtures for every row. |
| `total_points` | integer | No | FPL points in the match | FPL points | `6` | Observed | Fantasy-game field; not football data. |
| `was_home` | boolean | No | Player's club was the home side | boolean | `true` | Observed | Use with fixture to get the player's club in that match; there is no own-club field. |
| `kickoff_time` | string | No | Kick-off | datetime (UTC) | `"2026-08-21T19:00:00Z"` | Observed | Equals fixtures.kickoff_time. |
| `team_h_score` | integer | No | Home goals | count | `3` | Observed | Equals fixtures. |
| `team_a_score` | integer | No | Away goals | count | `1` | Observed | Equals fixtures. |
| `round` | integer | No | Gameweek | gameweek | `1` | Observed | Equals fixtures.event. Contiguous from the first round to 15; no repeats. |
| `modified` | boolean | No | Modified flag | boolean | `false` | Unverified | False in all rows. |
| `minutes` | integer | No | Minutes played (API label "Minutes played") — this match | minutes | `90` | Observed | Per-match maximum 90 in history: added time is not counted [Observed]. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `goals_scored` | integer | No | Goals scored — this match | count | `1` | Observed | Counting rules not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `assists` | integer | No | Assists — this match | count | `1` | Unverified | API label "Assists"; FPL's rule for what counts as an assist is not in the archive. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `clean_sheets` | integer | No | Clean sheets — this match | count | `1` | Inferred | Per match: every 1 had minutes ≥ 60 and goals_conceded 0; every player with ≥ 60 minutes in a match where the team conceded 0 had 1 [Observed]. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `goals_conceded` | integer | No | Goals conceded — this match | count | `1` | Inferred | Per player, not per team: teammates differ in 217 of 300 team-matches, never exceeding the team's conceded total [Observed]. Inferred: goals conceded while on the pitch. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `own_goals` | integer | No | Own goals — this match | count | `1` | Observed | Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `penalties_saved` | integer | No | Penalties saved — this match | count | `1` | Observed | Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `penalties_missed` | integer | No | Penalties missed — this match | count | `1` | Observed | Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `yellow_cards` | integer | No | Yellow cards — this match | count | `1` | Observed | Per-match maximum 1. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `red_cards` | integer | No | Red cards — this match | count | `1` | Observed | Per-match maximum 1. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `saves` | integer | No | Saves — this match | count | `1` | Observed | Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `bonus` | integer | No | Bonus (FPL bonus points) — this match | FPL points | `3` | Observed | Per-match values 0–3. FPL scoring output. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `bps` | integer | No | Bonus Points System score — this match | FPL index | `24` | Observed | Can be negative (minimum -23 per match). FPL's formula is not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `influence` | string (numeric) | No | Influence (FPL ICT component) — this match | FPL index | `"11.8"` | Unverified | Numeric string, 1 decimal. Formula not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `creativity` | string (numeric) | No | Creativity (FPL ICT component) — this match | FPL index | `"0.2"` | Unverified | Numeric string, 1 decimal. Formula not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `threat` | string (numeric) | No | Threat (FPL ICT component) — this match | FPL index | `"13.0"` | Unverified | Numeric string, 1 decimal. Formula not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `ict_index` | string (numeric) | No | ICT Index — this match | FPL index | `"1.2"` | Unverified | Numeric string. Equals (influence+creativity+threat)/10 within ±0.05 in 9,540 of 9,950 match rows only, so the exact formula is unknown. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `clearances_blocks_interceptions` | integer | No | Clearances, blocks and interceptions (one combined count) — this match | count | `1` | Observed | Not separable into its three parts. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `recoveries` | integer | No | Recoveries — this match | count | `8` | Observed | Definition not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `tackles` | integer | No | Tackles — this match | count | `1` | Observed | Definition not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `defensive_contribution` | integer | No | Defensive Contribution — this match | count | `5` | Observed | Formula differs by position, verified on every match row: DEF = clearances_blocks_interceptions + tackles; MID and FWD = that + recoveries; GKP always 0. Not comparable across positions. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `starts` | integer | No | Game(s) Started — this match | count | `1` | Observed | 0 or 1 per match. 1,326 match rows have minutes > 0 and starts 0 (substitute appearances). Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `expected_goals` | string (numeric) | No | Expected Goals (xG) — this match | xG | `"0.18"` | Observed | Numeric string, 2 decimals. Model not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `expected_assists` | string (numeric) | No | Expected Assists (xA) — this match | xG | `"0.01"` | Observed | Numeric string, 2 decimals. Model not published. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `expected_goal_involvements` | string (numeric) | No | Expected Goal Involvements — this match | xG | `"0.01"` | Observed | Equals expected_goals + expected_assists on all 9,950 match rows. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `expected_goals_conceded` | string (numeric) | No | Expected Goals Conceded — this match | xG | `"0.20"` | Inferred | Numeric string. Per player, like goals_conceded. Rows exist for 0-minute matches; every statistic is 0 in those rows. |
| `value` | integer | No | Fantasy price at the time | £0.1m | `60` | Inferred | Range 38–158. Fantasy-game field; not football data. |
| `transfers_balance` | integer | No | Net fantasy transfers | count | `24756` | Observed | Equals transfers_in − transfers_out in 9,948 of 9,950 rows. Fantasy-game field; not football data. |
| `selected` | integer | No | FPL teams selecting the player | count | `3347153` | Unverified | Fantasy-game field; not football data. |
| `transfers_in` | integer | No | Fantasy transfers in | count | `106734` | Unverified | Fantasy-game field; not football data. |
| `transfers_out` | integer | No | Fantasy transfers out | count | `81978` | Unverified | Fantasy-game field; not football data. |

## 6.2 `history_past`: one row per earlier season

These are **season totals, not match records.** There is no club, position or appearance count. Rows are in season order. 144 players have none.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `season_name` | string | No | Season | text "YYYY/YY" | `"2021/22"` | Observed | 2006/07–2025/26; one row per season per player; 102 players have gaps between seasons. |
| `element_code` | integer | No | Player, elements.code | id | `154561` | Observed | Not elements.id. |
| `start_cost` | integer | No | Fantasy price at season start | £0.1m | `45` | Unverified | Fantasy-game field; not football data. |
| `end_cost` | integer | No | Fantasy price at season end | £0.1m | `44` | Unverified | Fantasy-game field; not football data. |
| `total_points` | integer | No | FPL points in the season | FPL points | `95` | Observed | Fantasy-game field; not football data. |
| `minutes` | integer | No | Minutes played (API label "Minutes played") — past-season total | minutes | `2160` | Observed | Per-match maximum 90 in history: added time is not counted [Observed]. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `goals_scored` | integer | No | Goals scored — past-season total | count | `2` | Observed | Counting rules not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `assists` | integer | No | Assists — past-season total | count | `5` | Unverified | API label "Assists"; FPL's rule for what counts as an assist is not in the archive. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `clean_sheets` | integer | No | Clean sheets — past-season total | count | `8` | Inferred | Per match: every 1 had minutes ≥ 60 and goals_conceded 0; every player with ≥ 60 minutes in a match where the team conceded 0 had 1 [Observed]. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `goals_conceded` | integer | No | Goals conceded — past-season total | count | `27` | Inferred | Per player, not per team: teammates differ in 217 of 300 team-matches, never exceeding the team's conceded total [Observed]. Inferred: goals conceded while on the pitch. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `own_goals` | integer | No | Own goals — past-season total | count | `1` | Observed | Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `penalties_saved` | integer | No | Penalties saved — past-season total | count | `1` | Observed | Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `penalties_missed` | integer | No | Penalties missed — past-season total | count | `1` | Observed | Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `yellow_cards` | integer | No | Yellow cards — past-season total | count | `1` | Observed | Per-match maximum 1. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `red_cards` | integer | No | Red cards — past-season total | count | `1` | Observed | Per-match maximum 1. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `saves` | integer | No | Saves — past-season total | count | `78` | Observed | Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `bonus` | integer | No | Bonus (FPL bonus points) — past-season total | FPL points | `5` | Observed | Per-match values 0–3. FPL scoring output. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `bps` | integer | No | Bonus Points System score — past-season total | FPL index | `496` | Observed | Can be negative (minimum -23 per match). FPL's formula is not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `influence` | string (numeric) | No | Influence (FPL ICT component) — past-season total | FPL index | `"593.4"` | Unverified | Numeric string, 1 decimal. Formula not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `creativity` | string (numeric) | No | Creativity (FPL ICT component) — past-season total | FPL index | `"10.0"` | Unverified | Numeric string, 1 decimal. Formula not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `threat` | string (numeric) | No | Threat (FPL ICT component) — past-season total | FPL index | `"4.0"` | Unverified | Numeric string, 1 decimal. Formula not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `ict_index` | string (numeric) | No | ICT Index — past-season total | FPL index | `"60.1"` | Unverified | Numeric string. Equals (influence+creativity+threat)/10 within ±0.05 in 9,540 of 9,950 match rows only, so the exact formula is unknown. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `clearances_blocks_interceptions` | integer | No | Clearances, blocks and interceptions (one combined count) — past-season total | count | `37` | Observed | Not separable into its three parts. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `recoveries` | integer | No | Recoveries — past-season total | count | `304` | Observed | Definition not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `tackles` | integer | No | Tackles — past-season total | count | `1` | Observed | Definition not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `defensive_contribution` | integer | No | Defensive Contribution — past-season total | count | `82` | Observed | Formula differs by position, verified on every match row: DEF = clearances_blocks_interceptions + tackles; MID and FWD = that + recoveries; GKP always 0. Not comparable across positions. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `starts` | integer | No | Game(s) Started — past-season total | count | `38` | Observed | 0 or 1 per match. 1,326 match rows have minutes > 0 and starts 0 (substitute appearances). Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `expected_goals` | string (numeric) | No | Expected Goals (xG) — past-season total | xG | `"0.11"` | Observed | Numeric string, 2 decimals. Model not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `expected_assists` | string (numeric) | No | Expected Assists (xA) — past-season total | xG | `"0.12"` | Observed | Numeric string, 2 decimals. Model not published. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `expected_goal_involvements` | string (numeric) | No | Expected Goal Involvements — past-season total | xG | `"0.23"` | Observed | Equals expected_goals + expected_assists on all 9,950 match rows. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |
| `expected_goals_conceded` | string (numeric) | No | Expected Goals Conceded — past-season total | xG | `"50.12"` | Inferred | Numeric string. Per player, like goals_conceded. Season total. Zero is not reliable as a true zero for older seasons: see section 8. |

## 6.3 `fixtures`: the player's remaining matches

There are 23 rows for every player (gameweeks 16–38). This is the same information as `fixtures/`, seen from the player's club.

| Field | Data type | Nullable | Meaning | Unit | Example | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| `id` | integer | No | Fixture, fixtures.id | id | `151` | Observed |  |
| `code` | integer | No | fixtures.code | id | `2645346` | Observed |  |
| `team_h` | integer | No | Home club | id | `1` | Observed |  |
| `team_h_score` | null | Yes (always) | Home goals | count | null | Observed | Null for all (future matches). |
| `team_a` | integer | No | Away club | id | `16` | Observed |  |
| `team_a_score` | null | Yes (always) | Away goals | count | null | Observed | Null for all. |
| `event` | integer | No | Gameweek | gameweek | `16` | Observed | 16–38. |
| `finished` | boolean | No | Finished | boolean | `false` | Observed | False for all. |
| `minutes` | integer | No | Minutes | minutes | `0` | Observed | 0 for all. |
| `provisional_start_time` | boolean | No | As fixtures | boolean | `false` | Observed |  |
| `kickoff_time` | string | No | Kick-off | datetime (UTC) | `"2026-12-20T16:30:00Z"` | Observed |  |
| `event_name` | string | No | Gameweek label | text | `"Gameweek 16"` | Observed | Equals events.name. |
| `is_home` | boolean | No | Player's club is at home | boolean | `true` | Observed | Consistent with elements.team for every row. |
| `difficulty` | integer | No | FPL difficulty for the player's club | rating | `2` | Unverified | Equals team_h_difficulty or team_a_difficulty in fixtures for every row. Fantasy-game field; not football data. |

---

# 7. Open questions investigated

The numbers refer to the questions in FPL_ENDPOINT_INVENTORY.md section 7.

## 7.1 Player status codes (question 2)

Observed: what each code appears with in the same records (683 players).

| `status` | Players | `news` | `chance_of_playing_next_round` | `can_select` | Typical news text | Reading |
|---|---|---|---|---|---|---|
| `a` | 481 | always empty | null (261) or 100 (220) | true | — | Available **[Inferred]** |
| `d` | 28 | always set | 75, 50 or 25 | true | "Hamstring injury - 75% chance of playing" | Doubtful **[Inferred]** |
| `i` | 66 | always set | 0 | true | "Knee injury - Unknown return date", "Thigh injury - Expected back 27 Dec" | Injured **[Inferred]** |
| `s` | 1 | set | 0 | true | "Suspended until 27 Dec" | Suspended **[Inferred]** |
| `n` | 1 | set | 0 | true | "Ineligible to face parent club - Expected back 21 Dec" | Not available for the match (loan terms) **[Inferred]** |
| `u` | 106 | always set | 0 | **false** | "Has joined Al Hilal permanently", "Has joined … on loan for the rest of the season", "has departed the club as a free agent", "not included in squad", "has returned to …" | Unavailable: left the club or league, or not in the squad **[Inferred]** |

- **[Observed]** `removed` is false for all 106 `u` players. `u` players stay in `elements`, still have their history, and still have a Premier League club ID (1–20) in `team`. 7 of them have minutes this season.
- **[Unverified]** The official definitions, and whether `u` always means the player has left. The text "not included in squad" shows that it does not always.
- **[Provisional mapping]** For FR-69, PL-Dashboard treats `u` as the FPL signal that a player is no longer available to the league (DATA_SOURCE_ANALYSIS.md 14.1). This is a provider rule, not an official definition. The original `status` value is kept.
- **Known false positives:** elements 171 and 527 have status `u` with the news text "not included in squad." They appear to remain at their club **[Inferred]**, but the mapping marks them inactive. The news text is not used to separate them.

## 7.2 Answers

| Question | Status | Finding |
|---|---|---|
| 1. `teams.position` | Partly resolved | Matches a league table computed from fixtures for all 20 clubs **[Observed]**. Tie-break rules and update timing remain Unverified. |
| 2. Status codes | Partly resolved | See 7.1. Meanings are inferred from news text. |
| 3. Removed players | Unverified | None removed in this archive. Departed (`u`) players stay in every endpoint. |
| 4. Double and blank gameweeks | Unverified | None present: 10 fixtures in every gameweek, one `explain` entry per row. |
| 5. `finished` and `finished_provisional` | Unverified | Equal in all 380 fixtures. Also, a **finished fixture** (`fixtures.finished`) is not the same as a **finalised gameweek** (`events.data_checked`). |
| 6. `modified` | Unverified | False in all `history` and `event-live` rows. |
| 7. `history_past` reliability | Partly resolved | Structure: one row per season, no duplicates, in order. 102 players have gaps between seasons. **Zeros for statistics not recorded in older seasons** (section 8). No per-match data is available to check the totals against. |
| 8. ID stability | Partly resolved | Within the season, all joins hold (2.1). `code` links to `history_past.element_code` across 20 seasons. Club and fixture codes across seasons: Unverified. Fixture `pulse_id` is unpopulated. |
| 9. Mid-season additions | Partly resolved | 73 players (IDs 611–683) start in later rounds. They have no rows, and are absent from event-live, for earlier rounds. Their first round is when they were added to the game, not `team_join_date` (e.g. ID 672 joined 2026-07-01, first round 10). Whether earlier matches are ever back-filled is Unverified; one capture cannot show it. |
| 10. Live behaviour | Unverified | The only capture was taken between gameweeks. |
| 11. `sub_positions_locked` | Unverified | `[12]` for GKP and `[]` otherwise. 12 is not a position ID, and player ID 12 is a midfielder. The meaning cannot be found from the archive. |

---

# 8. Data-quality observations

1. **In older `history_past` seasons, zero means "not recorded".** Count of rows with minutes > 0 that have a non-zero value, by season:

   | Season | Rows | xG > 0 | starts > 0 | tackles > 0 | recoveries > 0 | CBI > 0 | def. contribution > 0 |
   |---|---|---|---|---|---|---|---|
   | up to 2021/22 | 594 | 0 | 0 | 0 | 0 | 0 | 0 |
   | 2022/23 | 206 | 184 | 193 | 0 | 0 | 0 | 0 |
   | 2023/24 | 252 | 213 | 234 | 0 | 0 | 0 | 0 |
   | 2024/25 | 327 | 281 | 300 | 0 | 0 | 0 | 298 |
   | 2025/26 | 409 | 345 | 374 | 370 | 400 | 384 | 371 |

   - **[Observed]** Expected-goals statistics and `starts` are 0 for every season before 2022/23.
   - **[Observed]** `tackles`, `recoveries` and `clearances_blocks_interceptions` are 0 before 2025/26.
   - **[Observed]** `defensive_contribution` is non-zero in 2024/25, even though its components are 0 there.
   - **[Inferred]** These are not recorded, not genuine zeros. The API does not mark them as missing.
2. **Numbers sent as strings.** Expected-goals fields, ICT fields, `form`, `points_per_game`, `selected_by_percent`, `value_*`, `ep_*` and `price_change_percent` are strings. xG strings always have 2 decimals, and ICT strings 1.
3. **Fields that are never populated:**
   - `teams`: `played`, `win`, `draw`, `loss`, `points` (all 0); `form`, `strength`, `team_division` (all null); `strength_attack_*` and `strength_defence_*` (all 0); `link_url` (all empty).
   - `fixtures.pulse_id` (all 0).
   - `elements.squad_number` (all null); `penalties_text` (all empty).
   - `events.release_time` (all null).
4. **The 14 players with no `birth_date`** also have no `region` or `team_join_date`. They are the same 14.
5. **`defensive_contribution` has a different formula per position** (2.3). It is not comparable across positions.
6. **Several calculated FPL fields are proven:** the 9 `*_per_90` fields, `points_per_game`, `value_season`, `value_form`, `form` (last 5 gameweeks), `cost_change_start`, `dreamteam_count` and `event_points`.
7. **Some are not:**
   - `ict_index` matches (I+C+T)/10 in only 9,540 of 9,950 rows.
   - The `*_rank` fields match no ranking rule tested.
   - `transfers_in` doesn't equal the sum of history.
   - `in_dreamteam` differs from gameweek 15 for 20 players.
   - `transfers_balance` ≠ in − out in 2 rows.
8. **`fixtures.stats` omits zero values** and covers only 11 statistics. It is not a complete per-match player table: `history` is.
9. **Per-match `minutes` never exceeds 90.** Added time is not counted.
10. **`web_name` is not unique** (21 duplicates).

---

# 9. Changes since version 0.1

| Change | Reason |
|---|---|
| **Corrected** descriptions in `teams`, `element_types` and `events` that had been filled in from a generic template. In v0.1, `teams.code` and `teams.id` were described as player keys, and `element_types.id` and `events.id` as "FPL player id". | They were wrong |
| **Corrected** `teams.id`: it is 1–20, alphabetical by name. Previously described as reassigned "as clubs are promoted and relegated", which can't be confirmed from one season. | Unsupported |
| **Corrected** `clean_sheets`, `assists` and the `elements` status descriptions. They now give evidence and confidence instead of outside knowledge. | Unsupported |
| **Corrected** `form`: it is the last 5 gameweeks, not "recent 30 days". | Proven from data |
| **Added** Nullable, Example and Confidence columns, nested structures, the `game_config` and `game_settings` objects, verified relationships, status codes and historical zero patterns. | Requested scope |
| **Removed** the "Used in V1" column and the "Derived fields" section. | These are analytical decisions, outside this dictionary |
| **Kept** the key findings that were valid: `code` as the cross-season player key, `opta_code` = "p" + code, the `defensive_contribution` formula, numeric strings, and per-90 values matching our own calculation. | Re-verified |
| **Post-review update (2026-12-17):** section 7.1 records the provisional `u` mapping and its two known false positives (OQ-05) | Approved resolution |
| **Clarified (v0.3):** `code` is the cross-season *matching attribute*, not PL-Dashboard's internal key. The v0.1 finding "`code` as the cross-season player key" still holds as a fact about FPL; the key decision is SYSTEM_ARCHITECTURE D5. Also noted that event-live is validated but not stored (D6). | OQ-06 resolved; D6 |

---

**End of DATA_DICTIONARY v0.3**
