# PL-Dashboard
## Acceptance Criteria

**Version:** 0.2  
**Status:** Initial Draft  
**Related Documents:** PRD.md, REQUIREMENTS.md, USER_STORIES.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League

---

# 1. Introduction

## 1.1 Purpose

This document defines the acceptance criteria for PL-Dashboard V1.

Acceptance criteria establish the conditions that must be satisfied for a user story or system capability to be considered complete.

They provide a common basis for:

- Feature implementation.
- Functional verification.
- Automated testing.
- Integration testing.
- User acceptance testing.
- Release readiness.

## 1.2 Format

Acceptance criteria follow the Given–When–Then format.

- **Given:** The initial condition or context.
- **When:** The action performed.
- **Then:** The expected outcome.

Example:

**Given** that a valid player exists in the database,  
**When** a scout searches for that player's name,  
**Then** the matching player should appear in the search results.

## 1.3 Identification Convention

Each criterion has a unique identifier:

- `AC-XXX`: Acceptance criterion.
- `US-XX`: Related user story.
- `FR-XX`: Related functional requirement.

Priority follows the associated user story unless otherwise specified.

---

# 2. Player Discovery

## US-01: Browse Premier League Players

**Related Requirements:** FR-01, FR-10  
**Priority:** P0

### AC-001: Display Player Directory

Given that valid player records exist in the database,  
When a user opens the player directory,  
Then the system shall display the available Premier League players.

### AC-002: Display Player Information

Given that players are displayed in the directory,  
When the directory loads,  
Then each player entry shall display the available identifying information, including player name, club and position.

### AC-003: Open Player Profile

Given that a player appears in the directory,  
When the user selects that player,  
Then the system shall navigate to or display the corresponding player profile.

---

## US-02: Search Players by Name

**Related Requirements:** FR-02, FR-09  
**Priority:** P0

### AC-004: Search for an Existing Player

Given that a player exists in the database,  
When the user enters the player's name into the search field,  
Then the corresponding player shall appear in the results.

### AC-005: Search with Partial Name

Given that a player exists in the database,  
When the user enters a recognizable partial name,  
Then the system shall return matching players.

### AC-006: Search Without Matching Results

Given that no player matches the entered search term,  
When the search is performed,  
Then the system shall display an appropriate empty state.

### AC-007: Clear Search

Given that a search term has been applied,  
When the user clears the search field,  
Then the directory shall return to the results corresponding to the remaining active filters.

---

## US-03: Filter Players by Club and Position

**Related Requirements:** FR-03, FR-04, FR-07  
**Priority:** P0

### AC-008: Filter by Club

Given that players from multiple clubs exist,  
When the user selects a club,  
Then only players belonging to that club shall be displayed.

### AC-009: Filter by Position

Given that players from multiple positions exist,  
When the user selects a position,  
Then only players belonging to the selected position shall be displayed.

### AC-010: Combine Club and Position Filters

Given that club and position filters are available,  
When the user selects both filters,  
Then the system shall display only players satisfying both conditions.

---

## US-04: Filter Players by Age and Playing Time

**Related Requirements:** FR-05, FR-07  
**Priority:** P0

### AC-011: Apply Age Filter

Given that player age information is available,  
When the user specifies an age condition,  
Then only players satisfying that condition shall be displayed.

### AC-012: Apply Playing-Time Filter

Given that player minutes data is available,  
When the user specifies a playing-time condition,  
Then only players satisfying that condition shall be displayed.

### AC-013: Handle Missing Age or Minutes

Given that a player's age or playing-time information is unavailable,  
When a filter requiring that information is applied,  
Then the system shall handle the missing value according to the documented filtering policy rather than treating it as a valid zero.

---

## US-05: Filter Players by Performance Statistics

**Related Requirements:** FR-06, FR-07  
**Priority:** P0

### AC-014: Apply Statistical Threshold

Given that a performance statistic is available,  
When the user specifies a minimum or maximum threshold,  
Then the system shall display players satisfying the selected condition.

### AC-015: Combine Statistical Filters

Given that multiple statistical filters are available,  
When the user applies more than one condition,  
Then only players satisfying all active conditions shall be displayed.

### AC-016: Handle Missing Statistical Values

Given that a player's statistic is unavailable,  
When a filter uses that statistic,  
Then the player shall not be incorrectly treated as having a zero value.

---

## US-06: Sort Player Search Results

**Related Requirements:** FR-08  
**Priority:** P0

### AC-017: Sort in Ascending Order

Given that players have valid values for a selected metric,  
When the user selects ascending sorting,  
Then the results shall be ordered from the lowest to the highest value.

### AC-018: Sort in Descending Order

Given that players have valid values for a selected metric,  
When the user selects descending sorting,  
Then the results shall be ordered from the highest to the lowest value.

### AC-019: Handle Missing Values During Sorting

Given that some players have missing values for the selected metric,  
When the results are sorted,  
Then missing values shall be handled consistently according to the documented sorting policy.

---

## US-07: Combine and Reset Filters

**Related Requirements:** FR-07, FR-71  
**Priority:** P0

### AC-020: Apply Multiple Filters

Given that multiple filter categories are available,  
When the user applies conditions across different categories,  
Then the results shall satisfy all active conditions.

### AC-021: Remove an Individual Filter

Given that multiple filters are active,  
When the user removes one filter,  
Then the system shall update the results while retaining the remaining filters.

### AC-022: Reset All Filters

Given that one or more filters are active,  
When the user selects the reset option,  
Then all applicable filters shall return to their default state.

---

# 3. Player Intelligence

## US-08: View Player Profile

**Related Requirements:** FR-11 to FR-15  
**Priority:** P0

### AC-023: Open Valid Player Profile

Given that a valid player record exists,  
When the user opens the player's profile,  
Then the system shall display the corresponding player information.

### AC-024: Display Identity Information

Given that a player profile is available,  
When the profile loads,  
Then it shall display available identity information, including name, club and position.

### AC-025: Display Season Statistics

Given that season statistics are available for the selected player,  
When the profile loads,  
Then the system shall display the corresponding statistics with their relevant season context.

### AC-026: Handle Invalid Player Reference

Given that the requested player does not exist,  
When the user attempts to open the profile,  
Then the system shall display an appropriate not-found state.

---

## US-09: Examine Per-90 Statistics

**Related Requirements:** FR-16  
**Priority:** P0

### AC-027: Calculate Per-90 Statistics

Given that a player has valid playing-time and performance data,  
When per-90 statistics are requested,  
Then the system shall calculate them using the documented formula.

For a count-based statistic:

`Per 90 = (Statistic / Minutes Played) × 90`

### AC-028: Handle Zero Playing Time

Given that a player has zero recorded minutes,  
When per-90 statistics are requested,  
Then the system shall not perform division by zero and shall display the result as unavailable.

### AC-029: Handle Missing Playing Time

Given that a player's playing-time information is missing,  
When per-90 statistics are requested,  
Then the system shall mark the derived statistic as unavailable.

---

## US-10: Examine Position-Relative Percentiles

**Related Requirements:** FR-17  
**Priority:** P1

### AC-030: Calculate Percentiles

Given that sufficient player statistics and an eligible comparison population exist,  
When percentile calculations are requested,  
Then the system shall calculate percentiles using the documented methodology.

### AC-031: Define Comparison Population

Given that a percentile is displayed,  
When the user views the metric,  
Then the system shall use an explicitly defined comparison population and statistical period.

### AC-032: Handle Insufficient Comparison Data

Given that the comparison population is insufficient,  
When a percentile is requested,  
Then the system shall display the percentile as unavailable rather than producing a misleading result.

---

## US-11: Understand Missing Statistics

**Related Requirements:** FR-18, FR-19, FR-49  
**Priority:** P0

### AC-033: Distinguish Zero from Missing

Given that one player has a genuine zero value and another has no recorded value,  
When their statistics are displayed,  
Then the system shall distinguish the zero value from the missing value.

### AC-034: Display Statistical Context

Given that a statistic is displayed,  
When the user views it,  
Then the system shall communicate its relevant unit and season or time period.

---

# 4. Similar Player Search

## US-12: Find Similar Players

**Related Requirements:** FR-20, FR-21, FR-23, FR-24, FR-25  
**Priority:** P0

### AC-035: Select Reference Player

Given that valid players exist in the system,  
When a user selects a reference player,  
Then the system shall make that player available for similarity analysis.

### AC-036: Generate Similarity Recommendations

Given that a reference player has sufficient valid statistical information,  
When similarity analysis is requested,  
Then the system shall identify eligible candidates and calculate their similarity using the approved methodology.

### AC-037: Rank Recommendations

Given that similarity scores have been calculated for eligible candidates,  
When results are displayed,  
Then candidates shall be ordered according to their calculated similarity.

### AC-038: Exclude Reference Player

Given that a player is selected as the reference player,  
When recommendations are generated,  
Then that player shall not appear in their own recommendation results.

### AC-039: Handle No Eligible Candidates

Given that no candidates satisfy the eligibility conditions,  
When similarity analysis is performed,  
Then the system shall display an appropriate empty state.

---

## US-13: Compare Players Within Relevant Positions

**Related Requirements:** FR-22  
**Priority:** P0

### AC-040: Apply Positional Comparison Rules

Given that positional comparison rules have been defined,  
When similarity recommendations are generated,  
Then the system shall apply the approved comparison-group rules.

### AC-041: Handle Unsupported Position Groups

Given that a player's position cannot be reliably mapped to a supported comparison group,  
When similarity analysis is requested,  
Then the system shall communicate the limitation and avoid producing misleading recommendations.

---

## US-14: Understand Similarity Recommendations

**Related Requirements:** FR-26  
**Priority:** P0

### AC-042: Explain Recommendation Features

Given that a similarity recommendation is displayed,  
When the user examines its explanation,  
Then the system shall identify the statistical dimensions contributing to the result.

### AC-043: Display Relevant Statistical Differences

Given that a recommended player differs from the reference player across relevant dimensions,  
When the recommendation is displayed,  
Then the system shall provide meaningful information about those differences.

### AC-044: Ensure Explanation Consistency

Given that a recommendation has been generated,  
When its explanation is displayed,  
Then the explanation shall correspond to the actual features and calculations used by the similarity engine.

---

## US-15: Customize Similarity Weights

**Related Requirements:** FR-27  
**Priority:** P1

### AC-045: Modify Feature Importance

Given that adjustable feature weights are supported,  
When the user changes the importance of a statistical feature,  
Then the system shall use the updated configuration for subsequent similarity calculations.

### AC-046: Validate Feature Weights

Given that the user provides custom weights,  
When the configuration is submitted,  
Then the system shall validate the weights according to the approved weighting methodology.

### AC-047: Reset Feature Weights

Given that custom weights have been applied,  
When the user resets the configuration,  
Then the system shall restore the default approved weighting configuration.

---

## US-16: Exclude Insufficiently Played Candidates

**Related Requirements:** FR-28, FR-29  
**Priority:** P0

### AC-048: Exclude Candidates Below Minimum Playing Time

Given that a minimum playing-time threshold has been configured,  
When similarity recommendations are generated,  
Then players below that threshold shall not appear as recommended candidates.

### AC-049: Retain Players in General Search

Given that a player does not satisfy the similarity playing-time threshold,  
When the general player directory is accessed,  
Then that player shall remain searchable if their player record exists.

### AC-050: Apply Eligibility Before Ranking

Given that candidate eligibility conditions and statistical ranking are defined,  
When recommendations are generated,  
Then eligibility conditions shall be evaluated before candidates are ranked.

---

## US-17: Understand Recommendation Limitations

**Related Requirements:** FR-30  
**Priority:** P0

### AC-051: Handle Insufficient Reference Data

Given that the reference player lacks sufficient valid statistical information,  
When similarity analysis is requested,  
Then the system shall communicate that reliable analysis cannot be performed.

### AC-052: Handle Missing Candidate Features

Given that a candidate has missing values for relevant similarity features,  
When similarity is calculated,  
Then the system shall apply the approved missing-data policy without silently substituting zero values.

### AC-053: Communicate Similarity Limitations

Given that a similarity score is displayed,  
When the user interprets the result,  
Then the system shall not represent the score as a probability of interchangeability or recruitment success.

---

# 5. Custom Player Discovery

## US-18: Define Recruitment Criteria

**Related Requirements:** FR-31, FR-32, FR-33  
**Priority:** P0

### AC-054: Define Eligibility Conditions

Given that supported player filters are available,  
When the scout specifies recruitment criteria,  
Then the system shall accept valid conditions.

### AC-055: Combine Eligibility Conditions

Given that multiple recruitment conditions have been specified,  
When the discovery process is executed,  
Then only players satisfying all active eligibility conditions shall be returned.

### AC-056: Validate Numerical Thresholds

Given that the user specifies a numerical threshold,  
When the condition is submitted,  
Then the system shall validate the input according to the metric's supported range and data type.

---

## US-19: Rank Eligible Candidates

**Related Requirements:** FR-34, FR-35, FR-36  
**Priority:** P0

### AC-057: Identify Eligible Candidates

Given that valid recruitment criteria have been specified,  
When the discovery process is executed,  
Then the system shall identify players satisfying the eligibility conditions.

### AC-058: Rank Eligible Candidates

Given that eligible candidates have been identified,  
When a ranking method is selected,  
Then the system shall rank candidates using the configured statistical criteria.

### AC-059: Preserve Eligibility Conditions

Given that a candidate does not satisfy an eligibility condition,  
When candidate ranking is performed,  
Then that candidate shall not appear in the ranked results.

### AC-060: Explain Candidate Ranking

Given that ranked candidates are displayed,  
When the user examines a candidate,  
Then the system shall display the relevant statistical information supporting the ranking.

---

## US-20: Modify Discovery Criteria

**Related Requirements:** FR-37  
**Priority:** P0

### AC-061: Modify Existing Criteria

Given that recruitment filters have been applied,  
When the user modifies one or more conditions,  
Then the system shall recalculate the eligible candidate set.

### AC-062: Reset Discovery Criteria

Given that custom recruitment criteria are active,  
When the user resets the filters,  
Then the system shall restore the default discovery state.

---

# 6. Player Comparison

## US-21: Compare Multiple Players

**Related Requirements:** FR-38, FR-39  
**Priority:** P0

### AC-063: Select Players for Comparison

Given that valid player records exist,  
When the user selects multiple players,  
Then the system shall prepare them for comparison.

### AC-064: Display Comparable Statistics

Given that multiple players have been selected,  
When the comparison view loads,  
Then the system shall display their available comparable statistics in a consistent format.

### AC-065: Handle Duplicate Selection

Given that a player is already selected,  
When the user attempts to add the same player again,  
Then the system shall prevent duplicate comparison entries.

---

## US-22: Compare Per-90 Performance

**Related Requirements:** FR-40  
**Priority:** P0

### AC-066: Compare Per-90 Statistics

Given that comparable playing-time and performance data exists for selected players,  
When the comparison view is displayed,  
Then per-90 statistics shall be calculated using consistent formulas.

### AC-067: Handle Insufficient Playing Time

Given that a selected player has insufficient or unavailable playing-time data,  
When per-90 statistics are displayed,  
Then the affected values shall be marked as unavailable.

---

## US-23: Compare Position-Relative Performance

**Related Requirements:** FR-41  
**Priority:** P1

### AC-068: Compare Percentiles

Given that valid percentile values exist for selected players,  
When their comparison view is displayed,  
Then the system shall present the corresponding percentile values.

### AC-069: Handle Incompatible Comparison Groups

Given that selected players belong to incompatible comparison groups,  
When percentile comparisons are requested,  
Then the system shall communicate the limitation rather than presenting misleading values.

---

## US-24: Visualize Player Differences

**Related Requirements:** FR-42, FR-43  
**Priority:** P1

### AC-070: Display Statistical Visualization

Given that comparable statistical data is available,  
When the user opens the visualization,  
Then the system shall display the selected metrics accurately.

### AC-071: Highlight Statistical Differences

Given that selected players have different values for a comparable metric,  
When the comparison is displayed,  
Then the system shall make relevant differences understandable.

### AC-072: Maintain Visualization Consistency

Given that a visualization is displayed,  
When the user compares it with the underlying numerical values,  
Then both representations shall be consistent.

---

## US-25: Understand Incomparable Statistics

**Related Requirements:** FR-44  
**Priority:** P0

### AC-073: Identify Missing Comparison Values

Given that a selected player's statistical value is unavailable,  
When the comparison is displayed,  
Then the system shall clearly identify the missing value.

### AC-074: Avoid Misleading Comparison

Given that a statistic cannot be compared reliably across selected players,  
When the comparison view is generated,  
Then the system shall communicate that limitation.

---

# 7. Performance Monitoring

## US-26: View Recent Performance

**Related Requirements:** FR-45, FR-46, FR-47  
**Priority:** P1

### AC-075: Display Historical Observations

Given that historical player performance records exist,  
When the user accesses a player's performance view,  
Then the system shall display the available historical observations in chronological order.

### AC-076: Display Recent Trends

Given that sufficient historical observations exist,  
When the user requests recent performance information,  
Then the system shall display trends based on the available observations.

### AC-077: Handle Historical Gaps

Given that historical observations are missing for one or more periods,  
When a performance trend is displayed,  
Then missing periods shall not be treated as zero-performance observations.

---

## US-27: Compare Historical Performance

**Related Requirements:** FR-48, FR-49  
**Priority:** P1

### AC-078: Compare Available Historical Periods

Given that records exist for multiple historical periods,  
When the user selects periods for comparison,  
Then the system shall display the corresponding statistics.

### AC-079: Identify Period Context

Given that historical statistics are displayed,  
When the user views them,  
Then each statistic shall be associated with its relevant season or time period.

### AC-080: Handle Unavailable Historical Data

Given that historical records are unavailable for a requested period,  
When the user requests that period,  
Then the system shall communicate that the information is unavailable.

---

## US-28: Preserve Historical Performance

**Related Requirements:** FR-45, FR-46, FR-50, FR-60  
**Priority:** P0

### AC-081: Retain Previous Observations

Given that historical performance records exist,  
When new performance data is ingested,  
Then previously stored historical observations shall remain available.

### AC-082: Avoid Duplicate Historical Records

Given that the same historical observation is ingested more than once,  
When the ingestion process runs,  
Then the system shall prevent unintended duplicate records according to the defined record identity.

### AC-083: Associate Observations with Correct Periods

Given that historical observations are stored,  
When they are retrieved,  
Then each observation shall be associated with the correct player and time period.

---

# 8. Scouting Shortlists

## US-29: Save Players to a Shortlist

**Related Requirements:** FR-51, FR-53  
**Priority:** P0

### AC-084: Add Player to Shortlist

Given that a valid player is available,  
When the user selects the save-to-shortlist action,  
Then the player shall be added to the shortlist.

### AC-085: Display Saved Player

Given that a player has been saved,  
When the user opens the shortlist,  
Then the saved player shall appear.

### AC-086: Prevent Duplicate Entries

Given that a player already exists in the shortlist,  
When the user attempts to save the same player again,  
Then the system shall prevent duplicate entries.

---

## US-30: Remove Players from a Shortlist

**Related Requirements:** FR-52  
**Priority:** P0

### AC-087: Remove Saved Player

Given that a player exists in the shortlist,  
When the user removes that player,  
Then the player shall no longer appear in the shortlist.

### AC-088: Handle Removal of Nonexistent Entry

Given that a player is not present in the shortlist,  
When a removal operation is requested,  
Then the system shall handle the operation safely without corrupting other entries.

---

## US-31: Retain Shortlists Across Sessions

**Related Requirements:** FR-54, FR-55  
**Priority:** P0

### AC-089: Persist Shortlist Data

Given that the user has saved one or more players,  
When the application is closed and reopened in the same browser environment,  
Then the saved shortlist shall remain available.

### AC-090: Handle Empty Shortlists

Given that no players have been saved,  
When the user opens the shortlist,  
Then the system shall display an appropriate empty state.

### AC-091: Handle Invalid Stored Data

Given that locally stored shortlist data is corrupted or invalid,  
When the application loads,  
Then the system shall handle the condition safely without crashing the application.

---

## US-32: Organize Multiple Shortlists

**Related Requirements:** FR-56  
**Priority:** P1

### AC-092: Create Multiple Shortlists

Given that multiple-shortlist functionality is supported,  
When the user creates a new shortlist,  
Then the system shall create a separate shortlist.

### AC-093: Keep Shortlists Separate

Given that multiple shortlists exist,  
When the user views a particular shortlist,  
Then only the players associated with that shortlist shall be displayed.

### AC-094: Prevent Duplicate Players Within a Shortlist

Given that a player already exists in a particular shortlist,  
When the user attempts to add the same player again to that shortlist,  
Then the system shall prevent duplicate entries.

---

# 9. Data Management and Reliability

## US-33: Automatically Update Player Data

**Related Requirements:** FR-57, FR-59, FR-64, FR-65  
**Priority:** P0

### AC-095: Retrieve Source Data

Given that the approved data provider is accessible,  
When the ingestion process executes,  
Then the system shall retrieve the required available data.

### AC-096: Process New Player Records

Given that a new player exists in the incoming data but not in the database,  
When ingestion is completed,  
Then the system shall add the new player according to the approved data model.

### AC-097: Update Existing Player Records

Given that an existing player's source data has changed,  
When ingestion is completed,  
Then the system shall update the corresponding records without creating unintended duplicates.

### AC-098: Repeat Ingestion Safely

Given that the same source data is ingested multiple times,  
When subsequent ingestion runs execute,  
Then the database shall remain consistent and free from unintended duplicate records.

### AC-130: Run Updates Automatically

Given that a gameweek has been finalised,  
When the scheduled update runs,  
Then the data shall be updated with no manual step.

---

## US-34: Validate Incoming Data

**Related Requirements:** FR-58, FR-63  
**Priority:** P0

### AC-099: Validate Required Fields

Given that incoming records are received,  
When validation is performed,  
Then records missing required fields shall be rejected or quarantined according to the defined validation policy.

### AC-100: Validate Data Types and Ranges

Given that incoming records contain statistical values,  
When validation is performed,  
Then values shall be checked against expected types and documented validity rules.

### AC-101: Handle Missing Optional Values

Given that an incoming record contains missing optional values,  
When validation is performed,  
Then the record shall be handled according to the documented missing-data policy.

### AC-102: Prevent Invalid Database Updates

Given that incoming data fails critical validation,  
When the ingestion process attempts to update the database,  
Then invalid data shall not overwrite previously validated information.

---

## US-35: Preserve Data During Failed Updates

**Related Requirements:** FR-62, FR-63  
**Priority:** P0

### AC-103: Preserve Last Valid Dataset

Given that a valid dataset already exists,  
When a subsequent ingestion process fails,  
Then the last successfully stored dataset shall remain available.

### AC-104: Record Failed Update

Given that an ingestion process encounters an error,  
When the process terminates,  
Then the system shall record the failure and relevant diagnostic information.

### AC-105: Recover from Temporary Provider Failure

Given that the data provider becomes temporarily unavailable,  
When an ingestion attempt fails,  
Then the application shall continue operating using the last valid dataset.

### AC-106: Avoid Partial Corruption

Given that a multi-record update fails during execution,  
When the update is rolled back or recovered,  
Then the database shall not remain in an unintended partially updated state.

---

## US-36: Monitor Data Update Status

**Related Requirements:** FR-61, FR-62  
**Priority:** P1

### AC-107: Record Successful Update Timestamp

Given that an ingestion process completes successfully,  
When its execution is recorded,  
Then the system shall store the successful update timestamp.

### AC-108: Record Execution Status

Given that an ingestion process executes,  
When its result is recorded,  
Then the system shall record whether the operation succeeded or failed.

### AC-109: Record Diagnostic Information

Given that an ingestion process encounters an error,  
When the failure is logged,  
Then relevant diagnostic information shall be available for investigation.

---

## US-37: Support Future Data Providers

**Related Requirements:** FR-66  
**Priority:** P0

### AC-110: Separate Provider Integration

Given that the application uses a configured data provider,  
When provider-specific data is retrieved and transformed,  
Then provider-specific logic shall remain separated from core application business logic.

### AC-111: Preserve Internal Data Contracts

Given that an additional data provider is introduced in the future,  
When its data is integrated,  
Then it should be possible to map provider-specific records into the internal data model without rewriting unrelated application components.

## US-47: Evaluate Similarity Quality

### AC-121: Beat the Baseline

Given that the evaluation has run,  
When results are reported for each position group,  
Then the selected method's mean Jaccard overlap, at the top-K defined in FR-67 (top-10 for DEF and MID, top-5 for GKP and FWD), shall exceed both the ICT-per-90 baseline and random selection, or the limitation shall be documented and shown to users for that group.

### AC-122: Record Football Review

Given that candidate results exist,  
When at least 10 reference players across position groups are reviewed,  
Then the judgments and reviewer shall be recorded.

## US-48: See Data Status

### AC-123: Show Current Status

Given a successful update,  
When a user opens the dashboard,  
Then the update time and latest gameweek are visible.

### AC-124: Show Failed Update

Given the latest update failed,  
When a user opens the dashboard,  
Then the failure is indicated and the last successful data is still shown.

## US-49: Keep Departed Players' History

### AC-125: Mark Inactive

Given a stored player is absent from a validated, complete source response, or the provider reports that the player is no longer available to the league, as interpreted by that provider's documented mapping,  
When ingestion completes,  
Then the player is marked inactive and not deleted.

### AC-126: Preserve History

Given an inactive player,  
When their profile is opened,  
Then historical statistics are available and the inactive status is shown.

### AC-127: Exclude From Recommendations

Given an inactive player,  
When similarity or discovery results are generated,  
Then they are excluded by default.

### AC-131: Reactivate a Player

Given an inactive player who is returned in a validated, complete source response and is no longer reported by the provider as unavailable to the league, as interpreted by that provider's documented mapping,  
When ingestion completes,  
Then the player is marked active again, and their historical statistics and previous lifecycle information are kept, not deleted or overwritten.

## US-50: Start From a Dashboard

### AC-128: Show Entry Points

Given the application is opened,  
When the dashboard loads,  
Then search, filter links, shortlisted players and data status are visible.

### AC-129: Empty Shortlist

Given no saved players,  
When the dashboard loads,  
Then an empty shortlist message is shown.

---

# 10. Cross-Cutting Acceptance Criteria

These criteria apply to multiple user stories and system components.

## 10.1 Reliability

### AC-112: Handle Unexpected Errors

**Related Requirements:** NFR-08

Given that an unexpected application error occurs,  
When the affected operation is executed,  
Then the system shall handle the error without exposing sensitive implementation details or crashing unrelated functionality.

### AC-113: Preserve Data Integrity

**Related Requirements:** NFR-10, NFR-14

Given that a database operation modifies stored information,  
When the operation completes,  
Then all applicable integrity constraints shall remain satisfied.

## 10.2 Usability

### AC-114: Display Loading Feedback

**Related Requirements:** NFR-24

Given that an operation requires processing time,  
When the operation is in progress,  
Then the interface shall communicate its loading state.

### AC-115: Display Empty States

**Related Requirements:** NFR-24, FR-09

Given that an operation produces no results,  
When the results are displayed,  
Then the interface shall provide a meaningful empty state.

### AC-116: Display Error Feedback

**Related Requirements:** NFR-24

Given that an operation fails,  
When the failure is returned to the interface,  
Then the user shall receive understandable feedback and an appropriate recovery option where possible.

### AC-117: Provide Responsive Layouts

**Related Requirements:** NFR-25

Given that the application is accessed using a supported screen size,  
When the interface is displayed,  
Then its core functionality shall remain accessible and usable.

## 10.3 Analytical Integrity

### AC-118: Reproducible Statistical Calculations

**Related Requirements:** NFR-27

Given that identical input data and calculation configurations are provided,  
When the same deterministic statistical calculation is executed,  
Then the result shall be reproducible.

### AC-119: Consistent Metric Definitions

**Related Requirements:** NFR-13

Given that a statistical metric is displayed in multiple parts of the application,  
When the metric is retrieved or calculated,  
Then its definition, unit and calculation methodology shall remain consistent.

### AC-120: Communicate Data Limitations

**Related Requirements:** NFR-30, FR-30

Given that a feature depends on unavailable or insufficient data,  
When the user accesses that feature,  
Then the system shall communicate the limitation rather than present an unsupported result.

---

# 11. Non-Functional Requirement Verification

The following table maps important non-functional requirements to their verification approach.

| Requirement IDs | Verification Approach |
|---|---|
| NFR-01 to NFR-04 | Performance and query testing |
| NFR-05 to NFR-08 | Failure simulation and recovery testing |
| NFR-09 to NFR-14 | Database constraints and data-integrity tests |
| NFR-15 to NFR-18 | Architecture and code review |
| NFR-19 to NFR-21 | Architecture review and extensibility assessment |
| NFR-22 to NFR-26 | Usability and responsive-interface testing |
| NFR-27 to NFR-31 | Statistical validation and analytical review |
| NFR-32 to NFR-35 | Security and privacy review |
| NFR-39 | Similarity response-time testing |
| NFR-40 | Update timing checks against gameweek finalisation |
| NFR-36 to NFR-38 | Compatibility and deployment verification |

Quantitative performance targets, browser support versions and security test requirements will be specified during technical design.

---

# 12. Release Acceptance Criteria

PL-Dashboard V1 shall be considered ready for release only when the following conditions are satisfied.

### Product Functionality

- All P0 user stories are implemented.
- Player discovery works correctly.
- Player profiles display validated information.
- Similar Player Search produces explainable recommendations.
- Custom Player Discovery correctly applies eligibility and ranking.
- Player comparison produces consistent results.
- Historical performance is retained where supported.
- Shortlists persist across browser sessions.

### Data Reliability

- Data ingestion is repeatable.
- Incoming data is validated.
- Failed updates preserve the last valid dataset.
- Historical records are not unintentionally overwritten.
- Data freshness and update status are recorded.

### Quality

- All critical acceptance criteria pass.
- No unresolved critical data-integrity defects remain.
- Essential user workflows pass end-to-end testing.
- Analytical limitations are documented.
- Known limitations are disclosed.

### Deployment

- The application is deployed successfully.
- Production configuration is secure.
- Critical features work in the deployed environment.
- Installation and deployment documentation is available.

---

# 13. Acceptance Criteria Governance

This document is a living specification.

The following rules apply throughout development:

1. Every new P0 or P1 user story must have corresponding acceptance criteria.
2. Acceptance criteria must be linked to their relevant user stories and functional requirements.
3. Changes to requirements must trigger a review of affected acceptance criteria.
4. Acceptance criteria must describe observable behavior rather than implementation details unless a technical constraint is essential.
5. Completed criteria must have corresponding test evidence.
6. A story shall not be marked complete merely because its interface has been implemented.
7. Criteria may be revised when new data or technical constraints are discovered, with the reason documented.

---

# 14. Traceability

The documentation relationship is:

**PRD → REQUIREMENTS → USER_STORIES → ACCEPTANCE_CRITERIA → TEST_CASES**

| Document | Responsibility |
|---|---|
| PRD.md | Product vision, scope and capabilities |
| REQUIREMENTS.md | Functional and non-functional system requirements |
| USER_STORIES.md | User goals and workflows |
| ACCEPTANCE_CRITERIA.md | Conditions for accepting each story |
| TEST_PLAN.md | Testing strategy and coverage |
| TEST_CASES | Executable verification scenarios |

**End of ACCEPTANCE_CRITERIA v0.2**