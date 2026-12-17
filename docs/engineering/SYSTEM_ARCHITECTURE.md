# PL-Dashboard
## System Architecture — Components and Boundaries

**Version:** 0.2.2  
**Status:** Draft, for review  
**Related Documents:** PRD.md, REQUIREMENTS.md, ACCEPTANCE_CRITERIA.md, ROADMAP.md, DATA_SOURCE_ANALYSIS.md, DATA_DICTIONARY.md, ANALYTICAL_FEASIBILITY.md, FPL_ENDPOINT_INVENTORY.md, DATA_FLOW.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Phase:** 2 — System Architecture and Technical Design (ROADMAP.md section 4)

---

# 1. Purpose and scope

This document records PL-Dashboard's **logical** architecture:
- the components and their responsibilities;
- the boundaries and dependency rules between them;
- the data contracts;
- who owns which data;
- the ingestion transaction boundary;
- the four approved ingestion decisions (D1–D4).

**It does not decide:**
- programming languages, frameworks or libraries;
- the database engine or the schema (Phase 3);
- the similarity algorithm, features or weights (Phase 5);
- deployment technology or hosting (Phase 9, BR-11);
- API endpoint design (API_DESIGN.md, a later Phase 2 task);
- detailed data flow (DATA_FLOW.md, a later Phase 2 task).

Open questions are listed in section 12. None of them is resolved here unless marked **Resolved**.

---

# 2. Architecture drivers (summary)

| Driver | Source |
|---|---|
| Separate ingestion, storage, analytics, business logic and presentation | NFR-15, NFR-16 |
| Provider-specific logic separate from core logic; more providers possible later | FR-66, NFR-17, NFR-19, PRD 7.1 |
| Validate before updating; never replace valid data with incomplete or invalid data; keep the last good dataset | FR-58, FR-63, NFR-05, NFR-07 |
| Retain history; repeatable ingestion without duplication | FR-45, FR-50, FR-60, FR-64, BR-07 |
| Record update times, failures and the latest gameweek; show them to users | FR-61, FR-62, FR-68, AC-123, AC-124 |
| Reversible inactive status from absence or a provider signal | FR-69, AC-125, AC-131, DATA_SOURCE_ANALYSIS 14.1 |
| Position-aware, explainable, reproducible similarity whose method is not yet chosen | FR-20–30, FR-67, NFR-27–31, AC-121, REQUIREMENTS 7.1 #5 |
| One definition for each derived metric; missing ≠ zero | NFR-12, NFR-13, BR-06, BR-09, AC-119 |
| Browser-local shortlists; no accounts | FR-51–56, BR-10, NFR-34, NFR-35 |
| Backend and data processing deployable separately from the frontend | NFR-37 |
| Private and personal use only | BR-11, DATA_SOURCE_ANALYSIS 7 |
| Small data volume: 683 players, about 26,000 match rows per season | DATA_SOURCE_ANALYSIS 8.1, 13 |
| FPL match-level data is served for the current season only, so it must be captured | DATA_SOURCE_ANALYSIS 5.1 |
| No scheduler implemented or approved; capture is manual | DATA_SOURCE_ANALYSIS 8.5; FR-65 (mechanism open) |

---

# 3. Architectural style

**Recommendation: a modular monolith with a separate web client.**

- **One backend unit** contains these components as modules:
  - C1 provider adapter;
  - C3 ingestion and validation;
  - the C4 access layer;
  - C5 metric registry;
  - C6 similarity engine;
  - C8 application services.

  The boundary rules in section 5 are enforced between the modules.
- **C9, the web client, is deployed separately** (NFR-37).
- **Ingestion is a command**, run separately from serving user requests.
- **Raw capture (S1) and evaluation (T1) are also separate commands.**

**Why:**
- NFR-15 asks for logical separation, not separate services.
- The data volume is small.
- V1 is for private use (BR-11).

This is a structural recommendation. It selects no technology, process model or hosting.

---

# 4. Components

## 4.1 Core runtime components

| ID | Component | Responsible for | Must not |
|---|---|---|---|
| **C1** | **FPL provider adapter** | <ul><li>Reading **archived** FPL responses and producing canonical records (section 7).</li><li>Converting FPL formats: numeric strings, positions, `id` and `code`.</li><li>Deriving season and gameweek finality from archived content.</li><li>Applying the FPL lifecycle mapping (DATA_SOURCE_ANALYSIS 14.1) while passing the original `status` through unchanged.</li><li>Marking past-season values that FPL did not record as "not recorded" (ANALYTICAL_FEASIBILITY 4.5).</li></ul> | Call the FPL API. Write to the store. Contain rules that apply to every provider. |
| **C3** | **Ingestion and validation** | Running the ingestion of one archived run:<ul><li>checking run integrity (read-only, I-7);</li><li>getting a canonical batch from C1;</li><li>validating it (D1, D2);</li><li>comparing it with stored data (new, updated, inactive, reactivated);</li><li>mapping provider IDs to internal keys;</li><li>applying the general lifecycle rules (AC-125, AC-131);</li><li>committing atomically;</li><li>writing the ingestion run record.</li></ul> | Read FPL formats directly. Define metrics. |
| **C4** | **Store of record** | Owning every persisted canonical record: players, provider-ID mappings, clubs, seasons, gameweeks, fixtures, per-match statistics, past-season totals, lifecycle history and ingestion run records. Enforcing integrity (NFR-10, NFR-11). Keeping missing, zero and "not recorded" distinct (NFR-12). Providing a read interface. | Calculate anything. Know provider formats. |
| **C5** | **Metric registry and calculations** | Owning derived-metric definitions and calculations: per-90, appearances, percentiles, pools. Owning statistic metadata: category, source type, applicable positions, comparability, first recorded season. Building prepared analytical data from C4's read interface. | Choose similarity features or weights. |
| **C6** | **Similarity engine** | Taking prepared analytical data and a similarity configuration. Returning candidates with scores, the contribution of each feature, and a confidence or abstention status. Deterministic (NFR-27). | Query C4. Understand provider formats. Define metrics. |
| **C8** | **Application services and API** | Running the user-facing use cases: directory, search, filtering and sorting; profiles; custom discovery; comparison; history and trends; data status; Similar Player Search. Reads C4, asks C5 for prepared data, passes it to C6. Returns explicit states for missing data, empty results and errors (NFR-24). | Write data. Read the archive or call a provider. Hold user state. |
| **C9** | **Web client** | Screens, visualisations, and loading, empty, error and success states. Responsive layout. Showing limitations and confidence. | Calculate metrics. Know about providers. Hold secrets (NFR-32). |
| **C9a** | **Shortlists** (a module inside C9) | Browser-local shortlists: add, remove, list, no duplicates, persistence across sessions, multiple lists (P1). Keyed by the internal player key (D5), which does not change when provider IDs change. | Send shortlist data to the server (BR-10, NFR-34). |

## 4.2 Supporting capabilities

| ID | Capability | Role |
|---|---|---|
| **S1** | **Raw capture** (`scripts/archive_fpl_raw.py`, run manually) | **The only thing that calls the FPL API.** Writes one run to the archive, with a manifest, sidecars, SHA-256 checksums and finality labels (DATA_SOURCE_ANALYSIS 8). Kept as it is. No scheduler is assumed. |
| **S2** | **Raw archive** (`data/raw/fpl/`, git-ignored) | The immutable **source for ingestion**. Never overwritten. Integrity can be checked (`--verify`). |
| **S3** | **Configuration** | Holds metric definitions (C5) and similarity configuration (C6). Versioning is open (OQ-08). |
| **S4** | **Logging and error handling** | Cross-cutting (NFR-08, AC-112). |

## 4.3 Offline tools

| ID | Tool | Role |
|---|---|---|
| **T1** | **Evaluation harness** | Development and analysis tooling, **not production runtime**. Runs the FR-67 and AC-121 checks, sensitivity analyses and the AC-122 review records. Reuses the C5 and C6 code on gameweek subsets, and reads C4 through the same read interface. |

## 4.4 Diagram

```
 [manual]  S1 Raw capture ──► S2 Raw archive (run R: manifest, gz responses, sidecars)
                                        │
 [command] ingest R ────────────────────┤
                                        ▼
           C3 Ingestion & validation ─── uses ──► C1 FPL adapter (reads R from S2 → canonical batch)
                    │
                    │ one atomic commit (section 10)
                    ▼
           C4 Store of record ◄──── read interface ─────┬───────────────┐
                                                         │               │
                                                C5 Metric registry   C8 Application services/API ◄──── C9 Web client
                                                         │               │                             └─ C9a Shortlists
                                                         │ prepared      │ similarity request             (browser-local)
                                                         │ data          ▼
                                                         └──────────►  C6 Similarity engine

 [offline] T1 Evaluation harness ── C4 read interface → C5 → C6 (gameweek subsets) → evaluation report
 Cross-cutting: S3 Configuration, S4 Logging and error handling
```

---

# 5. Dependency and boundary rules

1. Only S1 calls the FPL API. Only C1 reads FPL formats.
2. Only C3 writes to C4. Whether precomputed similarity results may also be written is open (OQ-03).
3. C6 has no access to C4 and no knowledge of providers. It receives prepared data only.
4. Metric definitions live only in C5. C6, C8 and T1 never define their own.
5. T1 uses the same C5 and C6 code as production.
6. C8 serves only committed data. It never reads S2 or calls a provider, so provider outages and failed updates do not affect users (NFR-06, NFR-07).
7. General lifecycle rules live in C3. Provider-specific signals live in C1.
8. C9 talks only to C8. C9a shortlists never leave the browser.

---

# 6. Flow: capture, archive, adapter, ingestion, validation, store

1. **Capture** (S1, manual): calls the FPL API and writes run R to S2. Capture and ingestion are **separate operations**.
2. **Ingestion is started** with an explicit run ID R (D3).
3. **Integrity:** C3 checks R's manifest and files: presence, parsing and checksums, the same checks as `--verify`.
4. **Adapter:** C1 reads R's files and sidecars, and produces a canonical batch (section 7).
5. **Validation:** C3 applies D1 and D2: acceptance by data category, completeness, and the cross-endpoint checks.
6. **Staging:** C3 compares the batch with C4 (new, updated, inactive, reactivated) and maps provider IDs to internal keys. Staged changes are not visible to readers.
7. **Commit:** one atomic commit to C4 (section 10).
8. **Failure at any step:** nothing is committed. A failed run record is written separately.

Ingestion never calls the FPL API. The same archived run can be ingested again later. Whether that is permitted is governed by D3 and OQ-04.

---

# 7. How the adapter reads archived responses

1. **Input:** a run ID. C1 reads the run's manifest and, for each response, its sidecar: endpoint, source URL, retrieval time, SHA-256, and finality label (v2) or the evidence used to derive one (v1, see D4).
2. **Manifest versions:**
   - A manifest with **no `manifest_version` key is v1**. The only v1 run is `20261216T154842Z`.
   - Later runs are **v2**, with `data_finality` labels.
   - C1 must read both.
3. **Normalisation:**
   - parses `bootstrap-static`, `fixtures`, `event/{gw}/live` and `element-summary`;
   - converts numeric strings;
   - maps `element_type` to position;
   - keeps `id` and `code` as provider identifiers;
   - derives the season label as the archive does (DATA_SOURCE_ANALYSIS 8.2).
4. **Lifecycle signal:** emits "provider reports unavailable" for `status = "u"`. Passes the original `status` through unchanged. **Does not read the `news` text** (DATA_SOURCE_ANALYSIS 14.1).
5. **Output: a canonical batch,** containing no FPL field names:
   - provider name and source run ID;
   - reference data and the availability snapshot;
   - gameweek state;
   - fixture schedule and accepted results;
   - match statistics;
   - past-season totals, with "not recorded" markers;
   - completeness information.

---

# 8. Data contracts

| From → To | Contract | Contents |
|---|---|---|
| C1 → C3 | **Canonical batch** | As in section 7, item 5. It is provider-neutral, so a second provider would produce the same shape. |
| C3 → C4 | **Commit unit** | Inserts and updates of canonical records, lifecycle transitions, provider-ID mappings, and the successful ingestion run record. Applied all together or not at all. |
| C4 → C5, C8, T1 | **Read interface** | Read-only access to the last committed dataset:<ul><li>players with lifecycle status and the original provider status;</li><li>match statistics, with the club for each match derived;</li><li>past-season totals, with "not recorded" markers;</li><li>fixtures;</li><li>ingestion run records.</li></ul>Every read carries a **dataset version**: the ingestion run it reflects. |
| C5 → C6 (through C8 or T1) | **Prepared analytical data** | For a position pool: each player's internal key, minutes and named per-90 features. Statistic metadata (comparability, whether recorded). The dataset version and the metric-definition version. **Values that were not recorded are passed as missing, never as 0.** |
| C8 → C6 | **Similarity request** | The query player, the prepared data, eligibility constraints (minimum minutes, inactive players excluded per AC-127, user filters per BR-04), and a reference to the similarity configuration. |
| C6 → C8 | **Similarity result** | Ranked candidates with scores and the contribution of each feature. Pool size. Confidence or abstention status, with a reason. The dataset and configuration versions (NFR-27). |
| C8 → C9 | **API responses** | Data for each use case, with explicit missing, empty, error and loading states, and data status (FR-68). No provider field names. Details are for API_DESIGN.md. |

These contracts work whether similarity is precomputed or computed per request (OQ-03).

---

# 9. Ownership

| Item | Defined or written by | Persisted in | Read by |
|---|---|---|---|
| Capture run metadata (manifest: requests, failures, skips, labels) | S1 | S2 | C1, C3 |
| **Ingestion run records** (source run ID, timing, outcome, errors, validation warnings such as per-90 mismatches, latest final gameweek) | **C3** | C4. **Failed runs are recorded outside the data commit.** | C8 (FR-61, FR-62, FR-68) |
| Provider lifecycle signal and original status | **C1** (FPL mapping) | C4, with the status kept as received | C3 |
| **Lifecycle rules and transitions** (reversible) | **C3** (general: AC-125, AC-131) | C4 **lifecycle history**: each transition, with the run that caused it | C8, C5 |
| Metric definitions | **C5** | S3 | C5, T1 |
| **Similarity configuration** (features, pools, thresholds, method) | **C6**. Content is decided in Phase 5. | S3. Versioning is open (OQ-08). | C6, T1 |
| Evaluation reports and review records | T1 | Location to be decided | Reviewers |

---

# 10. Ingestion transaction boundary

**One ingestion run produces exactly one atomic commit, or no change at all.**

| Point of failure | Result | Is the last validated dataset affected? |
|---|---|---|
| Run integrity (missing file, checksum, parse error) | Stops before C1 produces a batch. Failed run record written. | No |
| C1 normalisation (unexpected structure or type) | Stops. Failed run record. | No |
| C3 validation (D1, D2, cross-checks) | Stops before staging is applied. Failed run record. | No |
| Comparison or staging | Staged changes discarded. Failed run record. | No. Staging is not visible to readers. |
| Commit fails part-way | The store rolls the whole unit back. Failed run record. | No, **provided the store guarantees atomic commits** (section 13). |
| Commit succeeds | Data, lifecycle transitions and the successful run record become visible together. | Replaced by a new validated dataset |

**Further protections:**
- Readers (C8, C5, T1) only ever see the last committed dataset.
- Inactivity based on absence (AC-125) is only possible because incomplete runs are rejected (D2).
- Ingesting the same run again produces no changes (FR-64). Older runs are refused (D3).
- Only one ingestion runs at a time (I-3). A run that would change a stored final match record is rejected (I-1). If C4 is unavailable, the failure is recorded only through S4 (I-4).

---

# 11. Approved ingestion decisions

D1–D4 were **approved on 2026-12-17**. D5, D6 and the summary of I-1 to I-7 were added in v0.2, also approved on 2026-12-17.

## D1 — Acceptance by data category

Ingestion accepts data by category, not by endpoint label alone.

1. **Reference data:** player identity fields, teams, positions, gameweeks and phases from `bootstrap-static`. Accepted as a validated **snapshot**, replacing the current reference values. How earlier reference values are kept is a Phase 3 question.
2. **Availability snapshot:** `status` and related fields. Accepted as a validated snapshot. It is the source of the FPL lifecycle signal (DATA_SOURCE_ANALYSIS 14.1) and is never treated as a statistic.
3. **Gameweek state:** `events.finished` and `events.data_checked`. Accepted as a snapshot. **It is the only finality evidence used for statistics.**
4. **Fixture schedule:** IDs, gameweek, kick-off time and clubs. Accepted as a validated snapshot.
5. **Fixture results** (scores and status): accepted only for fixtures whose gameweek has `finished` and `data_checked` both true in the same run's bootstrap. `fixtures[].stats` is not stored as authoritative, because it leaves out zero values (DATA_DICTIONARY 4.2).
6. **Player match statistics and past-season totals:** taken only from `element-summary` files labelled `final`, or established as final under D4. Each history row's gameweek must also be `data_checked` in the same run's bootstrap.
7. **Bootstrap statistical fields are never stored as authoritative.** They are used only for validation:
   - **Additive equality checks apply only to additive season statistics:** the 26 statistics whose bootstrap season totals equal the sum of the player's match rows (DATA_DICTIONARY 2.2). If the sum of final match rows does not equal the bootstrap total, the run is rejected.
   - **Per-90 values** are recalculated by C5 from the underlying data. They are compared with the bootstrap `*_per_90` fields only where the metric and its inputs make a valid comparison possible. **A mismatch is a diagnostic warning, not a reason to reject the run** (decided 2026-12-17):
     - each warning records the player, metric, expected value (C5), observed value (FPL), difference and reason;
     - undefined cases, such as players with 0 minutes, are excluded from comparison;
     - missing or unrecorded inputs are kept distinct from zero and are never compared as 0;
     - comparison tolerances are defined during C5 metric design, not here.
   - **Ranks, form, points per game, FPL points, value fields and other provider-derived values** are not subjected to additive equality checks, and are never authoritative.
8. **FPL game fields** (price, transfers, expected points, chips, game settings) are not ingested. No requirement uses them.
9. **A run containing any `provisional`-labelled file is rejected entirely.** Ingesting only its reference data would be a partial ingestion, which D2 rules out.

**Basis:**
- Bootstrap is labelled `snapshot`, which carries no finality guarantee (DATA_SOURCE_ANALYSIS 8.3).
- Whether bootstrap statistics can be provisional can't be observed in the archive.
- Season totals can be derived from the final match rows for all 683 players.

## D2 — Incomplete runs are rejected

A run is ingested only if it is complete. Otherwise it is rejected entirely, and only a failed run record is written. A run is **complete** when all of the following hold:

1. **Status:** the manifest `status` is `"complete"` (not `partial`, `aborted` or `in_progress`), and `failures` is empty.
2. **Integrity:** every listed file is present and parses, and its checksum matches.
3. **Counts:** for **each required endpoint category**, the manifest's expected and captured counts are equal. There are **no unaccounted skipped or failed responses**. A skip is accounted for only if it is an `event_live` gameweek that does not have both `finished` and `data_checked` true in the run's bootstrap. Any `element_summary` skip makes the run incomplete (rule 7).
4. **`bootstrap-static`:** exactly one file, which validates.
5. **`fixtures`:** exactly one file, which validates. Every club it names exists in the bootstrap teams.
6. **`event/{gw}/live`:** one file for every gameweek with `finished` and `data_checked` true in the run's bootstrap. None missing.
7. **`element-summary`:** one file for every player ID in the run's bootstrap. Each is labelled `final` (or final under D4), and each file's `history.element` equals the requested ID.
8. **Labels:** no file is labelled `provisional`, and `element_summary` is not `skipped`.

A run captured while the current gameweek is unconfirmed has its summaries `skipped`, so it is rejected. It never becomes a partial ingestion of reference data only.

## D3 — Run ordering

Ingestion is given an explicit run ID. It refuses any run older than the latest successfully ingested run. **There is no exception for corrections or re-ingesting history.** That policy stays open under OQ-04.

Run IDs are UTC timestamps (DATA_SOURCE_ANALYSIS 8.2). **They are compared as parsed UTC timestamps, not as strings (I-6)**: early IDs use whole seconds and later IDs use microseconds, so text order can be wrong. Re-ingesting the latest successful run is allowed and makes no data changes; older runs are refused.

## D4 — v1 manifest compatibility

A manifest with no `manifest_version` is read as v1. For v1 runs, finality is derived only from evidence in the archive:

- `bootstrap-static` and `fixtures` are snapshots.
- `event/{gw}/live` is final if its gameweek has `finished` and `data_checked` true in the run's archived bootstrap.
- `element-summary` is final only if **all** of these hold:
  1. the manifest's `current_gameweek_data_checked` is `true`;
  2. the archived bootstrap shows the current gameweek with `finished` and `data_checked` true;
  3. every history row's gameweek is `data_checked` in that bootstrap.

**If any piece of evidence is missing, false or contradictory, the run fails safely and nothing is ingested.**

**The evidence for run `20261216T154842Z`:**

| Item | Value |
|---|---|
| Manifest | No `manifest_version` key. `status: "complete"`, `failures: []`. |
| Current gameweek | `current_gameweek: 15`, `current_gameweek_data_checked: true` |
| Live gameweeks | `gameweeks_live_captured` 1–15, none skipped |
| Counts | Expected = captured (1 / 1 / 15 / 683) |
| Archived bootstrap | GW1–15 have `finished` and `data_checked` true. GW16 has neither, and its deadline is 2026-12-19T11:00Z. |
| Capture window | 15:48:42–16:00:26 UTC, 2026-12-16, which is before the GW16 deadline |
| Match rows | All 9,950 history rows are in `data_checked` gameweeks 1–15. Match sums equal the bootstrap totals for all 683 players. |
| Verification | Passed, 700 of 700 files |

This run satisfies D4.

## D5 — Player identity (resolves OQ-06)

Approved 2026-12-17.

1. **Internal surrogate key.** C4 assigns each player an internal key when first seen. It is never reused, never derived from provider values, and does not depend on whether provider IDs or codes stay stable.
2. **Provider-ID mapping.** Each (provider, season, provider player ID) maps to exactly one internal key, and that triple is unique. Each mapping also stores the provider's cross-season matching attribute; for FPL, that is `code`.
3. **FPL `code` is a matching attribute, not a key.** A provider ID seen for the first time in a season is linked to an existing internal player only when **exactly one** existing player has the same `code` and nothing contradicts the match (point 4). If no player matches, a new internal player is created.
4. **Ambiguous matches are never merged.** A match is ambiguous when:
   - more than one existing player has the same `code`;
   - the `code` already maps to a different provider ID in the same season;
   - two players in the incoming run share a `code`;
   - or a recorded birth date conflicts with the matched player's recorded birth date. A missing birth date is not a conflict.

   An ambiguous match is an identity failure (I-2). **The whole run is rejected**, and the conflict is recorded in the failed run's diagnostics. It is resolved by hand before the run can be ingested.
5. **Past-season totals** attach to the internal player through the current season's mapping (`history_past.element_code` is that player's `code`).
6. **Internal keys and mappings are never deleted.** Inactive players keep their keys (AC-125, AC-126, AC-131).
7. **Still open:** whether `code` stays stable across seasons is checked at the July 2027 rollover (OQ-09). Club and fixture identity across seasons is not part of D5 and is left to Phase 3.

## D6 — Event-live data is validated, not stored

Approved 2026-12-17.

- `event/{gw}/live` is still **required for completeness** (D2.6) and is used for cross-checks.
- Differences from player history are **diagnostics** (I-2), unless a separate structural or integrity rule requires rejection. For example, an event-live player ID missing from the bootstrap is still an identity failure (DATA_FLOW 6.1).
- **C4 stores no event-live data in V1.** A diagnostic may quote the differing values.
- **The raw archive keeps everything, unchanged.** Storing event-live data later would be a migration plus a re-ingest from the archive.

## Ingestion rules recorded in DATA_FLOW (I-1 to I-7)

Approved 2026-12-17. The full rules are in DATA_FLOW.md.

| ID | Rule | DATA_FLOW |
|---|---|---|
| I-1 | A run that would change an already-stored final match record is rejected. The committed dataset is kept and the differences are recorded. **Interim; OQ-04 stays open.** | 7.1 |
| I-2 | Identity and structural relationship failures reject the run. Event-live vs history equality and other consistency checks are diagnostics until double-gameweek behaviour is verified. | 6.1–6.9 |
| I-3 | Only one ingestion runs at a time. How this is enforced is left to implementation. | 5.1 |
| I-4 | S4 logging is the fallback record when C4 is unavailable. FR-68 cannot show failures that were never stored in C4. | 7.4 |
| I-5 | Outdated wording on scheduling and overwriting corrected in DATA_SOURCE_ANALYSIS v0.4 | — |
| I-6 | Run IDs are compared as parsed UTC timestamps, not as strings | 5.1 |
| I-7 | C3 checks archive integrity itself, read-only. It never modifies S2 and does not depend on `verification.json` or `--verify`. | 5.2 |

---

# 12. Open questions

## 12.1 Phase 2 open questions

| ID | Question | Status |
|---|---|---|
| OQ-01 | Is the raw archive the ingestion source? | **Resolved:** yes. Ingestion reads archived runs (sections 6 and 7). |
| OQ-02 | How are updates triggered, given that no scheduler is approved? | **Resolved (2026-12-17):** a macOS launchd user agent runs capture (S1, unchanged), then ingestion, once a day at 06:00 (INGESTION_PIPELINE section 8). S1 can still be run by hand. |
| OQ-03 | Is similarity precomputed per update or computed per request? | Open. The contracts in section 8 support either. |
| OQ-04 | How are corrections after `data_checked`, and the re-ingestion of earlier runs, handled? | Open. D3 allows no exception in the meantime. |
| OQ-05 | How are inactive players detected? | **Resolved:** AC-125, AC-131, DATA_SOURCE_ANALYSIS 14.1. |
| OQ-06 | What is the internal player key across seasons? | **Resolved:** internal surrogate key with a provider-ID mapping; FPL `code` is a matching attribute only; ambiguous matches are never merged (D5). |
| OQ-07 | Where are "not recorded" season boundaries held? | Open. C1 applies the markers (section 7), because it is FPL-specific knowledge. Whether the boundaries are held as data, configuration or code is still open. |
| OQ-08 | How is analytics configuration versioned and recorded with results? | Open. The contracts carry version references (section 8). |
| OQ-09 | What is the season rollover procedure? | Open |
| OQ-10 | What do "deployment" and the V1 release mean under BR-11? | Open |
| OQ-11 | Is any of the older prototype code reused? | **Resolved (2026-12-17): no.** No prototype code is reused in V1. The prototype may be consulted for historical reference, but none of its implementation is carried forward. Its files were removed from the repository; `notebooks/similarity_model.ipynb` is kept temporarily as a historical analytical reference only; it is not approved for code reuse or as an authoritative source for Phase 5. |
| OQ-12 | When does milestone M1A happen relative to the Phase 2 documents? | Open |
| OQ-13 | What is the release-evaluation contract? | **Resolved:** AC-121 is aligned with FR-67 (ANALYTICAL_FEASIBILITY 8). |

## 12.2 Remaining ambiguities from D1–D4

1. **Bootstrap statistics:** whether they can be provisional can't be observed in the archive. D1 avoids depending on the answer.
2. **Finality is checked at the start of a run.** Both versions of the capture script record `data_checked` from the bootstrap fetched first. The D1.7 additive check catches a mid-run change that alters totals, but not every possible change.
3. **Per-90 mismatches (D1.7):** **Resolved 2026-12-17.** They are diagnostic warnings, not ingestion blockers. Tolerances are still to be defined in C5 metric design (section 13).
4. **`event/{gw}/live`:** **Resolved 2026-12-17 (D6).** Validated during ingestion, not stored in V1. How double gameweeks are represented is still unverified.
5. **`finished_provisional`:** its meaning is unverified (DATA_SOURCE_ANALYSIS 10, question 3). Fixture results depend on gameweek-level `data_checked` instead.
6. **Lifecycle updates happen only with complete final runs.** A status change in a rejected run waits for the next accepted run.
7. **Retention of earlier reference snapshots:** a Phase 3 question.

---

# 13. Requirements on later phases

| Requirement | Phase | Basis |
|---|---|---|
| The store must support atomic commits of one ingestion unit, with full rollback on failure | Phase 3 | Section 10; NFR-05, NFR-07, FR-63 |
| The schema must hold lifecycle history, the original provider status, the internal surrogate player key and the provider-ID mapping (D5), ingestion run records and "not recorded" values | Phase 3 | Sections 8, 9 and 11; NFR-09, NFR-12, AC-125, AC-131 |
| No event-live tables in V1 | Phase 3 | D6 |
| C1 must read v1 and v2 manifests | Phase 4 | D4 |
| Per-90 comparison tolerances must be defined as part of C5 metric design | C5 metric design | D1.7 |
| Ingestion must implement D1–D3 as validation rules | Phase 4 | Section 11 |
| T1 must reuse the C5 and C6 code | Phase 5 | Section 5, rule 5 |

---

# 14. Requirement coverage by component

| Component | Main requirements |
|---|---|
| C1 FPL adapter | FR-57, FR-66, NFR-17, NFR-19 |
| C3 Ingestion and validation | FR-58, FR-59, FR-61–65, FR-69, NFR-05–08, NFR-14, AC-125, AC-131 |
| C4 Store of record | FR-45, FR-46, FR-50, FR-60, NFR-02, NFR-09–12 |
| C5 Metric registry | FR-16–18, FR-40, FR-41, NFR-13, NFR-27, BR-09, AC-119 |
| C6 Similarity engine | FR-20–30, NFR-03, NFR-28–31, NFR-39, BR-03, BR-05, BR-08, AC-127 |
| C8 Application services | FR-01–15, FR-19, FR-31–39, FR-42–49, FR-68, FR-70, FR-71, NFR-01, NFR-24 |
| C9 / C9a Web client and shortlists | FR-51–56, NFR-22–26, NFR-32, NFR-34–36, BR-10 |
| S1 / S2 Capture and archive | DATA_SOURCE_ANALYSIS 8; ROADMAP Phase 1 task 11 |
| T1 Evaluation harness | FR-67, AC-121, AC-122 |

---

# 15. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First version: components, boundaries, contracts, transaction boundary, D1–D4 |
| 0.2 | 2026-12-17 | Added D5 (player identity, resolves OQ-06) and D6 (event-live validated, not stored). Summarised I-1 to I-7 from DATA_FLOW. D3 run-ID comparison made precise (I-6). Sections 4.1, 10, 12 and 13 updated to match. |
| 0.2.1 | 2026-12-17 | OQ-02 resolved: daily launchd update, capture then ingest (INGESTION_PIPELINE section 8) |
| 0.2.2 | 2026-12-17 | OQ-11 resolved: no prototype code is reused; prototype files removed |

---

**End of SYSTEM_ARCHITECTURE v0.2.2**
