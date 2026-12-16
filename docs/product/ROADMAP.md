# PL-Dashboard
## Product Development Roadmap

**Version:** 0.2  
**Status:** Initial Draft  
**Related Documents:** PRD.md, REQUIREMENTS.md  
**Product:** PL-Dashboard  
**Release Target:** V1 — English Premier League Scouting Platform

---

# 1. Roadmap Overview

PL-Dashboard will be developed through a structured, milestone-driven engineering process.

The development approach prioritizes requirements engineering, data understanding, system architecture and database design before application implementation.

Each phase will produce documented deliverables and must satisfy defined completion criteria before the project progresses.

## 1.1 Development Principles

1. Design before implementation.
2. Understand the data before selecting analytical algorithms.
3. Justify architectural and technology decisions.
4. Build modular, testable components.
5. Prioritize product usefulness over unnecessary technical complexity.
6. Validate every major feature before integration.
7. Document decisions and implementation progress.
8. Use AI-assisted development without surrendering engineering judgment.

## 1.2 High-Level Development Phases

| Phase | Focus | Priority |
|---|---|---|
| 0 | Product and requirements engineering | Critical |
| 1 | Data-source research and data audit | Critical |
| 2 | System architecture and technical design | Critical |
| 3 | Database design and implementation | Critical |
| 4 | Data engineering and ingestion | Critical |
| 5 | Statistical analysis and ML | Critical |
| 6 | Backend development | Critical |
| 7 | Frontend development | Critical |
| 8 | Integration and testing | Critical |
| 9 | Deployment and documentation | Critical |
| 10 | Product validation and future expansion | Ongoing |

---

# 2. Phase 0 — Product and Requirements Engineering

**Objective:** Establish a clear, agreed definition of the product before technical implementation.

### Tasks

- [x] Define product vision.
- [x] Identify target users.
- [x] Define initial competition scope.
- [x] Identify core product capabilities.
- [x] Establish initial data-source direction.
- [x] Define V1 scope and exclusions.
- [x] Draft functional requirements.
- [x] Draft non-functional requirements.
- [ ] Review and finalize PRD.
- [ ] Review and finalize REQUIREMENTS.
- [ ] Establish requirement priorities and dependencies.
- [ ] Define measurable V1 success metrics.
- [ ] Speak to 2 or 3 independent scouts or analysts.
- [ ] Record how they find comparable players and which statistics they use.
- [ ] Show them the proposed workflows and record what is useful, confusing or missing.
- [ ] Update requirements from the findings.

### Deliverables

- `docs/product/PRD.md`
- `docs/product/REQUIREMENTS.md`
- `docs/product/USER_STORIES.md`
- `docs/product/ACCEPTANCE_CRITERIA.md`
- `docs/product/USER_RESEARCH.md`

### Completion Criteria

- Product scope is agreed upon.
- Primary user workflows are documented.
- Every major V1 capability has testable requirements.
- Out-of-scope features are explicitly recorded.
- Open decisions are identified rather than silently assumed.

---

# 3. Phase 1 — Data-Source Research and Data Audit

**Objective:** Understand the available data before designing the database or selecting statistical models.

### Tasks

1. Examine the approved FPL data source and its available resources.
2. Identify player identity and performance fields.
3. Understand field definitions and units.
4. Examine missing values and data consistency.
5. Determine historical data availability.
6. Establish the appropriate historical data granularity.
7. Identify player transfers, additions and removals.
8. Examine data update behavior and potential limitations.
9. Investigate usage, redistribution and licensing constraints.
10. Assess whether the data supports the intended scouting capabilities.
11. After reviewing provider terms and storage limits, and with my explicit approval, save raw source responses with retrieval time, source and season. Capture all required match-level history before the 2026-27 season ends.
    - [x] Initial archive capture complete: run `20261216T154842Z` (2026-12-16, gameweeks 1–15, all 683 players, verified). See DATA_SOURCE_ANALYSIS.md section 8.
    - [ ] Capture after each later gameweek, and make a final full capture before the 2026-27 season ends.

### Data Quality Investigation

Evaluate:

- Completeness.
- Consistency.
- Uniqueness.
- Validity.
- Historical coverage.
- Update reliability.
- Statistical usefulness.

### Analytical Feasibility

Investigate whether the available data can support:

- Player comparison.
- Per-90 statistics.
- Position-relative percentiles.
- Similarity calculations.
- Performance trends.
- Custom player discovery.

### Deliverables

- `docs/data/DATA_SOURCE_ANALYSIS.md`
- `docs/data/DATA_DICTIONARY.md`
- Data quality findings: `docs/data/DATA_SOURCE_ANALYSIS.md` section 4 and `docs/data/DATA_DICTIONARY.md` section 8 (no separate report).
- `docs/data/ANALYTICAL_FEASIBILITY.md`

### Completion Criteria

- Available fields and their meanings are documented.
- Data limitations are understood.
- Historical data granularity is selected.
- Data quality issues are documented.
- V1 features are mapped to available data.
- Unsupported analytical capabilities are excluded or explicitly qualified.

**Dependency:** Phase 0.

---

## Milestone M1A: Thin Vertical Slice

**Objective:** Prove the path end to end with a small validated dataset: ingestion, database, one search endpoint, one search screen.

**Completion criteria:** A user can search stored players in the browser, and re-running ingestion creates no duplicates.

**Note:** This is a provisional schema and design. Phases 2 and 3 may replace it.

**Dependency:** Phase 1.

---

# 4. Phase 2 — System Architecture and Technical Design

**Objective:** Design the complete application architecture and establish how its components communicate.

### Tasks

1. Identify system components and responsibilities.
2. Define frontend and backend boundaries.
3. Define data ingestion architecture.
4. Design the data-processing pipeline.
5. Establish database interaction patterns.
6. Design the analytics and similarity engine.
7. Define backend interfaces and API contracts.
8. Establish error-handling strategies.
9. Define logging and monitoring requirements.
10. Evaluate technology alternatives and justify selections.
11. Consider security and future extensibility.

### Architecture Areas

- Presentation layer.
- Application and business logic.
- Backend services.
- Data ingestion and processing.
- Database.
- Statistical analytics.
- Similarity and recommendation engine.
- External data provider integration.

### Deliverables

- `docs/engineering/SYSTEM_ARCHITECTURE.md`
- `docs/engineering/TECH_STACK_DECISIONS.md`
- `docs/engineering/DATA_FLOW.md`
- `docs/engineering/API_DESIGN.md`
- `docs/decisions/ADR/`

### Completion Criteria

- Architecture diagram is approved.
- Component responsibilities are defined.
- Data flow is documented.
- Technology decisions are justified.
- Interfaces between major components are understood.
- No major architectural dependency remains unresolved.

**Dependencies:** Phases 0 and 1.

---

# 5. Phase 3 — Database Design and Implementation

**Objective:** Design a reliable relational database capable of supporting player discovery, historical analysis and scouting workflows.

### Learning and Engineering Concepts

- Entity Relationship Diagrams.
- Enhanced Entity Relationship Diagrams.
- Relational modelling.
- Primary and foreign keys.
- Functional dependencies.
- Database normalization.
- First, Second and Third Normal Forms.
- BCNF where appropriate.
- Constraints and referential integrity.
- Indexing.
- SQL queries and optimization.
- Transactions.

### Tasks

1. Identify core entities.
2. Define entity attributes and relationships.
3. Create conceptual ER diagrams.
4. Convert the ER model into relational tables.
5. Identify primary and foreign keys.
6. Analyze functional dependencies.
7. Normalize the schema where appropriate.
8. Identify justified denormalization opportunities.
9. Define constraints and validation rules.
10. Design indexes around expected query patterns.
11. Write representative SQL queries.
12. Implement the initial database.
13. Test data insertion, updates and retrieval.

### Potential Database Entities

These are candidates, not a finalized schema:

- Player.
- Club.
- Position.
- Season.
- Competition.
- Player Season Statistics.
- Historical Performance.
- Data Update Log.

Additional entities will be introduced only when justified by actual requirements and data structure.

### Deliverables

- `docs/database/ER_DIAGRAM.md`
- `docs/database/RELATIONAL_SCHEMA.md`
- `docs/database/NORMALIZATION.md`
- `docs/database/INDEXING_STRATEGY.md`
- `docs/database/SQL_QUERIES.md`
- Database migration scripts.

### Completion Criteria

- ER model represents the required product entities.
- Relational schema is documented.
- Keys and constraints are defined.
- Normalization decisions are justified.
- Historical records can be retained.
- Representative SQL queries work correctly.
- Database integrity tests pass.

**Dependencies:** Phases 1 and 2.

---

# 6. Phase 4 — Data Engineering and Ingestion Pipeline

**Objective:** Build a reliable and repeatable pipeline that collects, validates, transforms and stores player data.

### Learning and Engineering Concepts

- Python programming.
- HTTP requests and API integration.
- JSON processing.
- Pandas and NumPy.
- Data cleaning.
- Data validation.
- ETL architecture.
- Exception handling.
- Logging.
- Idempotency.
- Database transactions.
- Automated scheduling.

### Tasks

1. Implement the approved data-provider integration.
2. Retrieve available player and performance records.
3. Transform raw records into the internal data model.
4. Clean and standardize incoming data.
5. Validate records against defined rules.
6. Handle missing and invalid values.
7. Detect new, updated and removed players.
8. Store historical performance records.
9. Implement safe database updates.
10. Implement error handling and logging.
11. Make ingestion repeatable and idempotent.
12. Add an update scheduling mechanism.
13. Test failure and recovery scenarios.

### Deliverables

- `backend/ingestion/`
- `backend/transformations/`
- `backend/validation/`
- `docs/data/INGESTION_PIPELINE.md`
- `docs/data/VALIDATION_RULES.md`
- Automated ingestion tests.

### Completion Criteria

- Data can be retrieved and processed reliably.
- Valid records are stored correctly.
- Invalid records are handled safely.
- Historical data is preserved.
- Repeated runs do not create unintended duplicates.
- Failed updates preserve the last valid dataset.
- Ingestion execution is logged.

**Dependencies:** Phases 1, 2 and 3.

---

# 7. Phase 5 — Statistical Analysis and Machine Learning

**Objective:** Develop the analytical foundation of PL-Dashboard and implement an explainable player similarity engine.

This phase is particularly important because Similar Player Search is the product's signature feature.

### 7.1 Exploratory Data Analysis

Tasks:

- Understand statistical distributions.
- Identify outliers.
- Examine missing values.
- Study relationships between performance variables.
- Analyze player statistics by position.
- Investigate the influence of playing time.
- Identify redundant or highly correlated features.

Concepts:

- Descriptive statistics.
- Mean, median and standard deviation.
- Percentiles and quantiles.
- Correlation.
- Distribution analysis.
- Outlier detection.

Deliverable: `docs/analytics/EDA_REPORT.md`

### 7.2 Feature Engineering

Tasks:

- Identify suitable player comparison features.
- Calculate per-90 statistics where justified.
- Evaluate normalization strategies.
- Handle missing values.
- Establish positional comparison groups.
- Evaluate feature redundancy.
- Document feature definitions.

Potential techniques:

- Standardization.
- Min-max scaling.
- Robust scaling.
- Position-relative normalization.

No technique will be selected without examining the data and its statistical implications.

Deliverable: `docs/analytics/FEATURE_ENGINEERING.md`

### 7.3 Similarity Model Development

Experiment with suitable methods, potentially including:

- Cosine similarity.
- Euclidean distance.
- Manhattan distance.
- Weighted similarity.
- Hybrid similarity approaches.

Evaluate:

- Positional compatibility.
- Feature relevance.
- Sensitivity to feature weights.
- Robustness to missing values.
- Impact of small sample sizes.
- Recommendation consistency.

The final algorithm will be selected using documented experiments rather than assumptions.

Deliverable: `docs/analytics/SIMILARITY_MODEL.md`

### 7.4 Model Evaluation

Establish a meaningful evaluation framework.

Potential evaluation methods:

- Expert-reviewed player comparisons.
- Position-specific recommendation quality.
- Sensitivity analysis.
- Stability under different feature configurations.
- Qualitative assessment of recommendation usefulness.

A numerical similarity score alone will not be treated as evidence of model quality.

Deliverable: `docs/analytics/MODEL_EVALUATION.md`

### 7.5 Additional Analytics

After the core similarity engine is validated:

- Position-relative percentiles.
- Player performance trends.
- Clustering experiments.
- PCA for dimensionality reduction and visualization.
- Additional statistical visualizations.

Clustering and PCA are optional analytical enhancements, not prerequisites for launching the core scouting workflow.

### Completion Criteria

- Data distributions and limitations are understood.
- Feature engineering is documented.
- At least one baseline similarity approach is evaluated.
- Alternative methods are compared.
- The selected model has documented justification.
- Recommendations are explainable.
- Evaluation results and limitations are recorded.

**Dependencies:** Phases 1, 3 and 4.

---

# 8. Phase 6 — Backend Development

**Objective:** Build the application backend that connects the database, analytics engine and frontend.

### Tasks

1. Establish backend project structure.
2. Configure database connectivity.
3. Implement player retrieval services.
4. Implement player search and filtering.
5. Implement player profile services.
6. Integrate similarity calculations.
7. Implement custom discovery logic.
8. Implement player comparison services.
9. Implement historical performance retrieval.
10. Implement data update status retrieval.
11. Define API request and response schemas.
12. Add input validation.
13. Implement exception handling.
14. Write unit and integration tests.

### Potential API Groups

| API Group | Responsibility |
|---|---|
| Players | Search, list and retrieve players |
| Similarity | Find statistically similar players |
| Discovery | Apply custom recruitment criteria |
| Comparison | Retrieve comparable player statistics |
| Performance | Retrieve historical performance |
| Data Status | Retrieve update status and freshness |

Actual endpoints and request formats will be finalized during API design.

### Deliverables

- Backend application.
- Service and repository layers.
- API documentation.
- Request and response schemas.
- Backend unit tests.
- Backend integration tests.

### Completion Criteria

- Backend services return correct results.
- Database integration works reliably.
- Analytical functionality is accessible through defined interfaces.
- Invalid requests are handled appropriately.
- Automated tests pass.

**Dependencies:** Phases 2, 3, 4 and 5.

---

# 9. Phase 7 — Frontend Development

**Objective:** Build an intuitive scouting interface that makes player discovery and analysis accessible.

### Proposed Technology

- React.
- TypeScript.
- Tailwind CSS.

### Tasks

1. Establish frontend project structure.
2. Define reusable UI components.
3. Design application navigation.
4. Build the player directory.
5. Implement search and filtering interfaces.
6. Build player profile pages.
7. Implement Similar Player Search.
8. Build Custom Player Discovery.
9. Build player comparison interfaces.
10. Build performance visualizations.
11. Implement scouting shortlists.
12. Add loading, empty and error states.
13. Integrate frontend with backend APIs.
14. Implement responsive layouts.
15. Test important user workflows.

### Core Screens

| Screen | Purpose |
|---|---|
| Dashboard | Landing screen: search, filter links, shortlist, data status (FR-70) |
| Player Directory | Search and browse players |
| Player Profile | Individual player intelligence |
| Similar Players | Statistical recommendations |
| Player Discovery | Custom candidate filtering |
| Player Comparison | Side-by-side analysis |
| Performance | Historical trends |
| Shortlists | Saved scouting targets |

### Deliverables

- Functional frontend application.
- Reusable component library.
- Responsive layouts.
- API integration.
- Frontend tests.

### Completion Criteria

- All core scouting workflows are accessible.
- Data is displayed consistently with backend responses.
- Filters and search operate correctly.
- Visualizations represent actual statistical values.
- The interface handles loading, empty and error states.
- Responsive behavior is verified.

**Dependencies:** Phases 2 and 6. Frontend scaffolding and isolated UI work may proceed earlier, but integration depends on stable API contracts.

---

# 10. Phase 8 — Integration and System Testing

**Objective:** Validate the complete application as an integrated product.

### Testing Levels

**Unit Testing**
- Individual functions.
- Statistical calculations.
- Feature transformations.
- Validation rules.
- Business logic.

**Integration Testing**
- Backend and database interaction.
- Ingestion and database updates.
- Backend and analytics integration.
- Frontend and backend communication.

**System Testing**
- End-to-end player discovery.
- Player profile retrieval.
- Similarity recommendations.
- Custom discovery.
- Player comparison.
- Historical performance.
- Shortlist persistence.

**Data Testing**
- Duplicate records.
- Missing values.
- Invalid values.
- Historical consistency.
- Failed ingestion recovery.

**Performance Testing**
- Search response times.
- Database query performance.
- Similarity computation.
- Application behavior under expected usage.

### Deliverables

- `tests/`
- `docs/testing/TEST_PLAN.md`
- `docs/testing/TEST_REPORT.md`
- Bug and issue tracker.

### Completion Criteria

- Critical user workflows pass.
- P0 requirements have corresponding passing tests.
- No unresolved critical data-integrity issues remain.
- Major application errors are resolved.
- Performance meets agreed targets.
- Failed-update recovery is verified.

**Dependencies:** Phases 4, 5, 6 and 7.

---

# 11. Phase 9 — Deployment and Documentation

**Objective:** Prepare PL-Dashboard for real users and make the application maintainable.

### Tasks

1. Select deployment infrastructure.
2. Configure production environment variables.
3. Configure database deployment and persistence.
4. Deploy backend services.
5. Deploy frontend application.
6. Configure secure communication.
7. Configure automated data updates.
8. Establish application logging.
9. Establish basic monitoring.
10. Document deployment procedures.
11. Prepare user-facing documentation.
12. Publish project documentation.

### Documentation

- Project overview.
- Architecture.
- Database design.
- Data pipeline.
- Analytics methodology.
- API documentation.
- Installation instructions.
- Deployment instructions.
- Known limitations.

### Deliverables

- Deployed V1 application.
- Production configuration.
- `README.md`
- `docs/DEPLOYMENT.md`
- `docs/KNOWN_LIMITATIONS.md`

### Completion Criteria

- Application is accessible through its production environment.
- Data updates operate as expected.
- Application configuration is secure.
- Critical functionality works in production.
- Documentation is sufficient for another developer to understand and run the project.

**Dependencies:** Phase 8.

---

# 12. Phase 10 — Product Validation and Future Development

**Objective:** Evaluate the usefulness of PL-Dashboard with actual users and prioritize improvements.

### Tasks

1. Return to earlier interviewees and recruit more independent scouts and analysts.
2. Conduct usability sessions.
3. Observe player discovery workflows.
4. Gather feedback on similarity recommendations.
5. Evaluate whether statistical explanations are useful.
6. Identify confusing or unnecessary interface elements.
7. Prioritize improvements.
8. Review analytical performance.
9. Plan subsequent releases.

### Potential Future Features

- User accounts.
- Cloud-synchronized shortlists.
- Personal scouting notes.
- Multi-league support.
- Advanced player profiling.
- Tactical and role-based analysis with suitable data.
- Squad gap analysis.
- Recruitment recommendations.
- Advanced analytical models.
- AI-assisted scouting reports.

### Completion Criteria

- Feedback is collected from relevant users.
- Core workflows are evaluated.
- Product limitations are documented.
- Future priorities are based on evidence.

---

# 13. Milestone and Dependency Summary

| Milestone | Completion Condition |
|---|---|
| M0 — Product Defined | PRD and requirements approved |
| M1 — Data Understood | Data audit completed |
| M1A: Thin Slice | One search flow works end to end |
| M2 — Architecture Approved | System design documented |
| M3 — Database Ready | Schema implemented and tested |
| M4 — Data Pipeline Ready | Reliable ingestion operational |
| M5 — Analytics Validated | Similarity methodology evaluated |
| M6 — Backend Ready | Core application services operational |
| M7 — Frontend Ready | Core scouting workflows implemented |
| M8 — System Validated | Integration and acceptance tests pass |
| M9 — V1 Released | Application deployed and documented |
| M10 — Product Validated | Real-user feedback collected |

## 13.1 Dependency Flow

The primary development sequence is:

Product Definition → Data Research → System Architecture → Database Design → Data Engineering → Analytics and ML → Backend → Frontend Integration → Testing → Deployment → Product Validation.

Some work may overlap when interfaces and dependencies are sufficiently stable.

For example:
- UI wireframes can be developed while database design is underway.
- Frontend components can be developed against approved API contracts.
- Unit tests can be written alongside implementation.
- Documentation should be updated throughout development rather than postponed until release.

## 13.2 Requirement Coverage by Phase

This table shows where each P0 requirement is built or verified. A requirement may appear in more than one phase.

| Requirements | Phase or milestone |
|---|---|
| FR-66, NFR-08, NFR-15 to NFR-18, NFR-32, NFR-33, NFR-35 | Phase 2 — System Architecture and Technical Design |
| FR-46, FR-61, FR-62, NFR-09 to NFR-14 | Phase 3 — Database Design and Implementation |
| FR-45, FR-46, FR-50, FR-57 to FR-66, FR-68 (recording), FR-69, NFR-05 to NFR-08, NFR-14, NFR-40 | Phase 4 — Data Engineering and Ingestion Pipeline |
| FR-16, FR-20 to FR-26, FR-28 to FR-30, FR-67, NFR-27 to NFR-31 | Phase 5 — Statistical Analysis and Machine Learning |
| FR-01 to FR-16, FR-18 to FR-26, FR-28 to FR-40, FR-44, FR-49, FR-68 (status retrieval), FR-71 | Phase 6 — Backend Development |
| FR-01 to FR-16, FR-18 to FR-26, FR-28 to FR-40, FR-44, FR-49, FR-51 to FR-55, FR-68 (display), FR-70, FR-71, NFR-22 to NFR-24, NFR-26, NFR-34 | Phase 7 — Frontend Development |
| NFR-01, NFR-02, NFR-39 | Phase 8 — Integration and System Testing |
| FR-65, NFR-32, NFR-33, NFR-38, NFR-40 | Phase 9 — Deployment and Documentation |
| FR-01, FR-02, FR-57, FR-64 | Milestone M1A: Thin Vertical Slice |

Phase 8 verifies all P0 requirements through its completion criteria. This table lists only the requirements that Phase 8 specifically targets.

---

# 14. Development and AI Collaboration Strategy

AI-assisted development tools, including Claude Code, may be used throughout implementation.

However, development must follow an approval-based workflow.

For each major task:

1. Define the objective and relevant requirements.
2. Ask the AI assistant to inspect existing documentation and code.
3. Request an implementation plan.
4. Review architectural and technical decisions.
5. Approve the implementation scope.
6. Implement the smallest useful increment.
7. Run relevant tests.
8. Review the generated changes.
9. Update documentation.
10. Commit the verified changes to version control.

## 14.1 AI Development Constraints

- AI must not independently redefine the product scope.
- AI must not invent data-provider capabilities.
- AI must not introduce unapproved architectural changes.
- AI-generated code must be reviewed and tested.
- Significant dependencies must be justified.
- Important decisions must be documented.
- The developer must understand the code and its behavior.

The objective is to accelerate development while maintaining engineering ownership.

---

# 15. Definition of Done

A feature or development milestone is considered complete only when:

- Its requirements are clearly identified.
- Its implementation satisfies the acceptance criteria.
- Relevant tests have been written and passed.
- Data integrity and error handling have been considered.
- Documentation has been updated.
- Changes have been reviewed.
- The implementation is committed to version control.

A feature that merely works in a demonstration is not automatically considered complete.

---

# 16. V1 Release Criteria

PL-Dashboard V1 is ready for release when:

1. All essential P0 requirements are implemented.
2. Player discovery works reliably.
3. Player profiles contain validated information.
4. Similar Player Search produces explainable recommendations.
5. Custom Player Discovery applies eligibility and ranking correctly.
6. Player comparisons work consistently.
7. Historical data is retained where supported.
8. Shortlists persist across browser sessions.
9. Automated data updates are reliable.
10. Critical tests pass.
11. The application is deployed.
12. Documentation and known limitations are available.
13. Data usage and redistribution permissions have been reviewed.

---

# 17. Roadmap Governance

This roadmap is a living document.

It may be updated when:

- New data limitations are discovered.
- Technical feasibility changes.
- User feedback reveals new priorities.
- An architectural decision affects dependencies.
- A feature is found to be unnecessary or too costly.

Changes to the roadmap should be documented with their reasoning.

**The project should optimize for a reliable, useful scouting product rather than completing every proposed feature.**

---

**End of ROADMAP v0.2**