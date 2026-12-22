# ADR-0006: Accounts for scout mode, with Supabase

**Status:** Accepted (2026-12-22, owner). Replaces BR-10 and NFR-34 for the public site.

## Context

The dashboard is going public (`backend/api/public.py`, `scripts/build_site.py`). V1 had no accounts, and a shortlist
lived in one browser. The owner chose: fan mode stays open, scout mode needs a free account, and the shortlist
belongs to the account.

## Decision

- **Supabase** runs sign-in (Google, X, email link, password) and stores the shortlist. Our API stores nothing about users.
- **The website talks to Supabase directly** with the browser-safe key. The protection is the database's row-level
  security (`supabase/migrations`), checked by `supabase/checks/shortlist_rules.sql`.
- **Our API checks the access token** (`backend/api/account.py`) for the map, trends and forecast data: ES256 only, with
  issuer, audience and expiry. Those answers are `private, no-store`, so a shared cache never holds them.
- **No secret key is used anywhere.** Account deletion is a database function that can only delete its caller.
- **Without settings, accounts are off** and everything is open, as on the owner's computer. `scripts/build_site.py` stops
  without them, so a public site is never open by accident.

## Consequences

- Percentiles and the extra filters use data that the open fan pages also use. Their pages are locked; those figures are not secret.
- We hold email addresses. `/privacy` says what is kept, and `/account` deletes it.
- Email and password sign-in need an email sender and a Turnstile key first. `VITE_SIGN_IN_METHODS` decides which methods show.
- Supabase's free plan pauses a project after about 7 quiet days. Sign-in then stops; fan pages do not.
- A token stays valid until it expires (an hour by default), even after the account is deleted.
