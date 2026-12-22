# PL-Dashboard
## Software Requirements Specification (REQUIREMENTS)

**Version:** 0.2  
**Status:** Initial Draft  
**Related Document:** PRD.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League

---

# 1. Introduction

## 1.1 Purpose

This document defines the functional and non-functional requirements for PL-Dashboard V1.

It translates the product vision and capabilities established in the PRD into specific, verifiable requirements that will guide system design, implementation and testing.

Each requirement is assigned a unique identifier to support traceability throughout development.

## 1.2 Scope

PL-Dashboard V1 will provide a data-driven scouting and analytics environment for discovering, evaluating, comparing and monitoring English Premier League players.

The system will initially use the Fantasy Premier League API as its data provider.

The application will include player discovery, player intelligence, similar player recommendations, custom discovery, player comparison, performance monitoring, shortlists and automated data management.

## 1.3 Requirement Priorities

| Priority | Meaning |
|---|---|
| Must Have (P0) | Essential for V1 functionality |
| Should Have (P1) | Important but not a release blocker |
| Could Have (P2) | Optional enhancement |
| Out of Scope | Not planned for V1 |

---

# 2. User Requirements

## UR-01: Player Discovery

The user should be able to find Premier League players through search, filtering and sorting.

## UR-02: Player Evaluation

The user should be able to access relevant player information and statistical performance.

## UR-03: Similar Player Identification

The user should be able to select a player and discover other players with statistically similar profiles.

## UR-04: Custom Candidate Discovery

The user should be able to specify recruitment criteria and identify players who satisfy those criteria.

## UR-05: Player Comparison

The user should be able to compare multiple players across relevant statistical dimensions.

## UR-06: Performance Monitoring

The user should be able to examine player performance across available historical periods.

## UR-07: Scouting Shortlists

The user should be able to save and revisit players of interest.

## UR-08: Reliable Data

The user should receive consistent and validated information, with visibility into data freshness and limitations.

---

# 3. Functional Requirements

## 3.1 Player Discovery Module

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | The system shall display a directory of available Premier League players. | P0 |
| FR-02 | The system shall allow users to search players by name. | P0 |
| FR-03 | The system shall allow filtering by club. | P0 |
| FR-04 | The system shall allow filtering by playing position. | P0 |
| FR-05 | The system shall support filtering by available player attributes such as age and minutes played. | P0 |
| FR-06 | The system shall support filtering by available performance statistics. | P0 |
| FR-07 | The system shall allow multiple filters to be applied simultaneously. | P0 |
| FR-08 | The system shall allow players to be sorted using available statistical metrics. | P0 |
| FR-09 | The system shall display an appropriate message when no players match the search criteria. | P0 |
| FR-10 | The system shall allow users to access an individual player's profile from the directory. | P0 |
| FR-70 | The system shall provide a landing screen with player search, links to position and club filters, shortlisted players and data status. | P0 |
| FR-71 | The system shall allow users to remove individual directory filters and reset all directory filters. | P0 |

### Acceptance Criteria

- Searching for a valid player returns the corresponding player.
- Searching for a nonexistent player produces an appropriate empty state.
- Multiple filters operate together rather than independently overriding one another.
- Removing a filter updates the results accordingly.
- Sorting produces results in the requested order.
- The directory does not display duplicate player records.

## 3.2 Player Intelligence Module

| ID | Requirement | Priority |
|---|---|---|
| FR-11 | The system shall maintain a dedicated profile for each available player. | P0 |
| FR-12 | The profile shall display available identity information. | P0 |
| FR-13 | The profile shall display the player's club and position. | P0 |
| FR-14 | The profile shall display available season performance statistics. | P0 |
| FR-15 | The profile shall display playing time and appearances where available. | P0 |
| FR-16 | The system shall calculate per-90-minute statistics where the underlying data supports them. | P0 |
| FR-17 | The system shall calculate position-relative percentiles where sufficient data exists. | P1 |
| FR-18 | The profile shall distinguish unavailable statistics from genuine zero values. | P0 |
| FR-19 | The profile shall indicate the relevant season or period for displayed statistics. | P0 |

### Acceptance Criteria

- Every displayed player profile corresponds to a valid player record.
- Statistical values match the underlying stored data or documented calculations.
- Per-90 statistics use the correct playing-time denominator.
- Zero values are not confused with missing values.
- Percentiles are calculated against an explicitly defined comparison population.
- The profile indicates the period to which each statistic applies.

## 3.3 Similar Player Search Module

| ID | Requirement | Priority |
|---|---|---|
| FR-20 | The system shall allow a user to select a player for similarity analysis. | P0 |
| FR-21 | The system shall identify eligible comparison candidates. | P0 |
| FR-22 | The system shall support position-aware comparisons using the provider's position groups (FPL: GKP, DEF, MID, FWD). | P0 |
| FR-23 | The system shall calculate similarity using an approved statistical methodology. | P0 |
| FR-24 | The system shall rank eligible candidates by calculated similarity. | P0 |
| FR-25 | The system shall display the leading similarity results. | P0 |
| FR-26 | The system shall provide an explanation of the statistical dimensions contributing to similarity. | P0 |
| FR-27 | The system should allow users to adjust feature importance where technically and analytically justified. | P1 |
| FR-28 | The system shall exclude players who do not meet the configured minimum playing-time threshold from recommendations. | P0 |
| FR-29 | The system shall not exclude otherwise searchable players from the general player directory solely because of insufficient playing time. | P0 |
| FR-30 | The system shall communicate when insufficient data prevents reliable similarity analysis. | P0 |
| FR-67 | The similarity methodology shall be evaluated before release, separately by position group: (a) Jaccard overlap of each player's top-10 matches (top-5 for GKP and FWD, whose pools are too small for top-10) between odd and even gameweeks, using a documented minimum-minutes rule for each half; (b) the same measure for a baseline that picks the nearest players on ICT index per 90 within the same position; (c) the overlap expected from random selection. | P0 |

Stability does not prove footballing similarity. A sample of results must also be reviewed by a person with football knowledge.

### Acceptance Criteria

- Selecting a valid player produces a ranked list of eligible comparison candidates.
- The selected player is excluded from their own recommendation results.
- Candidates are ranked using the approved similarity methodology.
- Eligibility rules are applied before statistical ranking.
- Comparisons use compatible statistical features and populations.
- Insufficient sample sizes or missing feature values are handled explicitly.
- Similarity explanations correspond to the actual model inputs and calculations.
- The system does not describe similarity scores as probabilities of player interchangeability.

**Important:** The specific similarity algorithm, feature weights, scaling methodology and minimum-minute threshold remain undecided until the data audit and analytical experiments are completed.

## 3.4 Custom Player Discovery Module

| ID | Requirement | Priority |
|---|---|---|
| FR-31 | The system shall allow users to define custom player discovery criteria. | P0 |
| FR-32 | The system shall support combining multiple eligibility filters. | P0 |
| FR-33 | The system shall allow users to define numerical thresholds for supported statistics. | P0 |
| FR-34 | The system shall identify players satisfying all active eligibility conditions. | P0 |
| FR-35 | The system shall rank eligible players using selected statistical criteria. | P0 |
| FR-36 | The system shall display the statistics responsible for candidate ranking. | P0 |
| FR-37 | The system shall allow users to modify and reset discovery filters. | P0 |

### Acceptance Criteria

- A player appears only when all mandatory eligibility conditions are satisfied.
- Changing a filter updates the eligible candidate set.
- Ranking does not silently override eligibility conditions.
- The system handles empty result sets.
- Ranking calculations are reproducible from the same data and configuration.

## 3.5 Player Comparison Module

| ID | Requirement | Priority |
|---|---|---|
| FR-38 | The system shall allow users to select multiple players for comparison. | P0 |
| FR-39 | The system shall display selected players' comparable statistical metrics. | P0 |
| FR-40 | The system shall support per-90-minute comparisons where appropriate. | P0 |
| FR-41 | The system shall support position-relative percentile comparisons where available. | P1 |
| FR-42 | The system shall visualize selected statistical dimensions. | P1 |
| FR-43 | The system shall highlight relevant statistical differences between compared players. | P1 |
| FR-44 | The system shall communicate when statistics are unavailable or not directly comparable. | P0 |

### Acceptance Criteria

- All selected players are displayed correctly.
- Comparable statistics use consistent definitions and units.
- Missing values are clearly represented.
- Visualizations reflect the values displayed in the comparison.
- Positionally incompatible metrics are not presented as directly equivalent without explanation.

## 3.6 Performance Monitoring Module

| ID | Requirement | Priority |
|---|---|---|
| FR-45 | The system shall retain historical player performance records. | P0 |
| FR-46 | The system shall associate historical statistics with their relevant time period. | P0 |
| FR-47 | The system shall display available recent performance trends. | P1 |
| FR-48 | The system shall support comparisons across historical periods where data is available. | P1 |
| FR-49 | The system shall distinguish current-season information from historical information. | P0 |
| FR-50 | The system shall avoid overwriting historical records when new periods are ingested. | P0 |

### Acceptance Criteria

- Historical records remain accessible after subsequent data updates.
- Each record can be associated with the correct player and time period.
- Repeated ingestion does not create unintended duplicate historical records.
- Trends are calculated from chronologically ordered observations.
- Historical gaps are not represented as zero performance.

**Open design decision:** Historical data may need player-gameweek or player-fixture granularity. This will be established during data research and database design.

## 3.7 Scouting Shortlist Module

| ID | Requirement | Priority |
|---|---|---|
| FR-51 | The system shall allow users to add players to a shortlist. | P0 |
| FR-52 | The system shall allow users to remove players from a shortlist. | P0 |
| FR-53 | The system shall display saved players. | P0 |
| FR-54 | The system shall retain shortlist data across browser sessions. | P0 |
| FR-55 | The system shall prevent duplicate entries in a shortlist. | P0 |
| FR-56 | The system should support organizing players into multiple shortlists. | P1 |

### Acceptance Criteria

- Adding a player makes that player available in the shortlist.
- Removing a player removes the corresponding entry.
- Reloading the application does not erase saved entries.
- The same player cannot appear multiple times in the same shortlist.
- Shortlist data is stored locally in the initial release.

## 3.8 Data Management Module

| ID | Requirement | Priority |
|---|---|---|
| FR-57 | The system shall ingest player data from the approved initial data provider. | P0 |
| FR-58 | The system shall validate incoming records before database updates. | P0 |
| FR-59 | The system shall identify new, updated and potentially removed player records. | P0 |
| FR-60 | The system shall retain historical performance data. | P0 |
| FR-61 | The system shall record the time of successful data updates. | P0 |
| FR-62 | The system shall record ingestion errors and update failures. | P0 |
| FR-63 | The system shall avoid replacing valid stored data with incomplete or invalid incoming data. | P0 |
| FR-64 | The system shall support repeatable ingestion without unintended duplication. | P0 |
| FR-65 | The system shall run data updates automatically without manual data entry. The scheduling mechanism is an implementation choice. | P0 |
| FR-66 | The system shall separate provider-specific ingestion logic from core application logic. | P0 |
| FR-68 | The interface shall show the last successful update time, the latest gameweek included and whether the most recent update failed. | P0 |
| FR-69 | The system shall mark players who have left the league or are no longer returned by the provider as inactive, and keep their historical records searchable. | P0 |

### Acceptance Criteria

- Invalid records are rejected or quarantined according to defined validation rules.
- Failed updates do not corrupt the last known valid dataset.
- Repeated ingestion of unchanged source data does not create duplicate records.
- Successful updates record timestamps and execution status.
- New and updated records are reflected correctly.
- Ingestion failures are logged with enough information to diagnose the issue.

---

# 4. Non-Functional Requirements

## 4.1 Performance

| ID | Requirement | Priority |
|---|---|---|
| NFR-01 | Typical player search and filter operations shall respond in under 1 second (provisional). | P0 |
| NFR-02 | The system shall support efficient retrieval of player profiles and historical records. | P0 |
| NFR-03 | Similarity calculations shall be designed to avoid unnecessary repeated computation. | P1 |
| NFR-04 | Database queries shall use appropriate indexes where justified by query patterns. | P1 |
| NFR-39 | A typical similarity search shall return in under 3 seconds (provisional). | P0 |
| NFR-40 | Data shall be updated within 24 hours of a gameweek being finalised (provisional). | P0 |

These targets are provisional and will be confirmed after the data audit and performance testing. An availability target will be set once the deployment architecture is decided.

## 4.2 Reliability and Availability

| ID | Requirement | Priority |
|---|---|---|
| NFR-05 | A failed ingestion process shall not corrupt previously validated data. | P0 |
| NFR-06 | The system shall handle unavailable data-provider services gracefully. | P0 |
| NFR-07 | The system shall retain the last successfully updated dataset when a subsequent update fails. | P0 |
| NFR-08 | Critical data operations shall have appropriate error handling and logging. | P0 |

## 4.3 Data Integrity

| ID | Requirement | Priority |
|---|---|---|
| NFR-09 | Every player record shall have a stable internal or provider-linked identifier. | P0 |
| NFR-10 | The database shall enforce appropriate primary-key and foreign-key constraints. | P0 |
| NFR-11 | Historical statistics shall be associated with valid player records. | P0 |
| NFR-12 | Missing, null and zero statistical values shall be represented distinctly. | P0 |
| NFR-13 | Derived metrics shall have documented calculation definitions. | P0 |
| NFR-14 | The system shall preserve consistency across data ingestion and transformation operations. | P0 |

## 4.4 Maintainability

| ID | Requirement | Priority |
|---|---|---|
| NFR-15 | The application shall separate ingestion, storage, analytics, business logic and presentation responsibilities. | P0 |
| NFR-16 | Components shall be organized to support independent testing and modification. | P0 |
| NFR-17 | Provider-specific data processing shall not be tightly coupled to application presentation logic. | P0 |
| NFR-18 | Important architectural and analytical decisions shall be documented. | P0 |

## 4.5 Scalability and Extensibility

| ID | Requirement | Priority |
|---|---|---|
| NFR-19 | The architecture shall permit additional data providers to be integrated in future releases. | P1 |
| NFR-20 | The data model shall support expansion beyond the initial set of player statistics. | P1 |
| NFR-21 | The application should support future expansion to additional competitions without requiring a complete architectural redesign. | P1 |

## 4.6 Usability

| ID | Requirement | Priority |
|---|---|---|
| NFR-22 | The interface shall support common scouting workflows with minimal unnecessary navigation. | P0 |
| NFR-23 | Statistical visualizations shall include meaningful labels and units. | P0 |
| NFR-24 | The interface shall communicate loading, empty, error and success states. | P0 |
| NFR-25 | The application shall support common desktop and mobile screen sizes. | P1 |
| NFR-26 | Important analytical results shall be understandable without requiring users to understand the underlying ML algorithm. | P0 |

## 4.7 Analytical Integrity and Explainability

| ID | Requirement | Priority |
|---|---|---|
| NFR-27 | Statistical calculations shall be reproducible using the same input data and configuration. | P0 |
| NFR-28 | Similarity recommendations shall be explainable through their contributing features. | P0 |
| NFR-29 | Statistical comparisons shall account for relevant differences in playing time and position. | P0 |
| NFR-30 | The system shall communicate limitations arising from insufficient or incomplete data. | P0 |
| NFR-31 | The system shall not present correlation or statistical similarity as proof of equivalent footballing ability. | P0 |

## 4.8 Security and Privacy

| ID | Requirement | Priority |
|---|---|---|
| NFR-32 | The application shall not expose secrets or API credentials in publicly accessible frontend code. | P0 |
| NFR-33 | Data-provider credentials shall be stored outside source-controlled application code when applicable. | P0 |
| NFR-34 | A shortlist shall be reachable only by its owner: kept in the browser without accounts, or in the signed-in user's account (changed 2026-12-22, ADR-0006). | P0 |
| NFR-35 | The system shall avoid collecting unnecessary personal information in V1. | P0 |

## 4.9 Compatibility and Portability

| ID | Requirement | Priority |
|---|---|---|
| NFR-36 | The application shall support modern mainstream web browsers. | P1 |
| NFR-37 | The backend and data-processing components shall be deployable independently of the frontend. | P1 |
| NFR-38 | The project shall provide documented installation and execution instructions. | P0 |

---

# 5. Business Rules

The following rules define important application behavior.

| ID | Business Rule |
|---|---|
| BR-01 | The initial competition scope is the English Premier League. |
| BR-02 | The FPL API is the sole initial data provider. |
| BR-03 | Insufficient playing time may disqualify a player from similarity recommendations but must not automatically remove them from general search. |
| BR-04 | Custom discovery filters determine candidate eligibility before ranking. |
| BR-05 | Similarity comparisons should use appropriate position-based comparison groups when supported by data. |
| BR-06 | Missing statistics must not automatically be treated as zero. |
| BR-07 | Historical observations must be retained when new data is ingested. |
| BR-08 | Similarity scores represent statistical resemblance, not the probability of recruitment success or player interchangeability. |
| BR-09 | Derived statistics must use documented formulas and consistent definitions. |
| BR-10 | On the public site, scout mode and shortlists need an account and fan mode does not. Run locally without sign-in settings, everything is open and shortlists stay in the browser (changed 2026-12-22, ADR-0006). |
| BR-11 | **Withdrawn as a project rule by the owner, 2026-12-22.** It read: V1 is built and run for private and personal use only; FPL data, raw or stored, is not published, shared or deployed publicly. The Premier League's own terms are unaffected by this (docs/data/DATA_SOURCE_ANALYSIS.md section 7). Real data, databases and secrets still stay out of git, and tests use synthetic players. Publishing anything is a separate step that the owner starts. |

---

# 6. Data Requirements

## 6.1 Player Data

The system must support the storage of relevant player information, including:

- Player identifier.
- Player name.
- Club identifier and name.
- Playing position.
- Age or date of birth where available.
- Other verified identity attributes.

## 6.2 Performance Data

The system must support relevant performance statistics, subject to source availability:

- Appearances.
- Minutes played.
- Goals.
- Assists.
- Available attacking statistics.
- Available defensive statistics.
- Other verified performance indicators.

## 6.3 Historical Data

The system must retain historical performance information associated with the relevant player and time period.

Historical grain (decided in Phase 1, see docs/data/ANALYTICAL_FEASIBILITY.md section 4.4):

- Per player per match from season 2026/27 onwards, captured by PL-Dashboard and kept permanently.
- Per player per season for 2025/26 and earlier, as provided by the FPL API (totals only, with no club or position).

The retention approach will be finalized during database design.

## 6.4 Derived Data

The system may calculate:

- Per-90-minute statistics.
- Position-relative percentiles.
- Statistical similarity scores.
- Performance trends.
- Other justified analytical metrics.

Each derived metric must have a documented calculation method and appropriate handling for missing or insufficient data.

---

# 7. Constraints and Assumptions

## 7.1 Constraints

1. V1 is limited to the English Premier League.
2. FPL is the only planned data provider for V1.
3. Available statistical depth is constrained by the selected provider.
4. V1 does not include user authentication or cloud-synchronized shortlists.
5. The similarity methodology cannot be finalized before data assessment.

## 7.2 Assumptions

1. The initial data provider will supply sufficient information for a useful, constrained scouting experience.
2. The application can retain historical observations through its ingestion process.
3. The initial user experience will primarily target desktop usage while remaining responsive.
4. The system will initially operate at a scale appropriate for Premier League player data.

All assumptions must be validated during the relevant research and design phases.

---

# 8. Out-of-Scope Requirements

The following are explicitly excluded from V1:

- User registration and authentication.
- Cloud-based shortlist synchronization.
- Multi-league support.
- Live match tracking.
- Video and event-level analysis.
- Automated injury prediction.
- Transfer fee prediction.
- AI-generated scouting reports.
- Tactical role classification requiring unavailable data.
- Advanced recruitment workflow management.

---

# 9. Requirements Traceability

Every functional requirement should map to:

1. A user requirement or product capability.
2. A system component.
3. One or more implementation tasks.
4. One or more test cases.

Example:

| Requirement | Related Module | Verification |
|---|---|---|
| FR-02 | Player Discovery | Search tests |
| FR-23 | Similarity Engine | Algorithm tests |
| FR-34 | Custom Discovery | Filter tests |
| FR-45 | Historical Data | Data-retention tests |
| FR-54 | Shortlists | Persistence tests |
| FR-63 | Data Ingestion | Failure-recovery tests |

A detailed requirement-to-test mapping should be maintained as implementation progresses.

---

# 10. Open Technical Decisions

The following must not be treated as finalized requirements:

1. Exact player statistics supported by the data provider.
2. Minimum playing-time threshold.
3. Player comparison groups and positional segmentation.
4. Similarity algorithm and feature weights.
5. Statistical normalization and scaling methodology.
6. Percentile calculation methodology.
7. Historical data granularity.
8. Database engine and indexing strategy.
9. Quantitative performance benchmarks.
10. Deployment and hosting configuration.
11. Data update frequency.
12. Data licensing and redistribution permissions.

These decisions will be resolved through research, experimentation and system design.

---

**End of REQUIREMENTS v0.2**

**Next document:** `ROADMAP.md` — development phases, milestones, dependencies, deliverables and completion criteria.