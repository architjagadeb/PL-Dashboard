# PL-Dashboard web: design direction

**Status:** approved with the recommended decisions (2026-12-18): dark only, Geist, no GSAP, lookup endpoint
before the shortlist, text-morph kept. Steps 0 to 7 implemented (2026-12-18). Produced with the Hallmark skill
(app-screen scope, theme Vantage, dealt 2/3, seed `premium-professional-football-scouting-4e76·3a457f35·2026-12-18·r0`).

A private, local scouting workspace. It should feel like an instrument: quiet, exact, fast to read, and
honest about what the numbers can and cannot say. It is not a SaaS admin template and not an FPL game screen.

---

## 1. Principles

1. **The data is the interface.** Tables before cards, figures before decoration, one idea per screen.
2. **Only what the API returns.** No ratings, scores out of 100, roles, form arrows, percentiles, photos or
   crests. Where the API says a value is missing, not recorded or undefined, the screen says so in words.
3. **Descriptive, not evaluative.** Nothing on any screen declares one player better than another.
4. **Limits are part of the result.** Confidence, abstentions, minutes and missing data are shown next to the
   thing they qualify, never hidden behind a tooltip only.
5. **Speed.** Every action is at most one click from where the scout is; state lives in the URL.

## 2. Pre-flight (what exists and is kept)

| Found | Where | Decision |
|---|---|---|
| React 19, TypeScript 7, Vite 8, React Router 8, TanStack Query 5 | `package.json` | Keep |
| Tailwind 4 with shadcn `radix-nova` tokens (`--background`, `--primary`, …) mapped in `@theme inline` | `src/index.css` | Keep the token **names**; replace the **values** (section 4) |
| Geist Variable | `@fontsource-variable/geist` | Keep (no new font dependency) |
| Lucide icons | `lucide-react` | Keep; icons only beside a word, never alone as meaning |
| text-morph component | `src/components/ui/text-morph.tsx` | Keep on the home heading only; static under reduced motion |
| Typed API client, hooks, routes | `src/api/*`, `src/App.tsx` | Keep unchanged |
| Motion library | none (`tw-animate-css` only) | GSAP is **not** added without approval (section 9) |

Hallmark baseline (static lint, `--scope app`): 34 FAIL, 59 REFLEX, 1 WARN, all from shadcn defaults: raw
zero-chroma colours and an unused `.dark` block, `transition-all` on the button, no reduced-motion variant,
no stamp, unthemed selection and scrollbar. Step 0 of the plan clears them.

## 3. Direction

**Theme: Vantage, steel colourway, Restrained posture**, borrowed for its palette, radius and surfaces only
(app screens never take a theme's layout or ornament).

- A blue-black working ground, pale steel ink, hairline rules.
- **One lime signal for "found" and "act":** the primary action, the current selection, the focused field,
  the row a scout is inspecting. Lime never colours a statistic, a heading, or a comparison cell, so it can
  never read as "this player wins".
- Flat depth: no shadows, no gradients, no glow. Corner-tick frames are reserved for the signature (below).
- Dark only in V1. A light colourway can be derived later (`dark-mode.md`) if the owner wants one.

**Signature: the match ledger.** The Similar players tab, set as a ruled ledger: each candidate with its
distance drawn as a measured bar, its plain-language "matches on / differs on" lines, and on expansion the
per-feature shares of the difference beside both players' per-90 values. It is the one object this tool is
known by, and it shows the model's limits in the same frame as its answer.

## 4. Tokens

All colour goes through tokens. Values are Vantage's, written onto the existing shadcn names so every shadcn
component inherits them. The `.dark` block is removed (single theme).

| shadcn token | Role | Value |
|---|---|---|
| `--background` | paper | `oklch(13.5% 0.012 235)` |
| `--card`, `--popover` | paper-2 (panels, menus, input wells) | `oklch(17% 0.014 235)` |
| `--muted`, `--secondary`, `--accent` | paper-3 (hover rows, selected chips) | `oklch(21% 0.016 235)` |
| `--foreground`, `--card-foreground`, `--popover-foreground` | ink | `oklch(95% 0.006 230)` |
| `--ink-2` (new) | secondary ink, body copy | `oklch(82% 0.012 230)` |
| `--muted-foreground` | muted (labels, units, captions) | `oklch(66% 0.016 230)` |
| `--border` | rule | `oklch(27% 0.014 235)` |
| `--input` | rule-2 (input frames, secondary buttons) | `oklch(50% 0.018 235)`: lighter than Vantage's 34% so field edges reach 3:1 on paper and panels |
| `--primary`, `--ring` | lime signal, focus | `oklch(89% 0.19 126)` |
| `--primary-hi` (new) | lime hover | `oklch(93% 0.17 126)` |
| `--primary-foreground` | ink on lime | `oklch(19% 0.04 126)` |
| `--destructive` | errors (always with words and an icon) | `oklch(72% 0.15 25)` |
| `--bar` (new) | neutral data bars | `oklch(70% 0.04 232)` |
| `--radius` | panels, inputs, tables | `4px` (pills for buttons and chips) |

Contrast (measured, WCAG 2): ink 15.3 to 17.3:1, ink-2 10.2 to 11.5:1, muted 5.7 to 6.5:1 and errors 6.7 to 7.6:1
on every surface; ink on lime 13.8:1; lime focus ring 15:1 on paper; input frames 3.2 to 3.35:1.

**Type** (Geist, one family, two weights: 400 and 600; `tabular-nums` on every figure):

| Role | Size / line-height | Weight | Use |
|---|---|---|---|
| Display | 40 / 1.05, tracking -0.03em | 400 | Home heading only |
| Page title | 28 / 1.15, tracking -0.02em | 600 | Player name, page names |
| Section | 19 / 1.3 | 600 | Stat groups, panel titles |
| Body, table cells | 16 / 1.5 | 400 | Everything readable |
| Label, caption, table head | 14 / 1.4 | 400, muted | Sentence case, never tracked capitals |
| Unit | 0.8em after a thin space, muted | 400 | `596 min`, `0.45 per 90` |

**Spacing:** Tailwind's 4px scale. Container capped at 1280px, centred, 32px gutters (24px under 60rem).
Controls 36px tall with a 44px hit area; one button size in tables (32px), one elsewhere (36px).

**Motion tokens:** `--dur-micro 120ms` (press, colour), `--dur-short 220ms` (hover, menus, tabs),
`--dur-long 420ms` (drawers, expanding rows); `--ease-out cubic-bezier(.2,.8,.2,1)`, `--ease-in`
`cubic-bezier(.4,0,1,1)`, `--ease-in-out cubic-bezier(.6,0,.2,1)`. Only `transform` and `opacity` animate.

**Browser surfaces:** `::selection` in paper-3 with ink, `scrollbar-color` rule-2 on paper, lime caret,
`overflow-x: clip` on `html` and `body`.

## 5. Shared components

| Component | Behaviour |
|---|---|
| **Top bar** (56px, sticky) | Wordmark `PL-Dashboard` (links home), nav `Players`, `Compare`, `Shortlist` with counts as words (`Shortlist, 3`), global search on the right (`/` focuses it). The current section is ink on paper-3, never a lime fill. |
| **Data line** | Under the top bar, right-aligned, muted: `Data to gameweek 15 of 2026/27, updated 17 Dec 2026`, from any response's `meta` (no new endpoint). |
| **Stat value** | One renderer for every `StatValue`: recorded figures in tabular numerals with their unit; otherwise a short drawn rule (no figure) with the reason in text for screen readers and a tooltip (`Missing`, `Not recorded this season`, `No minutes played`). A recorded 0 shows `0`. |
| **Notice** | A ruled line with an info icon and one sentence; never a coloured box. Limitation notices sit directly above the thing they qualify. |
| **Flag** | Comparability and status words (`No longer listed`, `Under 900 minutes`, `Different positions`) as quiet text tags on paper-3; never a coloured dot. |
| **Player cell** | Display name (ink, links to the profile), club short name and position (muted) on the same line; an inactive player adds the `No longer listed` flag. |
| **Row actions** | `Compare` and `Shortlist` as quiet icon-and-label toggles, always visible (nothing hidden behind hover), announcing their pressed state. |
| **Compare tray** | Docked to the bottom when 1 to 4 players are chosen: their names as removable chips and one primary `Compare` button (disabled with a reason until 2). Kept in the URL and session storage. |
| **States** | Every data region draws four states: loading (skeleton rows in the table's shape), empty (what belongs here and the one action that fills it), error (`ApiError` message plus `Try again`; a network error says to start the API), full. |
| **Tabs** | Standard underline tabs, the active one ink with a 2px lime underline; each tab is a URL. |

## 6. Screens

### Home (`/`)
- The display heading with the text-morph phrase, one sentence, and a large search field (the primary action).
- Position shortcuts (Goalkeepers, Defenders, Midfielders, Forwards) linking to the filtered directory.
- Shortlist preview: up to five saved players as player cells, or the empty state with one sentence on how to
  save a player.
- No stat tiles, no "top performers", no charts: the API has nothing that ranks players, and the home page
  must not imply one.

### Player directory (`/players`)
- **Filter bar** above the table: name search, position as four toggle chips, club as a searchable multi-select
  (from `/reference`), and a `Include players no longer listed` switch. Active filters repeat as removable chips
  with `Clear all` (FR-71). All filters are URL parameters.
- **Table:** player (name, club, position), age, minutes (right-aligned, tabular), status flag, row actions.
  Order is by name, as the API returns it; no sort controls until the API supports sorting.
- **Paging:** `Showing 1 to 50 of 577` with previous and next; page in the URL.
- **States:** skeleton rows; empty (`No players match these filters` with `Clear all`); error.

### Player profile (`/players/:id`)
- **Header:** name as the page title, full name, club, position, age, minutes, appearances; actions
  `Add to compare` (secondary) and `Shortlist` (secondary). The page's one primary is none: the tabs are the task.
- **Tabs:** `Season statistics` and `Similar players` (`/players/:id/similar`).
- **Notices** above the statistics: low minutes, no minutes, missing values, not recorded, no longer listed,
  percentiles not yet available.
- **Statistics:** grouped tables (playing time; attacking; defending; goalkeeping; discipline; FPL scoring
  indices, last, with the note that these are game-scoring measures, not match statistics). Columns:
  statistic, season total, per 90. All 26 statistics shown; grouping is presentation only.

### Similar players tab: the match ledger
- **Frame** (corner ticks, the only ones in the product): query player, `Experimental configuration`, the
  confidence in words (`Normal confidence` or `Low confidence`, with every reason listed under it), and the pool
  in one sentence (`Compared with 54 midfielders with at least 900 minutes, on 7 statistics`).
- **Permanent notice:** statistical resemblance only, not role, tactical fit or quality; the score is a
  distance, lower is closer.
- **Ledger rows:** rank, player cell, minutes, flags (`Under 900 minutes`, `No longer listed`), and the distance:
  the figure plus a neutral bar from zero, scaled to the largest distance in the list, labelled
  `Distance, lower is closer`. Lime marks only the row being inspected.
- **Expanded row:** the `Matches on` and `Differs on` sentences, then one horizontal bar per feature showing its
  share of the difference (neutral bars, shares written as percentages that sum to 100), with both players'
  per-90 values beside each bar. Actions: open the profile, add to compare, shortlist.
- **Abstained:** the frame holds the reason in plain words (for example the minutes threshold) and two actions,
  `View season statistics` and `Compare manually`. No empty table.
- `Show more` raises `limit` (up to 50) in the URL.

### Compare (`/compare?ids=a,b,c`)
- **Players row:** up to four player cells as column heads, each removable, plus `Add player` (search popover)
  while fewer than four.
- **Flags** above the table as plain sentences (different positions, low or no minutes, no longer listed).
- **Toggle:** `Per 90` or `Season total` (segmented control, in the URL).
- **Table:** statistic rows grouped as on the profile, one column per player, the statistic column pinned.
  Each cell shows its value and, optionally, a thin neutral bar for its size relative to the largest value in
  that row. The bars never use lime, never mark a maximum, and are absent where any value in the row is
  unavailable. No sorting by values, no totals, no "advantages" column.
- **Notices:** the descriptive notice, unavailable values, percentiles not available.

### Shortlist (`/shortlist`)
- Saved players in the browser only (FR-54, NFR-34), shown as the directory's table with `Remove` and a checkbox
  to send 2 to 4 to Compare. Removing offers `Undo` for a few seconds.
- Current names, clubs and status need the lookup endpoint (`GET /api/v1/lookup/players`, API_DESIGN 5.5), the
  approved choice; until it exists this page is not built.

## 7. Responsive (desktop first)

- Designed at 1280 and 1440; capped container, so 1920 only widens the gutters.
- Under 60rem: nav links move into a menu; the directory filter bar becomes a `Filters` disclosure; tables keep
  the player column pinned and scroll sideways; the match-ledger frame stacks above the rows; the compare tray
  becomes a `Compare (n)` button. Body text never drops under 16px.

### Verification (step 7)

- Narrow layouts are built with `max-[60rem]` variants: the section links move into a Menu popover, the
  directory filters collapse behind a Filters button, the directory and shortlist pin the player column
  while the table scrolls sideways, the match ledger stacks each row onto three lines, and the compare
  tray drops the name chips.
- Not yet verified in a rendered browser: Hallmark's render tier needs `puppeteer-core`, which is not
  installed. When it is, run it only against an API serving the synthetic test database (BR-11).

## 8. Accessibility

Keyboard reachable everywhere, visible `:focus-visible` rings (lime, instant), skip link to main content,
headings in order, tables with real `<th scope>`, bars with text equivalents, no information by colour alone,
44px hit areas, `prefers-reduced-motion` honoured by every transition and by text-morph.

`src/test/a11y.test.tsx` checks every screen for one `h1`, no skipped heading levels, a name on every link,
button and field, a caption on every table and unique IDs; it also checks focus moves to the main region
on a new page (not on a tab or filter change).

## 9. Motion and GSAP

Hallmark's rule for app screens: **motion is state, never decoration.** CSS transitions on the motion tokens
cover almost everything: hover and press colours (micro), tabs and menus (short), expanding ledger rows and
the compare tray (long, transform and opacity only).

GSAP is not installed and adding it is a dependency decision for the owner. If approved, it has two honest jobs:

1. **Flip** a chosen player from a row into the compare tray, so the scout sees where it went (220ms).
2. **Flip** ledger rows when one expands, so the rows below move instead of jumping, without animating height.

Under `prefers-reduced-motion: reduce` (via `gsap.matchMedia`), both become instant state changes. No scroll
choreography, no page-load reveals, no number counters, no animated charts. The text-morph heading shows its
first phrase still under reduced motion.

Recommendation: build without GSAP; add it only if the CSS versions of these two moments feel abrupt in use.

## 10. Implementation plan

| Step | Scope | Files |
|---|---|---|
| 0 | Tokens and base: Vantage values on the shadcn names, remove `.dark`, motion tokens, selection and scrollbar, `overflow-x: clip`, Hallmark stamp; fix `transition-all` and reduced motion in `button.tsx`; restyle the top bar and add the data line; text-morph static under reduced motion | `src/index.css`, `src/components/ui/button.tsx`, `src/components/layout/AppShell.tsx`, `src/pages/Home.tsx` |
| 1 | Shared components: StatValue, Notice, Flag, PlayerCell, RowActions, state components, compare tray state | `src/components/*` |
| 2 | Player directory | `src/pages/Players.tsx`, `src/api` (reference call) |
| 3 | Player profile and statistics groups | `src/pages/Player.tsx` |
| 4 | Similar players tab (the match ledger) | `src/pages/PlayerSimilar.tsx` |
| 5 | Compare | `src/pages/Compare.tsx` |
| 6 | Shortlist (after the lookup endpoint) and the home shortlist preview | `src/pages/Shortlist.tsx`, `src/pages/Home.tsx` |
| 7 | Under-60rem layouts, accessibility pass, Hallmark sweep | all |

Each step: Vitest tests with mocked API data (no real data), type-check, build, and Hallmark's static lint
(`sloplint --scope app`). Hallmark's render checks take screenshots; to respect BR-11 they run only against the
API serving the synthetic test database, never the real one, and the screenshots are not kept.

## 11. Decisions for the owner

1. Dark-only V1 in the Vantage palette (recommended), or a light theme first?
2. Keep Geist (recommended, no new dependency), or add Vantage's own face, Geologica?
3. GSAP: not now (recommended), or approve it for the two Flip moments?
4. Shortlist: build the small lookup endpoint before step 6 (the approved choice)?
5. Keep the text-morph heading on Home?
