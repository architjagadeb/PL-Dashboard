# PL-Dashboard web: design direction

**Status:** approved with the recommended decisions (2026-12-18): dark only, Geist, no GSAP, lookup endpoint
before the shortlist, text-morph kept. Steps 0 to 7 implemented (2026-12-18). Redesign phases 0 to 6
(navbar, landing page, profile cards, shared states, match ledger, final pass) implemented 2026-12-18; GSAP and
Hairline were approved for it (sections 9 and 12). Produced with the Hallmark skill
(app-screen scope, theme Vantage, dealt 2/3, seed `premium-professional-football-scouting-4e76·3a457f35·2026-12-18·r0`).

A private, local scouting workspace. It should feel like an instrument: quiet, exact, fast to read, and
honest about what the numbers can and cannot say. It is not a SaaS admin template and not an FPL game screen.

---

## 1. Principles

1. **The data is the interface.** Tables before cards, figures before decoration, one idea per screen.
2. **Only what the API returns.** No overall ratings, scores out of 100, roles, photos or crests.
   Percentiles are shown one statistic at a time on their own tab, never combined (owner decision, 2026-12-22). Where the API says a value is missing, not recorded or undefined, the screen says so in words.
3. **Rank by a named statistic, never overall** (owner decision, 2026-12-22). Leaderboards, sorting and "leads on
   6 of 9 statistics" are welcome, and always say which statistic. Nothing calls one player better than another.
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
| Motion library | GSAP 3 with `@gsap/react` (approved for the redesign) | One shared helper file, `src/lib/motion.ts` (section 9) |
| Line drawings | `@lucasmarkes/hairline` (approved) | Empty states only, loaded on demand (section 12) |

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
| **Navbar** (64px, sticky) | Three columns: wordmark (`PL` under 30rem), centred nav, search and data pill on the right. The bar blurs the page behind it (`bg-background/80 backdrop-blur-md`, the owner's request; Hallmark WARN 29 kept) and gains a hairline once the page scrolls. The current section has a 2px lime underline that slides between links with GSAP (jumps under reduced motion). The shortlist count is a small badge; the link's name is `Shortlist, N saved`. Under 60rem the links move into a sheet menu (radix Dialog, focus trapped, Escape closes, focus returns to the Menu button). |
| **Command search** | The navbar's search is a combobox (`role="combobox"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`). `/` and Cmd/Ctrl+K focus it. After 2 characters and 180ms it lists up to 6 players and an `All results for "q"` option; arrows move, Enter opens, Escape closes. Older requests are aborted. When the API is down the panel says so, with `Try again`. The landing page's `Find similar players` puts it in similar mode: choosing a player opens their similar players. |
| **Data pill** | In the navbar, right: `Gameweek 15 · 18 Dec` as two words, or `API offline`, with the full sentence for screen readers (polite live region). Hidden under 60rem; the sheet menu shows it instead. |
| **Stat value** | One renderer for every `StatValue`: recorded figures in tabular numerals with their unit; otherwise a short drawn rule (no figure) with the reason in text for screen readers and a tooltip (`Missing`, `Not recorded this season`, `No minutes played`). A recorded 0 shows `0`. |
| **Notice** | A ruled line with an info icon and one sentence; never a coloured box. Limitation notices sit directly above the thing they qualify. |
| **Flag** | Comparability and status words (`No longer listed`, `Under 900 minutes`, `Different positions`) as quiet text tags on paper-3; never a coloured dot. |
| **Player cell** | Display name (ink, links to the profile), club short name and position (muted) on the same line; an inactive player adds the `No longer listed` flag. |
| **Row actions** | `Compare` and `Shortlist` as quiet icon-and-label toggles, always visible (nothing hidden behind hover). Each is named by its visible word plus the player (`Compare Abbot`, `Shortlist Abbot`), a name that never changes; `aria-pressed` says whether it is on (WCAG 2.5.3, label in name). The profile's sticky action bar uses the same toggles (icons only under 48rem). |
| **Compare tray** | Docked to the bottom when 1 to 4 players are chosen: their names as removable chips and one primary `Compare` button (disabled with a reason until 2). Kept in the URL and session storage. |
| **States** | Every data region draws four states, all from `src/components/scout/states.tsx`. **Loading:** skeletons in the shape of what loads (`LoadingRows` for tables, `LoadingProfile` for the player page, `LoadingCards` for card grids), announced once; the pulse stops under reduced motion. **Empty:** `EmptyState`, a centred card with a Hairline line drawing (or a Lucide icon in a soft circle), a title at the heading level the page needs, one line, and the one primary action that fills the area. **Error:** `ErrorState`, the same card with an icon in a soft circle (an unplugged cable when the API is offline), the `ApiError` message, and `Try again` as the primary action. **Full.** |
| **Count-up** | `StatValueText animate` counts a recorded figure up from 0 once on mount (profile per-90 values, the landing data strip). Zeros and missing values are drawn final at once. |
| **Tabs** | Standard underline tabs, the active one ink with a 2px lime underline; each tab is a URL. |

## 6. Screens

### Home (`/`), the landing page
- **Hero**, full bleed, one viewport tall: `Find statistical` with the text-morph phrase (alternatives,
  profiles, comparisons; static under reduced motion) in `--text-hero`, one sentence, a search form, and two
  actions: `Browse players` (primary) and `Find similar players` (opens the navbar search in similar mode).
  Behind it, the **pitch**: our own SVG of a pitch drawn to scale in Hairline's line style, tilted in 3D,
  right of the text on desktop and below it on phones, following the pointer slowly with GSAP (still under
  reduced motion; aria-hidden). Hallmark waiver 80.
- **Data strip:** only figures the API gives: `Players listed` (the directory's `total`), `Clubs`,
  `Latest gameweek` from `/reference`, and the update date. A figure the API does not return is left out;
  the strip is left out when the API is down.
- **Search, match, compare:** three numbered steps, one line each.
- **Three ways in:** Directory, Similar players (a card that is a button, opening the search; waiver 39b),
  Compare.
- **Browse by position:** four cards, each a small pitch with its zone shaded, linking to the filtered directory.
- **Shortlist preview:** up to five saved players as cards, or the empty state.
- **Footer:** what the tool runs on, the disclaimer, the data date, and three footer links named apart from
  the navbar's (`Player directory`, `Compare players`, `Your shortlist`).
- No ratings, no "top performers", no charts that rank: the API has nothing that ranks players.

### Player directory (`/players`)
- **Filter bar** above the table: name search, position as four toggle chips, club as a searchable multi-select
  (from `/reference`), and a `Include players no longer listed` switch. Active filters repeat as removable chips
  with `Clear all` (FR-71). All filters are URL parameters.
- **Table:** player (name, club, position), age, minutes (right-aligned, tabular), status flag, row actions.
  Order is by name, as the API returns it; no sort controls until the API supports sorting.
- **Paging:** `Showing 1 to 50 of 577` with previous and next; page in the URL.
- **States:** skeleton rows; empty (`No players match these filters` with `Clear all`); error.

### Player profile (`/players/:id`)
- **Header card:** the name large (the page's h1), the full name, then a `dl` of chips: Club, Minutes and
  Appearances large; Position, Age and Season smaller. `Under 900 minutes` and `No longer listed` are word
  chips beside the name.
- **Sticky action bar** under the navbar: the `Season statistics`, `Percentiles`, `Forecast` and `Similar players`
  tabs (each a URL) on the left, scrolling sideways on phones, the `Compare` and `Shortlist` toggles on the right. The Similar players tab is the
  bar's similar-players action; there is no second link with that name.
- **Notices** in one soft bordered callout under the bar.
- **Statistic cards:** one card per group (playing time; attacking; defending; goalkeeping; discipline; FPL
  scoring indices, last, with its note), each with a Lucide icon in a soft circle. Cards flow into CSS
  columns (3, then 2 under 75rem, 1 under 48rem), so groups of different lengths leave no holes. Each card is
  still a table (caption, row headers, season total then per 90 in DOM order), drawn as rows: the per-90
  value large in tabular digits, the season total small under it, with a small column key at the top. Cards
  stagger in; per-90 values count up once. All 26 statistics shown; grouping is presentation only.

### Percentiles tab (`/players/:id/percentiles`)
- One sentence says who the player is compared with; the API's notices follow.
- **Cards** by statistic group. Each row: the statistic, its per-90 value, the pool drawn as one line per player
  in order (this player and any tied are taller), and the API's approved sentence. The drawing is the same
  neutral grey and white for every statistic, never lime, and is hidden from screen readers: the sentence says it all.
- Statistics not given for the position are listed with the reason. Nothing adds statistics together.
- **Not in the pool / not built yet:** the shared empty state with the API's reason.

### Forecast tab (`/players/:id/forecast`)
- One sentence says which gameweeks, from which data, and when it was made. Notices include that injury news
  and suspensions are not used.
- **Cards:** chance of playing per gameweek (never a flat 100%; a flat 0% only for no match), total minutes, and
  xG and xA per 90. Each figure has its 80% range in words and on a neutral scale from zero; xG and xA share
  one scale.
- **No forecast / not built yet:** the shared empty state with the API's reason.

### Similar players tab: the match ledger
- **Frame** (corner ticks, the only ones in the product): query player, `Experimental configuration`, the
  confidence in words (`Normal confidence` or `Low confidence`, with every reason listed under it), and the pool
  in one sentence (`Compared with 54 midfielders with at least 900 minutes, on 7 statistics`).
- **Permanent notice:** statistical resemblance only, not role, tactical fit or quality; the score is a
  distance, lower is closer.
- **Ledger rows:** the rank large and muted, the name larger (links to the profile), club and position as filled
  chips under it, flags (`Under validated minutes`, `No longer listed`) as outlined chips, minutes, and the
  distance: the figure plus a 12px neutral grey bar (`--bar`, never lime) from zero, scaled to the largest
  distance in the list, labelled `Distance, lower is closer`. Lime marks only the row being inspected (its
  left rule). Rows stagger in once.
- **Expanded row:** slides open with GSAP (`useSlideOpen`: transform and opacity, under 600ms; closing is
  instant). `Matches on` (filled chips) and `Differs on` (outlined chips) as two columns, then the table of
  each statistic's share of the difference beside both players' per-90 values (a keyboard-focusable scroll
  region on phones), then `Compare with <player>` as the primary action beside the row's Compare and
  Shortlist toggles.
- **Include players with fewer minutes:** a switch above the frame, off every time the tab opens; its state is only
  in the URL (`?fewer=1`). On, it asks `/similar/extended` for the same method on a larger pool, always low
  confidence. It stays mounted while lists load, so it keeps keyboard focus, and is hidden when the API says it
  would change nothing. A player it would help is pointed to it from the abstained state.
- **Abstained:** the shared empty state inside the frame (the sieve drawing), with the reason in plain words
  (for example the minutes threshold) and two actions, `View season statistics` and `Compare manually`
  (primary). No empty table.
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
- Verified in a rendered browser at 1440 and 390 (touch, DPR 2) with Playwright (`e2e/screens.e2e.ts`, which
  fails if any page scrolls sideways; `e2e/touch.e2e.ts`, which checks every button is at least 44px on touch
  screens) and Hallmark's render tier. Both run only against an API serving the synthetic test database
  (BR-11). One command runs them: `npm run e2e` (all specs), `npm run e2e:axe` or `npm run e2e:screens`.
  `web/scripts/e2e-synthetic.mjs` builds the synthetic database (`web/e2e/synthetic/build_db.py`: invented
  clubs and players, a fixed seed, no FPL data) and its percentiles and forecasts (`ml.serve`) in the system temp folder if it is missing (`-- --rebuild`
  builds it again), starts the API on it and a dev server on free ports, runs Playwright with screenshots
  going to the system temp folder, and stops everything it started, also when interrupted.
- Under 30rem the wordmark shortens to `PL`; under 48rem the profile action buttons show icons only.

## 8. Accessibility

Keyboard reachable everywhere, visible `:focus-visible` rings (lime, instant), skip link to main content,
headings in order, tables with real `<th scope>`, bars with text equivalents, no information by colour alone,
44px hit areas, `prefers-reduced-motion` honoured by every transition and by text-morph.

`src/test/a11y.test.tsx` checks every screen for one `h1`, no skipped heading levels, a name on every link,
button and field, a caption on every table and unique IDs; it also checks focus moves to the main region
on a new page (not on a tab or filter change).

`e2e/axe.e2e.ts` runs axe (WCAG 2.2 A and AA) on every page and the main states (empty, error, loading, an
open ledger row, saved players) at 1440 and 390, against the synthetic database only. A region that scrolls
sideways and holds no focusable content gets `tabIndex={0}`, a role and a name. A link or button's visible
words must be part of its accessible name (WCAG 2.5.3).

## 9. Motion and GSAP

GSAP was approved for the redesign. Every animation goes through one file, `src/lib/motion.ts`, and follows
these rules:

- **Only on first mount or a route change**, never on a re-render (each helper takes a `key`).
- **Under 600ms.** The landing pitch is the one exception: it follows the pointer, slowly, while it moves.
- **Only `transform` and `opacity`.** Never width, height, top or left; sliding is position plus opacity.
- **Reduced motion jumps to the final state** (`motionAllowed()` checks `prefers-reduced-motion` live).
- **Content is visible without scripts:** helpers animate *from* hidden, and clear their inline styles after.
- **Unit tests run with motion off** (`setMotionInTests` turns it on for the tests of the fallback itself).

| Helper | Where | What |
|---|---|---|
| `usePageEnter(scope, key)` | Landing hero | `[data-enter]` elements fade in and rise 12px, 0.42s, staggered |
| `useStagger(scope, selector, key)` | Landing sections, statistic cards, ledger rows | Fade and rise 10px; the stagger shrinks so the whole run stays under 0.58s |
| `useCountUp(ref, value, format, key)` | Data strip, per-90 values | Counts from 0 in 0.55s; skips zeros and missing values; the final text is in the DOM before and after |
| `useSlideOpen(scope)` | An opened ledger row | The panel drops 8px into place, then its `[data-reveal]` parts follow; about 0.48s |
| `gsap.to` / `gsap.set` in `AppShell` | Nav underline, sheet menu | The underline slides between links (jumps under reduced motion); the sheet slides in with `xPercent` |
| `gsap.quickTo` in `PitchDrawing` | Landing pitch | Rotation follows the pointer; still under reduced motion |

CSS transitions (on the motion tokens) still cover hover and press colours and the chevron's rotation.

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

## 13. Discovery (2026-12-22)

- **Home** opens on live content: six season leaders, form over the last five gameweeks, and goals against xG.
  Each card is a top five that links to its full table. The feature and step sections are gone.
- **Leaders** (`/leaders`): one statistic at a time. The line under the title always states the statistic, basis,
  period, minimum minutes and how many players are ranked. Tied players share a place.
- **Players:** every column heading sorts; up to four statistic columns; ranges and statistic minimums in a
  popover. All of it is in the URL, and "Clear all" clears the filters but keeps the columns and sorting.
- **Compare:** the leader of each row is bolder, has the bright bar and carries the word "Leads". The summary
  says "Leads on 6 of 11" and names the statistics. It never says who is better.
- **Percentile scale:** `--scale-1` to `--scale-5`, one steel hue from dim to bright, in steps of 20, always with
  the number. Never red to green, never lime.

## 11. Decisions for the owner

1. Dark-only V1 in the Vantage palette (recommended), or a light theme first?
2. Keep Geist (recommended, no new dependency), or add Vantage's own face, Geologica?
3. GSAP: approved for the redesign (section 9).
4. Shortlist: build the small lookup endpoint before step 6 (the approved choice)?
5. Keep the text-morph heading on Home?

## 12. Redesign additions (2026-12-18)

- **Tokens:** one new token, `--text-hero` (`clamp(2.75rem, 1.6rem + 4.2vw, 5.5rem)`, line-height 1,
  letter-spacing -0.035em), for the landing headline. Everything else uses the existing tokens.
- **Button sizes:** every button size grows to 44px on touch screens (`pointer-coarse:` variants in
  `button.tsx`), in one place.
- **Hairline:** six figures, only in empty states: loupe (no players match, past the last page), drawer (empty
  shortlist), basket (compare, choosing players), query (unknown players, page not found), sieve (no similar
  players listed), plot (no season statistics). Their six colour properties are mapped onto our tokens in
  `.empty-figure` (`index.css`), never Hairline's own. They are decorative (`aria-hidden`), hold still under
  reduced motion, load on demand (a 30 kB chunk; the six are mounted directly, because Hairline's React
  wrapper would bring in all 33), and are left out where `IntersectionObserver` is missing.
- **The landing pitch** is our own SVG in Hairline's style (Hairline has no pitch), the only drawing outside
  an empty state.
- **Hallmark waivers** (in `index.css`): 80 (the landing pitch) and 39b (the Similar players card is a
  button the size of a card). Kept warning: 29 (the navbar's blur, at the owner's request). F18 warnings on
  shadcn's `data-slot="button"` are false positives.
- **21st.dev** was used for layout patterns only (a hero and a feature grid), adapted to our tokens, Geist and
  shadcn; no colours, fonts or gradients were taken. No player data was sent to it.


# 14. Fan and scout modes (owner decision, 2026-12-22)

One app with a switch in the navbar (`state/mode.ts`). The mode only decides which cards and filters a page shows. Every address works in both, and a first visit is in fan mode.

| | Fan | Scout |
|---|---|---|
| Home | "Who's the next …?", "Settle it", leaderboards | Search, data strip, leaderboards, shortlist |
| Player | Overview: plain sentences, main numbers, player card | Season statistics, Percentiles, Trends, Forecast |
| Players, Leaders | Search, position, club, sorting | Also ranges, column picker, order, minimum minutes |
| Compare | "X or Y?" on the main statistics | Every statistic |
| Only here | Who's next | Player map, Shortlist and its CSV export |

- New analysis goes into scout mode first. Fan mode words it more simply and never replaces it.
- Fan sentences (`lib/summary.ts`) state recorded facts. A missing figure drops the sentence.
- The finder says "Nobody yet" when no young player is in the closest quarter. Do not soften that for a better headline.
- The player card has no crest, photo or overall rating. It is drawn in the browser and sent nowhere.
- **Charts (Trends, Map)** are drawn for the eye and hidden from screen readers. A table beside each one holds every figure. Two measures never share one axis.
- **Player types** have a colour and a shape. When a position has none, the page says why.
