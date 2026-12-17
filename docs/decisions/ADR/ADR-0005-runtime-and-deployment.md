# ADR-0005: Runtime and deployment — local machine for V1

**Status:** Accepted (2026-12-17)  
**Decision area:** T-12 in `docs/engineering/TECH_STACK_DECISIONS.md`

## Context

- BR-11: V1 is built and run for private, personal use only. FPL data, raw or stored, is not published, shared or deployed publicly.
- The backend and frontend must be deployable independently (NFR-37), and installation must be documented (NFR-38).
- What "deployment" and "V1 release" mean is still open (OQ-10). Triggering and scheduling are open (OQ-02).

## Decision

Run every V1 component on the **developer's local machine**:
- S1 capture is run by hand;
- C3 ingestion is run as a command;
- C8 runs as a local API process;
- C9 is served locally as a static build.

There is no cloud hosting, no containers and no public deployment.

## Consequences

**Positive:**
- Meets BR-11.
- No hosting cost or operations work.
- The data stays on one machine.

**Negative:**
- The tool is only available on that machine.
- No remote access.
- Updates depend on someone running capture and ingestion (OQ-02).

**Still open:** any future hosting (OQ-10). Hosting would revisit ADR-0001 (engine), security and BR-11. No scheduler is chosen (OQ-02).
