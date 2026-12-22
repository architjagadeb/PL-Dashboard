# PL-Dashboard
## Data Source Analysis — Fantasy Premier League API

**Version:** 0.4  
**Status:** Draft, for review  
**Related Documents:** FPL_ENDPOINT_INVENTORY.md, DATA_DICTIONARY.md, ANALYTICAL_FEASIBILITY.md, PRD.md, REQUIREMENTS.md, USER_STORIES.md, ACCEPTANCE_CRITERIA.md, ROADMAP.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Evidence:** raw archive run `20261216T154842Z` (2026-12-16, season 2026-27, after gameweek 15) and project documentation. No live API calls were made for this version.

> **Layout in v0.3.** Sections 1–6 and 9–11 are the source assessment. Sections 7 (terms of use) and 8 (raw archive) keep their v0.2 numbers, because the archive script, ROADMAP.md and ANALYTICAL_FEASIBILITY.md refer to them. Sections 12–15 keep the rest of the v0.2 analysis.

**Confidence labels** used throughout follow DATA_DICTIONARY.md section 1.3:
- **Observed:** proven from the archive.
- **Inferred:** supported by patterns in the data.
- **Unverified:** not established.

---

# 1. Executive assessment

**Central question:** to what extent can FPL data support PL-Dashboard's requirements, and what would it cost?

**Answer:** FPL can support a credible **V1 for current-season Premier League player discovery and statistical comparison.** It cannot support a scouting product in the professional sense. Its limits are breadth of statistics, depth of history and granularity of position, not reliability.

| Finding | Basis |
|---|---|
| **The current-season data is complete and internally consistent.** All endpoints agree with each other on every record checked: season totals equal match sums, gameweek stats equal match rows, and fixture events equal player rows. | Observed (DATA_DICTIONARY.md 2.2) |
| **The statistics are narrow.** There are 26 statistics. Several are FPL scoring constructs with unpublished formulas (ICT, BPS), and one is defined differently by position (`defensive_contribution`). There is no passing, carrying, dribbling, shooting volume, aerial, pressing or duel data. | Observed |
| **Match-level history covers the current season only.** Earlier seasons are season totals with no club or position, going back to 2006/07. For older seasons, many statistics read 0 where they were not recorded. | Observed |
| **There are 4 positions only** (GKP, DEF, MID, FWD), with no roles. | Observed |
| **Player availability is a snapshot.** The API keeps no history of injuries or status. Departed players keep their former club in `team`. | Observed |
| **Several behaviours are untested:** double and blank gameweeks, corrections, removed players, and cross-season identifier stability. | Unverified |

**Requirements coverage** (section 3), across 71 functional requirements:

| Classification | Count |
|---|---|
| Fully supported | 50 (24 of them have no dependency on the data source) |
| Partially supported | 19 |
| Unsupported | 0 |
| Not yet verifiable | 2 |

The partial ones cluster in three areas:
- player identity and club accuracy;
- filtering, ranking and comparison on the narrow statistic set;
- historical performance.

**Similar Player Search** is feasible within the statistics FPL provides, and its results look plausible. But its scope must be described honestly. It finds players with similar **FPL-measured output profiles** (goals, chances, expected goals, defensive actions) **within one of four position groups.** It cannot capture playing style, role, passing or progression. Whether the method is good enough is a Phase 5 question (FR-23, FR-67), so it is "Not yet verifiable" here.

**Licensing** is unchanged. V1 is private and personal use only (BR-11, section 7).

---

# 2. Data coverage assessment

Field-level detail is in DATA_DICTIONARY.md. Endpoint shapes are in FPL_ENDPOINT_INVENTORY.md.

**Endpoint names** used in the table below:
- **BS** = `bootstrap-static`
- **FX** = `fixtures`
- **LV** = `event/{gw}/live`
- **ES** = `element-summary`. Its parts are ES.h (`history`), ES.hp (`history_past`) and ES.f (`fixtures`).

| Area | Available data | Endpoint | Granularity | Historical coverage | Completeness | Known limitations | Confidence |
|---|---|---|---|---|---|---|---|
| Player identity and profile | Names (`first_name`, `second_name`, `web_name`, `known_name`), `birth_date`, `region`, `code`, `opta_code`, `team_join_date` | BS | Player | Current snapshot only | 683/683 names. `birth_date`, `region` and `team_join_date` are missing for the same 14 players (2%). `squad_number` is null for all. | `region` is an ID with no lookup, so nationality can't be shown. There is no height, foot or contract data. 21 display names are duplicated. Photos are excluded by the terms (section 7). | Observed |
| Club and position | `team`, `team_code`, `element_type`; `teams` names and codes; `element_types` | BS | Player (current); club | Current snapshot only | Complete | 4 positions, no roles. `team` is the **former** club for departed players (all 7 `u` players who played this season). No position history. | Observed |
| Match-level performance | 26 statistics + context (fixture, opponent, home/away, kick-off, scores) | ES.h | Player × match | **Current season only** (rounds 1–15) | Complete for every player from the round they were added. 0-minute rows included. | No own-club field (it has to be derived). No in-match timing (minute of goal, substitution time). No line-ups or formations. | Observed |
| Season-level performance | 26 statistics, season to date | BS (current); ES.hp (past) | Player × season | Current; 2006/07–2025/26 | Current: complete, and equal to match sums. Past: see "Historical performance". | Current totals are a snapshot of a season in progress. | Observed |
| Historical performance | 26 statistics as season totals, plus `season_name` and fantasy prices | ES.hp | Player × past season | 20 seasons (2006/07–2025/26), only for players in the current game | 2,117 rows. 144 current players have none. 102 have gaps between seasons. | **Not recorded is stored as 0:** xG family and `starts` before 2022/23; `tackles`, `recoveries` and CBI before 2025/26. No club, position or appearances. No data for players not in the current game. No match-level history. | Observed |
| Gameweek performance | 26 statistics + FPL points per gameweek | LV | Player × gameweek | Current season | Identical to ES.h while each gameweek has one fixture | Double gameweek aggregation unverified | Observed (DGW: Unverified) |
| Availability and status | `status`, `news`, `news_added`, `chance_of_playing_*`, `scout_risks` | BS | Player, current snapshot | **None:** only the current state | Complete. News text present for every non-`a` status. | Status meanings are inferred from free text. No injury or suspension history, unless the archive captures snapshots over time. | Observed / Inferred |
| Fixture information | Clubs, gameweek, kick-off, scores, state, FPL difficulty, 11 per-match event lists | FX; ES.f | Match | Current season (380 fixtures) | Complete schedule. Scores and events once started. | Event lists omit zero values and cover 11 statistics. No venue, attendance, referee, line-ups or event timing. `pulse_id` is 0. | Observed |
| Transfers and club changes | `team_join_date`; club per match derivable via fixture + `was_home`; departure text in `news` | BS; ES.h + FX | Player | Current season only | 17 within-season PL club changes found (rounds 2–3) | No transfer records, fees or past clubs. Outgoing destinations only as free text. Former club kept in `team` after departure. | Observed / Inferred |
| Attacking statistics | `goals_scored`, `assists`, `expected_goals`, `expected_goal_involvements`, `threat`, `penalties_missed` | All player endpoints | Match, gameweek, season | Goals and assists: all past seasons. xG: from 2022/23. | Complete for the current season | **No shots, shots on target, touches or dribbles.** No penalty and non-penalty split of goals. FPL assist rules and `threat` formula unpublished. | Observed |
| Defensive statistics | `tackles`, `clearances_blocks_interceptions` (one combined count), `recoveries`, `defensive_contribution`, `goals_conceded`, `expected_goals_conceded`, `clean_sheets` | All player endpoints | Match, gameweek, season | Tackles, CBI, recoveries: 2025/26 onward | Complete for the current season | **No interceptions, blocks or clearances separately. No duels, aerials, pressures, fouls or errors.** `defensive_contribution` is defined differently by position. Goals conceded and clean sheets reflect team outcomes while on the pitch (Inferred). | Observed |
| Goalkeeping statistics | `saves`, `penalties_saved`, `goals_conceded`, `expected_goals_conceded`, `clean_sheets` | All player endpoints | Match, gameweek, season | Saves: all seasons. xGC: from 2022/23. | Complete for the current season. 26 goalkeepers have played. | **No post-shot xG, claims, sweeper actions or distribution.** `defensive_contribution` is always 0 for goalkeepers. | Observed |
| Creativity and expected statistics | `expected_assists`, `expected_goals`, `expected_goal_involvements`, `expected_goals_conceded`, `creativity` | All player endpoints | Match, gameweek, season | From 2022/23 | Complete for the current season | **No key passes, chances created, passes or progressive actions.** `creativity` is an unpublished FPL formula. xG model unpublished. | Observed |
| Minutes and appearances | `minutes`, `starts`; appearances derivable (`minutes > 0`); `played` in LV | All player endpoints | Match, gameweek, season | Minutes: all seasons. `starts`: from 2022/23. | Complete | No explicit appearance count. Per-match minutes are capped at 90, so stoppage time is uncounted. Departed and unused players accumulate 0-minute rows. | Observed |

---

# 3. Requirements coverage matrix

**How a requirement is classified:**
- **Fully supported:** the data needed is present, complete enough, and means what the requirement needs. Requirements with no dependency on the data source are marked "Fully supported (no source dependency)".
- **Partially supported:** possible, but with a material compromise in completeness, meaning or scope.
- **Unsupported:** the data needed does not exist.
- **Not yet verifiable:** it depends on evaluation or on behaviour the archive cannot show.

The confidence label applies to the reasoning.

## 3.1 Player discovery

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-01 Directory | Fully supported | All 683 players in BS, including 106 departed (`u`) players who remain listed. | Observed |
| FR-02 Name search | Fully supported | First, second, display and known-as names are present. 21 display-name duplicates need club context, and names contain diacritics (e.g. "Ødegaard"). | Observed |
| FR-03 Filter by club | **Partially supported** | Correct for active players. For departed players, `team` is the club they left, so a club filter would list them under that club unless status is also used. | Observed |
| FR-04 Filter by position | Fully supported | `element_type` for all players. Limited to 4 groups, as FR-22 accepts. | Observed |
| FR-05 Filter by age and minutes | Fully supported | Minutes complete. Age derivable for 669 of 683, and the remaining 14 can be shown as unavailable (FR-18). | Observed |
| FR-06 Filter by performance statistics | **Partially supported** | Only 26 statistics. Some are FPL constructs with unpublished formulas (ICT, BPS). `defensive_contribution` is not comparable across positions. Core scouting dimensions (passing, progression, duels) are absent. | Observed |
| FR-07 Multiple filters | Fully supported (no source dependency) | — | — |
| FR-08 Sort by metrics | **Partially supported** | Sorting works, but sorting across positions on `defensive_contribution` or ICT values is misleading for the same reasons as FR-06. | Observed |
| FR-09 Empty-state message | Fully supported (no source dependency) | — | — |
| FR-10 Open profile | Fully supported | Stable player ID within the season. | Observed |
| FR-70 Landing screen | Fully supported | Search, club and position lists, and data status (latest final gameweek from `events.data_checked`, plus our own update time). | Observed / Inferred |
| FR-71 Remove and reset filters | Fully supported (no source dependency) | — | — |

## 3.2 Player profiles

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-11 Profile per player | Fully supported | One record per player, with match history. | Observed |
| FR-12 Identity information | **Partially supported** | Names complete. Date of birth missing for 14. Nationality is an unresolvable region ID. No height, foot or contract. | Observed |
| FR-13 Club and position | **Partially supported** | Position coarse (4 groups). Club wrong for departed players (former club kept). | Observed |
| FR-14 Season statistics | Fully supported | 26 statistics, complete for the current season. | Observed |
| FR-15 Playing time and appearances | Fully supported | Minutes and starts provided. Appearances derivable from match rows with minutes > 0. | Observed |
| FR-16 Per-90 statistics | Fully supported | Exact minutes. FPL's own per-90 fields equal statistic ÷ minutes × 90 for all players. | Observed |
| FR-17 Position percentiles (P1) | **Partially supported** | Calculable, but pools are small mid-season (FWD 13, GKP 20 with 900+ minutes), and DEF and MID mix several roles. | Observed |
| FR-18 Unavailable vs zero | **Partially supported** | Current season: no nulls in statistics, and zeros are genuine. Past seasons: the API stores "not recorded" as 0 with no marker. The boundaries can only be inferred from the observed patterns (section 4). | Observed / Inferred |
| FR-19 Period of statistics | Fully supported | `round`, `kickoff_time` and `season_name` are provided. The current season label must be derived (no field). | Observed |

## 3.3 Similar Player Search

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-20 Select player | Fully supported | — | Observed |
| FR-21 Eligible candidates | Fully supported | Minutes, position and status available to define eligibility. | Observed |
| FR-22 Position-aware comparison | Fully supported | Matches the requirement as worded (FPL's 4 groups). Within-group role differences remain (section 6). | Observed |
| FR-23 Approved methodology | **Not yet verifiable** | The data supports computing similarity. Whether any method is good enough is the Phase 5 decision. | — |
| FR-24 Rank candidates | Fully supported (no source dependency) | — | — |
| FR-25 Display leading results | Fully supported (no source dependency) | — | — |
| FR-26 Explain contributing dimensions | **Partially supported** | Explainable for counts and expected statistics. The ICT components (`influence`, `creativity`, `threat`) have no published definition, so an explanation can name them but not say what they measure. | Observed |
| FR-27 Adjust feature importance (P1) | Fully supported (no source dependency) | — | — |
| FR-28 Minimum playing time | Fully supported | Exact minutes. | Observed |
| FR-29 Keep low-minute players searchable | Fully supported (no source dependency) | — | — |
| FR-30 Communicate insufficient data | Fully supported | Minutes and pool sizes are known, and low sample is detectable. | Observed |
| FR-67 Release evaluation | **Partially supported** | Odd and even gameweek split and the ICT baseline are available from current-season match data. Results at gameweek 15 are weak (ANALYTICAL_FEASIBILITY.md 5.2), and how a double gameweek affects the split is Unverified. | Observed / Unverified |

## 3.4 Custom player discovery

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-31 Define criteria | Fully supported (no source dependency) | — | — |
| FR-32 Combine filters | Fully supported (no source dependency) | — | — |
| FR-33 Numerical thresholds | Fully supported | All statistics are numeric. Some arrive as strings, but are numeric. | Observed |
| FR-34 Players meeting all conditions | Fully supported (no source dependency) | — | — |
| FR-35 Rank by selected criteria | **Partially supported** | Same limitation as FR-08 for cross-position ranking on position-dependent or composite statistics. | Observed |
| FR-36 Show ranking statistics | Fully supported | — | Observed |
| FR-37 Modify and reset | Fully supported (no source dependency) | — | — |

## 3.5 Player comparison

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-38 Select players | Fully supported (no source dependency) | — | — |
| FR-39 Comparable metrics | **Partially supported** | Comparable within the 26 statistics. `defensive_contribution` cannot be compared across positions. Past-season values are not comparable to recent ones where "not recorded" is stored as 0. | Observed |
| FR-40 Per-90 comparison | Fully supported | As FR-16. | Observed |
| FR-41 Percentile comparison (P1) | **Partially supported** | As FR-17. | Observed |
| FR-42 Visualise dimensions (P1) | Fully supported (no source dependency) | — | — |
| FR-43 Highlight differences (P1) | Fully supported | — | Observed |
| FR-44 Communicate non-comparability | **Partially supported** | The API flags nothing. The known cases (`defensive_contribution`, historical zeros) can be documented, but other cases may exist undetected. | Observed / Unverified |

## 3.6 Performance monitoring and history

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-45 Retain historical records | **Partially supported** | Match records exist for the current season only. Before 2026/27, only season totals. Retaining match-level history from now on depends on our own archive, because the API drops it at season end (Inferred from the endpoint shape). | Observed / Inferred |
| FR-46 Associate statistics with period | Fully supported | Round, kick-off time and season name. | Observed |
| FR-47 Recent trends (P1) | **Partially supported** | Match-level trends within the current season. Across seasons, only totals, with the historical zero problem. No availability history. | Observed |
| FR-48 Compare historical periods (P1) | **Partially supported** | Season totals with minutes, from 2006/07. Statistic coverage varies by season. No club or position per season. | Observed |
| FR-49 Current vs historical | Fully supported | Current season (BS, ES.h) and past seasons (ES.hp) are separate structures. | Observed |
| FR-50 Don't overwrite history | Fully supported (no source dependency) | How FPL corrections interact with this is unresolved (section 10). | Unverified |

## 3.7 Shortlists

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-51 to FR-55 | Fully supported (no source dependency) | Need only a player identifier. Within a season, `id` is stable. A shortlist that must survive a season change would depend on `code` staying the same across seasons, which is Unverified. | Observed / Unverified |
| FR-56 Multiple shortlists (P1) | Fully supported (no source dependency) | — | — |

## 3.8 Data management

| Req | Classification | Reason | Confidence |
|---|---|---|---|
| FR-57 Ingest from provider | Fully supported | Proven by the archive (700 requests, 0 failures). Use is limited to private use (BR-11). | Observed |
| FR-58 Validate records | Fully supported | Structure is known and cross-endpoint consistency checks exist (DATA_DICTIONARY.md 2.2). There is no schema contract (section 13). | Observed |
| FR-59 New, updated and removed players | **Partially supported** | New players are detectable (new IDs, 611–683 this season). Departure is inferred from `status = "u"` and news text. `removed` has never been seen true, and whether departed players ever disappear from the API is Unverified. | Observed / Unverified |
| FR-60 Retain historical data | **Partially supported** | As FR-45. | Observed |
| FR-61 Record update time | Fully supported (no source dependency) | — | — |
| FR-62 Record errors | Fully supported (no source dependency) | — | — |
| FR-63 Don't replace valid data | Fully supported (no source dependency) | — | — |
| FR-64 Repeatable ingestion | Fully supported | Stable keys within a season (player ID, fixture ID, round). Cross-season keys Unverified. | Observed |
| FR-65 Automatic updates | **Not yet verifiable** | `events.data_checked` looks like the finality signal (Inferred), but its timing, and how corrections appear after it, have not been observed. | Inferred / Unverified |
| FR-66 Provider separation | Fully supported (no source dependency) | — | — |
| FR-68 Show update status | Fully supported | Latest final gameweek from `events`, and update times from our own runs. | Observed |
| FR-69 Mark departed players inactive | **Partially supported** | AC-125 covers both triggers: absence from a complete response, or a provider signal. FPL has not dropped any departed player, so the provider signal carries the rule: `status = "u"`, mapped provisionally (section 14.1). `u` also covers 2 players "not included in squad", accepted as known false positives. There is no explicit "left the league" flag, and status definitions are unofficial. Inactive status is reversible (AC-131). History stays available. | Observed / Inferred |

**Totals:**
- Fully supported: 50. Of these, 24 have no dependency on the data source.
- Partially supported: 19.
- Unsupported: 0.
- Not yet verifiable: 2 (FR-23, FR-65).

**No requirement is unsupported.** That is because the requirements already say "available" or "where the data supports". Their wording absorbs the limitations, so the compromises appear as Partial classifications rather than gaps.

**Analytical NFRs:**
- **NFR-28 (explainability):** inherits the FR-26 limitation.
- **NFR-29 (account for playing time and position):** supportable within the 4 groups.
- **NFR-30 (communicate limitations):** depends on documenting the cases in section 4, because the API marks none.

---

# 4. Data quality and reliability

| # | Issue | Confirmed (Observed) | Assumption (Inferred) | Unresolved (Unverified) |
|---|---|---|---|---|
| 1 | **Historical zeros mean "not recorded"** | Every past row with minutes > 0 has 0 for: the xG family and `starts` before 2022/23; `tackles`, `recoveries` and CBI before 2025/26. `defensive_contribution` is non-zero in 2024/25 while its components are 0. | These zeros are not measured values. | Exact boundaries for other statistics. Whether `defensive_contribution` 2024/25 was calculated retroactively. |
| 2 | **Nulls and unpopulated fields** | The same 14 players lack `birth_date`, `region` and `team_join_date`. Never populated: `squad_number`, `teams` standings counts, `strength_attack/defence_*`, `fixtures.pulse_id`, `events.release_time`. | — | Whether the unpopulated fields fill later in the season. |
| 3 | **Incomplete fixture-level statistics** | `fixtures.stats` covers 11 statistics and omits zero values. Every entry matches the player's match row. | — | — |
| 4 | **Position-dependent `defensive_contribution`** | DEF = CBI + tackles. MID/FWD = CBI + tackles + recoveries. GKP = 0. Holds for all 9,950 match rows. | — | — |
| 5 | **Identifier stability** | Within the season, all keys join perfectly. `code` = `history_past.element_code` across 20 seasons of rows. `opta_code` = "p" + `code`. | `code` links a player across seasons. PL-Dashboard uses it as a **matching attribute**, not as its internal key (SYSTEM_ARCHITECTURE D5). | Whether `elements.id`, `teams.id` and `teams.code` are reassigned at rollover. Whether `fixtures.code` has cross-season meaning. |
| 6 | **Mid-season additions** | 73 players (IDs 611–683) appear from later rounds, with no earlier rows in ES.h or LV. Their first round is when they were added to the game, not `team_join_date`. | — | Whether their earlier matches are ever back-filled. |
| 7 | **Transfers and historical club reconstruction** | No own-club field per match. Deriving it via fixture + `was_home` finds 17 club changes. Departed players keep their former club in `team` and continue to get 0-minute rows. Past seasons have no club. | The changes are summer-window transfers (matches `team_join_date`). | Clubs for past seasons cannot be reconstructed from FPL. |
| 8 | **Corrections to finished gameweeks** | `modified` is false in every ES.h and LV row. | — | Whether, when and how FPL corrects data after `data_checked`. |
| 9 | **Double and blank gameweeks** | None in the archive: 10 fixtures per gameweek, one `explain` entry per row. | — | How LV `stats`, `explain` and ES.h represent them. |
| 10 | **`finished` vs `finished_provisional`** | Equal in all 380 fixtures. A finished fixture is not the same as a `data_checked` gameweek. | — | What separates them. |
| 11 | **Missing profile information** | No height, foot, contract or nationality name. Photos are excluded by terms. | — | — |
| 12 | **Status codes and ranking formulas** | Each status code co-occurs with characteristic news text (DATA_DICTIONARY.md 7.1). The `*_rank` fields match no tested ranking rule. `ict_index` ≈ (I+C+T)/10 in only 9,540 of 9,950 rows. | Status meanings (available, doubtful, injured, suspended, ineligible, unavailable). | Official definitions, the rank method and the ICT formula. |
| 13 | **Season label** | No season field anywhere. | Derived from gameweek 1's deadline year. | — |
| 14 | **Minutes capping** | Per-match minutes are never above 90. | Stoppage time is not counted. | — |

**Reliability as a source:**
- **Consistent:** every cross-endpoint consistency check passed on every record (DATA_DICTIONARY.md 2.2).
- **Uncontracted:** there is no documentation, schema or versioning (section 13).
- **Untested:** one capture cannot show how the data behaves over time (issues 8–10).

---

# 5. Historical data feasibility

## 5.1 Current-season match-level data (ES.h, LV)

- **Content:** 9,950 player-match rows, rounds 1–15, with all 26 statistics, fixture, opponent, home/away and kick-off.
- **Supports:**
  - per-match form and trends within the season (FR-47);
  - splits by period (odd and even gameweeks for FR-67, last *n* matches);
  - home and away splits;
  - opponent context;
  - appearance counts and starts versus substitute appearances;
  - per-90 rates over any match window;
  - reconstructing a player's club per match.
- **Cannot support:**
  - in-match timing (minute-level events);
  - line-ups and tactical roles;
  - any statistic outside the 26;
  - matches from before a player was added to the game.
- **Durability:** the API serves match rows for the current season only. Keeping them beyond May 2027 depends on our archive (section 8).

## 5.2 Current-season season totals (BS)

- **Content:** a snapshot of season-to-date totals for 683 players, equal to the sum of match rows.
- **Supports:** the directory, filters, sorting, profiles, per-90 rates, percentiles and season comparisons between players.
- **Cannot support:**
  - anything time-based, since totals carry no internal timeline;
  - how a player's status or availability changed, because only the current status is given.

## 5.3 Historical season-level data (ES.hp)

- **Content:** 2,117 rows of season totals for current players, 2006/07–2025/26, with `season_name`, `minutes` and the 26 statistics.
- **Supports:**
  - career length in FPL terms;
  - season-by-season minutes, goals, assists, cards, saves and clean sheets;
  - season-level per-90 rates for those statistics;
  - xG-based season comparisons from 2022/23;
  - defensive-action comparisons only for 2025/26.
- **Cannot support:**
  - **any historical match-level analysis.** Season totals are not historical match records: there are no within-season trends or form for past seasons, and no odd/even or home/away splits;
  - club or position context for past seasons, so a player's past season cannot be put into position-relative percentiles reliably;
  - players no longer in the game;
  - reliable comparison of recorded zeros with "not recorded" zeros (section 4, issue 1).

| Analysis | 5.1 Match level (current) | 5.2 Totals (current) | 5.3 Totals (historical) |
|---|---|---|---|
| Directory, filters, profiles | — | Yes | — |
| Per-90 rates | Yes, any window | Yes | Yes, for recorded statistics |
| Position percentiles | Yes | Yes | No (no position per season) |
| Within-season trends | Yes | No | No |
| Season-to-season comparison | — | Current season only | Partial: minutes, goals and assists from 2006/07; xG from 2022/23; defensive actions 2025/26 only |
| Similarity stability (FR-67) | Yes | No | No |
| Club history | Current season (derived) | Current club only | No |

## 5.4 Selected grain (from v0.2; Phase 1 completion criterion)

- *Current season and later:* per player per match, kept permanently.
- *Earlier seasons:* per player per season (totals only).

This resolves REQUIREMENTS.md section 6.3 and open decision 7. Sections 5.1–5.3 confirm it: season totals are the only grain the API offers for earlier seasons.

---

# 6. V1 source suitability

**Positioning (PRD sections 1 and 4):** a Premier League scouting and player-discovery platform for independent scouts and analysts. The PRD already says (section 4.2) that the data does not support professional-grade recruitment decisions.

## 6.1 What FPL enables convincingly

- **Discovery:** a complete, current directory of every Premier League player, with search, club, position, age and minutes filters (FR-01 to FR-10).
- **Profiles:** accurate season and per-match output for the current season, with per-90 rates (FR-11, FR-14 to FR-16).
- **Output data:** goal-scoring and chance-creation output, including expected goals and assists, from a consistent source.
- **Within-season monitoring:** match-by-match form (FR-46, FR-47 within the season).
- **Comparison:** side-by-side comparison on the 26 statistics, within a position group.

## 6.2 What can only be delivered with compromises

| Capability | Compromise |
|---|---|
| Position-aware analysis | 4 groups. Full-backs and centre-backs are both DEF; wingers, holding midfielders and number 10s are all MID. |
| Defensive profiling | Tackles, a combined CBI count, recoveries, and a position-dependent `defensive_contribution`. No duels, aerials or pressing. |
| Historical comparison | Season totals only, with statistic coverage that changes by season, and no club or position. |
| Player identity | Nationality unresolvable, 14 without date of birth, no physical attributes. |
| Departed players | Detectable only through status and news text. Their club field is stale. |
| Explanations | ICT components can be named but not defined. |
| Availability context | Current snapshot only. |

## 6.3 What should be excluded from V1

These are recommendations for review. The PRD and requirements are not changed here.

- Historical **match-level** analysis for any season before 2026/27: the data does not exist.
- Past-season **position-relative** percentiles or role analysis: there is no position per season.
- Any metric that depends on passing, progression, carrying, dribbling, shots, duels, aerials or pressing.
- Injury or availability history: the API gives no history.
- **The source cannot supply** player photos, club crests or Premier League branding (section 7).
- `defensive_contribution` as a cross-position comparison or similarity feature.

## 6.4 Important scouting metrics that are unavailable

- **Passing:** passes, completion, key passes, progressive passes, passes into the final third or box, crosses.
- **Carrying and dribbling:** progressive carries, take-ons, touches (in total or in the box).
- **Shooting volume:** shots, shots on target, non-penalty goals, non-penalty xG.
- **Defending:** duels and aerials won, pressures, interceptions, blocks and clearances (each separately), fouls, errors leading to shots.
- **Goalkeeping:** post-shot xG, crosses claimed, sweeper actions, distribution.
- **Context:** line-ups, formations, roles, minute-level events, physical data.

## 6.5 Does this undermine Similar Player Search?

**No, provided it is described accurately.** It does, however, define the feature's ceiling.

- **Achievable:**
  - finding players whose **FPL-measured output** (goals, assists, expected goals, chance and threat indices, tackles, CBI, recoveries, saves) resembles the selected player's;
  - within the same FPL position;
  - with explanations in terms of those statistics.
  
  An early test gave plausible results for wide forwards, strikers and attacking full-backs (ANALYTICAL_FEASIBILITY.md 6.5).
- **Not achievable:**
  - style or role similarity, which needs passing, carrying and positional data;
  - separating roles within DEF and MID except where output differs;
  - history-based similarity before 2026/27.
- **At risk:**
  - stability of matches early in the season, which was weak at gameweek 15 (ANALYTICAL_FEASIBILITY.md 5.2);
  - small FWD and GKP pools.

These go to Phase 5 under FR-23 and FR-67. No algorithm is chosen here.

The feature therefore stays viable as **"statistical output similarity"**, consistent with BR-08 and NFR-31. It would be overstated as "similar player" in a scouting-role sense.

---

# 7. Terms of use and licensing

**Sources reviewed (2026-12-16):**
- The Premier League *Terms of Use*, https://www.premierleague.com/terms-and-conditions, readable.
- The FPL terms, https://fantasy.premierleague.com/help/terms. These render only in a browser, so the text could not be retrieved and **still needs reading by a person**.

**What the Premier League Terms of Use say** (the page has no clause numbers, so passages are cited by heading):

| Topic | Text | Effect on PL-Dashboard |
|---|---|---|
| Personal use | "You may download and print material from the Website or App as is reasonable for your own private and personal use" (Intellectual Property Rights) | Private study of the data is allowed. |
| Databases | "...you may not otherwise reproduce, re-utilise or redistribute it (including, by way of example, creating a database (electronic or otherwise) that includes material downloaded or otherwise obtained from the Website or App)..." | **Storing FPL data in a database, as V1 is designed to do, is not permitted without approval.** |
| Commercial use | "The Website and App must not be used in any other way, including for commercial purposes" | Any paid or monetised version is excluded. |
| Ownership | "...protected by copyright, database rights and other intellectual property and related rights... owned by us and our suppliers." | The statistics are claimed as Premier League and supplier (Opta) property. |
| Logos and marks | "No rights are granted to use any of them without the prior written permission of the owner." | Do not use club crests, Premier League branding or player photos. |
| Linking | Links "to the home page only"; no framing or deep-linking "without our prior written approval" | Do not embed FPL pages or images. |

Many independent FPL tools use this API publicly. That shows the API is reachable and widely used. It does not grant permission.

**Options:**

| Option | What it allows | Risk |
|---|---|---|
| A. Private and personal use only | Build and run V1 on your own machine as a study or portfolio project. Do not deploy it publicly, and do not share the database. | Lowest. Closest to "private and personal use", though the terms still mention databases. |
| B. Ask the Premier League for written permission | A public deployment | Slow, and the answer may be no. |
| C. Licensed provider for public use | Public or commercial use | Cost. FR-66 already keeps the provider replaceable. |

**Decision (2026-12-16): Option A.** It is recorded as BR-11 in REQUIREMENTS.md and will be revisited before Phase 9 (deployment). Phase 9 and the V1 release criteria assume a deployed application, so they must be updated to match. This is not legal advice.

**Update (2026-12-22):** the owner withdrew BR-11 as a project rule. The terms in the table above have not changed and still apply to the owner: withdrawing our rule grants no permission. Options B and C remain the ways to get one. The app still has no crests or player photos, and nothing has been published.

---

# 8. Raw response archive (ROADMAP Phase 1, task 11)

**Status: archival has started, and the initial capture is complete.**

The archive is approved under Option A (BR-11). It is private, kept only on the owner's machine and git-ignored (`data/raw/`).

## 8.1 Initial capture

| Item | Value |
|---|---|
| Run ID | `20261216T154842Z` |
| Time (UTC) | 2026-12-16, 15:48:42 to 16:00:26 (704 seconds) |
| Requests | 700, with 0 failures and 0 retries |
| Season | 2026-27 |
| Current gameweek | 15, confirmed final (`data_checked = true`) |
| Coverage | `bootstrap-static` (683 players, 20 clubs, 38 gameweeks); `fixtures` (380 fixtures, 150 finished); `event/{gw}/live` for gameweeks 1–15; `element-summary` for all 683 players (9,950 match rows for this season, 2,117 past-season total rows) |
| Size | 22.7 MB of raw responses, 6.1 MB gzipped |
| Verification | **Passed.** All 700 files were present, decompressed, matched their SHA-256 hashes and parsed as JSON. Counts matched what was expected. For every player, match minutes summed to their season minutes. |

This run was made with script version 1.0. Its run ID is precise to the second, and its manifest has no finality labels (manifest version 1). It still verifies with the current script.

## 8.2 Implementation

**Script:** `scripts/archive_fpl_raw.py`. It uses the Python standard library only. Tests are in `tests/test_archive_fpl_raw.py` and run against a local mock server.

**Directory structure:**

```
data/raw/fpl/<season>/
  bootstrap-static/<retrieved_at>.json.gz         + <retrieved_at>.meta.json
  fixtures/<retrieved_at>.json.gz                 + .meta.json
  event-live/<gameweek>/<retrieved_at>.json.gz    + .meta.json
  element-summary/<fpl_id>/<retrieved_at>.json.gz + .meta.json
  runs/<run_id>.json                 (run manifest)
  runs/<run_id>.verification.json    (verification result)
```

- **Timestamps:** run IDs and file names are UTC times to the microsecond, for example `20261217T101500.123456Z`. The first run used whole seconds.
- **Player folders:** `<fpl_id>` is the current season's FPL ID. It is unique within a season folder.
- **Season label:** the API has no season field, so `<season>` comes from the year of gameweek 1's deadline. Each file records how it was derived.

**Endpoint categories captured in each run:**

| Category | When it is captured |
|---|---|
| `bootstrap-static` | Every run |
| `fixtures` | Every run |
| `event/{gw}/live` | Every gameweek that is finished and has `data_checked = true`. Earlier gameweeks are fetched again on every run, so later FPL corrections are kept as new snapshots. |
| `element-summary/{id}` | Every player in that run's bootstrap, when the current gameweek is final. Otherwise see section 8.3. |

**Raw responses are preserved.** Each response body is gzipped byte for byte, never parsed and re-written. The server sends bodies uncompressed.

**Sidecar** (`.meta.json`) for every file:
- source URL and API path;
- retrieval time (UTC, to the microsecond);
- season and how it was derived;
- gameweek, the current gameweek at capture and its `data_checked` value;
- `data_finality` (section 8.3);
- HTTP status, content type, attempts and body size;
- hash, stored file name and run ID.

**Hash:** SHA-256, calculated over the **uncompressed** response body exactly as received. The sidecar states the algorithm and what the hash covers.

**Manifest** (`runs/<run_id>.json`, version 2):
- run ID and status (`complete`, `partial` or `aborted`);
- start and end times;
- current gameweek and its `data_checked` value;
- `include_provisional`, `data_finality` for each category (section 8.3), `contains_provisional_data`, `provisional_categories` and `skipped` (each skipped category with its reason);
- live gameweeks captured and skipped;
- expected and captured counts;
- failures, every file with its hash and label, and the request pacing used.

**Run ID safety:** a run reserves its ID by creating its manifest exclusively. If the ID is already taken, it moves forward one microsecond. Data files and sidecars are also created exclusively. If a name is taken, `-1`, `-2` and so on is added. An existing file is never overwritten.

**Requests:**
- At least 1 second between any two requests, including retries.
- Up to 3 attempts, with backoff of 2 seconds then 4 seconds.
- `Retry-After` is honoured on 429 and 503 responses.
- A 404 is not retried.
- The run aborts after 5 consecutive failed requests. An aborted run still writes its manifest.

**Progress output** is flushed line by line, so it shows when output goes to a log file.

## 8.3 Data labels: snapshot, final, provisional and skipped

Every stored file has a `data_finality` label in its sidecar and in the manifest.

| Label | Meaning |
|---|---|
| `snapshot` | The source's state at the moment of retrieval. **Point-in-time data, not a guarantee of finality.** It may hold a mix of settled and changing values. |
| `final` | FPL has confirmed the data as final (`data_checked = true`). |
| `provisional` | Captured on purpose with `--include-provisional` while the current gameweek was not yet final. |
| `skipped` | Used in the manifest only: the category was not captured in this run, and the reason is recorded in `skipped`. |

| Data category | Label |
|---|---|
| `bootstrap-static` | `snapshot`, always |
| `fixtures` | `snapshot`, always |
| `event/{gw}/live` for a finished gameweek with `data_checked = true` | `final` (other gameweeks are not captured and are listed as skipped) |
| `element-summary` while the current gameweek is `data_checked = true` | `final` |
| `element-summary` while it is not, default | not captured: `skipped`, with the reason recorded |
| `element-summary` while it is not, with `--include-provisional` | `provisional` |

- **Why bootstrap and fixtures are snapshots:**
  - `bootstrap-static` holds season totals that change during a live gameweek.
  - `fixtures` can mix scheduled, live and finished matches in one response.
  
  Neither response is final or provisional as a whole. Their sidecars record the current gameweek and its `data_checked` value, so anyone using the data can tell what state the source was in.
- **Finality** comes only from FPL's `data_checked` flag. It is never inferred from deadlines.
- **`element-summary`** is a player-level summary (this season's matches plus past-season totals), not a per-gameweek endpoint. A run with summaries skipped still has status `complete`. The skip and its reason are in `skipped`.
- **Verification fails** if:
  - a file has a label its category doesn't allow;
  - a player summary is labelled `final` while the current gameweek was not `data_checked`;
  - the labels in the manifest and the sidecars disagree.

## 8.4 How to run

From the repository root:

```
python3 scripts/archive_fpl_raw.py                        # new capture, verified automatically
python3 scripts/archive_fpl_raw.py --include-provisional  # also capture summaries mid-gameweek
python3 scripts/archive_fpl_raw.py --verify <run_id>      # re-verify an earlier run
python3 -m unittest discover -s tests -v                  # run the tests (no real API calls)
```

Run a capture after FPL marks the latest gameweek final (`data_checked`), and make a full capture before the season ends in May 2027. A capture exits with 0 only when the run is complete and verification passes. `--verify` exits with 0 when verification passes.

## 8.5 Known limitations

- **Manual execution.** Nothing schedules captures. Scheduling will be decided once the deployment and storage approach is clear.
- **Capture duration.** A full run takes about 12 minutes for about 700 requests, because of the 1-second pacing. Requests are deliberately not run in parallel. Each file's own timestamp is the reliable time, and a run is not an instant snapshot.
- **Undocumented rate limits.** One request per second has worked without throttling. The limit is not known and has not been probed.
- **Season label** is derived, as described in section 8.2.

---

# 9. Confirmed limitations

Each of these is Observed in the archive.

1. There are 26 statistics in total. Passing, carrying, dribbling, shooting volume, duels, aerials and pressing are absent.
2. Three of them (`influence`, `creativity`, `threat`) and their combination `ict_index` have unpublished formulas. `bps` and the `*_rank` fields are also unexplained.
3. `defensive_contribution` is defined differently for DEF, for MID/FWD, and for GKP.
4. `clearances_blocks_interceptions` is one combined count.
5. There are 4 positions only, with no roles and no position history.
6. Match-level data covers the current season only.
7. Past seasons are totals only, with no club, position or appearances, and only for players in the current game.
8. In past seasons, statistics that were not recorded read 0. There is no missing-value marker.
9. `fixtures.stats` omits zeros and covers 11 statistics.
10. Match rows have no own-club field. Departed players keep their former club in `team`.
11. Player availability is a current snapshot only.
12. Nationality is an ID with no lookup. 14 players lack date of birth, region and club join date.
13. Several fields are never populated (section 4, issue 2).
14. There is no season field, and per-match minutes are capped at 90.
15. There is no documentation, schema or versioning.
16. Use is limited to private and personal use (BR-11, section 7).

---

# 10. Unresolved questions

| # | Question | How it could be answered |
|---|---|---|
| 1 | How are double and blank gameweeks represented in LV and ES.h? | Capture once one occurs in 2026/27 |
| 2 | Does FPL correct data after `data_checked`? When does `modified` become true, and are values replaced in place? | Compare successive archive captures of the same gameweeks |
| 3 | What separates `finished` from `finished_provisional`, and when is `data_checked` set? | A capture taken while a gameweek is in progress |
| 4 | Are `elements.id`, `teams.id`, `teams.code` and `fixtures.code` stable across seasons? Is `code` always stable? | Captures either side of the 2027 season rollover |
| 5 | Do departed or removed players ever disappear from the API? Does `removed` ever become true? | Successive captures |
| 6 | Are players added mid-season ever given back-filled earlier matches? | Successive captures |
| 7 | What are the official status code definitions? Is `u` ever used for anything beyond departure and "not in squad"? | FPL documentation (none found); further captures |
| 8 | How are the rank fields and `ict_index` calculated? | Not answerable from the archive |
| 9 | Where exactly does each statistic's history start in `history_past`, and is 2024/25 `defensive_contribution` comparable? | A per-statistic, per-season analysis of the existing archive |
| 10 | What does `sub_positions_locked` (`[12]` for GKP) mean? | Not answerable from the archive |
| 11 | What do the FPL-specific terms say? They have not been read. | A person reading the page in a browser |
| 12 | Do the unpopulated fields (standings counts, strengths, `squad_number`) become populated later? | Successive captures |

---

# 11. Recommendations for the next research stage

These recommend research only. They make no design or algorithm decisions.

1. **Keep archiving after each final gameweek** (section 8). This is the only way to answer questions 1, 2, 5, 6 and 12 in section 10 and to keep 2026/27 match data. Capture once while a gameweek is live to address question 3.
2. **Plan a capture either side of the 2027 season rollover** for question 4, because cross-season keys underpin FR-45, FR-48 and FR-54.
3. **Analyse when each statistic's history begins in `history_past`** (question 9) before any historical feature is designed. The result decides what FR-18 and FR-48 can honestly show.
4. **Done in ANALYTICAL_FEASIBILITY.md v0.2** (sections 2, 3.7 and 9). It re-examined:
   - which of the 26 statistics are meaningful similarity inputs, given the unpublished formulas (limitation 2) and the position-dependent `defensive_contribution` (limitation 3);
   - how much role variety within DEF and MID affects the results;
   - the FR-67 stability check, re-run at gameweek 15. **Still pending:** repeating it at season end (ANALYTICAL_FEASIBILITY.md section 9, recommendation 9).
5. **Owner review of the scope recommendations in section 6.3** before any change to the PRD or requirements. In particular, decide whether past-season data appears in V1 at all, and in what form.
6. **Read the FPL terms page in a browser** (question 11).
7. **Record the metrics FPL lacks (section 6.4) as input to any later provider decision** (FR-66, Option C in section 7). No second provider is proposed now.

---

# 12. Access and endpoints

## 12.1 Access

| Item | Finding |
|---|---|
| Base URL | `https://fantasy.premierleague.com/api/` |
| Authentication | None for the endpoints below |
| Documentation | None published: no schema, versioning or changelog |
| Format | JSON over HTTPS |
| Rate limits | None published. Requests made for this analysis (7 calls) were not throttled. A full player refresh is 683 calls, so ingestion should pace requests, for example 1 per second, and retry with backoff. |
| Availability | The API is often slow or unavailable around FPL deadlines and during season rollover (late July to early August). |

## 12.2 Endpoints used

| Endpoint | Content | Size | Calls per refresh |
|---|---|---|---|
| `bootstrap-static/` | All players (season totals), 20 clubs, 4 positions, 38 gameweeks | 1.8 MB | 1 |
| `fixtures/` | All 380 matches with scores and per-match event lists | 0.46 MB | 1 |
| `element-summary/{id}/` | One player: per-match `history` this season, per-season `history_past` | about 20 KB | 683 |
| `event/{gw}/live/` | All players' stats for one gameweek | 0.52 MB | 1 per gameweek |

Endpoints not used: manager, league, transfer and team-picking endpoints. They concern fantasy managers, and some return personal data.

Field-level detail is in DATA_DICTIONARY.md, and endpoint structure in FPL_ENDPOINT_INVENTORY.md.

---

# 13. Change and update behaviour

- **Season rollover.** In July and August, `bootstrap-static` resets to the new season. The previous season moves into `history_past` as totals (Observed from the structure of `history_past`). Whether player `id`s and team `id`s are reassigned has not been observed in the archive (section 10, question 4). Ingestion matches players across seasons on `code` (SYSTEM_ARCHITECTURE D5), and the final match-level state must be captured before rollover.
- **Schema drift.** With no versioning, a field can disappear or change type. Ingestion must check required fields and types and fail safely by keeping the last good data (FR-63, US-35).
- **Update timing.** Live stats change during matches. Bonus and final data settle after `data_checked`. How captures and ingestion are triggered is open (OQ-02); capture is currently manual. How corrections are handled is open (OQ-04). In the meantime, ingestion rejects a run that would change a stored final match record (DATA_FLOW 7.1, I-1). Whether corrections happen after `data_checked` is Unverified (section 10, question 2).
- **Volume.** About 15 MB of raw responses per full refresh, and about 0.6 GB a season if raw responses were stored once per gameweek.

---

# 14. Ingestion handling notes (from v0.2)

These notes recorded how ingestion was expected to handle each finding. They are kept for reference and are not a design decision. Sections 4 and 9 supersede the findings where they differ.

Checked on 683 players and 380 fixtures, 2026-12-16.

| Check | Result | Handling |
|---|---|---|
| Unique player key | `code` unique (0 duplicates) | Use `code` to match players across seasons; the internal key is a surrogate (SYSTEM_ARCHITECTURE D5). |
| Display name uniqueness | 21 duplicate `web_name` values | Show club and full name in search results. |
| Missing date of birth | 14 of 683 (2%) | Show age as unavailable (FR-18). |
| Missing Opta code | 0 | — |
| Numbers sent as strings | 16 fields, including `expected_goals`, `influence`, `creativity`, `threat`, `ict_index` | Convert during ingestion and reject any value that is not numeric (FR-58). |
| Totals consistency | v0.2: Raya only. v0.3: all 26 statistics and `total_points` equal the sum of match rows for all 683 players | Validate this sum for every player at ingestion. |
| FPL per-90 values | `expected_goals_per_90` matches xG ÷ minutes × 90 for all 276 players with 450+ minutes | Recompute per-90 values ourselves (one documented method, NFR-27). |
| `defensive_contribution` | **Definition differs by position:** DEF = CBI + tackles (102 of 102 match); MID and FWD = CBI + tackles + recoveries (153 of 153); GKP = 0 | Do not compare across positions. Use the components instead. |
| Zero-heavy statistics (450+ minutes) | Tackles 7% zero, xG 7%, xA 3%, recoveries 0% | Usable. |
| Positions | 4 only (GKP 77, DEF 223, MID 303, FWD 80). No sub-positions (full-back, centre-back, winger, number 10) | See ANALYTICAL_FEASIBILITY.md, section 3. |
| Squad size vs players used | 683 listed, 467 have played at least 1 minute | The directory lists all 683 players (FR-29). Analysis uses the minimum-minutes pool. |
| Departed or inactive | `status = "u"` for 106 players (7 of them have minutes this season); `removed` = false for all | Treat `u` as the FPL signal for "no longer available to the league", provisionally (section 14.1). Keep their history (FR-69). `u` also covers "not included in squad", and `team` keeps the former club (section 4, issue 7). |
| Corrections after publication | `history.modified` flag exists. v0.3: false in every row, so its behaviour is Unverified (section 10, question 2). | S1 re-fetches finished gameweeks on each run. Ingestion **does not overwrite** stored final match records; a changed record rejects the run (DATA_FLOW 7.1, I-1). The correction policy is open (OQ-04). |
| Gameweek finality | `events.data_checked` becomes true once FPL confirms the data (GW15: true; GW16: false) | Treat a gameweek as final only when `data_checked` is true. **No scheduler is approved** (OQ-02); FR-65 and AC-130 remain to be met. |

## 14.1 FPL player lifecycle rule (provisional)

This rule belongs to the FPL provider only. The requirement that applies to every provider is FR-69, tested by AC-125 (marking inactive) and AC-131 (reactivating). Each provider documents its own mapping.

| Item | Rule |
|---|---|
| Provider signal | `elements.status = "u"` means "no longer available to the league" for AC-125. Any other status means the player is available. **Provisional.** |
| Absence | Separate from this rule. A player missing from a validated, complete response is marked inactive under AC-125 for any provider. |
| Provider status | The original `status` value is kept as received. The internal lifecycle status is stored alongside it and does not replace it. |
| Reversal | When a `u` player's status changes to any other value, or an absent player is returned again, the player becomes active (AC-131). History and earlier lifecycle information are kept. |
| News text | Not used. The rule does not read `news` to separate the cases below. |

**Evidence** (run `20261216T154842Z`; 106 players with status `u`):

| Status | Finding |
|---|---|
| Observed | All 106 are still in `bootstrap-static` and `element-summary`. `removed` is false for all of them. `team` still holds a Premier League club. 7 have minutes this season. |
| Inferred | Grouped by news text: 68 joined another club on loan, 34 joined another club permanently, 1 left as a free agent, 1 returned to a parent club. None of these news texts names a Premier League club. |
| **Known false positives** | 2 players have the news text "not included in squad.": element 171 (GKP, 0 minutes) and element 527 (FWD, 67 minutes). They appear to remain at their club **[Inferred]**, but the rule marks them inactive. Accepted. |
| Unverified | FPL publishes no status definitions. Whether `u` is used in other ways, and whether players ever disappear or get `removed = true`, is open (section 10, questions 5 and 7). |

Revisit this mapping if later captures show `u` being used differently.

---

# 15. Open items (from v0.2)

1. Read the FPL terms in a browser and add them to section 7. (Also section 10, question 11.)
2. ~~Owner decision: Option A, B or C (section 7).~~ Decided: Option A (BR-11).
3. ~~Owner approval for the raw archive (section 8).~~ Approved. Initial capture complete (run `20261216T154842Z`).
4. Update ROADMAP Phase 9 and the PRD's deployment assumptions to match Option A.
5. The GitHub repository is public. Do not commit FPL data (raw or stored) to it.

---

# 16. Changes since version 0.2

| Change | Reason |
|---|---|
| **Added** sections 1–6 and 9–11: executive assessment, coverage by area, requirements coverage matrix, data quality, historical feasibility, V1 suitability, limitations, unresolved questions and recommendations | Phase 1 source assessment |
| **Replaced** the v0.2 summary (section 1) and historical availability (section 4). Their content is in sections 1 and 5. The selected grain is kept in section 5.4. | Superseded |
| **Moved** access and endpoints to section 12, change behaviour to section 13, data quality findings to section 14, open items to section 15 | Sections 7 and 8 keep their numbers for existing references |
| **Corrected** the rollover statement in section 13: ID reassignment was stated as fact but has not been observed | Unsupported |
| **Kept** sections 7 and 8 unchanged | Still valid |
| **Post-review update (2026-12-17):** section 3.8 FR-69 row, section 14 "Departed or inactive" row, and new section 14.1, which records the provisional FPL lifecycle rule (OQ-05) | Approved resolution |
| **Corrected (v0.4):** outdated statements on scheduling, overwriting and the player key in sections 4 (row 5), 13 and 14 | I-5; SYSTEM_ARCHITECTURE D5 |

---

**End of DATA_SOURCE_ANALYSIS v0.4**
