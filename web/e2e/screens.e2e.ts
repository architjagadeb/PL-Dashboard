import { test } from '@playwright/test'

// Full-page screenshots of each route at desktop width and as a phone (390px, touch). Needs
// SCREENS_BASE (a dev server on the synthetic database, never the real one: BR-11) and
// SCREENS_OUT (a folder outside the repo); ROUTES limits the run, as comma-separated paths. `fan:` before a path shows it in fan mode, otherwise it is in scout mode.
const ROUTES = (process.env.ROUTES ?? 'fan:/,fan:/next,fan:/next?star=9,fan:/players/9,fan:/players,fan:/compare?ids=9,111,/,/leaders,/leaders?metric=goals_minus_expected&order=asc&window=5,/players,/players?basis=per90&sort=tackles&minutes=900&price=9&min=tackles:1,/players/9,/players/9/percentiles,/players/9/forecast,/players/9/trends,/map,/map?position=DEF,/players/9/similar,/players/9/similar?fewer=1,/compare?ids=9,111,/shortlist')
  .split(/,(?=\/|fan:)/)
const SIZES = [
  { name: '1440', viewport: { width: 1440, height: 900 }, touch: false },
  { name: '390', viewport: { width: 390, height: 844 }, touch: true },
]

test.skip(!process.env.SCREENS_BASE || !process.env.SCREENS_OUT, 'set SCREENS_BASE and SCREENS_OUT')

for (const route of ROUTES) {
  for (const size of SIZES) {
    test(`${route} at ${size.name}`, async ({ browser }) => {
      const context = await browser.newContext({
        baseURL: process.env.SCREENS_BASE, colorScheme: 'light', viewport: size.viewport,
        isMobile: size.touch, hasTouch: size.touch, deviceScaleFactor: size.touch ? 2 : 1,
      })
      const page = await context.newPage()
      if (!route.startsWith('fan:')) await page.addInitScript(() => localStorage.setItem('pl-dashboard.mode', '{"version":1,"mode":"scout"}'))
      await page.goto(route.replace('fan:', ''))
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(800)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
      if (overflow > 0) throw new Error(`${route} scrolls sideways by ${overflow}px at ${size.name}`)
      const slug = route.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'home'
      await page.screenshot({ path: `${process.env.SCREENS_OUT}/${slug}-${size.name}.png`, fullPage: true })
      await context.close()
    })
  }
}
