# PL-Dashboard
## Data Source Analysis — Fantasy Premier League API

**Version:** 0.1  
**Status:** Initial Draft  
**Related Documents:** DATA_DICTIONARY.md, ANALYTICAL_FEASIBILITY.md, PRD.md, REQUIREMENTS.md, ROADMAP.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Observed:** 2026-12-16, season 2026/27, after gameweek 15

---

# 1. Summary

The FPL API provides enough data for V1's scouting workflows, with the limits in section 5. It is free, needs no key and has no published documentation.

The main issue is not technical. **The Premier League's published terms do not permit building a database from its data, or using it commercially, without written approval** (section 7). That affects storing raw responses (ROADMAP Phase 1, task 11) and the product as a whole. It needs a decision before data is stored at scale.

The second issue is timing. **Match-by-match data is available only for the current season.** Once a season ends, the API keeps only season totals (section 4). The 2026/27 match-level history must be captured before the season ends in May 2027, or it is lost.

---

# 2. Access

| Item | Finding |
|---|---|
| Base URL | `https://fantasy.premierleague.com/api/` |
| Authentication | None for the endpoints below |
| Documentation | None published: no schema, versioning or changelog |
| Format | JSON over HTTPS |
| Rate limits | None published. Requests made for this analysis (7 calls) were not throttled. A full player refresh is 683 calls, so ingestion should pace requests, for example 1 per second, and retry with backoff. |
| Availability | The API is often slow or unavailable around FPL deadlines and during season rollover (late July to early August). |

# 3. Endpoints used

| Endpoint | Content | Size | Calls per refresh |
|---|---|---|---|
| `bootstrap-static/` | All players (season totals), 20 clubs, 4 positions, 38 gameweeks | 1.8 MB | 1 |
| `fixtures/` | All 380 matches with scores and per-match event lists | 0.46 MB | 1 |
| `element-summary/{id}/` | One player: per-match `history` this season, per-season `history_past` | about 20 KB | 683 |
| `event/{gw}/live/` | All players' stats for one gameweek | 0.52 MB | 1 per gameweek |

Endpoints not used: manager, league, transfer and team-picking endpoints. They concern fantasy managers, and some return personal data.

Field-level detail is in DATA_DICTIONARY.md.

# 4. Historical data availability

| Grain | Current season (2026/27) | Past seasons |
|---|---|---|
| Per match, per player | Yes: `element-summary.history`, with fixture, opponent, home/away and all 26 stats | **No** |
| Per gameweek, per player | Yes: `event/{gw}/live` | **No** (the endpoint serves the current season only) |
| Per season, per player | Yes: sum of the above | Yes: `element-summary.history_past`, with the same 26 statistics as totals and no club or position |
| Fixtures and results | Yes | **No** |

`history_past` goes back to the player's first FPL season (2021/22 for a sampled player, Raya). It does not record which club the player was at or what position they were listed in. The roadmap requires match-level data for odd and even gameweek evaluation (FR-67) and for trends (FR-47).

**Selected grain (Phase 1 completion criterion):**
- *Current season and later:* per player per match, kept permanently.
- *Earlier seasons:* per player per season (totals only).

This resolves REQUIREMENTS.md section 6.3 and open decision 7.

# 5. Data quality findings

Checked on 683 players and 380 fixtures, 2026-12-16.

| Check | Result | Handling |
|---|---|---|
| Unique player key | `code` unique (0 duplicates) | Use `code` as the key. |
| Display name uniqueness | 21 duplicate `web_name` values | Show club and full name in search results. |
| Missing date of birth | 14 of 683 (2%) | Show age as unavailable (FR-18). |
| Missing Opta code | 0 | — |
| Numbers sent as strings | 16 fields, including `expected_goals`, `influence`, `creativity`, `threat`, `ict_index` | Convert during ingestion and reject any value that is not numeric (FR-58). |
| Totals consistency | Raya: sum of `history.minutes` = 1,329 = `elements.minutes` | Validate this sum for every player at ingestion. |
| FPL per-90 values | `expected_goals_per_90` matches xG ÷ minutes × 90 for all 276 players with 450+ minutes | Recompute per-90 values ourselves (one documented method, NFR-27). |
| `defensive_contribution` | **Definition differs by position:** DEF = CBI + tackles (102 of 102 match); MID and FWD = CBI + tackles + recoveries (153 of 153); GKP = 0 | Do not compare across positions. Use the components instead. |
| Zero-heavy statistics (450+ minutes) | Tackles 7% zero, xG 7%, xA 3%, recoveries 0% | Usable. |
| Positions | 4 only (GKP 77, DEF 223, MID 303, FWD 80). No sub-positions (full-back, centre-back, winger, number 10) | See ANALYTICAL_FEASIBILITY.md, section 3. |
| Squad size vs players used | 683 listed, 467 have played at least 1 minute | The directory lists all 683 players (FR-29). Analysis uses the minimum-minutes pool. |
| Departed or inactive | `status = "u"` for 106 players (7 of them have minutes this season); `removed` = false for all | Use `u` with no club change as a sign of departure. Keep their history (FR-69). |
| Corrections after publication | `history.modified` flag exists | Re-fetch recent gameweeks on each run and overwrite only those matches (FR-50, FR-64). |
| Gameweek finality | `events.data_checked` becomes true once FPL confirms the data (GW15: true; GW16: false) | Treat a gameweek as final only when `data_checked` is true. This is the trigger for the scheduled update (FR-65, AC-130). |

# 6. Change and update behaviour

- **Season rollover.** In July and August, `bootstrap-static` resets to the new season. Player `id`s and team `id`s are reassigned, and the previous season moves into `history_past` as totals. Ingestion must key on `code` and capture the final match-level state before rollover.
- **Schema drift.** With no versioning, a field can disappear or change type. Ingestion must check required fields and types and fail safely by keeping the last good data (FR-63, US-35).
- **Update timing.** Live stats change during matches. Bonus and final data settle after `data_checked`. One scheduled run after each gameweek is final, plus one re-check a day later, covers corrections.
- **Volume.** About 15 MB of raw responses per full refresh, and about 0.6 GB a season if raw responses were stored once per gameweek.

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

# 8. Raw response archive (ROADMAP Phase 1, task 11)

**Status: not started.** Option A is chosen. Starting the archive still needs the owner's explicit go-ahead (ROADMAP Phase 1, task 11).

Proposed design, if approved under Option A:
- **Storage location:** `data/raw/fpl/<season>/<endpoint>/<retrieved_at_utc>.json.gz`, git-ignored and private.
- **Recorded with each file:** source URL, retrieval time (UTC), season, gameweek, HTTP status and a SHA-256 hash, all in a JSON sidecar.
- **Schedule:** once after each gameweek's `data_checked` becomes true, plus a full capture before the season ends in May 2027.
- **Pacing:** 1 request per second, and stop on repeated errors.

# 9. Open items

1. Read the FPL terms in a browser and add them to section 7.
2. ~~Owner decision: Option A, B or C (section 7).~~ Decided: Option A (BR-11).
3. Owner approval for the raw archive (section 8).
4. Update ROADMAP Phase 9 and the PRD's deployment assumptions to match Option A.
5. The GitHub repository is public. Do not commit FPL data (raw or stored) to it.

---

**End of DATA_SOURCE_ANALYSIS v0.1**
