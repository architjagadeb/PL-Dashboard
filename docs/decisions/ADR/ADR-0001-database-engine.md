# ADR-0001: Database engine — SQLite for V1

**Status:** Accepted (2026-12-17)  
**Decision area:** T-2 in `docs/engineering/TECH_STACK_DECISIONS.md`

## Context

- The store of record (C4) must commit one ingestion run atomically, with full rollback (SYSTEM_ARCHITECTURE 10 and 13; NFR-05, NFR-07, FR-63).
- Readers must only see committed data (DATA_FLOW 9.1), and only one ingestion may run at a time (DATA_FLOW 5.1, I-3).
- Primary and foreign keys must be enforced (NFR-10).
- V1 is for private, personal use only (BR-11): one user, about 700 players and about 10,000 match rows per season.
- The PRD calls for a relational database.

## Decision

Use **SQLite** as the C4 engine for V1.

**Options considered:**
- PostgreSQL: rejected for V1, because it means running a server and raises hosting questions early (OQ-10).
- DuckDB: rejected, because it is built for analysis rather than frequent transactional updates.

## Consequences

**Positive:**
- No server to run.
- Atomic transactions, including schema changes.
- A single writer at a time, which fits I-3.
- In WAL mode, readers can keep reading committed data during a write.
- A local file keeps FPL data private.

**Negative, and what must be handled:**
- Foreign keys are off by default, so every connection must enable them.
- Types are loose unless tables are declared `STRICT` (Phase 3 decides).
- `ALTER TABLE` is limited, so some changes need table rebuilds.

**PostgreSQL later:** it may be considered if OQ-10 leads to hosting or several users. **Moving would not be trivial.** SQL dialects, transaction behaviour, migrations and data transfer would all need work. Keeping SQL inside C4 limits how much code is affected.
