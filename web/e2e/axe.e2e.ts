import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// An axe scan (WCAG 2.2 A and AA) of every page and the main states, at desktop width and as a
// phone. Needs SCREENS_BASE: a dev server on the synthetic database, never the real one (BR-11).
// PLAYER and OPEN pick a synthetic player with similar players, and one of those players;
// ABSTAINED picks one with none listed.
const PLAYER = process.env.PLAYER ?? '9'
const OPEN = process.env.OPEN ?? ''
const ABSTAINED = process.env.ABSTAINED ?? '41'

type Setup = (page: Page) => Promise<void>
const down: Setup = (page) => page.route('**/api/v1/**', (r) => r.abort('connectionrefused'))
const slow: Setup = (page) =>
  page.route('**/api/v1/**', async (r) => {
    if (!r.request().url().includes('/reference')) await new Promise(() => {})
    else await r.continue()
  })
const saved: Setup = (page) =>
  page.addInitScript((id) => {
    localStorage.setItem('pl-dashboard.shortlist', JSON.stringify({ version: 1, entries: [{ player_id: id, added_at: '2026-12-01T00:00:00Z' }] }))
  }, PLAYER)

/** Fan mode is the default for a first visit; every other page here is scanned in scout mode. */
const FAN_PAGES: [string, string, Setup?][] = [
  ['fan home', '/'],
  ['fan finder, choosing', '/next'],
  ['fan finder, a star', `/next?star=${PLAYER}`],
  ['fan finder, not comparable', `/next?star=${ABSTAINED}`],
  ['fan profile', `/players/${PLAYER}`],
  ['fan directory', '/players'],
  ['fan compare', `/compare?ids=${PLAYER},111`],
]

const PAGES: [string, string, Setup?][] = [
  ['home', '/'],
  ['home, one saved player', '/', saved],
  ['leaders', '/leaders'],
  ['leaders, per 90', '/leaders?metric=tackles&basis=per90&position=DEF'],
  ['directory', '/players'],
  ['directory, sorted and filtered', '/players?basis=per90&sort=tackles&minutes=900&price=9&min=tackles:1'],
  ['directory, no match', '/players?q=zzzz'],
  ['directory, past the end', '/players?page=999'],
  ['profile', `/players/${PLAYER}`],
  ['percentiles', `/players/${PLAYER}/percentiles`],
  ['percentiles, not in the pool', `/players/${ABSTAINED}/percentiles`],
  ['forecast', `/players/${PLAYER}/forecast`],
  ['trends', `/players/${PLAYER}/trends`],
  ['map, midfielders', '/map'],
  ['map, defenders', '/map?position=DEF&minutes=900'],
  ['similar players', `/players/${PLAYER}/similar`],
  ['similar players, one row open', `/players/${PLAYER}/similar${OPEN ? `?open=${OPEN}` : ''}`],
  ['similar players, fewer minutes', `/players/${PLAYER}/similar?fewer=1`],
  ['similar players, none listed', `/players/${ABSTAINED}/similar`],
  ['compare, choosing', '/compare'],
  ['compare, two players', `/compare?ids=${PLAYER},111`],
  ['compare, unknown player', `/compare?ids=${PLAYER},99999`],
  ['shortlist, empty', '/shortlist'],
  ['shortlist, one saved', '/shortlist', saved],
  ['page not found', '/no-such-page'],
  ['directory, API down', '/players', down],
  ['profile, loading', `/players/${PLAYER}`, slow],
]
const SIZES = [
  { name: '1440', viewport: { width: 1440, height: 900 }, touch: false },
  { name: '390', viewport: { width: 390, height: 844 }, touch: true },
]

test.skip(!process.env.SCREENS_BASE, 'set SCREENS_BASE')

for (const [name, path, setup] of [...FAN_PAGES, ...PAGES]) {
  for (const size of SIZES) {
    test(`axe: ${name} at ${size.name}`, async ({ browser }) => {
      const context = await browser.newContext({
        baseURL: process.env.SCREENS_BASE, colorScheme: 'light', viewport: size.viewport,
        isMobile: size.touch, hasTouch: size.touch, reducedMotion: 'reduce',
      })
      const page = await context.newPage()
      if (!name.startsWith('fan ')) await page.addInitScript(() => localStorage.setItem('pl-dashboard.mode', '{"version":1,"mode":"scout"}'))
      await setup?.(page)
      await page.goto(path)
      await page.waitForTimeout(setup === down ? 4500 : 1200)
      const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
      const report = violations.map((v) => `${v.id} (${v.impact}): ${v.help}\n  ${v.nodes.map((n) => n.target.join(' ')).slice(0, 5).join('\n  ')}`)
      expect(report, report.join('\n')).toEqual([])
      await context.close()
    })
  }
}
