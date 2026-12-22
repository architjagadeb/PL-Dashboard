# PL-Dashboard
## API Design

**Version:** 0.1  
**Status:** Draft, for review  
**Related Documents:** SYSTEM_ARCHITECTURE.md, DATA_FLOW.md, TECH_STACK_DECISIONS.md (T-4, T-5, T-12), ADR-0003, REQUIREMENTS.md, ACCEPTANCE_CRITERIA.md, ROADMAP.md (phase 6)  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Phase:** 2 — System Architecture and Technical Design (ROADMAP.md section 4)

---

# 1. Purpose and scope

This document specifies the HTTP API between **C8** (application services) and **C9** (web client): the C8 → C9 contract in SYSTEM_ARCHITECTURE 8.

- It is the normative design. The OpenAPI description that FastAPI generates (T-4) must match it.
- **Not exposed through the API:**
  - capture (S1) and ingestion (C3), which are local commands run daily by launchd (OQ-02, resolved 2026-12-17), so there is no trigger endpoint;
  - writes of any kind, because C8 never writes (SYSTEM_ARCHITECTURE 4.1);
  - shortlists, which stay in the browser (C9a; NFR-34, BR-10);
  - evaluation (T1).
- **Not decided here:**
  - the similarity algorithm and its features (C6);
  - metric formulas and thresholds (C5 metric design);
  - the database schema (Phase 3);
  - frontend presentation (Phase 7).

**Labels:**

| Label | Meaning |
|---|---|
| **[Approved: A-n]** | A decision approved on 2026-12-17 (section 12.1) |
| **[Open: ID]** | Not decided |
| **[Design]** | A detail specified by this document that follows from approved decisions. Open to change in review. |

---

# 2. Principles

1. **Read-only.** Every endpoint is safe and changes nothing. POST is used only to send structured queries (A-9).
2. **Shaped around use cases**, not database tables. **No provider field names** (SYSTEM_ARCHITECTURE 8).
3. **One dataset per response.** Each response is served from a single committed dataset and says which one (`meta`, section 4.1).
4. **Missing, zero, not recorded and undefined are never merged** (NFR-12, BR-06, FR-18; section 4.2).
5. **Explicit states.** Empty results, abstentions and limitations are part of the response, not errors (NFR-24, NFR-30).
6. **No internal details in errors** (AC-112).
7. **Interpretation stays honest.** Similarity scores are never presented as a probability or as interchangeability (BR-08, NFR-31, AC-053).

---

# 3. Conventions

| Topic | Convention |
|---|---|
| Base path | `/api/v1`. The version is in the path. A breaking change needs a new version. |
| Format | JSON, UTF-8 |
| Field names | `snake_case` |
| Times | ISO 8601 in UTC, for example `2026-12-16T16:00:26Z` |
| Player identifier | `player_id`: the internal surrogate key (SYSTEM_ARCHITECTURE D5), sent as an **opaque string**. Clients must not interpret it. **[Approved: A-8]** It does not change when provider IDs change. A player who can't be matched unambiguously across seasons gets a new key rather than being merged, so a saved shortlist entry may point to the earlier record, which is still returned (possibly as inactive). |
| Other identifiers | `club_id`, `position` (`GKP`, `DEF`, `MID`, `FWD`; FR-22), `season` (for example `2026/27`), `metric_id`. Codes come from `/reference`. |
| Pagination | `limit` and `offset`. Responses include `total`. Default and maximum `limit` come from configuration (S3), set in Phase 6. |
| Lists in query strings | Repeated parameters, for example `club=1&club=7` |
| Network | Local machine only (section 10) |

---

# 4. Shared types

## 4.1 `meta` (in every successful dataset-backed response, except `/status`)

`meta` appears in every successful response that is read from the committed dataset: sections 5.2 to 5.9. `/status` (section 5.1) is the only exception, because it reports on ingestion runs rather than reading the dataset. Error responses (section 7) do not include `meta`.

| Field | Meaning |
|---|---|
| `dataset_version` | Opaque identifier of the ingestion run whose committed data answered the request (SYSTEM_ARCHITECTURE 8) |
| `data_as_of` | Time of that run's successful commit |
| `latest_final_gameweek` | Latest final gameweek included in that dataset |
| `metric_definitions_version` | Version of the C5 metric definitions used |
| `similarity_configuration_version` | Similarity responses only (NFR-27) |

How versions are produced and recorded is **[Open: OQ-08]**. The API only carries them, as opaque strings.

**Changing datasets [Design]:** a client making several calls may see the `dataset_version` change between them (after an ingestion). Each response is internally consistent. The client can compare versions and refresh if they differ.

## 4.2 `StatValue` **[Approved: A-2]**

Every statistic is sent as an object:

```json
{ "value": 0.42, "state": "recorded" }
```

| `state` | `value` | Meaning | Source |
|---|---|---|---|
| `recorded` | a number (can be `0`) | A real value, including a genuine zero | FR-18, AC-033 |
| `missing` | `null` | Expected but not available for this player | NFR-12, BR-06 |
| `not_recorded` | `null` | The provider did not record this statistic for that period (for example, expected-goals statistics before 2022/23) | DATA_FLOW 4.5 |
| `undefined` | `null` | Cannot be calculated, for example a per-90 value with 0 minutes | AC-028 |

A `null` value never appears with `recorded`. A `0` never stands in for any other state.

## 4.3 `PlayerSummary`

| Field | Notes |
|---|---|
| `player_id` | Opaque (section 3) |
| `display_name`, `first_name`, `last_name` | |
| `club` | `{ club_id, name, short_name }` |
| `position` | `GKP`, `DEF`, `MID` or `FWD` |
| `age` | `StatValue` (it may be missing; AC-013) |
| `minutes` | `StatValue`, current season |
| `lifecycle_status` | `active` or `inactive` (FR-69, AC-125) |
| `availability` | **Nullable and extensible.** A provider-neutral availability state, or `null` when no approved mapping applies (see below). Raw provider status codes and news text are never exposed. |

**`availability` contract [Design]:**
- The only approved provider-neutral mapping today is FPL `status = "u"` → **`unavailable_to_league`** (DATA_SOURCE_ANALYSIS 14.1, AC-125). It is provisional, with two known false positives.
- In V1, `availability` is therefore either `"unavailable_to_league"` or `null`. `null` means "no approved provider-neutral state applies"; it does **not** mean the player is available.
- Further values (for example, for injury or suspension) may be added only when a provider-neutral mapping is approved and documented in C1. This is an additive change within `v1` (section 8).
- Clients must accept unknown values and treat them like `null`.
- `lifecycle_status` (`active` or `inactive`) remains the field that decides inclusion and exclusion (AC-125, AC-127; V1 similarity deviation: A-11). `availability` is informational.

## 4.4 `Period`

`{ "kind": "current_season" | "past_season" | "gameweek_range", "season": "2026/27", "from_gameweek": 1, "to_gameweek": 15 }`. Used wherever statistics are shown (FR-19, FR-46, FR-49, AC-079).

## 4.5 `Notice`

`{ "code": "...", "message": "..." }`. A limitation or explanation attached to a result (NFR-30, AC-053, AC-120). Codes are listed in each endpoint.

## 4.6 Missing values in filters and sorting **[Approved: A-3]**

- **Filters:** a player whose value for a filtered metric is not `recorded` does **not** meet that condition. This applies to age and minutes too (AC-013, AC-016).
- **Sorting:** players whose sort value is not `recorded` are placed **last in both directions** (AC-019).
- **Reporting:** list responses include `excluded_missing_count`. A player is counted **at most once**, and **only if** values that are not `recorded` are the **sole** reason they were excluded: that is, the player meets every other condition, and fails only conditions whose value is `missing`, `not_recorded` or `undefined`. A player who also fails a condition on a `recorded` value is not counted.
- **Tie-break [Design]:** equal sort values are ordered by `display_name`, then `player_id`, so results are reproducible (AC-118).

---

# 5. Endpoints

## Summary

| # | Method and path | Group | Purpose |
|---|---|---|---|
| 5.1 | `GET /api/v1/status` | Data status | Freshness and last update outcome |
| 5.2 | `GET /api/v1/reference` | Reference | Clubs, positions, seasons, metric catalogue |
| 5.3 | `GET /api/v1/players` | Players | Directory: search, filter, sort |
| 5.4 | `GET /api/v1/players/{player_id}` | Players | Profile |
| 5.5 | `GET /api/v1/lookup/players` | Players | Several players by ID (shortlists) |
| 5.6 | `GET /api/v1/players/{player_id}/history` | Performance | Match-level and season-level history |
| 5.7 | `GET /api/v1/players/{player_id}/similar` | Similarity | Similar Player Search |
| 5.8 | `POST /api/v1/discovery/search` | Discovery | Custom criteria with ranking explanations |
| 5.9 | `POST /api/v1/comparison` | Comparison | Compare 2 to 4 players |

## 5.1 `GET /api/v1/status`

**Serves:** FR-68, AC-123, AC-124, AC-128.

| Field | Meaning |
|---|---|
| `last_successful_update` | Time of the most recent successful ingestion, or `null` if none has succeeded |
| `latest_final_gameweek` | From that ingestion, or `null` if none has succeeded |
| `latest_run_outcome` | `succeeded`, `failed` or **`not_run`**: the outcome of the most recent **recorded** ingestion run. `not_run` means no ingestion run has ever been recorded in C4. |
| `latest_failure` | If `latest_run_outcome` is `failed`: its time and a short, user-safe reason category, with no internal details (AC-112). **Otherwise `null`.** |
| `dataset_version` | The current committed dataset, or `null` if none |

**Limit (DATA_FLOW 7.4, I-4):** this shows only runs recorded in C4. A failure that could only be logged through S4 does not appear here.

**No `meta` (section 4.1):** this response reports on ingestion runs rather than reading the dataset. It carries `dataset_version` as its own field instead.

**Before any ingestion:** `/status` still returns 200, with `latest_run_outcome: "not_run"` and every other field `null`. Dataset-backed endpoints return 503 `no_dataset` until a dataset is committed (section 6).

**A failure after earlier successes:** `latest_run_outcome` is `failed`, while `last_successful_update` and `latest_final_gameweek` still describe the last successful run, which is the dataset users still see (AC-103, AC-124).

## 5.2 `GET /api/v1/reference`

**Serves:** filter options (FR-03, FR-04), metric labels and units (NFR-23), threshold checks (AC-056), consistent definitions (AC-119, BR-09, NFR-13).

| Field | Contents |
|---|---|
| `clubs` | `club_id`, `name`, `short_name` |
| `positions` | Codes and labels |
| `seasons` | Seasons with data, marked as match-level (from 2026/27) or season-level (2025/26 and earlier) |
| `metrics` | The **metric catalogue** from C5: `metric_id`, label, unit, short definition, basis (`total` or `per_90`), whether it can be filtered or sorted, valid range and type for thresholds, and the seasons where it is `not_recorded` |
| `similarity` | The configured minimum minutes for similarity (FR-28) and the default result count for each position group. Values come from configuration (S3). |

**V1 implements a minimal subset [Approved: A-13]:** `meta`, `clubs` (`club_id`, `name`, `short_name` for the clubs with players in the current season, sorted by name) and `positions` (`code`, `label`). No provider codes or other provider fields. `seasons` and `similarity` are added when the client needs them (an additive change within `v1`, section 8).

**Added 2026-12-22:** `metrics` (`metric_id`, `label`, `unit`, `per_90`): the statistics players can be sorted, filtered and ranked by. It is the recorded catalogue plus `goals_minus_expected` (goals scored minus xG).

## 5.3 `GET /api/v1/players`: directory

**Serves:** FR-01–FR-10, FR-29, FR-69, FR-70, FR-71; AC-001–AC-022, AC-049.

| Parameter | Type | Notes |
|---|---|---|
| `q` | string | Partial, case-insensitive name search (AC-004, AC-005) |
| `club` | repeated `club_id` | AC-008 |
| `position` | repeated code | AC-009 |
| `age_min`, `age_max` | integer | AC-011, A-3 |
| `minutes_min`, `minutes_max` | integer | AC-012, A-3 |
| `filter` | repeated `metric_id:operator:value`; operator is `gte` or `lte` | Statistic thresholds (FR-06, AC-014, AC-015). Values are checked against the catalogue (AC-056). |
| `include_inactive` | boolean, default `false` | **[Approved: A-4]** |
| `sort` | `metric_id`, or `name`. **Default: `name`.** | FR-08 |
| `order` | `asc` or `desc`. **Default: `asc` when sorting by `name`; `desc` when sorting by a metric.** | AC-017, AC-018 |
| `limit`, `offset` | integer | Section 3 |

**Inactive players [Approved: A-4]:**
- The directory lists only active players by default.
- `include_inactive=true` adds inactive players.
- **When `q` is given, inactive players are always included**, so their records stay searchable (FR-69).
- Inactive players are always marked with `lifecycle_status`.

**Playing time:** low minutes never remove a player from the directory unless the user filters on minutes (FR-29, AC-049, BR-03).

**Response:**
- `meta`, `total`, `excluded_missing_count`;
- `items`: `PlayerSummary` plus the `StatValue` of the sort metric and of any filtered metrics;
- `empty_reason` when `items` is empty (FR-09, AC-006).

**Default order [Design]:** with no `sort`, results are ordered by `display_name` ascending, then `player_id` (the section 4.6 tie-break). When a metric is given without `order`, it sorts descending, highest first. Either way, values that are not `recorded` go last (A-3).

**As implemented 2026-12-22** (this replaces the draft names in the table above):

| Parameter | Notes |
|---|---|
| `sort` | `name` (default), `age`, `minutes`, `price`, `selected_by` or any `metric_id` |
| `order` | As above |
| `basis` | `total` (default) or `per_90`: how a statistic is sorted and filtered |
| `min_minutes`, `age_min`, `age_max`, `price_max` | Inclusive. Price is in millions of pounds. |
| `stat_min` | `metric_id:number`, up to 3, on `basis` |
| `column` | `metric_id`, up to 4: returned in each item's `stats` as `total` and `per_90` |

Each item also carries `market` (`price`, `selected_by`), as of the loaded data; so does the profile. A player whose filtered value is missing is left out and counted in `excluded_missing_count`, unless another filter excludes them anyway.

Filters combine with AND (FR-07, AC-020). Removing or resetting filters is done by the client sending fewer parameters (FR-71, AC-021, AC-022).

## 5.4 `GET /api/v1/players/{player_id}`: profile

**Serves:** FR-10–FR-19, AC-023–AC-034.

| Field | Contents |
|---|---|
| `player` | `PlayerSummary`, plus other available identity fields (FR-12) |
| `period` | The `Period` the statistics cover (FR-19) |
| `appearances` | `StatValue` (FR-15) |
| `season_stats` | List of `{ metric_id, total: StatValue, per_90: StatValue }` (FR-14, FR-16, AC-027–AC-029) |
| `percentiles` | List of `{ metric_id, percentile: StatValue, population }`. `population` gives the position group, minimum minutes, period and size (FR-17, AC-030, AC-031). If the population is too small, `percentile.state` is `undefined` and a notice explains why (AC-032). |
| `notices` | Limitations, for example per-90 values based on low minutes (AC-034) |

**Unknown `player_id`:** 404 (AC-026). **Inactive players** are returned normally, marked as inactive.

## 5.5 `GET /api/v1/lookup/players?player_id=…`

**Serves:** shortlist display (FR-53, AC-085, AC-090) and safe handling of stale IDs (AC-091).

- Up to a configured maximum number of IDs per request: **100 in V1** (`LOOKUP_MAX`). IDs are sent as repeated `player_id` parameters, each at most 64 characters; none, or more than 100, is a 422 `validation_error`.
- `found` keeps the request order; a repeated ID is returned once. Inactive players are returned normally, marked as inactive.
- The path is outside `/players/` so it cannot be confused with a `player_id` [Design].
- **Response:** `meta`, `found` (a list of `PlayerSummary`), and `not_found` (IDs that don't exist in this dataset).
- **Unknown IDs are not an error.** C9 decides how to show them.

## 5.6 `GET /api/v1/players/{player_id}/history`

**Serves:** FR-45–FR-49, AC-075–AC-083.

| Field | Contents |
|---|---|
| `current_season` | `period`, plus `matches`: each with `gameweek`, `kickoff_time`, `opponent` (club), `venue` (`home` or `away`), `minutes`, and statistics as `StatValue`. Only final gameweeks appear (D1). |
| `past_seasons` | For each season: `period` and totals as `StatValue`. Statistics the provider did not record are `not_recorded` (DATA_FLOW 4.5). Totals are never split into matches (REQUIREMENTS 6.3). |
| `trends` | **[Approved: A-10]** Trend metrics computed by C5, each with its definition and `period`. **[Open]** The trend window and which metrics have trends are C5 metric-design decisions. Until defined, `trends` is an empty list with a notice. |
| `notices` | Gaps, for example missing seasons (AC-077, AC-080) |

Current-season and historical data are kept separate (FR-49). **Unknown `player_id`:** 404.

## 5.7 `GET /api/v1/players/{player_id}/similar`: Similar Player Search

**Serves:** FR-20–FR-30, BR-03–BR-05, BR-08, AC-035–AC-053. AC-127 is **not met in V1** (deviation A-11).

| Parameter | Notes |
|---|---|
| `limit` | Number of results. The default for each position group comes from configuration (see `/reference`). |
| `club`, `age_min`, `age_max`, `minutes_min`, `filter` | Discovery filters applied **before** ranking (BR-04, AC-050), using the same syntax and A-3 rules as the directory. **[Deferred in V1: A-12]** Not implemented; the response reports `pool.filters_applied: []`. |

**Fixed rules, not parameters:**
- Candidates come only from the query player's position group (FR-22, BR-05, AC-040).
- The query player is excluded (AC-038).
- **[Deviation from AC-127, approved: A-11]** Inactive players are **not** excluded in V1. The frozen V1 similarity configuration (`experimental-b0-v1`, `include_inactive=True`) keeps them in the pool, as in the Phase 5.4 review; excluding them would change the 153 reviewed lists. Each inactive candidate is marked with `lifecycle_status: "inactive"`, and the response carries the `inactive_candidates` notice.
- Candidates below the configured minimum minutes are excluded (FR-28, AC-048). The threshold is shown in `/reference` and in this response. V1 uses 900 minutes; the experimental 450-minute option is not offered by the API **[Deferred: A-12]**.
- **Adjustable feature weights (FR-27, AC-045–AC-047) are not offered in v1 [Approved: A-6].** They wait for an approved weighting method.

**Response:**

| Field | Contents |
|---|---|
| `meta` | Includes `similarity_configuration_version` |
| `query_player` | `PlayerSummary` |
| `status` | `ok` or `abstained` (FR-30) |
| `abstention_reason` | When abstained. For example: `insufficient_reference_minutes` (AC-051), `unsupported_position_group` (AC-041), `no_eligible_candidates` (AC-039), `insufficient_features`. Thresholds behind these come from C5/C6 configuration, not from this document. |
| `pool` | Eligible candidate count, the minimum minutes applied, and the filters applied |
| `results` | Ranked (FR-24, AC-037): `PlayerSummary`, `score`, and `contributions` (a list of `{ metric_id, query_value: StatValue, candidate_value: StatValue, contribution }`) (FR-26, AC-042–AC-044) |
| `confidence` | The confidence category and its reason, as returned by C6 |
| `notices` | **Always includes** a notice that scores measure statistical resemblance, not interchangeability or likely recruitment success (BR-08, NFR-31, AC-053). Also notes missing candidate features (AC-052). |

**Unknown `player_id`:** 404. **An inactive query player** may be used; the response marks them as inactive.

The response is the same whether similarity is precomputed or computed per request **[Open: OQ-03]**.

## 5.8 `POST /api/v1/discovery/search`: custom discovery

**Serves:** FR-31–FR-37, BR-04, AC-054–AC-062, AC-127. **[Approved: A-1, A-9]** Separate from the directory, and sent as a read-only POST with a JSON body.

**Request:**

```json
{
  "position": ["DEF"],
  "club": [],
  "age": { "min": null, "max": 25 },
  "minutes": { "min": 900, "max": null },
  "conditions": [ { "metric_id": "…", "operator": "gte", "value": 0.5 } ],
  "rank_by": [ { "metric_id": "…", "order": "desc" } ],
  "include_inactive": false,
  "limit": 50, "offset": 0
}
```

- **Conditions** combine with AND (FR-32, FR-34, AC-055). They are checked against the metric catalogue (AC-056). Missing values fail conditions (A-3).
- **Ranking [Design]:** `rank_by` is an ordered list of sort keys. The first metric decides the order, and later metrics break ties, followed by the section 4.6 tie-break.
  - **`rank_by` is optional.** If it is omitted or empty, results are ordered by the section 4.6 tie-break only (`display_name`, then `player_id`), and `explanation` lists the condition metrics only.
  - **`order` defaults to `desc`** for each key when omitted.
  - **Duplicate keys:** a `metric_id` may appear only once in `rank_by`. A repeated `metric_id`, with the same or a different order, returns **422 `validation_error`**, because a repeated key adds nothing or contradicts itself.
  - Values that are not `recorded` sort last for each key (A-3). **No combined score is calculated**, so no weighting method is implied.
- **Inactive players** are excluded unless `include_inactive` is `true` (AC-127).
- The request is echoed back in the response, so the client can show, change and reset criteria (FR-37, AC-059, AC-061, AC-062).

**Response:**
- `meta`, `criteria` (the echoed request), `total`, `excluded_missing_count`;
- `items`: `PlayerSummary`, plus `explanation`: the `StatValue` of every condition metric and every `rank_by` metric (FR-36, AC-060);
- `empty_reason` when empty.

## 5.9 `POST /api/v1/comparison`

**Serves:** FR-38–FR-44, AC-063–AC-074.

**Request:** `{ "player_ids": ["…", "…"], "metric_ids": [ … ] }`
- **Validation order:**
  1. **Deduplicate** `player_ids`, keeping the **first occurrence** of each ID and its position. A notice says duplicates were removed (AC-065).
  2. **Check the limit against the distinct IDs:** 2 to 4 **[Approved: A-7]**. Fewer than 2 or more than 4 distinct IDs returns 422 `validation_error`. For example, `[a, b, a]` becomes `[a, b]` and is valid; `[a, a]` becomes `[a]` and is rejected.
  3. Check that each distinct ID exists (404, below).
- `metric_ids` is optional. If omitted, a default set from configuration is used.

**Response:**

| Field | Contents |
|---|---|
| `meta` | |
| `players` | `PlayerSummary` for each distinct player, in the order of first occurrence in the request |
| `period` | The `Period` compared |
| `metrics` | For each metric: per player, `total`, `per_90` and `percentile` as `StatValue` (FR-39–FR-41, AC-064, AC-066, AC-068) |
| `comparability` | Flags such as `different_position_groups` (percentiles not comparable; AC-069) and `low_minutes` for a player (AC-067) |
| `notices` | Unavailable or non-comparable values (FR-44, AC-073, AC-074) |

- **Leaders (2026-12-22):** each metric has `leader_total` and `leader_per_90` (a `player_id`, or null for a tie or a missing value) and `lower_leads`. The lower per-90 value leads for cards, goals conceded, expected goals conceded, own goals and penalties missed; their totals have no leader, because playing less would be enough. Minutes, starts, FPL's composites, and sums of other rows (expected goal involvements, defensive contribution) never have one. Leads are not added up into a winner.
- **`percentile`** comes from the insight artifact, within each player's own position; it is `undefined` outside the pool.
- Highlighting differences (FR-43, AC-071) and visualisation (FR-42, AC-070, AC-072) are done by the client, using these values.
- **Unknown IDs:** 404, listing the unknown IDs.

## 5.10 `GET /api/v1/leaders`

Active players in order of **one** named statistic (owner decision, 2026-12-22).

| Parameter | Notes |
|---|---|
| `metric` | Required `metric_id` (see 5.2) |
| `basis` | `total` (default) or `per_90` |
| `order` | `desc` (default) or `asc`, which lists the lowest first |
| `position` | Repeated code |
| `window` | The latest N final gameweeks; default the whole season |
| `min_minutes` | Default 0 for totals, 900 per 90 over the season, 45 × `window` per 90 over a window |
| `limit` | 1 to 50, default 10 |

- Tied players share a place; ties are listed by name.
- Players without a value are left out, and so are players on zero when the highest come first.
- **Response:** `meta`, `metric`, `basis`, `order`, `period`, `min_minutes`, `ranked` (players with a place) and `items` (`place`, `player`, `value`, `minutes` in the period).

## 5.11 `GET /api/v1/players/{player_id}/next`

Fan mode's "Who's the next …?" (owner decision, 2026-12-22): the active players aged `age_max` (16 to 30, default 23) or under, and younger than the star, who are closest to the star. `limit` is 1 to 20, default 5.

- The ranking is V1's, unchanged, on the opt-in pool of `/similar/extended`. Only the age filter is new.
- Each item has `overall_rank` (the place among everyone compared) and `close` (in the closest quarter). The quarter is a product choice, not calibrated. The client says "nobody yet" when no item is close.
- Players with no birth date are left out and counted in `unknown_age`.
- `status` is `abstained`, with a `reason`, when the star cannot be compared.

## 5.12 `GET /api/v1/players/{player_id}/gameweeks`

One item per final gameweek, for the Trends tab. `status` is `played`, `did_not_play` (listed, no minutes) or `no_match` (a blank gameweek, or not yet at a club). `matches` has the opponent and venue, two in a double gameweek, whose values are added up. `values` is by `metric_id`: empty unless played, and `null` where the data is missing.

## 5.13 `GET /api/v1/types?position=MID`

A position's player types from the insight artifact (analytics/ML_PLAYER_TYPES.md). `status` is `ok`, `not_offered` (with a `reason`) or `unavailable` (an artifact from before types). `checks` holds the two agreement scores and their pass marks. `members` maps `player_id` to its share of each type, in the order of `types`.

---

# 6. States

| Situation | HTTP | Body |
|---|---|---|
| Results found | 200 | Normal response |
| No results match | 200 | `items: []`, `empty_reason` (FR-09, AC-006, AC-115) |
| Similarity cannot give a reliable answer | 200 | `status: "abstained"`, `abstention_reason` (FR-30) |
| A value is unavailable | 200 | `StatValue` with a state other than `recorded` |
| No dataset committed yet | 503 | Error `no_dataset` |
| Loading | — | Handled by the client (NFR-24, AC-114) |

---

# 7. Errors **[Approved: A-5]**

Errors use **RFC 9457 Problem Details** (`application/problem+json`). FastAPI's default validation errors are wrapped into the same format.

```json
{
  "type": "https://pl-dashboard.local/problems/validation-error",
  "title": "Invalid request",
  "status": 422,
  "detail": "One or more parameters are invalid.",
  "code": "validation_error",
  "errors": [ { "location": "query", "field": "filter", "message": "Unknown metric_id" } ]
}
```

| Status | `code` | When |
|---|---|---|
| 400 | `bad_request` | Malformed request (for example, invalid JSON), or a `Host` header that isn't an allowed loopback host (section 10) |
| 404 | `player_not_found` | Unknown `player_id` (AC-026); for comparison, the unknown IDs are listed |
| 404 | `not_found` | Unknown path |
| 422 | `validation_error` | Invalid parameter or body: unknown metric, value out of range (AC-056), wrong number of comparison players (A-7) |
| 500 | `internal_error` | Unexpected error. **No stack traces, SQL or file paths** (AC-112). Details go to S4 logs only. |
| 503 | `store_unavailable` / `no_dataset` | C4 can't be read, or nothing has been committed yet (NFR-06, AC-105) |

The `type` URIs are identifiers only and do not need to resolve.

---

# 8. Consistency and versioning

- **One dataset per response:** C8 reads everything for one response from a single committed dataset (SYSTEM_ARCHITECTURE 5 rule 6; DATA_FLOW 9.1).
- **No partial data:** readers never see an ingestion in progress (DATA_FLOW D-5).
- **API versioning:**
  - Additive changes (new optional fields, new endpoints) stay in `v1`.
  - Removing or renaming fields, or changing meanings, requires `v2`.
  - Clients must ignore fields they don't know.

---

# 9. Performance

- **Targets (provisional):** directory search and filtering under 1 s (NFR-01); similarity under 3 s (NFR-39). Profile and history retrieval should be efficient (NFR-02).
- The scale is small (about 700 players), so no caching layer is designed for V1.
- Whether similarity is precomputed is **[Open: OQ-03]**. The response contract is unchanged either way.

---

# 10. Security and privacy

| Rule | Source |
|---|---|
| **Loopback-only binding.** The API server binds only to a loopback address (`127.0.0.1` or `::1`), never to `0.0.0.0` or another network interface, so it cannot be reached from other machines. | BR-11, T-12, ADR-0005 |
| **Host-header validation.** Requests are accepted only when the `Host` header names a configured loopback host (for example, `localhost` or `127.0.0.1`, with the configured port). Any other `Host` is rejected with 400 `bad_request`. This protects a local service from DNS-rebinding attacks through a browser. | BR-11 |
| **Exact-origin CORS.** Cross-origin requests are allowed only from the single configured local frontend origin, matched exactly on scheme, host and port. No wildcards, no pattern matching and no credentials. | BR-11, NFR-32 |
| With accounts on, `/types`, `/players/{id}/gameweeks` and `/players/{id}/forecast` need a Supabase access token: 401 `sign_in_required`, or 503 `sign_in_unavailable` when the public keys cannot be fetched. Their answers are `private, no-store`. Without accounts (the local default) every endpoint is open. | BR-10, ADR-0006 |
| The API stores no personal data; no shortlist data is sent to it except player IDs to look up | NFR-34, NFR-35 |
| No secrets in responses or in frontend code | NFR-32, NFR-33 |
| Errors never expose internals | AC-112 |
| Inputs are validated against the catalogue and limits | AC-056 |

Any change to these rules (for example, hosting) depends on **[Open: OQ-10]**.

---

# 11. How endpoints map to components

| Endpoint | C8 reads from C4 | C5 | C6 |
|---|---|---|---|
| `/status` | Ingestion run records | — | — |
| `/reference` | Clubs, positions, seasons | Metric catalogue | — |
| `/players`, `/lookup/players` | Players, lifecycle | Per-90 values for filters and sorting | — |
| `/players/{id}` | Player, match rows | Per-90 values, percentiles, populations | — |
| `/players/{id}/history` | Match rows, past seasons | Trends | — |
| `/players/{id}/similar` | Players, lifecycle | Prepared analytical data | Similarity request and result (SYSTEM_ARCHITECTURE 8) |
| `/discovery/search` | Players, lifecycle | Metrics for conditions and ranking | — |
| `/comparison` | Players | Per-90 values, percentiles | — |

C8 maps C4, C5 and C6 contracts into its own Pydantic API models at this boundary. It never exposes internal contracts directly (T-5).

---

# 12. Decisions and open questions

## 12.1 Decisions applied (approved 2026-12-17)

| ID | Decision |
|---|---|
| A-1 | Directory (`GET /players`) and custom discovery (`POST /discovery/search`) are separate endpoints |
| A-2 | Statistics are sent as `StatValue`: a value plus a state (`recorded`, `missing`, `not_recorded`, `undefined`) |
| A-3 | Values that aren't recorded fail filters and sort last in both directions; responses report `excluded_missing_count` |
| A-4 | Directory shows active players by default, with `include_inactive=true`; name search and profiles always include inactive players, marked |
| A-5 | Errors use RFC 9457 Problem Details, including validation errors |
| A-6 | Adjustable feature weights (FR-27) are not in v1, until a weighting method is approved |
| A-7 | Comparison takes 2 to 4 players |
| A-8 | `player_id` is opaque; its stability is provided by D5 (SYSTEM_ARCHITECTURE 11) |
| A-9 | GET with query parameters for the directory; read-only POST with a JSON body for discovery and comparison |
| A-10 | Trend metrics are computed by C5. The trend window is a C5 metric-design decision. |
| A-11 | **Approved 2026-12-18. Deviation from AC-127 (V1 only).** Similar Player Search keeps inactive players in the candidate pool, because the frozen V1 configuration includes them and excluding them would change the 153 reviewed lists. They are marked inactive and announced by the `inactive_candidates` notice. Revisit with the V2 model. Discovery (5.8) is unaffected. |
| A-12 | **Approved 2026-12-18.** Deferred from V1 similarity (5.7): discovery filters before ranking (`club`, `age_min`, `age_max`, `minutes_min`, `filter`) and the experimental 450-minute threshold. Both would change the pool, and so the rankings, of the frozen configuration. |
| A-13 | **Approved 2026-12-18.** `/reference` (5.2) is minimal in V1: only the club and position options the client's filters need, with no provider data. |

## 12.2 Open questions carried forward

| ID | Question | Effect here |
|---|---|---|
| OQ-02 | Triggering and scheduling. **Resolved (2026-12-17):** launchd, daily | No ingestion endpoint |
| OQ-03 | Precomputed or on-request similarity | Contract unchanged either way |
| OQ-04 | Corrections | None on the API |
| OQ-08 | Configuration versioning | Version fields are opaque (section 4.1) |
| OQ-10 | Hosting | Localhost only for V1 (section 10) |
| — | Similarity algorithm, features, confidence categories and abstention thresholds | Carried as C6 results only (5.7) |
| — | Feature weighting method (FR-27, AC-046) | A-6 |
| — | Metric formulas, percentile populations, trend windows | C5 metric design |
| — | Default and maximum `limit`, maximum lookup size (100 in V1, 5.5), default comparison metrics | Configuration, set in Phase 6 |

---

# 13. Traceability

| Requirement group | Endpoint |
|---|---|
| FR-01–FR-10, FR-29, FR-69–FR-71; AC-001–AC-022, AC-049, AC-128 | 5.3, 5.1, 5.2 |
| FR-11–FR-19; AC-023–AC-034 | 5.4 |
| FR-20–FR-30; AC-035–AC-053 (AC-045–AC-047 deferred, A-6; AC-050 deferred, A-12); AC-127 (V1 deviation, A-11) | 5.7 |
| FR-31–FR-37; AC-054–AC-062; AC-127 | 5.8 |
| FR-38–FR-44; AC-063–AC-074 | 5.9 |
| FR-45–FR-49; AC-075–AC-080 | 5.6 |
| FR-51–FR-56; AC-084–AC-094, AC-129 | 5.5 (lookup only; shortlists stay in the browser) |
| FR-68; AC-123, AC-124 | 5.1 |
| NFR-01, NFR-02, NFR-39 | 9 |
| NFR-12, BR-06, FR-18 | 4.2 |
| NFR-24, NFR-30; AC-112–AC-116, AC-120 | 6, 7 |
| NFR-27, AC-118 | 4.1, 4.6 |
| NFR-31, BR-08, AC-053 | 5.7 |
| NFR-32–NFR-35, BR-10, BR-11 | 10 |

---

# 14. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft, applying A-1 to A-10 |
| 0.1 | 2026-12-17 | Review corrections: `meta` scope (4.1); `/status` before any run and `latest_failure` null (5.1); comparison dedupe before the 2–4 check (5.9); `excluded_missing_count` definition (4.6); default directory sort and `rank_by` rules (5.3, 5.8); `availability` contract (4.3); loopback binding, Host validation and exact-origin CORS (10) |
| 0.1 | 2026-12-17 | Cross-reference update: OQ-06 resolved by SYSTEM_ARCHITECTURE D5 (sections 3, 12.1, 12.2) |
| 0.1 | 2026-12-17 | Cross-reference update: OQ-02 resolved (launchd daily update); no endpoint change |
| 0.1 | 2026-12-18 | 5.2: A-13 (minimal `/reference` in V1: clubs and positions only); section 12.1 |
| 0.1 | 2026-12-18 | 5.7: A-11 (approved deviation from AC-127: inactive players kept in V1 similarity, marked, with a notice) and A-12 (discovery filters and the 450-minute option deferred); sections 4.3, 12.1, 13 |
| 0.1 | 2026-12-18 | 5.5: `/lookup/players` implemented for browser-local shortlists; maximum 100 IDs per request in V1 |
| 0.1 | 2026-12-22 | 5.2 `metrics`; 5.3 sorting, filters, columns and `market`; 5.9 leaders and percentiles; 5.10 `/leaders` |
| 0.1 | 2026-12-22 | 5.11 `/players/{id}/next` (fan mode) |
| 0.1 | 2026-12-22 | 5.12 `/players/{id}/gameweeks`; 5.13 `/types` (scout mode) |

---

**End of API_DESIGN v0.1**
