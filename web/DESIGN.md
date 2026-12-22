# PL-Dashboard web: design direction

**Status:** Grid redesign, approved by the owner and built 2026-12-22. It replaces the dark "Vantage" look
(in git history before `c608fc5`). Produced with the Hallmark skill: theme Grid, dealt 1/3, seed
`premier-league-football-scouting-5a69·130be898·2026-12-22·r0`.

## 1. Principles

1. **The data is the interface.** Tables before cards, one idea per screen.
2. **Only what the API returns.** No overall ratings, roles, photos or crests. A missing, unrecorded or undefined
   value is said in words, never shown as zero.
3. **Rank by a named statistic, never overall.** "Leads on 6 of 9" always names the statistics. Nothing calls one player better.
4. **Limits are part of the result.** Confidence, minutes and missing data sit beside what they qualify.
5. **State lives in the URL.** Every address works in both modes.

## 2. The look

White poster paper, blue-black ink, very large sentence-case type, two flat colours, square corners. No boxes,
shadows, gradients or tracked capitals. Light only. White space and colour separate things; hairlines appear
only between rows and under inputs.

| Colour | Means | Never |
|---|---|---|
| **Field** (blue) | The player or answer on show. One or two a page, never touching | Decoration, or an empty block |
| **Mark** (red) | What the user has chosen: tab, filter, picked player, open row. Also the wordmark's square | A statistic, a winner, an error; never on blue |
| **Ink** | Text and the main button, one a page | |

Errors are ink with an icon and words.

**Signature:** a name set very large that starts on paper and crosses onto the field, turning white at its edge,
with one strong figure at the field's foot (`components/scout/Overprint.tsx`).

- `lib/overprint.ts` works out the size and the field's edge from the letters, so names of 3 to 26 letters cross.
- The white copy is drawn by CSS (`content: attr(data-text) / ""`), so it is not in the text or read twice.
- Under 60rem nothing crosses: the field is a block of its own.
- In scout mode the header is `compact`: the field's edge is fixed, so the facts fit on two lines and the tab
  below stays in view. Only long names cross there.

**Two levels of loudness.** Fan home, the finder and the player header are posters. Scout tables and charts use the
same fonts and colours at a fixed, compact scale.

## 3. Tokens

All in `src/index.css`, on the shadcn names so shadcn components inherit them. Never write a raw colour in a component.

- **`.field`** re-points every token, so any component placed on blue reads correctly. `.field-right` runs it off the page's edge.
- **Percentiles:** `--scale-1` to `--scale-5`, one blue, pale to deep, in steps of 20, always beside the number. Never red to green.
- **Player types:** `--type-1` to `--type-3` (teal circle, amber diamond, purple square), checked together for colour blindness on this paper.
- **Type:** Radio Canada Big 700 for names and headings, Radio Canada 400 to 700 for the rest. Both are served locally. Its digits share one width.
  Roles: `text-figure`, `text-display`, `text-title`, `text-section`. Everything else is 16px, or 14px for labels.
- **Layout:** container 1280px, gutters 32px (24px under 60rem). Controls 36px, 44px on touch.

## 4. Shared components

| Component | Notes |
|---|---|
| Navbar | Wordmark, mode switch, sections, search, data line, account ("Sign in", or the email's initial with a menu). Red rule under the current section. Solid, not blurred. A sheet menu under 60rem |
| Footer | What was built, who by, their links (`lib/owner.ts`), then the unofficial note. No section links |
| Buttons | Square. Ink primary, tinted secondary, underlined link. A pressed toggle has a red rule |
| Inputs, selects | Tinted, one line beneath, no outline |
| `StatValueText` | The one renderer for a `StatValue`; missing values say why |
| `Notice`, `Flag` | Limits as a sentence, status as a quiet tag |
| `RowActions` | Compare and Shortlist; the name never changes, `aria-pressed` says whether it is on |
| `states.tsx` | Loading, empty and error for every data region |

## 5. Screens

| Screen | Fan | Scout |
|---|---|---|
| Home | The question across the field, big names to pick, "Settle it", leaderboards | Search, leaderboards, positions, shortlist, data strip |
| Player | Overview in sentences, main numbers, player card | Season statistics, Percentiles, Trends, Forecast, Similar players |
| Leaders | Statistic, period, position | Also order and minimum minutes |
| Players | Search, position, club, sorting | Also ranges, columns, basis, unlisted players |
| Compare | "X or Y?" on the main statistics | Every statistic |
| Only here | Who's next | Map, Shortlist and its CSV export |

- **Player header figure:** the highest percentile, naming the statistic and the group. With no percentiles, a season
  total that says so (`headline` in `lib/card.ts`).
- **Leaders:** first place on the field, up to three tied players named; then rows with bars.
- **Compare:** the leading value is heavier with an ink bar and the word "Leads". No colour for winning.
- **Map:** the panel reads out the player pointed at, and before that whoever is highest on the chart. A position
  without types says why.
- **Finder:** "Nobody yet" when no young player is in the closest quarter. Do not soften that.
- **Player card:** drawn in the browser, sent nowhere. No crest, photo or overall rating.
- New analysis goes into scout mode first. Fan mode words it more simply and never replaces it.

## 6. Motion

Everything goes through `src/lib/motion.ts` (GSAP). Things move only because something changed; nothing plays when a
page opens. Transform and opacity only, under 600ms, and reduced motion jumps to the end.

| Helper | Where |
|---|---|
| `useMoveRows` | Leaders rows slide to their new places and bars grow by scale |
| `useSwap` | The leader, and the finder's star, settle in when they change |
| `useSlideOpen` | An opened similar-players row |
| `AppShell` | The navbar rule and the sheet menu |

## 7. Accessibility and responsive

- One `h1`, headings in order, real table headers, focus rings that appear at once, no meaning by colour alone.
- Charts are hidden from screen readers; the table beside each holds every figure.
- Under 60rem filters fold away and wide tables scroll sideways with the player pinned.

## 8. Checks

- `npm test`, `npm run lint`, `npm run build`.
- `npm run e2e` runs axe (WCAG 2.2 AA), sideways-scroll and touch-size checks on a synthetic database of made-up
  players. Screenshots of real data stay out of git.
- Hallmark's lint: `sloplint src --genre editorial --scope app`. Waiver: gate 54 on `FanHome` (its `h1` is inside `Overprint`).
