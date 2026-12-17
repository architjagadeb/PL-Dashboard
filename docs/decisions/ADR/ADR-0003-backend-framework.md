# ADR-0003: Backend framework — FastAPI

**Status:** Accepted (2026-12-17)  
**Decision area:** T-4 in `docs/engineering/TECH_STACK_DECISIONS.md`

## Context

- C8 serves the separate web client (C9) over an API.
- The architecture needs clear, testable boundaries (NFR-15, NFR-16, NFR-17), and the backend must be deployable independently (NFR-37).
- V1 has no user authentication (BR-10).
- The backend language is Python (T-1).

## Decision

Use **FastAPI** for C8.

**Options considered:**
- Flask: no built-in validation or API description.
- Django: brings an ORM, admin and authentication that V1 does not need, and that would conflict with T-3.

## Consequences

**Positive:**
- Typed request and response models.
- An OpenAPI description generated from the code, which supports API_DESIGN.md and the frontend.
- Lightweight, with a built-in test client.

**Negative:**
- A dependency on Pydantic.
- Its async model has to be understood. Sync handlers are also supported; the choice is left to Phase 6.

**Boundary:** FastAPI is imported only by C8. Endpoints, payloads and error formats are defined in API_DESIGN.md, not here.
