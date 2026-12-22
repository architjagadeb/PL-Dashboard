# ADR-0005: Runtime and deployment — local machine for V1

**Status:** Accepted (2026-12-17)  
**Decision area:** T-12 in `docs/engineering/TECH_STACK_DECISIONS.md`

## Context

- BR-11: V1 is built and run for private, personal use only. FPL data, raw or stored, is not published, shared or deployed publicly.
- The backend and frontend must be deployable independently (NFR-37), and installation must be documented (NFR-38).
- What "deployment" and "V1 release" mean is still open (OQ-10). Triggering and scheduling were open (OQ-02) when this was accepted.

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
- Updates depend on the machine being on: the daily update does not run while it is shut down.

**Update (2026-12-22):** the owner decided to publish the dashboard. `--public` and `scripts/build_site.py` serve it; accounts are ADR-0006. The local setup is unchanged.

**Still open when accepted:** any future hosting (OQ-10). Hosting would revisit ADR-0001 (engine), security and BR-11.

**Update (2026-12-17), OQ-02 resolved:** capture and ingestion run once a day at 06:00 under a macOS launchd user agent, still entirely on the local machine. S1 can still be run by hand. See INGESTION_PIPELINE section 8.
