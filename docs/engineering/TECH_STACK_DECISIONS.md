# PL-Dashboard
## Technology Stack Decisions

**Version:** 0.1.2  
**Status:** Draft, for review  
**Related Documents:** SYSTEM_ARCHITECTURE.md, DATA_FLOW.md, PRD.md, REQUIREMENTS.md, ROADMAP.md, DATA_SOURCE_ANALYSIS.md, ADRs in `docs/decisions/ADR/`  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Phase:** 2 — System Architecture and Technical Design (ROADMAP.md section 4)

---

# 1. Purpose and scope

This document records the technologies chosen to build the components in SYSTEM_ARCHITECTURE.md, and why. PRD section 11 lists candidate technologies and says "Final technology choices will be justified during system design." This is that justification.

**It does not decide:**
- the database schema (Phase 3);
- API endpoints, payloads or error formats (API_DESIGN.md);
- the similarity method or any other algorithm (C6);
- a charting library (Phase 7);
- anything that would resolve OQ-02, OQ-03, OQ-04, OQ-08, OQ-10 or OQ-11 (section 5).

**Labels:**

| Label | Meaning |
|---|---|
| **[Approved]** | Decided on 2026-12-17 |
| **[Recommended — awaiting approval]** | A recommendation not yet approved. None remain in v0.1: T-3 and T-5 were approved on 2026-12-17. |
| **[Open: ID]** | Not decided. The ID points to the open question. |
| **[Observed]** | A fact about the existing repository or the local machine |

---

# 2. Decision criteria

Each choice is judged against these criteria. They are all taken from approved documents.

| # | Criterion | Source |
|---|---|---|
| K-1 | One ingestion run is committed atomically, with full rollback on failure | SYSTEM_ARCHITECTURE 10 and 13; DATA_FLOW 7; NFR-05, NFR-07, FR-63 |
| K-2 | Primary-key and foreign-key constraints are enforced | NFR-10, NFR-11 |
| K-3 | Missing, null and zero values stay distinct | NFR-12, BR-06 |
| K-4 | Readers only see the last committed dataset while an ingestion runs | SYSTEM_ARCHITECTURE 5 rule 6; DATA_FLOW 9.1 |
| K-5 | Only one ingestion runs at a time; enforcement is left to implementation | DATA_FLOW 5.1 (I-3) |
| K-6 | Logging still works when the store is unavailable | DATA_FLOW 7.4 (I-4); NFR-08 |
| K-7 | Ingestion, storage, analytics, business logic and presentation are kept separate and can be tested independently | NFR-15, NFR-16, NFR-17 |
| K-8 | Results are reproducible from the same inputs and configuration | NFR-27 |
| K-9 | Secrets are kept out of source control and out of frontend code | NFR-32, NFR-33 |
| K-10 | Private, personal use only. FPL data is not published or deployed publicly. | BR-11 |
| K-11 | The backend can be deployed independently of the frontend | NFR-37 |
| K-12 | Installation and execution are documented and repeatable | NFR-38 |
| K-13 | Indicative performance: search under 1 s, similarity under 3 s (both provisional) | NFR-01, NFR-39 |
| K-14 | Low running and maintenance cost for one developer | Project context (a single-person private project) |
| K-15 | Fits the learning goals in the roadmap (Python data processing; relational modelling, SQL and transactions; React, TypeScript, Tailwind) | ROADMAP phases 3, 4 and 7 |
| K-16 | Consistent with the technical direction in the PRD | PRD 11 |

**Scale [Observed]:** about 700 players a season, about 10,000 match rows for the season so far, and about 15 MB of raw responses per capture run (DATA_SOURCE_ANALYSIS 13). One user. This is small for every option considered here.

**Existing code [Observed]:**
- S1 (`scripts/archive_fpl_raw.py`) uses only the Python standard library. Its tests use `unittest`.
- The local machine has Python 3.14.2 (with SQLite 3.50.4) and Node 24.18.
- The older prototype used Python with pandas, scikit-learn and `sqlite3`, plus `web-react/` (React 19, Vite 8, Tailwind 4, TypeScript). **[Resolved: OQ-11, 2026-12-17]** None of its code is reused in V1; it may be consulted for historical reference only. Its files were removed from the repository; `notebooks/similarity_model.ipynb` is kept temporarily as a historical analytical reference only; it is not approved for code reuse or as an authoritative source for Phase 5.

---

# 3. Decisions

## Summary

| ID | Area | Decision | Status | ADR |
|---|---|---|---|---|
| T-1 | Backend language | Python 3 | **[Approved]** | — |
| T-2 | Store of record (C4) engine | SQLite for V1 | **[Approved]** | ADR-0001 |
| T-3 | Database access and migrations | Standard-library `sqlite3` with explicit, versioned SQL migrations | **[Approved]** | ADR-0002 |
| T-4 | Backend API framework (C8) | FastAPI | **[Approved]** | ADR-0003 |
| T-5 | Contract and validation models | Pydantic where it adds value (API validation first). Each component contract is defined separately; there is no single shared model. | **[Approved]** | — |
| T-6 | Numerical libraries (C5, C6, T1) | NumPy and pandas; SciPy only where required | **[Approved]** | — |
| T-7 | Web client (C9) | React, TypeScript, Tailwind CSS, built with Vite | **[Approved]** | ADR-0004 |
| T-8 | Testing | pytest (existing `unittest` tests still run) and Vitest | **[Approved]** | — |
| T-9 | Logging (S4) | Python standard-library `logging`, structured records to local files | **[Approved]** | — |
| T-10 | Configuration (S3) | TOML files plus environment variables for secrets | **[Approved]**; versioning **[Open: OQ-08]** | — |
| T-11 | Environments and packaging | uv with `pyproject.toml` for Python; npm for the frontend | **[Approved]** | — |
| T-12 | Runtime and deployment | Local machine for V1 | **[Approved]**; future hosting **[Open: OQ-10]** | ADR-0005 |

---

## T-1 Backend language: Python 3 [Approved]

**Applies to:** C1, C3, C4 access, C5, C6, C8, S1, S3, S4, T1.

| Option | For | Against |
|---|---|---|
| **Python 3** | PRD direction; S1 and the Phase 1 analyses are already in Python; strongest data and statistics ecosystem; roadmap phase 4 learning goals | Slower than compiled languages (not significant at this scale, K-13) |
| TypeScript/Node for the backend too | One language across the stack | Weaker numerical ecosystem; would mean rewriting S1; goes against PRD 11 |
| Others (Go, Java, etc.) | Performance and typing | No ecosystem fit; not in the PRD; high learning cost against K-14 |

**Rationale:** K-15 and K-16, plus continuity with S1.

**Left to Phase 4:** the minimum Python version (the `requires-python` setting). [Observed] The local version is 3.14.2.

---

## T-2 Store of record engine: SQLite for V1 [Approved — ADR-0001]

| Option | For | Against |
|---|---|---|
| **SQLite** | Runs in-process, with no server (K-14). Transactions are atomic, and schema changes (DDL) can also be rolled back (K-1). One writer at a time suits K-5. In WAL mode, readers keep seeing the last commit while a write is in progress (K-4). A single local file keeps the data private (K-10). | Foreign keys are **off by default** and must be enabled on every connection [Observed] (K-2). Types are loose unless tables are declared `STRICT`. Limited `ALTER TABLE`. Only one writer at a time (fine here). |
| PostgreSQL | Full SQL and types, concurrency, strong constraints, the standard for hosting | A server to install and run, against K-14; brings hosting questions forward (OQ-10) that V1 doesn't need |
| DuckDB | Excellent for analytical queries | Built for analysis rather than frequent transactional updates; a weaker fit for the store of record |

**Rationale:** SQLite meets K-1, K-4, K-5 and K-10 for one user with no running service. Its weaknesses (foreign keys off by default, loose typing) are configuration and schema concerns that Phase 3 must deal with (section 6).

**PostgreSQL later.** It may be considered if OQ-10 leads to hosting or multiple users. **Moving would not be trivial:**
- SQL dialects differ (types, `STRICT` tables, date and time handling, upserts, `PRAGMA`s);
- transaction and locking behaviour differ;
- migrations would have to be rewritten or translated;
- data would have to be moved and checked.

Keeping SQL inside C4 limits how much code is affected. It does not remove the work.

---

## T-3 Database access and migrations [Approved — ADR-0002]

### Options compared

| Factor | **A. Standard-library `sqlite3` + explicit SQL migrations** | **B. SQLAlchemy Core + Alembic** |
|---|---|---|
| **Dependencies** | None. Already used by the prototype. | Two libraries plus their own concepts (engine, connection, `MetaData`, Alembic environment, revision graph) |
| **Transaction control** | Direct and explicit: open the connection with `autocommit=True` and issue `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` yourself. `BEGIN IMMEDIATE` takes the write lock at the start (useful for K-5). [Observed] DDL inside an explicit transaction rolls back. **Risk:** the module's default transaction mode commits implicitly in some cases, so it must be overridden and tested. | `engine.begin()` gives a clear transaction scope. But SQLAlchemy's SQLite driver has its own documented quirks with SQLite transaction handling and needs configuration to get explicit `BEGIN` behaviour. **This adds a layer to understand rather than removing the underlying issue.** |
| **Migration management** | Numbered `.sql` files applied in order, each in a transaction, with the version recorded (for example, `PRAGMA user_version` or a version table). About 50–100 lines of runner code that **we own and must test**. No automatic generation. | Mature: revision history, upgrade and downgrade, automatic generation of migration drafts. **Batch mode** handles SQLite's limited `ALTER TABLE` by copying the table. |
| **SQLite `ALTER TABLE` limits** | Handled by hand using SQLite's documented table-rebuild procedure | Batch mode does the same rebuild automatically. You still need to check the result. |
| **Maintainability** | The SQL is the source of truth and easy to read in review. Phase 3's schema work (normalisation, constraints, indexes) maps directly to SQL files. | Schema is defined in Python and Alembic files, with SQL generated from them. Two representations to keep in sync. |
| **Query style** | Hand-written SQL with parameters. Mapping rows to the C4 read contract is written by hand. | A query builder lets queries be composed and partly abstracts over SQL dialects |
| **Future PostgreSQL move** | Dialect-specific SQL must be rewritten. Contained within C4. | Somewhat easier: the query builder hides some dialect differences, but migrations written with SQLite batch mode in mind still need work. **Not trivial either way** (T-2). |
| **Testing** | Fast in-memory or temporary-file databases; nothing to mock | The same, plus configuring a test engine and running Alembic in tests |
| **Fit with roadmap learning goals (K-15)** | Strong: Phase 3 explicitly covers SQL, constraints, indexing and transactions | The abstraction hides some of that |
| **Overall complexity for this project** | **Low** | **Moderate** |

### Decision: Option A, standard-library `sqlite3` with explicit SQL migrations

Approved on 2026-12-17, over SQLAlchemy Core + Alembic.

**Why:**
- V1 uses one engine (T-2), one writer (K-5) and a small schema. Option B's main advantage, abstracting over different engines, matters less, especially since a PostgreSQL move is not promised to be trivial.
- Explicit `BEGIN IMMEDIATE … COMMIT` gives the clearest match to the atomic-commit rule (K-1) and to D-5 in DATA_FLOW.
- SQL files are the most direct output of Phase 3's schema work and are easiest to review.
- No new dependencies (K-14).

**What we accept with this choice:**
- We must write, document and test a small migration runner.
- No automatic generation of migrations.
- Table rebuilds are done by hand.
- Row-to-contract mapping in C4 is written by hand.

**Approved requirements (recorded in ADR-0002):**
1. **Explicit transaction control.** Ingestion and migrations use explicit `BEGIN` / `COMMIT` / `ROLLBACK`. The module's default implicit transaction handling is never relied on.
2. **Versioned SQL migration files**, applied in order.
3. **A schema-version table** records each applied migration.
4. **Transactional migration execution where supported.** SQLite can roll back schema changes inside a transaction. A few statements cannot run inside a transaction: for example, switching foreign-key enforcement on or off, which SQLite's table-rebuild procedure needs. A migration that needs one must state this and handle it explicitly.
5. **A failed migration stops execution** and leaves no partially migrated schema: its transaction is rolled back, its version is not recorded, and no later migration runs.
6. **Explicit foreign-key enforcement** on every connection, checked rather than assumed.
7. **All database access and migration execution stay inside C4**, behind its read and write interfaces (SYSTEM_ARCHITECTURE 5).
8. **Transaction and rollback behaviour is tested**, rather than relying on assumptions about SQLite or `sqlite3` defaults.

**Scope of the migration runner:** small and specific to this project. It is **not** a general-purpose migration framework.

**When to reconsider:** if PostgreSQL is adopted (OQ-10), or if the schema changes often enough that hand-written migrations become a burden.

---

## T-4 Backend API framework: FastAPI [Approved — ADR-0003]

**Applies to:** C8.

| Option | For | Against |
|---|---|---|
| **FastAPI** | Typed request and response models; an OpenAPI description generated from the code (useful for API_DESIGN.md and for the frontend); lightweight; good test client | Async model to understand (sync handlers are also supported); depends on Pydantic |
| Flask | Simple and mature | No built-in validation or OpenAPI; these would need plugins |
| Django | Everything included | Its own ORM, admin and authentication, none of which V1 needs; clashes with T-3 and K-14 |

**Rationale:**
- Typed boundaries and a generated API description support NFR-15 and NFR-16, and API_DESIGN.md.
- It doesn't impose an ORM or authentication (BR-10: no user authentication in V1).

**Boundary:** FastAPI is used only in C8. C1, C3, C4, C5 and C6 do not import it (NFR-17, SYSTEM_ARCHITECTURE 5).

**Not decided here:** endpoints, payloads, error format and API versioning (API_DESIGN.md); whether handlers are sync or async (Phase 6).

---

## T-5 Contract and validation models [Approved]

**Approved principles (2026-12-17):**
- Pydantic is used where it adds value, especially for API validation.
- Component contracts are defined independently.
- There is **no single universal model** shared across C1, C3, C5, C6 and C8.

**Representation for each boundary (approved 2026-12-17):**

| Boundary (SYSTEM_ARCHITECTURE 8) | Representation | Why |
|---|---|---|
| C8 ↔ C9: API requests and responses | **Pydantic models, owned by C8** | Validation at the trust boundary; FastAPI generates the OpenAPI description from them |
| Inside C1: archived FPL response shapes | **Pydantic models, private to C1** | Structural and type checking of untrusted provider data (AC-099, AC-100; DATA_FLOW 5.5 "unexpected structure or type"). They never leave C1. |
| C1 → C3: canonical batch | **Immutable data classes, defined by the provider-neutral canonical batch contract** | Already validated data inside the process; keeps C3 independent of provider formats and validation libraries |
| C4 read interface → C5, C8, T1 | **Immutable data classes, owned by C4** | Read-only data; no validation needed on every read |
| C5 → C6: prepared analytical data | **Immutable data classes holding NumPy arrays and metadata, owned by C5** | Numerical data; Pydantic adds overhead without benefit |
| C6 → C8: similarity results | **Immutable data classes, owned by C6** | C8 maps them into its own API models. C6 does not know about the API (SYSTEM_ARCHITECTURE 5). |

**Rules:**
- Each contract is defined once, by its owner, and is versioned with it.
- Mapping between contracts is done explicitly at the boundary, never by sharing a class.
- No unnecessary conversions: a contract is converted only where it crosses a boundary into another owner's contract.
- A missing value is represented explicitly (for example, `None` or a "not recorded" marker), never as 0 (K-3).

**Options considered:**
- **Pydantic everywhere:** simple, but couples every component to Pydantic and invites one shared model. Rejected under the approved principle.
- **No Pydantic:** duplicates FastAPI's built-in validation. Rejected.
- **Per-boundary choice, as above:** approved.

---

## T-6 Numerical libraries: NumPy and pandas; SciPy only where required [Approved]

**Applies to:** C5, C6, T1.

- **NumPy:** numerical arrays for prepared data and calculations.
- **pandas:** tabular transformation for C5 and T1 analyses.
- **SciPy:** only where a needed statistical routine isn't otherwise available (for example, rank correlation for T1's reliability checks).

**Not decided:**
- **scikit-learn**, or any other machine-learning library (listed in PRD 11), is **not adopted here**. It depends on the C6 method decision.
- **No similarity algorithm is chosen** (SYSTEM_ARCHITECTURE 1).

**Reproducibility (K-8):** library versions are pinned in the lockfile (T-11). Analysis configuration is versioned as decided under OQ-08.

---

## T-7 Web client: React, TypeScript, Tailwind CSS and Vite [Approved — ADR-0004]

**Applies to:** C9 and C9a.

| Option | For | Against |
|---|---|---|
| **React + TypeScript + Tailwind, built with Vite** | PRD and roadmap direction; typed client; Vite produces a static bundle served separately from the backend (K-11) | Two languages across the project |
| A server-rendered meta-framework (for example, Next.js) | Routing and server rendering included | Brings its own server and deployment model, overlapping C8; not needed for a private local tool |
| Server-rendered pages from C8 | One deployable | Goes against the approved separate web client and NFR-37 |

**Architecture:** a single-page application that talks only to C8 (SYSTEM_ARCHITECTURE 5 rule 8). Shortlists (C9a) use browser storage (BR-10, NFR-34). The client holds no secrets (NFR-32).

**Not decided here:**
- routing, state management and data-fetching libraries (Phase 7);
- the charting library (Phase 7, NFR-23);
- the linting tool. [Observed, historical] The removed prototype used oxlint; that does not decide it.

---

## T-8 Testing: pytest and Vitest [Approved]

- **pytest** for Python. It runs the existing `unittest` tests (`tests/test_archive_fpl_raw.py`) without changes, which keeps them compatible.
- **Vitest** for the frontend, which fits the Vite build.
- Which test levels to use, coverage targets and end-to-end tests are left to the Phase 8 test strategy.

---

## T-9 Logging: standard-library logging with structured local records [Approved]

**Applies to:** S4.

- Python's `logging`, with one structured record per event (for example, JSON lines) written to local files.
- It does not depend on C4, so it still works when the store is unavailable (K-6, DATA_FLOW 7.4).
- Log files may include player identifiers and values from FPL data, so they stay local and out of git (K-10).

**Not decided here:** retention, rotation and the field list (Phase 4 or later). Any monitoring beyond local logs depends on OQ-10.

---

## T-10 Configuration: TOML plus environment variables [Approved]

**Applies to:** S3.

- **TOML** files hold non-secret configuration: thresholds, metric definitions and paths. Python reads TOML with the standard library.
- **Environment variables** hold secrets and machine-specific values (NFR-33). FPL needs no credentials today, but the rule is set now.
- Secrets never go in the repo or in frontend code (NFR-32).

**[Open: OQ-08]** How analytics configuration is versioned and recorded with results. Choosing TOML as the format does not answer this.

---

## T-11 Environments and packaging: uv and pyproject.toml; npm [Approved]

- **Python:** `pyproject.toml` declares dependencies, and **uv** creates the environment and lockfile (K-8, K-12).
- **Frontend:** npm with `package-lock.json`.
- The empty `package-lock.json` the prototype left at the repo root was removed with OQ-11 (2026-12-17). The frontend's lockfile will live with the frontend (Phase 7).

---

## T-12 Runtime and deployment: local machine for V1 [Approved — ADR-0005]

- In V1, every component runs on the developer's own machine:
  - S1 capture is run by hand;
  - C3 ingestion is run as a command;
  - C8 runs as a local API process;
  - C9 is served locally.
- No cloud, containers or public hosting (K-10, BR-11).
- The backend and frontend are separate processes (K-11).
- **[Open: OQ-10]** What "deployment" and "V1 release" mean under BR-11, and any future hosting.
- **Resolved (2026-12-17): OQ-02.** A macOS launchd user agent runs capture (S1, unchanged), then ingestion of the run it wrote, once a day at 06:00 (INGESTION_PIPELINE section 8).

---

# 4. Effect on approved architecture rules

| Architecture rule | How the stack supports it |
|---|---|
| One atomic commit per ingestion (SYSTEM_ARCHITECTURE 10) | SQLite transactions with explicit control (T-2, T-3) |
| Readers see only committed data (DATA_FLOW D-5) | SQLite isolation. WAL mode is the recommended setting (Phase 3 or 4). |
| One ingestion at a time (I-3) | **Enforcement is left to implementation.** SQLite's single-writer lock (`BEGIN IMMEDIATE`) is one available mechanism. It is not chosen here. |
| S4 is the fallback when C4 is unavailable (I-4) | Logging is independent of the store (T-9) |
| C6 neither queries the database nor knows provider formats | T-5 contracts; NumPy and pandas only in C5 and C6 (T-6) |
| C9 talks only to C8 | Separate single-page app (T-7) and API (T-4) |
| Provider formats stay inside C1 | C1-private Pydantic models (T-5) |

---

# 5. Open questions carried forward (not resolved here)

| ID | Question | How this document relates to it |
|---|---|---|
| OQ-02 | Triggering and scheduling | **Resolved (2026-12-17):** macOS launchd, daily at 06:00, capture then ingest, on the local machine (T-12) |
| OQ-03 | Precomputed vs on-request similarity | The stack supports either. Not decided. |
| OQ-04 | Corrections and re-ingestion | No effect on the technology choice. Remains open. |
| OQ-08 | Versioning analytics configuration | TOML is the format only (T-10). Versioning remains open. |
| OQ-10 | Meaning of deployment and release; future hosting | V1 is local (T-12). Hosting and any PostgreSQL move remain open (T-2). |
| OQ-11 | Reuse of prototype code | **Resolved (2026-12-17): no reuse.** Historical reference only; prototype files removed (the similarity notebook kept temporarily, not authoritative) |

Also not decided here: the database schema (Phase 3), API endpoints (API_DESIGN.md), the similarity algorithm and scikit-learn (T-6), the charting library (Phase 7), the minimum Python version (T-1), and the WAL setting (section 4).

---

# 6. Requirements on later phases

| Requirement | Phase | Source |
|---|---|---|
| Enable SQLite foreign keys on every connection, and test that they are on | Phase 3 and 4 | T-2, K-2 |
| Decide whether to use `STRICT` tables, and how to represent missing vs zero vs not recorded | Phase 3 | T-2, K-3 |
| Use explicit transactions for ingestion; never rely on the module's implicit transaction handling | Phase 4 | T-3 |
| Keep the migration runner small and project-specific: versioned SQL files, a schema-version table, transactional execution where supported, stop on failure with no partial schema | Phase 3 | T-3 |
| Test transaction, rollback and foreign-key behaviour, and the migration runner's failure handling | Phase 3 and 4 | T-3 |
| Define each component contract with its owner and map explicitly at boundaries; no shared universal model | Phase 4–6 | T-5 |
| Keep all SQL inside C4 | Phase 3 and 4 | T-2, T-3 |
| Keep FastAPI and Pydantic API models inside C8 | Phase 6 | T-4, T-5 |
| Pin dependencies in lockfiles | Phase 4 and 7 | T-11, K-8 |
| Keep logs and the database file out of git | Phase 4 | T-9, K-10 |

---

# 7. ADR index

ADRs are written only for major architectural decisions. Library choices are recorded in this document only.

| ADR | Title | Status | Decision area |
|---|---|---|---|
| [ADR-0001](../decisions/ADR/ADR-0001-database-engine.md) | Database engine: SQLite for V1 | Accepted | T-2 |
| [ADR-0002](../decisions/ADR/ADR-0002-database-access-and-migrations.md) | Database access and migrations: standard-library `sqlite3` with explicit SQL migrations | Accepted | T-3 |
| [ADR-0003](../decisions/ADR/ADR-0003-backend-framework.md) | Backend framework: FastAPI | Accepted | T-4 |
| [ADR-0004](../decisions/ADR/ADR-0004-frontend-architecture.md) | Frontend architecture and build tooling: React, TypeScript, Tailwind CSS, Vite | Accepted | T-7 |
| [ADR-0005](../decisions/ADR/ADR-0005-runtime-and-deployment.md) | Runtime and deployment: local machine for V1 | Accepted | T-12 |

---

# 8. Traceability

| Decision | Requirements and architecture |
|---|---|
| T-1 | PRD 11; NFR-15, NFR-16 |
| T-2 | NFR-05, NFR-07, NFR-10, NFR-11, NFR-14, FR-63, BR-11; SYSTEM_ARCHITECTURE 10 and 13; DATA_FLOW 5.1, 7 |
| T-3 | NFR-05, NFR-10, NFR-14, NFR-16, FR-63, FR-64; SYSTEM_ARCHITECTURE 10; DATA_FLOW 7 |
| T-4 | NFR-15, NFR-16, NFR-17, NFR-37, BR-10; SYSTEM_ARCHITECTURE 5 |
| T-5 | NFR-12, NFR-15, NFR-17, NFR-19, AC-099, AC-100, AC-110, AC-111, BR-06; SYSTEM_ARCHITECTURE 5 and 8 |
| T-6 | NFR-03, NFR-27, NFR-28, FR-67, AC-121 |
| T-7 | PRD 11; NFR-22–NFR-26, NFR-32, NFR-34, NFR-36, NFR-37, BR-10 |
| T-8 | NFR-16, NFR-38 |
| T-9 | NFR-08, FR-62, AC-104, AC-109; DATA_FLOW 7.4 |
| T-10 | NFR-27, NFR-32, NFR-33 |
| T-11 | NFR-27, NFR-38 |
| T-12 | BR-11, NFR-37, NFR-38 |

---

# 9. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First draft. T-1, T-2, T-4, T-6 to T-12 approved; T-3 and T-5 recommended. Five ADRs created. |
| 0.1 | 2026-12-17 | T-3 (standard-library `sqlite3` with explicit SQL migrations) and T-5 (separate contracts at each boundary) approved. ADR-0002 accepted. |
| 0.1.1 | 2026-12-17 | OQ-02 resolved: launchd schedules the daily update (section 5 and the open-question table) |
| 0.1.2 | 2026-12-17 | OQ-11 resolved: no prototype code reused; prototype files and the empty root `package-lock.json` removed (sections 2, 3, 4 and 5) |

---

**End of TECH_STACK_DECISIONS v0.1.2**
