# PL-Dashboard
## Data Flow

**Version:** 0.2.2  
**Status:** Signed off 2026-12-17 as the Phase 2 data-flow design. v0.2 records D5 (OQ-06, player identity) and D6 (event-live). OQ-04 and the other open questions in section 12.2 are carried forward.  
**Related Documents:** SYSTEM_ARCHITECTURE.md (governing), DATA_SOURCE_ANALYSIS.md, DATA_DICTIONARY.md, FPL_ENDPOINT_INVENTORY.md, ANALYTICAL_FEASIBILITY.md, REQUIREMENTS.md, ACCEPTANCE_CRITERIA.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Phase:** 2 — System Architecture and Technical Design (ROADMAP.md section 4)

---

# 1. Purpose, scope and conventions

This document describes **how data moves** between the components approved in SYSTEM_ARCHITECTURE.md. It adds no components or technologies, and it does not repeat that document's decisions in a different form. Where the two differ, SYSTEM_ARCHITECTURE.md governs.

**It does not cover:**
- schemas (Phase 3);
- API endpoints or payloads (API_DESIGN.md);
- implementation, scheduling or hosting.

**Labels.** Every rule carries one of these:

| Label | Meaning |
|---|---|
| **[Approved: source]** | Decided, with its source: D1–D6 (SYSTEM_ARCHITECTURE 11), I-1 to I-7 (decided 2026-12-17, recorded in section 12), an acceptance criterion, or a SYSTEM_ARCHITECTURE section |
| **[Observed]** | A fact from the archive run `20261216T154842Z` or from the capture script |
| **[Open: ID]** | Unresolved. The ID points to the open question. |

**Components:** C1 FPL adapter, C3 ingestion and validation, C4 store of record, C5 metric registry, C6 similarity engine, C8 application services, C9 web client (C9a shortlists), S1 raw capture, S2 raw archive, S3 configuration, S4 logging, T1 evaluation harness (SYSTEM_ARCHITECTURE 4).

**Glossary:**

| Term | Meaning |
|---|---|
| Capture run | One execution of S1. It writes one manifest and its response files to S2. |
| Ingestion run | One execution of C3 against one capture run |
| Canonical batch | C1's provider-neutral output for one capture run |
| Staging | C3's comparison of the batch with C4. It is not visible to readers. |
| Commit unit | Everything one successful ingestion run writes to C4, applied atomically |
| Dataset version | The ingestion run that produced the committed data a reader sees |
| Finality label | `final`, `provisional`, `snapshot` or `skipped`, as recorded by S1 (DATA_SOURCE_ANALYSIS 8.3) |
| Diagnostic | A recorded discrepancy that does not block ingestion |

---

# 2. End-to-end overview

**D-1: Context**

```
            FPL API
               │  (only S1 calls it)
     [manual]  ▼
          S1 Raw capture ──writes──► S2 Raw archive (immutable)
                                          │ read-only
     [command: ingest <run ID>]           ▼
          C3 Ingestion & validation ◄── C1 FPL adapter (archive → canonical batch)
               │ one atomic commit, or nothing          │
               ▼                                        └─ S4 logging (always)
          C4 Store of record ──read interface──┬──────────────┬──────────────┐
                                               ▼              ▼              ▼
                                         C5 Metric registry  C8 App services   T1 Evaluation (offline)
                                               │ prepared data   │    ▲            │ uses C5 + C6
                                               └──────► C6 ◄─────┘    │            ▼
                                                     Similarity       │       evaluation report
                                                                      │
                                                            C9 Web client (+ C9a shortlists in browser)
```

| Flow | Trigger | Input | Output | Owner | Online or offline |
|---|---|---|---|---|---|
| Capture | Daily by launchd, or by hand (OQ-02, resolved 2026-12-17) | FPL API | One capture run in S2 | S1 | Offline operation |
| Ingestion | A command with an explicit run ID | One capture run | One commit to C4, or a failed run record | C3 | Offline operation |
| Read path | User request | Committed data | Responses with explicit states | C8 | Online |
| Similarity | User request | Prepared data and configuration | Scores, contributions, confidence | C8 → C6 | Online (precompute is **[Open: OQ-03]**) |
| Evaluation | A developer command | Committed data and gameweek subsets | Evaluation report | T1 | Offline tool |

---

# 3. Data sources and archive capture (S1 → S2)

## 3.1 Manual capture

- **[Approved: SYSTEM_ARCHITECTURE 4.2]** S1 (`scripts/archive_fpl_raw.py`) is the only thing that calls the FPL API.
- **Resolved (2026-12-17): OQ-02.** A macOS launchd user agent runs capture (S1, unchanged), then ingestion of the run it wrote, once a day at 06:00 (INGESTION_PIPELINE section 8).
- **[Observed]** How S1 behaves (DATA_SOURCE_ANALYSIS 8.2):
  - at least 1 second between requests;
  - up to 3 attempts, with `Retry-After` honoured;
  - a 404 is not retried;
  - the run aborts after 5 consecutive failures;
  - an aborted run still writes its manifest.

## 3.2 What a capture run contains

| Endpoint category | When S1 captures it | Label |
|---|---|---|
| `bootstrap-static` | Every run | `snapshot` |
| `fixtures` | Every run | `snapshot` |
| `event/{gw}/live` | Every gameweek that is `finished` and `data_checked`. Earlier gameweeks are fetched again on every run. | `final` |
| `element-summary/{id}` | Every player in that run's bootstrap, **only when the current gameweek is final** | `final`; or `provisional` with `--include-provisional`; or `skipped` with a reason |

**[Observed]** Source: script lines 438–497 and DATA_SOURCE_ANALYSIS 8.2–8.3.

## 3.3 Archive layout

```
data/raw/fpl/<season>/
  bootstrap-static/<retrieved_at>.json.gz  + .meta.json
  fixtures/<retrieved_at>.json.gz          + .meta.json
  event-live/<gameweek>/<retrieved_at>.json.gz + .meta.json
  element-summary/<fpl_id>/<retrieved_at>.json.gz + .meta.json
  runs/<run_id>.json                 (manifest)
  runs/<run_id>.verification.json    (written by S1 --verify; not used by ingestion, I-7)
```

**[Observed]** Data files are named by **retrieval time, not by run ID**. A run's files are located through the manifest's `files` list, which gives each file's path, sidecar, endpoint, key and SHA-256.

## 3.4 Manifest and sidecar fields used by ingestion

| Field | v1 manifest (`20261216T154842Z`) | v2 manifest |
|---|---|---|
| `manifest_version` | **absent** (treated as 1) | `2` |
| `status`, `abort_reason`, `failures` | present | present |
| `current_gameweek`, `current_gameweek_data_checked` | present | present |
| `expected_counts`, `captured_counts` | present | present |
| `gameweeks_live_captured`, `gameweeks_live_skipped` | present | present |
| `data_finality`, `contains_provisional_data`, `provisional_categories`, `skipped`, `include_provisional` | **absent** | present |
| `files[]` (path, sidecar, SHA-256) | present | present (also a label per file) |
| Sidecar `data_finality` | **absent** | present |
| Sidecar `retrieved_at_utc`, `current_gameweek_at_capture`, `hash` | present | present |

**[Observed]** from the archived manifest and sidecars, and script line 610.

## 3.5 Immutability

**[Approved: SYSTEM_ARCHITECTURE 4.2, I-7]** S2 is never overwritten. Ingestion opens it **read-only**, and never writes to it, including verification files.

**D-2: Capture sequence**

```
S1 start → reserve run ID (manifest created exclusively)
  → bootstrap-static  [snapshot]
  → fixtures          [snapshot]
  → for each gw: finished & data_checked? ── yes → event/{gw}/live [final]
                                           └─ started, not checked → record skip
  → current gw final? ── yes → element-summary for every player [final]
                      ├─ no, --include-provisional → [provisional]
                      └─ no → record skip (element_summary: skipped)
  → write manifest (status complete | partial | aborted; counts; failures; labels)
```

---

# 4. Adapter flow: archived FPL responses to canonical records (C1)

## 4.1 Inputs and reading order

1. The run manifest, which gives the version, status, counts and the file list.
2. `bootstrap-static` first, because it holds the reference data and the gameweek finality evidence.
3. `fixtures`.
4. `event/{gw}/live` files.
5. `element-summary` files.

Each file is read through the manifest's entry and sidecar.

## 4.2 Normalisation

**[Approved: SYSTEM_ARCHITECTURE 7]**
- Numeric strings are converted to numbers.
- `element_type` is mapped to a position.
- `id` (unique within the season) and `code` (links seasons) are both kept as provider identifiers.
- The season label is derived as the archive does it.
- The club for each match is derived from `fixture` + `was_home` → `fixtures.team_h/team_a`.

## 4.3 Finality

| Manifest | How finality is established |
|---|---|
| v2 | From the file labels (`snapshot`, `final`, `provisional`) |
| v1 | **[Approved: D4]** Derived from archive evidence only. Event-live: its gameweek is `finished` and `data_checked`. Element-summary: the manifest's `current_gameweek_data_checked` is true **and** the bootstrap's current gameweek is `finished` and `data_checked` **and** every history row's gameweek is `data_checked`. **Missing or contradictory evidence: the run fails safely.** |

## 4.4 Lifecycle signal

**[Approved: AC-125, DATA_SOURCE_ANALYSIS 14.1]**
- `status = "u"` is emitted as "provider reports unavailable".
- The original `status` value passes through unchanged.
- `news` is **not** read.
- The FPL mapping is provisional, with two known false positives (elements 171 and 527).

## 4.5 "Not recorded" markers

- **[Approved: SYSTEM_ARCHITECTURE 7]** C1 marks past-season values that FPL did not record. Known boundaries are in ANALYTICAL_FEASIBILITY 4.5:
  - expected-goals statistics and `starts` before 2022/23;
  - `tackles`, `clearances_blocks_interceptions` and `recoveries` before 2025/26.
- **[Open: OQ-07]** Whether these boundaries are held as data, configuration or code.

## 4.6 Data categories (D1)

**D-3: Endpoint → field group → category**

| Source | Field group | Category | Acceptance rule **[Approved: D1]** |
|---|---|---|---|
| bootstrap `elements` | Identity (17 fields: `id`, `code`, names, `team`, `element_type`, `birth_date` and others) | Reference | Validated snapshot. Replaces current values. Retention of earlier values is a Phase 3 question. |
| bootstrap `elements` | `status`, `news`, `chance_of_playing_*`, `removed` and others (9 fields) | Availability snapshot | Validated snapshot. Lifecycle signal source. Never a statistic. |
| bootstrap `teams`, `element_types`, `phases` | All used fields | Reference | Validated snapshot |
| bootstrap `events` | IDs, deadlines, `finished`, `data_checked` | Gameweek state | Snapshot. **The only finality evidence for statistics.** |
| bootstrap `elements` | 26 season statistics, 9 `*_per_90` | Validation-only | Never authoritative. Used for the D1.7 checks (section 6.4 and 6.5). |
| bootstrap `elements` | Ranks, form, points, value fields | Validation-only (excluded from checks) | Never authoritative. No equality checks. |
| bootstrap `elements` and others | Price, transfers, expected points, chips, game settings | Not ingested | — |
| `fixtures` | IDs, gameweek, kick-off time, clubs | Fixture schedule | Validated snapshot |
| `fixtures` | Scores and status | Fixture results | Only for gameweeks that are `finished` and `data_checked` in the same run's bootstrap |
| `fixtures` | `stats` | Not authoritative | Leaves out zero values (DATA_DICTIONARY 4.2) |
| `element-summary` | `history` | Match statistics | Only from `final` files (or final under D4). Each row's gameweek must be `data_checked`. |
| `element-summary` | `history_past` | Past-season totals | Same file-level rule. "Not recorded" markers applied. |
| `element-summary` | `fixtures` (upcoming) | Not authoritative | The schedule comes from `fixtures` |
| `event/{gw}/live` | `elements[].stats`, `explain` | Validation input | Required for completeness (D2.6). **Validated, not stored in V1 (D6).** |

## 4.7 The canonical batch

**[Approved: SYSTEM_ARCHITECTURE 7 and 8]** The batch contains no FPL field names. It holds:
- provider name and source run ID;
- reference data;
- the availability snapshot, with the provider-unavailable signal and the original status;
- gameweek state;
- fixture schedule and accepted results;
- match statistics;
- past-season totals with "not recorded" markers;
- validation-only values;
- completeness information.

---

# 5. Ingestion orchestration (C3)

## 5.1 Run selection

- **[Approved: D3]** Ingestion is given an explicit run ID. It refuses any run older than the latest successfully ingested run.
- **Re-ingesting the latest successfully ingested run is allowed** and idempotent: it finds every record unchanged and commits no data changes (section 7.5).
- **Older runs are rejected under D3**, including attempts to use an older run to correct historical data.
- **[Approved: I-6]** Run IDs are compared as **parsed UTC timestamps, not as strings**. The first run's ID uses whole seconds (`20261216T154842Z`), and later IDs use microseconds (`…T101500.123456Z`). Compared as text, `.` sorts before `Z`.
- **[Approved: D3]** There is no exception for corrections or re-ingesting history. How historical corrections are handled remains subject to **[Open: OQ-04]**.
- **[Approved: I-3]** **Only one ingestion runs at a time.** This is an architectural invariant. How it is enforced is left to implementation (Phase 4).

## 5.2 Integrity

**[Approved: I-7]** C3 checks integrity itself, in read-only mode:
- every file listed in the manifest is present;
- it decompresses and parses as JSON;
- the SHA-256 of the uncompressed body matches the manifest and sidecar.

C3 does **not** modify S2. It does not depend on `verification.json` or on `--verify` having been run.

## 5.3 Completeness (D2)

**[Approved: D2]** A run is complete only if **all** of these hold:

| # | Rule |
|---|---|
| 1 | Manifest `status` is `"complete"`, and `failures` is empty |
| 2 | Integrity passes (section 5.2) |
| 3 | For each required endpoint category, expected count = captured count. No unaccounted skipped or failed responses. The only accounted skip is an `event_live` gameweek for which the same run's bootstrap does **not** report **both** `finished = true` **and** `data_checked = true`. **Any `element_summary` skip makes the run incomplete.** |
| 4 | Exactly one `bootstrap-static` file, and it validates |
| 5 | Exactly one `fixtures` file, and it validates. Every club it names exists in bootstrap `teams`. |
| 6 | One `event/{gw}/live` file for every gameweek that is `finished` and `data_checked` in the run's bootstrap |
| 7 | One `element-summary` file for every bootstrap player ID, each `final` (or final under D4), with `history.element` equal to the requested ID |
| 8 | No `provisional` file, and `element_summary` not `skipped` |

## 5.4 Finality

**[Approved: D1, D4]**
- No `provisional` file anywhere: the whole run is rejected (D1.9).
- Every history row's gameweek is `data_checked` in the same run's bootstrap (D1.6).
- Fixture results are accepted only for confirmed gameweeks (D1.5).
- For v1 runs, the D4 evidence rule applies (section 4.3).

## 5.5 Rejection conditions

| Condition | Source |
|---|---|
| Run ID older than the latest successfully ingested run (compared as parsed times) | D3, I-6 |
| Run status not `complete`, or failures present | D2.1 |
| Missing, unreadable or checksum-mismatched file | D2.2, I-7 |
| Count mismatch, or an unaccounted skip or failure | D2.3 |
| Missing bootstrap, fixtures, event-live or element-summary file | D2.4–D2.7 |
| Any `provisional` file, or `element_summary` skipped | D1.9, D2.8 |
| v1 finality evidence missing or contradictory | D4 |
| History row in an unconfirmed gameweek | D1.6 |
| Unexpected structure or type in any response | SYSTEM_ARCHITECTURE 10 |
| Identity or structural relationship failure | I-2 (section 6.1–6.2) |
| Additive season statistics don't match | D1.7 (section 6.4) |
| An already-stored final match record has changed | I-1 (section 7.1) |

D3 refuses only **older** runs. Re-ingesting the latest successfully ingested run is not refused. It produces no data changes (section 7.5).

**D-4: Ingestion pipeline**

```
ingest <run ID>
  │
  ├─ [gate 0] single-ingestion invariant (I-3) ─────────── violated → refuse
  ├─ [gate 1] run ordering (D3, I-6) ───────────────────── older → reject
  ├─ [gate 2] integrity, read-only (I-7) ────────────────── fail → reject
  ├─ [gate 3] completeness (D2) ─────────────────────────── fail → reject
  ├─ C1 normalise + finality (D1, D4) ───────────────────── fail → reject
  ├─ [gate 4] validation (section 6): reject-level checks ── fail → reject
  │            diagnostic checks ─────────────────────────── record, continue
  ├─ staging: diff vs C4 (section 7.1) ──────────────────── changed final match (I-1) → reject
  └─ atomic commit (section 7.2) ────────────────────────── fail → rollback → reject
        │
        └─ success: data + lifecycle transitions + run record (with diagnostics) visible together

  reject → failed run record in C4, outside the data commit (with diagnostics); also logged via S4
           C4 unavailable → S4 log only (I-4)
```

---

# 6. Validation (C3; recalculation by C5)

## 6.1 Identity (reject)

**[Approved: I-2]**
- Provider player IDs are unique in bootstrap `elements`.
- Each element-summary's `history[].element` equals the requested ID.
- Every event-live element ID exists in the run's bootstrap.
- **[Approved: D5]** Staging maps each (FPL, season, provider ID) to an internal key. A new provider ID is linked to an existing player only on a unique, uncontradicted `code` match. **Ambiguous matches reject the run**, with the conflict in the failure diagnostics. They are never merged (SYSTEM_ARCHITECTURE 11, D5).
- **Not a rejection condition (diagnostic, Unverified):** `history_past[].element_code` equals that player's `code`. **[Observed]** for all 2,117 rows in the initial archive, but its stability across future runs and seasons is not established. It is recorded as a diagnostic until there is stronger evidence (section 6.8).

## 6.2 Structural relationships (reject)

**[Approved: I-2]**
- `elements.team` exists in `teams`, and `elements.element_type` exists in `element_types`.
- `fixtures.team_h` and `team_a` exist in `teams`. Where `fixtures.event` is set, it exists in `events`. **[Observed]** Every fixture has a gameweek. **[Open]** How a fixture with no gameweek (for example, a postponed match) is handled has not been observed.
- Every `history.fixture` exists in `fixtures`, and `history.round` equals that fixture's `event`.
- **Opponents:** `history.opponent_team` equals the other side of the fixture, as given by `was_home`.
- **Scores:** `history.team_h_score` and `team_a_score` equal the fixture's scores.
- **[Observed]** All of these held for all 9,950 history rows (DATA_DICTIONARY 2.2).

## 6.3 Counts (reject)

**[Approved: D2.3–D2.7]** See section 5.3.

## 6.4 Additive season statistics (reject)

**[Approved: D1.7]**
- For each player, the sum of each of the **26 statistics** over final match rows must equal the bootstrap season total. **A mismatch rejects the run.**
- **[Observed]** Equal for all 683 players in the initial run.

## 6.5 Per-90 diagnostics (warning only)

**[Approved: D1.7, decided 2026-12-17]**
- C5 recalculates each per-90 value from the underlying data.
- It is compared with the bootstrap `*_per_90` field **only where the metric and its inputs make a valid comparison possible**.
- Undefined cases, such as players with 0 minutes, are excluded.
- Missing or unrecorded inputs are kept distinct from zero, and never compared as 0.
- **Each mismatch is recorded** with player, metric, expected value (C5), observed value (FPL), difference and reason, **in the ingestion run record** (SYSTEM_ARCHITECTURE 9).
- **Warnings never block ingestion.**
- Tolerances are defined in C5 metric design **[Open: SYSTEM_ARCHITECTURE 13]**.

## 6.6 Provider-derived values

**[Approved: D1.7]** Ranks, form, points per game, FPL points and value fields: no equality checks, never authoritative.

## 6.7 Event-live vs player history (diagnostic)

- **[Approved: I-2]** The equality check of `event/{gw}/live` statistics against the player's history row for that round is **not an ingestion blocker** until double-gameweek behaviour is verified. Discrepancies are recorded as diagnostics.
- **[Approved: D6]** Event-live is compared and then discarded. Differences are recorded as diagnostics, which may quote the values; the event-live data itself is not stored. Separate structural rules still reject, for example an unknown player ID (6.1).
- **[Observed]** The values were identical in all 9,950 pairs. Every gameweek in the archive had one fixture per club.
- **[Open: DATA_SOURCE_ANALYSIS 10, question 1]** How double and blank gameweeks are represented.

## 6.8 Other consistency checks (diagnostic)

**[Approved: I-2]** These are recorded as diagnostics, not blockers:
- `history_past[].element_code` vs the player's `code` (Unverified; section 6.1);
- kick-off time in history vs fixtures;
- `fixtures[].stats` entries vs history values;
- other consistency checks listed in DATA_DICTIONARY 2.2 that are not identity or structural.

## 6.9 Severity summary

| Check | Severity | Source |
|---|---|---|
| Ordering, integrity, completeness, finality | Reject | D1–D4, I-6, I-7 |
| Identity (6.1), except `element_code` | Reject | I-2 |
| Ambiguous identity match (6.1) | Reject | D5, I-2 |
| `history_past[].element_code` vs `code` (6.1) | Diagnostic (Unverified) | DATA_FLOW review, 2026-12-17 |
| Structural relationships, opponents, scores (6.2) | Reject | I-2 |
| Additive season statistics (6.4) | Reject | D1.7 |
| Changed stored final match record (7.1) | Reject | I-1 |
| Per-90 comparison (6.5) | Diagnostic | D1.7 |
| Event-live vs history (6.7) | Diagnostic | I-2 |
| Other consistency checks (6.8) | Diagnostic | I-2 |
| Ranks, form, points (6.6) | Not checked | D1.7 |

**Where diagnostics go:**
- In a successful run's record, inside the commit.
- In a failed run's record, outside the data commit, together with the reason for rejection (AC-104, AC-109).

---

# 7. Transaction flow (C3 → C4)

## 7.1 Staging

C3 compares the validated batch with the current committed dataset and classifies each record:

| Class | Meaning | Handling |
|---|---|---|
| New | Not yet stored: a new player, a new gameweek's match rows, a new past-season total | Added (AC-096). New players get a new internal key; new provider IDs get a mapping (D5). |
| Updated reference or availability | The snapshot value differs | Replaced (D1.1–D1.2, AC-097) |
| Unchanged | Identical | No change (FR-64) |
| **Changed final match record** | A stored final match row now has a different value | **Run rejected** (I-1, below) |
| **Changed past-season total** | A stored past-season total now has a different value | **Not overwritten.** Correction policy **[Open: OQ-04]** (below) |
| Lifecycle: inactive | Absent from this complete run, or the provider reports unavailable | Transition recorded (AC-125) |
| Lifecycle: reactivated | Inactive, now present and not reported unavailable | Transition recorded (AC-131) |

**[Approved: I-1] Interim policy, with OQ-04 still open:**
- If an already-stored **final match record** (a player's per-match statistics row) differs in the incoming run, the whole run is **rejected**.
- The committed dataset is kept.
- The detected differences (player, match, statistic, stored value, incoming value) are recorded as failure diagnostics in the failed run record.
- This holds until OQ-04 decides how corrections are handled.

**[Open]** I-1 covers changed match records only. These cases are **not decided** here:
- a stored match row that is **missing** from a later complete run, while the player is still present;
- a changed **fixture result** for an already-stored fixture, where the history scores stay the same;
- changed **past-season totals**. Under this document, a changed existing total is **not overwritten**. Whether such a run is rejected, or the stored value kept and the difference recorded, is part of OQ-04.

They belong with OQ-04.

## 7.2 Commit unit

**[Approved: SYSTEM_ARCHITECTURE 8 and 10]** All of the following, or nothing:
- canonical changes;
- lifecycle transitions, with the run that caused them;
- provider-ID mappings;
- the successful ingestion run record, with its diagnostics.

## 7.3 Rollback

**[Approved: SYSTEM_ARCHITECTURE 10 and 13]** Any failure before or during the commit discards staging. The store must guarantee atomic commits with full rollback (AC-102, AC-103, AC-106).

## 7.4 Recording failed runs

- **[Approved: SYSTEM_ARCHITECTURE 9]** A failed run record is written to C4 **outside** the data commit. It holds the source run ID, the time, the reason for rejection and the diagnostics (FR-62, AC-104, AC-108, AC-109).
- **[Approved: I-4]** Every run outcome is also logged through **S4**. If C4 is unavailable, **S4 is the only record**.
- **FR-68 and AC-124 can only show failures that were persisted in C4.** A failure recorded only in S4 is not visible to users.

## 7.5 Idempotency

**[Approved: FR-64, D3]**
- **Re-ingesting the latest successfully ingested run is allowed and idempotent.** It finds every record unchanged, commits no data changes beyond its run record, and creates no duplicates (AC-098). The same holds for a newer run with identical data.
- **Older runs are rejected under D3**, including attempts to use them for historical corrections.
- How historical corrections are handled remains subject to **[Open: OQ-04]**.

**D-5: Commit visibility timeline**

```
time ─────────────────────────────────────────────────────────────►
readers (C8, C5, T1) see:   dataset v(n) ....................... │ dataset v(n+1)
ingestion run n+1:          [gates][normalise][validate][stage]  commit ✓
                                                                 (atomic switch)

failure case:               dataset v(n) ........................................
ingestion run n+1:          [gates][normalise][validate][stage] ✗ → rollback/discard
                            failed run record (C4, outside commit) + S4 log
```

---

# 8. Storage view (C4)

This is conceptual, not a schema (Phase 3).

## 8.1 Canonical records and write semantics

| Record group | Write semantics | Source |
|---|---|---|
| Reference: players, clubs, positions, gameweeks, phases | Snapshot replaces current values. **[Open]** retention of earlier values (Phase 3). | D1.1 |
| Availability and original provider status | Snapshot replaces current values. The original status is kept as received. | D1.2, DATA_SOURCE_ANALYSIS 14.1 |
| Fixture schedule | Snapshot | D1.4 |
| Fixture results | Confirmed gameweeks only | D1.5 |
| Match statistics (current season) | Added. Never overwritten. A changed value rejects the run. | FR-50, I-1 |
| Past-season totals | New records added from final files, with "not recorded" markers. Unchanged existing records stay unchanged. **Changed existing totals are not overwritten**; their correction policy is **[Open: OQ-04]** (section 7.1). | D1.6, BR-06 |
| Event-live | **[Approved: D6]** Not stored in V1. The raw archive (S2) keeps it. | D2.6, D6 |

## 8.2 Historical data

**[Approved: REQUIREMENTS 6.3]**
- Per match, from 2026/27 onwards.
- Per season, for 2025/26 and earlier.
- Totals are never broken down into match records.

## 8.3 Lifecycle history

**[Approved: AC-125, AC-126, AC-131, SYSTEM_ARCHITECTURE 9]**
- Each transition is stored with the run that caused it.
- Transitions are reversible.
- History and earlier lifecycle information are never deleted.
- Inactive players are excluded from recommendations and discovery by default (AC-127).

**D-6: Lifecycle states**

```
             absent from a complete run, OR provider reports unavailable (AC-125)
   ACTIVE ───────────────────────────────────────────────────────────────► INACTIVE
     ▲                                                                        │
     └────────────────────────────────────────────────────────────────────────┘
        present in a complete run AND not reported unavailable (AC-131)
   (each transition recorded with its run; statistics and earlier transitions kept)
```

## 8.4 Ingestion run records

**[Approved: SYSTEM_ARCHITECTURE 9]** Each record holds:
- source run ID and timing;
- outcome;
- reason for rejection, if any;
- errors;
- diagnostics, including per-90 warnings;
- latest final gameweek.

They feed data status (FR-61, FR-62, FR-68, AC-107, AC-108, AC-123, AC-124).

---

# 9. Application read path (C8, C5, C6, C9)

## 9.1 Consistency

**[Approved: SYSTEM_ARCHITECTURE 5, rule 6]**
- C8 reads only the last committed dataset.
- Every result carries the dataset version.
- C8 never reads S2 or calls a provider, so capture outages and failed ingestions don't affect users (NFR-06, NFR-07, AC-105).

## 9.2 Directory, profile and history

**D-7**

```
C9 ──request──► C8 ──read──► C4 (players, lifecycle, match rows, past seasons)
                 │
                 └──► C5 (per-90, appearances, percentiles; missing ≠ zero ≠ not recorded)
C8 ──response (explicit missing / empty / error states, dataset version)──► C9
```

## 9.3 Similar Player Search

**D-8**

```
C9 ──query player + filters──► C8
C8 ──► C5: prepared analytical data for the position pool
          (internal key, minutes, named per-90 features, metadata, dataset + metric versions;
           not-recorded values passed as missing, never 0)
C8 ──► C6: prepared data + eligibility (minimum minutes, inactive excluded AC-127, BR-04 filters)
          + similarity configuration reference
C6 ──► C8: candidates, scores, per-feature contributions, pool size,
          confidence/abstention + reason, dataset + configuration versions
C8 ──► C9
```

- **[Open: OQ-03]** Whether similarity is precomputed per ingestion or computed per request. The diagram shows the logical flow, which is the same either way.
- **[Open: OQ-08]** How the configuration is versioned.

## 9.4 Data status

**[Approved: FR-68, AC-123, AC-124]** C8 reads the ingestion run records for the last successful update time, the latest final gameweek, and whether the most recent recorded run failed. This shows only what C4 has recorded (section 7.4).

## 9.5 Web client and shortlists

**[Approved: SYSTEM_ARCHITECTURE 5, rule 8]**
- C9 talks only to C8.
- C9a shortlists stay in the browser, keyed by the internal player key (D5).

---

# 10. Offline evaluation (T1)

**D-9**

```
T1 (developer command)
  ──read──► C4 read interface (committed dataset, match rows)
  ──► select gameweek subsets (odd / even)
  ──► C5 (same code): prepared data per subset
  ──► C6 (same code): matches per subset
  ──► compare: mean Jaccard at FR-67 top-K (10 DEF/MID, 5 GKP/FWD)
               vs ICT-per-90 baseline and random selection (AC-121)
  ──► evaluation report; expert review records (AC-122)
```

- **[Approved: SYSTEM_ARCHITECTURE 4.3]** T1 is offline tooling, not production runtime. It **never writes to C4**.
- **[Approved: AC-121]** 95% intervals are supporting evidence only, not a pass condition.
- **[Open]** Where T1's outputs are stored.
- **[Open: ANALYTICAL_FEASIBILITY 8, decision 12]** When the evaluation runs.

---

# 11. Failure scenarios and expected behaviour

| Scenario | Detected by | Outcome | What users see | What is recorded |
|---|---|---|---|---|
| Capture aborted or `partial` | C3, D2.1 | Rejected | Last valid dataset (AC-103) | Failed run record + S4 |
| Captured while the current gameweek is unconfirmed (summaries skipped) | C3, D2.3, D2.8 | Rejected | Last valid dataset | Failed run record + S4 |
| Run includes `provisional` files | C3, D1.9 | Rejected | Last valid dataset | Failed run record + S4 |
| Missing or corrupt archive file, or checksum mismatch | C3, I-7 | Rejected | Last valid dataset | Failed run record + S4 |
| v1 run with missing or contradictory finality evidence | C1/C3, D4 | Rejected | Last valid dataset | Failed run record + S4 |
| Response structure or type changed | C1 | Rejected | Last valid dataset | Failed run record + S4 |
| Identity or relationship failure | C3, I-2 | Rejected | Last valid dataset | Failed run record (with diagnostics) + S4 |
| Ambiguous player identity | C3, D5 | Rejected | Last valid dataset | Failed run record with the conflicting IDs + S4 |
| Additive statistic mismatch | C3, D1.7 | Rejected | Last valid dataset | Failed run record (with diagnostics) + S4 |
| Per-90 mismatch | C3/C5, D1.7 | **Accepted** | New dataset | Warning in the run record |
| Event-live differs from history | C3, I-2 | **Accepted** | New dataset | Diagnostic in the run record |
| History row in an unconfirmed gameweek | C3, D1.6 | Rejected | Last valid dataset | Failed run record + S4 |
| Stored final match record changed | C3, I-1 | Rejected | Last valid dataset | Failed run record with the differences + S4 |
| Run older than the latest ingested run | C3, D3, I-6 | Rejected | Last valid dataset | Failed run record + S4 |
| Second ingestion started while one is running | C3, I-3 | Refused | Unchanged | S4 (and C4 if available) |
| Commit fails part-way | C4 | Rolled back | Last valid dataset (AC-106) | Failed run record + S4 |
| C4 unavailable during ingestion | C3 | Rejected | Depends on C8's access to C4 (outside this flow) | **S4 only**. Not visible through FR-68 (I-4). |
| Player absent from a complete run | C3, AC-125 | Marked inactive | Inactive status shown; history kept (AC-126) | Lifecycle transition |
| An inactive `u` player becomes available | C3, AC-131 | Reactivated | Active again | Lifecycle transition |
| Stored match row missing, changed fixture result, or changed past-season total | C3 staging | **[Open: OQ-04]** (section 7.1). Changed past-season totals are not overwritten. | Stored values | — |
| Season rollover | — | **[Open: OQ-09]** | — | — |
| Provider (FPL) unavailable | S1 | The capture fails. Ingestion isn't affected. | Last valid dataset (AC-105) | S1 manifest |

---

# 12. Approved rules and open questions

## 12.1 Decisions applied here

| ID | Decision | Recorded in |
|---|---|---|
| D1–D4 | Acceptance by data category; incomplete runs rejected; explicit run ordering; v1 manifests supported | SYSTEM_ARCHITECTURE 11 |
| D1.7 (per-90) | Per-90 mismatches are diagnostic warnings | SYSTEM_ARCHITECTURE 11 |
| D5 | Internal surrogate player key with a provider-ID mapping; FPL `code` is a matching attribute only; ambiguous matches reject the run (resolves OQ-06) | SYSTEM_ARCHITECTURE 11 |
| D6 | Event-live is validated, not stored in V1; differences from history are diagnostics | SYSTEM_ARCHITECTURE 11 |
| **I-1** | Reject the run if a stored final match record has changed. Keep the dataset. Record the differences. **Interim; OQ-04 stays open.** | This document, 7.1 |
| **I-2** | Identity and structural relationship failures reject the run. Event-live vs history equality, and other non-structural checks, are diagnostics until double-gameweek behaviour is verified. | This document, 6.1–6.8 |
| **I-3** | Only one ingestion at a time. Enforcement is left to implementation. | This document, 5.1 |
| **I-4** | S4 logging is the fallback when C4 is unavailable. FR-68 cannot show failures that were never stored in C4. | This document, 7.4 |
| **I-6** | Run IDs are compared as parsed UTC timestamps | This document, 5.1 |
| **I-7** | C3 checks integrity itself, read-only. It never modifies S2 and doesn't depend on `verification.json` or `--verify`. | This document, 5.2 |

I-1 to I-7 were approved on 2026-12-17. I-5 was corrected in DATA_SOURCE_ANALYSIS v0.4. I-1 to I-7 are also summarised in SYSTEM_ARCHITECTURE 11.

## 12.2 Open questions

| ID | Question | Where it affects this document |
|---|---|---|
| OQ-02 | How captures and ingestion are triggered. **Resolved (2026-12-17):** launchd, daily, capture then ingest | 2, 3.1 |
| OQ-03 | Whether similarity is precomputed or computed per request | 2, 9.3 |
| **OQ-04** | How corrections and re-ingestion are handled, including stored match rows that go missing, changed fixture results and changed past-season totals | 5.1, 7.1, 11 |
| OQ-07 | How "not recorded" boundaries are represented | 4.5 |
| OQ-08 | How analytics configuration is versioned | 9.3 |
| OQ-09 | Season rollover, including whether `code` stays stable (D5 matching) | 6.1, 11 |
| OQ-10 | Deployment under BR-11 | — |
| OQ-11 | Older prototype code. **Resolved (2026-12-17):** not reused in V1 | — |
| OQ-12 | When M1A happens | — |
| SYSTEM_ARCHITECTURE 13 | Per-90 comparison tolerances | 6.5 |
| — | Retention of earlier reference snapshot values (Phase 3) | 8.1 |
| — | Where T1 outputs are stored | 10 |
| DATA_SOURCE_ANALYSIS 10, question 1 | Double and blank gameweeks | 6.7 |
| — | Fixtures with no gameweek (for example, postponed matches): not observed | 6.2 |

## 12.3 Points to note in existing documents (no changes made here)

- **AC-095** ("…When the ingestion process executes, Then the system shall retrieve the required available data") and **AC-130** ("…When the scheduled update runs…") were written before capture and ingestion were separated, and before scheduling was left open. With OQ-01 resolved, retrieval happens in S1 and ingestion reads the archive. Whether these criteria need rewording is for review.
- **AC-097** ("…an existing player's source data has changed … update the corresponding records") matches the handling of reference and availability snapshots. Under I-1, a changed **final match record** rejects the run instead.
- **DATA_SOURCE_ANALYSIS 13 and 14:** the outdated wording about scheduling and overwriting was corrected in v0.4 (I-5).

---

# 13. Traceability

| Flow step | Requirements and criteria |
|---|---|
| Capture (S1 → S2) | FR-57, FR-60; DATA_SOURCE_ANALYSIS 8 |
| Adapter (C1) | FR-66, NFR-17, NFR-19, AC-110, AC-111 |
| Run selection and idempotency | FR-64, AC-098 |
| Integrity, completeness, finality | FR-58, FR-63, NFR-05, AC-099, AC-100, AC-102 |
| Validation and diagnostics | FR-58, FR-62, NFR-08, NFR-12, NFR-14, AC-099–AC-101, AC-109 |
| Staging: new and updated records | FR-59, AC-096, AC-097 |
| Lifecycle | FR-59, FR-69, AC-125, AC-126, AC-127, AC-131 |
| Atomic commit and rollback | FR-63, NFR-05, NFR-07, AC-102, AC-103, AC-106 |
| Run records and data status | FR-61, FR-62, FR-68, AC-104, AC-107, AC-108, AC-123, AC-124 |
| History retention | FR-45, FR-46, FR-50, FR-60, BR-07 |
| Read path | FR-01–FR-19, FR-31–FR-49, NFR-01, NFR-02, NFR-06, NFR-24, AC-105 |
| Similarity | FR-20–FR-30, NFR-27–NFR-31, BR-04, BR-08 |
| Shortlists | FR-51–FR-56, BR-10, NFR-34 |
| Evaluation (T1) | FR-67, AC-121, AC-122 |

---

# 14. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | Signed off as the Phase 2 data-flow design |
| 0.2 | 2026-12-17 | Recorded D5 (player identity, resolves OQ-06) in 6.1, 6.9, 7.1, 9.5 and 11, and D6 (event-live validated, not stored) in 4.6, 6.7 and 8.1. Updated sections 12.1–12.3 to match. |
| 0.2.1 | 2026-12-17 | OQ-02 resolved: daily launchd update (sections 2, 3.1 and the open-question table) |
| 0.2.2 | 2026-12-17 | OQ-11 resolved (open-question table) |

---

**End of DATA_FLOW v0.2.2**
