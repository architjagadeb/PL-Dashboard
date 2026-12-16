# PL-Dashboard
## Product Requirements Document (PRD)

**Version:** 0.1  
**Status:** Initial Draft  
**Product:** PL-Dashboard  
**Competition:** English Premier League (EPL)  
**Initial Data Source:** Fantasy Premier League (FPL) API  
**Primary Audience:** Recruitment Scouts and Talent Identification Scouts

---

## 1. Product Overview

PL-Dashboard is a football scouting and analytics platform designed to help scouts discover, evaluate, compare and monitor Premier League players through structured statistical analysis.

The platform combines traditional player discovery workflows with data-driven insights and machine-learning-assisted recommendations.

Its primary capability is **Similar Player Search**, which helps scouts identify players with statistical profiles resembling a selected player. Alongside this, the platform will provide custom player discovery, detailed player profiles, statistical comparisons, performance monitoring and scouting shortlists.

PL-Dashboard aims to make player analysis more accessible, structured and efficient without presenting statistical similarity as a substitute for professional scouting judgment.

The initial release will focus exclusively on the English Premier League and use the FPL API as its initial data provider.

## 2. Problem Statement

Player scouting and recruitment involve identifying suitable players, evaluating their performances and finding potential alternatives.

Scouts may need to:

- Search through large numbers of players.
- Identify players who fit specific recruitment criteria.
- Find statistically similar alternatives to existing players.
- Compare multiple players across relevant performance metrics.
- Monitor changes in player performance over time.
- Maintain lists of potential recruitment targets.

Performing these activities manually or across disconnected statistical platforms can make the process time-consuming and inconsistent.

PL-Dashboard aims to provide a centralized environment where scouts can perform these activities through structured data, statistical comparisons and explainable analytical recommendations.

## 3. Product Vision

To build an accessible, data-driven football scouting platform that helps recruitment professionals and independent scouts make better-informed player discovery and evaluation decisions.

The long-term vision is to evolve PL-Dashboard into a modular football intelligence platform capable of supporting increasingly sophisticated scouting workflows and analytical capabilities.

## 4. Target Users

### 4.1 Primary Users

**Recruitment Scouts**

Professionals responsible for identifying potential transfer targets and evaluating players against recruitment requirements.

Their needs include:
- Finding alternatives to existing players.
- Identifying players who meet specific statistical criteria.
- Comparing potential recruitment targets.
- Evaluating performance across relevant metrics.

**Talent Identification Scouts**

Scouts responsible for identifying players with promising performance profiles and potential recruitment suitability.

Their needs include:
- Discovering players through statistical filters.
- Identifying lesser-known candidates.
- Monitoring player development and performance.
- Comparing players within relevant positions.

### 4.2 Secondary Users

**Independent Scouts and Football Analysts**

Individuals who conduct independent player research, statistical analysis and recruitment-related evaluation.

**Heads of Recruitment**

Decision-makers who may use aggregated player information and comparisons to support recruitment discussions.

These secondary users are relevant to the product's direction, but the initial experience will prioritize recruitment and talent identification workflows.

## 5. Product Goals

The initial release should achieve the following:

1. Make Premier League player discovery straightforward and efficient.
2. Enable scouts to find statistically similar players.
3. Support custom player discovery through configurable filters.
4. Provide structured player profiles with relevant performance statistics.
5. Enable meaningful comparisons between players.
6. Allow scouts to monitor player performance over time.
7. Provide a simple mechanism to save and revisit potential targets.
8. Maintain reliable, validated and consistently structured player data.

## 6. Core Product Capabilities

### 6.1 Player Discovery

Users should be able to browse and search Premier League players.

Expected capabilities:
- Search players by name.
- Filter by club and position.
- Filter by available demographic and performance attributes.
- Filter by playing time.
- Sort players using available statistical metrics.
- Browse results through an organized player directory.

### 6.2 Player Intelligence and Profiles

Each player should have a dedicated profile containing available identity and performance information.

Potential profile sections:
- Player identity and basic information.
- Current club and position.
- Age and playing time.
- Season performance statistics.
- Per-90-minute statistics where appropriate.
- Position-relative statistical percentiles.
- Recent performance trends.
- Historical season comparisons where data is available.

The exact statistics displayed will depend on the verified capabilities and quality of the selected data source.

### 6.3 Similar Player Search

This is the signature feature of PL-Dashboard.

Users should be able to select a player and discover other players with similar statistical profiles.

Expected capabilities:
- Identify candidates based on statistical similarity.
- Account for positional differences where the available data supports it.
- Rank recommended players.
- Show the statistical dimensions contributing to similarity.
- Explain meaningful differences between the selected player and recommendations.
- Potentially allow users to customize feature importance.

The similarity methodology is **not finalized**.

A hybrid similarity approach is a potential direction, but the final methodology must be selected after examining the actual data, evaluating its suitability and testing alternative approaches.

A similarity score must not be represented as the probability that two players are interchangeable or equally effective.

### 6.4 Custom Player Discovery

Users should be able to define recruitment criteria and discover players who satisfy them.

Examples:
- Find forwards under a specified age.
- Find midfielders with a minimum number of assists.
- Find defenders who meet a playing-time threshold.
- Discover players from selected clubs or positions.

The discovery process should distinguish between:

- **Eligibility:** Filters determine which players qualify.
- **Ranking:** Statistical criteria determine how eligible players are prioritized.

The platform should support combining multiple filters.

### 6.5 Player Comparison

Users should be able to compare multiple players through a structured statistical interface.

Expected capabilities:
- Compare relevant performance statistics.
- Compare per-90-minute metrics.
- Compare position-relative percentiles.
- Visualize selected statistical dimensions.
- Highlight relative strengths and differences.

Potential visualizations include radar charts and other appropriate statistical charts.

### 6.6 Performance Monitoring

Users should be able to understand how a player's performance changes over time.

Potential capabilities:
- Current-season performance tracking.
- Recent match or gameweek performance.
- Statistical trends.
- Historical comparisons where data permits.

Historical data should be retained rather than simply overwritten during updates.

The appropriate historical data granularity must be established during data-source research and database design.

### 6.7 Scouting Shortlists

Users should be able to save players they want to revisit.

Initial release:
- Add players to a shortlist.
- Remove players from a shortlist.
- View saved players.
- Retain shortlist data locally in the browser.

Future releases may introduce accounts, cloud synchronization and personal scouting notes.

## 7. Data Strategy

### 7.1 Initial Data Provider

The Fantasy Premier League API will be the sole initial data provider for V1.

The application should be designed with a source-independent data architecture so that additional providers can potentially be integrated in the future.

### 7.2 Data Principles

- Store structured player information.
- Retain historical performance records.
- Validate incoming data before updating the application database.
- Avoid corrupting existing data when an update fails.
- Maintain information about data freshness and update status.
- Separate source-specific ingestion logic from the application's core business logic.

### 7.3 Data Limitations

The FPL API is primarily designed around fantasy football rather than professional scouting.

Consequently, the platform must not assume that all statistics required for comprehensive football analysis will be available.

The product must:
- Clearly communicate limitations in the available data.
- Avoid fabricating or estimating unavailable statistics without a documented methodology.
- Distinguish observed statistics from derived metrics.
- Ensure recommendations are based only on appropriate, validated features.

Data coverage, historical availability, field definitions, reliability and permitted usage remain subject to further investigation.

## 8. V1 Scope

### 8.1 Included in V1

| Capability | Priority |
|---|---|
| Player search and directory | Must have |
| Player filtering and sorting | Must have |
| Player profiles | Must have |
| Similar Player Search | Must have |
| Custom Player Discovery | Must have |
| Player Comparison | Must have |
| Performance Monitoring | Should have |
| Local Scouting Shortlists | Should have |
| Automated Data Updates | Must have |
| Explainable statistical recommendations | Must have |

### 8.2 Excluded from V1

The following capabilities are outside the initial release:

- Multiple football leagues.
- User accounts and authentication.
- Cloud-synchronized shortlists.
- Personal scouting notes.
- Video analysis.
- Live match tracking.
- Injury prediction.
- Transfer fee prediction.
- Tactical role identification beyond what the data can reliably support.
- AI-generated scouting reports.
- Advanced squad planning and recruitment recommendation systems.

These may be considered for future releases based on user needs, data availability and technical feasibility.

## 9. Product Experience Principles

PL-Dashboard should follow these principles:

**Scouting-first design**

The interface should support real scouting workflows rather than simply display statistical dashboards.

**Explainability**

Users should understand why a player is recommended or ranked above another candidate.

**Statistical integrity**

Metrics should be presented with appropriate context, including playing time, position and sample size where relevant.

**Clarity over complexity**

The platform should make statistical analysis accessible without overwhelming users with unnecessary metrics or visualizations.

**Data transparency**

Users should understand where information comes from, how recently it was updated and where data limitations exist.

**Modularity**

The application should support future expansion without requiring a complete redesign of its core architecture.

## 10. Success Criteria

The initial release will be considered successful when:

1. Users can reliably discover Premier League players.
2. Search, filtering and sorting produce correct results.
3. Player profiles display validated and consistent information.
4. Similar Player Search produces meaningful, explainable recommendations.
5. Custom Discovery correctly applies eligibility filters and ranking criteria.
6. Player comparisons present consistent and relevant statistics.
7. Historical performance can be accessed where supported by available data.
8. Shortlists remain available across browser sessions.
9. Data updates do not corrupt existing records when ingestion fails.
10. The application provides a coherent and usable scouting workflow from discovery to evaluation.

Quantitative targets for response times, recommendation quality and data freshness will be defined in the requirements document.

## 11. Technical Direction

The following technologies are initial candidates, not all final architectural decisions.

| Layer | Proposed Direction |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS |
| Backend | Python |
| Database | Relational database |
| Data Processing | Python data-processing ecosystem |
| Analytics | Statistical analysis and visualization |
| Machine Learning | Scikit-learn and other justified libraries |
| Version Control | Git and GitHub |

Final technology choices will be justified during system design.

The application should maintain separation between:
- Data ingestion.
- Data storage.
- Business logic.
- Statistical analysis and recommendation engines.
- Backend interfaces.
- Frontend presentation.

## 12. Risks and Constraints

### Data-related risks
- Changes to the FPL API.
- Missing or inconsistent statistics.
- Limited historical data.
- Delayed or incomplete updates.
- Unclear redistribution or commercial usage permissions.

### Analytical risks
- Similarity scores may produce misleading recommendations.
- Small playing-time samples may distort comparisons.
- Different positions may require different evaluation methods.
- Available metrics may not capture tactical contribution or actual player quality.

### Product risks
- Building features that scouts do not actually need.
- Overcomplicating the interface.
- Prioritizing technical demonstrations over practical usefulness.

### Engineering risks
- Overengineering the initial architecture.
- Poor separation of responsibilities.
- Inadequate testing and data validation.
- Excessive dependence on generated code without understanding its behavior.

## 13. Future Product Direction

After validating V1, PL-Dashboard may expand into:

- Advanced player profiling.
- Tactical and role-based analysis, subject to richer data.
- Squad gap analysis.
- Recruitment target recommendations.
- Multi-league player discovery.
- More sophisticated statistical and ML models.
- Cloud-based scouting workspaces.
- Personalized scouting reports.

Future development should be driven by actual user requirements and verified data capabilities rather than adding algorithms or features solely for technical demonstration.

## 14. Open Decisions

The following decisions must remain open until the relevant research and design stages:

1. Final statistical features available from the FPL API.
2. Historical data granularity and coverage.
3. Final similarity methodology.
4. Position and role segmentation strategy.
5. Feature scaling and normalization methods.
6. Recommendation evaluation metrics.
7. Final database technology and schema.
8. Quantitative performance and reliability targets.
9. Data redistribution and commercial usage permissions.
10. Deployment architecture and operating costs.

These decisions should be documented and updated as the project progresses.

---

**End of PRD v0.1**

**Next document:** `REQUIREMENTS.md` — translating this product definition into precise, testable functional and non-functional requirements.