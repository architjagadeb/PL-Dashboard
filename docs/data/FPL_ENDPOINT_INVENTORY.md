# PL-Dashboard
## FPL Endpoint Inventory

**Version:** 0.1  
**Status:** Initial Draft, for review  
**Related Documents:** DATA_SOURCE_ANALYSIS.md, DATA_DICTIONARY.md, ROADMAP.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Source:** raw archive run `20261216T154842Z` (2026-12-16, season 2026-27)

---

# 1. Scope and methodology

**Scope.** This document lists every FPL endpoint in the raw archive, with its shape, granularity and coverage. It does not define every field; DATA_DICTIONARY.md v0.1 has a preliminary field list, and the full field-level dictionary is the next task. It does not cover database design or analytical methods.

**Method.**
- **Read-only.** Only the archived responses under `data/raw/fpl/2026-27/` were read. No live API requests were made, and the archive and script were not changed.
- **Files read:**
  - the run manifest;
  - the bootstrap and fixtures responses;
  - all 15 `event-live` responses;
  - all 683 `element-summary` responses.
- **How they were checked:** each file was decompressed and parsed. Shapes, counts and cross-references were computed with small read-only scripts.

**How statements are marked.** Statements are marked by how certain they are:

| Mark | Meaning |
|---|---|
| **[Observed]** | Seen directly in the archived data, or computed from it. |
| **[Inferred]** | A reasonable reading supported by the data, but not confirmed by any FPL documentation. FPL publishes none. |
| **[Unverified]** | Suggested only by a field name or by outside knowledge. It needs checking before anything relies on it. |

---

# 2. Archive overview

| Item | Value **[Observed]** |
|---|---|
| Run | `20261216T154842Z`, status `complete`, 700 requests, 0 failures |
| Capture window (UTC) | 2026-12-16, 15:48:42 to 16:00:26 |
| Current gameweek at capture | 15, with `data_checked = true` |
| Raw size | 22,659,872 bytes, gzipped on disk |
| Response format | Every response's `Content-Type` was `application/json`, with no content encoding |
| Manifest version | 1: no finality labels. This run predates the snapshot/final labelling. |

```
data/raw/fpl/2026-27/
  bootstrap-static/                 1 response
  fixtures/                         1 response
  event-live/<gw>/                  15 responses (gw = 1..15)
  element-summary/<player_id>/      683 responses (player_id = 1..683)
  runs/                             manifest + verification report
```

Each response has a `.meta.json` sidecar holding its source URL, retrieval time, HTTP status and SHA-256 hash.

---

# 3. Endpoint inventory

| # | Endpoint pattern | Archive folder | Responses | Top-level JSON | Granularity | Season coverage |
|---|---|---|---|---|---|---|
| 1 | `/api/bootstrap-static/` | `bootstrap-static/` | 1 | object, 11 keys | Several: game, gameweek, team, position, player (season to date) | Current season only |
| 2 | `/api/fixtures/` | `fixtures/` | 1 | array of 380 objects | Fixture (match) | Current season only: played and scheduled matches |
| 3 | `/api/event/{gw}/live/` | `event-live/{gw}/` | 15 (gw 1–15) | object with one key, `elements` | Player × gameweek | Current season only |
| 4 | `/api/element-summary/{id}/` | `element-summary/{id}/` | 683 (id 1–683) | object with keys `fixtures`, `history`, `history_past` | Player; inside it player × match and player × past season | **Current and historical** |

**Variations [Observed]:**
- `event/{gw}/live/` varies by gameweek number. Gameweeks 1–15 are archived. Gameweeks 16–38 had not been played.
- `element-summary/{id}/` varies by player ID. IDs 1–683 are archived, one for every player in `bootstrap-static.elements`.
- The two other endpoints take no parameters.

---

# 4. Endpoint details

## 4.1 `bootstrap-static/`

**Shape [Observed]:** an object with the following keys.

| Key | Type and size | Observed content |
|---|---|---|
| `elements` | array, 683 | One object per player, with 109 keys. Identity (for example `id` 1, `code` 154561, `web_name` "Raya", `opta_code` "p154561", `birth_date` "1995-09-15", `team_join_date` "2024-07-04"). Club (`team`), position (`element_type`) and `status`. Season-to-date statistics (for example `minutes` 1329, `expected_goals` "0.00"). FPL ranks and per-90 values. Fantasy-game fields (price, ownership, transfers). |
| `teams` | array, 20 | One object per club, with 22 keys: `id`, `code`, `name`, `short_name`, `position`, `pulse_id`, and `strength_*` ratings. |
| `events` | array, 38 | One object per gameweek, with 29 keys: `id`, `deadline_time`, `finished`, `data_checked`, `is_current`/`is_previous`/`is_next`, and fantasy aggregates (average score, chip plays, most captained, `top_element_info`). |
| `element_types` | array, 4 | The positions: GKP 77, DEF 223, MID 303, FWD 80 players (`element_count`). |
| `element_stats` | array, 26 | `{label, name}` pairs naming the 26 statistics in player records, for example `{"label": "Expected Goals", "name": "expected_goals"}`. |
| `phases` | array, 12 | Named gameweek ranges: "Overall" 1–38, monthly phases (for example "December" 13–18), and "Festive Fixtures" 16–19. |
| `chips` | array, 8 | Fantasy chips (wildcard, freehit, bboost, 3xc), each in two halves (gameweeks 1/2–19 and 20–38). |
| `contests` | array, 1 | "Festive Fixtures", shown in gameweeks 14–20. |
| `game_settings` | object, 35 keys | Fantasy rules: squad size 15, budget 1000, `timezone` "UTC", `stats_form_days` 30. |
| `game_config` | object: `settings`, `rules`, `status`, `scoring` | Fantasy configuration. `scoring` gives the points value of each statistic. |
| `total_players` | integer | 11,430,170 |

**What it provides:** a snapshot of the current season at the moment of capture. It holds the player list with season-to-date totals, the club list, the gameweek calendar and its state, and the fantasy-game configuration.

**Findings:**
- **[Observed]** Every `teams` record has `played`, `win`, `draw`, `loss` and `points` equal to 0, and `form` and `strength` equal to null. So these fields do not hold the league standings.
- **[Observed]** `teams.position` (values 1–20) matched, for all 20 clubs, a league table computed from the finished fixtures in `fixtures/` (points, then goal difference, then goals scored).
- **[Inferred]** `position` is the current league position. The tie-break order FPL uses is not confirmed, because the table matched without needing to test tied cases.
- **[Observed]** `events`: gameweeks 1–15 have `finished = true` and `data_checked = true`. Gameweek 15 is current.
- **[Observed]** `elements.status` values: `a` 481, `u` 106, `i` 66, `d` 28, `n` 1, `s` 1. `removed` is false for all players.
- **[Unverified]** What each status code means (available, unavailable, injured, doubtful and so on). The codes are not defined anywhere in the response.

## 4.2 `fixtures/`

**Shape [Observed]:** an array of 380 objects, each with 17 keys: `id`, `code`, `event`, `kickoff_time`, `team_h`, `team_a`, `team_h_score`, `team_a_score`, `finished`, `finished_provisional`, `started`, `minutes`, `provisional_start_time`, `stats`, `team_h_difficulty`, `team_a_difficulty` and `pulse_id`.

**What it provides:** every match of the season, with both clubs, kick-off time, state and score. Played matches also list per-match player events.

**Findings:**
- **[Observed]** 380 fixtures, exactly 10 in each of the 38 gameweeks.
  - No fixture has a null `event`.
  - Kick-off times run from 2026-08-21 to 2027-05-30, and none is null.
- **[Observed]** 150 fixtures are `started`, `finished` and `finished_provisional`, which is gameweeks 1–15. The other 230 have not started: their scores are null and `stats` is empty.
- **[Observed]** Example of a finished fixture: `id` 1, `event` 1, `team_h` 1 v `team_a` 7, score 3–0, kick-off 2026-08-21T19:00:00Z, `minutes` 90.
- **[Observed]** `stats` is an array of 11 entries, each shaped `{identifier, h: [...], a: [...]}`, with lists of `{element, value}`. The identifiers are `goals_scored`, `assists`, `own_goals`, `penalties_saved`, `penalties_missed`, `yellow_cards`, `red_cards`, `saves`, `bonus`, `bps` and `defensive_contribution`.
  - Example: fixture 1 `goals_scored` → `h: [{element 12, value 1}, {element 15, value 1}, {element 26, value 1}]`, `a: []`.
- **[Observed]** The `stats` lists do not include xG, minutes, tackles, recoveries or CBI. Those appear only in the player-level endpoints.
- **[Unverified]** What the `team_h_difficulty` and `team_a_difficulty` scales mean, and what distinguishes `finished_provisional` from `finished`. In this archive, all 150 played fixtures have both flags true.

## 4.3 `event/{gw}/live/`

**Shape [Observed]:** `{"elements": [...]}`. Each element has the keys `id`, `stats`, `explain` and `modified`.

| Key | Observed content |
|---|---|
| `id` | Player ID, the same ID space as `bootstrap-static.elements.id` |
| `stats` | 31 keys: the 26 `element_stats`, plus `total_points`, `in_dreamteam`, `played`, `can_auto_sub_out` and `can_auto_sub_in`. Example, gameweek 15, player 1: `minutes` 90, `starts` 1, `goals_scored` 0, `expected_goals` "0.00", `total_points` 2. |
| `explain` | A list of `{fixture, stats: [{identifier, value, points, points_modification}]}`. Example: `{"fixture": 141, "stats": [{"identifier": "minutes", "value": 90, "points": 2, ...}]}` |
| `modified` | Boolean |

**What it provides:** each player's statistics and FPL points for one gameweek.

**Findings:**
- **[Observed]** The number of players listed rises through the season:

  | Gameweek | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | Players | 610 | 626 | 654 | 659 | 667 | 667 | 668 | 669 | 670 | 672 | 674 | 675 | 677 | 679 | 683 |

  These counts match, gameweek by gameweek, the number of `element-summary` history rows for that round.
- **[Inferred]** Players added to the game during the season appear from the gameweek they were added. For example, 16 players' history starts in round 2.
- **[Observed]** Every `explain` list has exactly one fixture (9,950 of 9,950). So the archive has no double gameweeks so far, and the fixture count suggests no blank gameweeks either.
- **[Unverified]** How a double gameweek would appear in `stats` (summed or otherwise) and in `explain`. The archive contains none to check against.

## 4.4 `element-summary/{id}/`

**Shape [Observed]:** an object with three arrays.

| Key | Granularity | Observed content |
|---|---|---|
| `history` | Player × match, current season | 9,950 rows across 683 players; 1–15 per player (610 players have 15). Each row has `element`, `fixture`, `opponent_team`, `was_home`, `kickoff_time`, `round`, both scores, `modified`, the 26 statistics, `total_points`, and fantasy fields (`value`, `selected`, `transfers_*`). Example, player 1, round 1: fixture 1, opponent 7, home, 90 minutes. |
| `history_past` | Player × past season | 2,117 rows. Each has `season_name`, `element_code`, `start_cost`, `end_cost`, `total_points` and the 26 statistics as season totals. Example, player 1: `season_name` "2021/22", `element_code` 154561. |
| `fixtures` | Player's remaining matches | Exactly 23 rows for every player (gameweeks 16–38). Example, player 1: fixture 151, gameweek 16, home v club 16, `difficulty` 2. |

**What it provides:** one player's per-match record for the current season, their per-season totals for earlier seasons, and their remaining fixtures.

**Findings:**
- **[Observed]** `history` includes matches where the player had 0 minutes: 5,324 of 9,950 rows.
- **[Observed]** No round repeats within a player's `history`, and no row has `modified = true`.
- **[Observed]** For every player, `history` minutes sum to the bootstrap `minutes`. The summary is consistent with the snapshot.
- **[Observed]** `history` rows have **no field for the player's own club**. That can be derived from `fixture` and `was_home` using `fixtures/`. Doing so shows **17 players who changed club** during their history, all at round 2 or 3. Example: player 147 (Tosin) changed at round 3, and his `team_join_date` is 2026-09-01. **[Inferred]** These are summer-window transfers between Premier League clubs.
- **[Observed]** `history_past` covers 20 seasons, from 2006/07 (1 player) to 2025/26 (485 players). 144 players have no past seasons.
- **[Observed]** `history_past` rows have **no club, position, appearances or starts-by-match**. They hold season totals and fantasy prices only.
- **[Observed]** `history_past` is keyed by `element_code`, which equals `bootstrap-static.elements.code` (for example 154561 for player 1). It is not keyed by the current-season `id`.

---

# 5. Data granularity and historical coverage

| Granularity | Endpoint(s) | Current season | Earlier seasons |
|---|---|---|---|
| Player, season to date | `bootstrap-static.elements` | Yes | No |
| Player × match | `element-summary.history` | Yes, rounds 1–15 | **No** |
| Player × gameweek | `event/{gw}/live` | Yes, gameweeks 1–15 | **No** |
| Player × season | `element-summary.history_past` | No (current season is in `history`) | Yes, 2006/07–2025/26, totals only |
| Match | `fixtures` | Yes, all 380 (150 played) | **No** |
| Match × player events | `fixtures.stats` (11 identifiers) | Yes, played matches | **No** |
| Club | `bootstrap-static.teams` | Yes (identity and position; no standings counts) | **No** |
| Gameweek calendar | `bootstrap-static.events`, `phases` | Yes | **No** |
| Position | `bootstrap-static.element_types` | Yes, 4 positions | **No** |

**[Observed]** In this archive, the only historical (pre-2026/27) data is `history_past`: season totals per player, with no club or position. No endpoint returns earlier seasons' matches, fixtures or clubs.

---

# 6. Missing information and limitations

1. **Limits of a single run.** There is one capture at one moment. The archive shows nothing about how responses change during a live gameweek, how corrections appear, or what happens at season rollover.
2. **Endpoints not archived.** Manager, league, team-picks, transfers, dream-team and set-piece endpoints were not archived, by design. Whether other relevant public endpoints exist can't be determined from the archive.
3. **League standings.** The `teams` win, draw, loss, played and points fields are all 0. Only `position` is populated, and standings counts would have to be computed from `fixtures/`.
4. **Player club history.** There is no explicit club per match, and no club or position for past seasons.
5. **Position granularity.** There are 4 positions only (`element_types`). **[Observed]** Player records have no sub-position field. `element_types.sub_positions_locked` is `[12]` for GKP and `[]` for DEF, MID and FWD. **[Unverified]** It looks like a fantasy-game setting rather than a playing role.
6. **Statistics coverage.** The 26 statistics in `element_stats` are the complete set of football statistics across all endpoints. **[Observed]** No passing, carrying, dribbling, shooting-volume, aerial or pressing statistics appear anywhere.
7. **Untested scenarios.** The archive has no double or blank gameweeks, no removed players (`removed` is false for all), and no `modified = true` rows. How the API handles these is unknown.
8. **Numbers sent as strings.** **[Observed]** Some numeric values arrive as strings, for example `expected_goals` "0.00".
9. **Season label.** The API has no season field. The archive derives the season from gameweek 1's deadline year.

---

# 7. Questions requiring further investigation

1. **`teams.position`:**
   - Is it always the live league table?
   - Which tie-breakers does it use?
   - When does it update relative to `data_checked`?
2. **Status codes:** what do `status` codes `a`, `u`, `i`, `d`, `n` and `s` mean, and how do they relate to `removed`? Specifically, is `u` used for players who have left the league? (106 players have it.)
3. **Removed players:** what happens to `element-summary` and `history` when a player is removed or leaves mid-season?
4. **Double and blank gameweeks:** how do `event/{gw}/live.stats`, `explain` and `history` represent them? This can be checked once a double or blank gameweek occurs in 2026/27.
5. **`finished` and `finished_provisional`:** what separates them? Is there a window after a match when only one is true?
6. **`modified` flags:** what triggers `modified` in `history` and `event-live`, and do corrected values replace earlier ones in place?
7. **`history_past` reliability:**
   - Are its totals final and consistent with what the per-match data was at the time?
   - Does any past season have gaps?
8. **ID stability:**
   - Are `element_code` and `team.code` stable across seasons?
   - Do `opta_code` and `pulse_id` provide reliable cross-references?
   
   This needs data from a second season, or past-season responses, to confirm.
9. **Data completeness for new players:** for players added mid-season, are their earlier-round matches ever back-filled?
10. **Live behaviour:** how stale or volatile is `bootstrap-static` while matches are being played? This needs a capture taken during a gameweek. Under the current script defaults, that capture would be labelled snapshot or provisional.
11. **`sub_positions_locked`:** what does it mean (`[12]` for GKP)?

---

**End of FPL_ENDPOINT_INVENTORY v0.1**
