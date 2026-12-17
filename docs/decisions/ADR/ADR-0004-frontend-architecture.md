# ADR-0004: Frontend architecture and build tooling — React, TypeScript, Tailwind CSS, Vite

**Status:** Accepted (2026-12-17)  
**Decision area:** T-7 in `docs/engineering/TECH_STACK_DECISIONS.md`

## Context

- SYSTEM_ARCHITECTURE defines a separate web client (C9) that talks only to C8, with shortlists kept in the browser (C9a; BR-10, NFR-34).
- PRD section 11 and roadmap phase 7 name React, TypeScript and Tailwind CSS.
- The frontend must hold no secrets (NFR-32) and must be deployable separately from the backend (NFR-37).

## Decision

Build C9 as a **single-page application** using **React**, **TypeScript** and **Tailwind CSS**, built with **Vite** into static files served separately from C8.

**Options considered:**
- A server-rendered meta-framework such as Next.js: rejected, because it adds a second server that overlaps C8.
- Pages rendered by C8: rejected, because it goes against the separate web client.

## Consequences

**Positive:**
- A typed client.
- A static build with no server of its own.
- A clean boundary with C8.
- Matches the PRD direction.

**Negative:**
- Two languages and two toolchains across the project.

**Not decided here:** routing, state management, data-fetching and charting libraries (Phase 7); and the linting tool.

**Update (2026-12-17), OQ-11 resolved:** none of the prototype's `web-react/` code is reused. The V1 frontend is built fresh; the prototype was removed from the repository and may be consulted for historical reference only.
