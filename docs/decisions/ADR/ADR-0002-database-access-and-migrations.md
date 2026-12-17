# ADR-0002: Database access and migrations — standard-library `sqlite3` with explicit SQL migrations

**Status:** Accepted (2026-12-17)  
**Decision area:** T-3 in `docs/engineering/TECH_STACK_DECISIONS.md` (full comparison there)

## Context

- C4 needs explicit control of transactions for atomic ingestion commits (SYSTEM_ARCHITECTURE 10; DATA_FLOW 7) and a reliable way to evolve the schema (Phase 3).
- The engine is SQLite (ADR-0001). There is one writer.
- Moving to PostgreSQL is not planned, and would not be trivial.
- Phase 3's learning goals include SQL, constraints, indexing and transactions.
- The two options compared were:
  - **A:** Python's standard-library `sqlite3` with explicit SQL migrations;
  - **B:** SQLAlchemy Core with Alembic.

## Decision

Use Python's standard-library **`sqlite3`** module, with **explicit, versioned SQL migration files**. This was chosen over SQLAlchemy Core + Alembic.

**Requirements:**
1. **Explicit transaction control.** Ingestion and migrations use explicit `BEGIN` / `COMMIT` / `ROLLBACK`. The module's default implicit transaction handling is never relied on.
2. **Versioned SQL migration files**, applied in order.
3. **A schema-version table** records each applied migration.
4. **Transactional migration execution where supported.** A statement that cannot run inside a transaction (for example, switching foreign-key enforcement on or off for SQLite's table-rebuild procedure) must be declared by its migration and handled explicitly.
5. **A failed migration stops execution** and leaves no partially migrated schema: its transaction is rolled back, its version is not recorded, and no later migration runs.
6. **Explicit foreign-key enforcement** on every connection, checked rather than assumed.
7. **All database access and migration execution stay inside C4.**
8. **Transaction and rollback behaviour is tested**, rather than relying on assumptions about SQLite or `sqlite3` defaults.

**The migration runner is small and specific to this project.** It is not a general-purpose migration framework.

## Consequences

**Positive:**
- No new dependencies.
- Transactions are as explicit as they can be.
- The SQL files are the readable source of truth for the schema.
- Simple to test with temporary databases.
- Matches the Phase 3 goals.

**Negative:**
- We must write and test the migration runner.
- No automatic generation of migrations.
- Table rebuilds for SQLite's `ALTER TABLE` limits are done by hand.
- Row-to-contract mapping is written by hand.
- A move to PostgreSQL would need SQL to be rewritten.

**When to reconsider:** if PostgreSQL is adopted (OQ-10), or if hand-written migrations become a burden.
