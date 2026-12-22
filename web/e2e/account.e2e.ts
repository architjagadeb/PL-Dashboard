import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// The site with accounts on (ACCOUNT_BASE, from scripts/e2e-synthetic.mjs): each new page is scanned with
// axe, checked for sideways scroll and touch size, and photographed. Supabase is answered here, never called.
const BASE = process.env.ACCOUNT_BASE
const SUPABASE = 'https://synthetic.invalid'
const PLAYER = process.env.PLAYER ?? '9'
const USER = { id: '00000000-0000-4000-8000-000000000001', aud: 'authenticated', email: 'fan@example.com', app_metadata: {}, user_metadata: {}, created_at: '2026-01-01T00:00:00Z' }

type Setup = (page: Page) => Promise<unknown>
const click = (name: string): Setup => (page) => page.getByRole('button', { name, exact: true }).click()
// The account menu; under 60rem the account is in the phone menu.
const openMenu: Setup = async (page) => {
  const wide = page.getByRole('button', { name: 'Your account', exact: true })
  await ((await wide.isVisible()) ? wide : page.getByRole('button', { name: 'Menu', exact: true })).click()
  await page.getByText(USER.email).waitFor()
}
const PAGES: { name: string; path: string; heading: string; signedIn?: boolean; then?: Setup }[] = [
  { name: 'sign in', path: '/sign-in', heading: 'Sign in for the scout tools' },
  { name: 'sign in, failed', path: '/sign-in?error=access_denied', heading: 'Sign in for the scout tools' },
  { name: 'sign in, creating', path: '/sign-in', heading: 'Sign in for the scout tools', then: click('Create an account') },
  { name: 'map, locked', path: '/map', heading: 'Sign in to use the player map' },
  { name: 'trends, locked', path: `/players/${PLAYER}/trends`, heading: 'Sign in to use trends' },
  { name: 'privacy', path: '/privacy', heading: 'Privacy' },
  { name: 'terms', path: '/terms', heading: 'Terms' },
  { name: 'fan home, signed out', path: '/', heading: 'Want every number?' },
  { name: 'account menu open', path: '/terms', heading: 'Terms', signedIn: true, then: openMenu },
  { name: 'account', path: '/account', heading: 'Your account', signedIn: true },
  { name: 'account, deleting', path: '/account', heading: 'Your account', signedIn: true, then: click('Delete account') },
  { name: 'new password', path: '/reset-password', heading: 'Set a new password', signedIn: true },
  { name: 'shortlist, signed in', path: '/shortlist', heading: 'Shortlist', signedIn: true },
  { name: 'map, signed in', path: '/map', heading: 'Player map', signedIn: true },
]
const SIZES = [
  { name: '1440', width: 1440, height: 900, touch: false },
  { name: '768', width: 768, height: 1024, touch: true },
  { name: '320', width: 320, height: 700, touch: true },
]

test.skip(!BASE, 'set ACCOUNT_BASE')

async function answerSupabase(page: Page) {
  await page.route(`${SUPABASE}/**`, (route) => {
    const url = route.request().url()
    const headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*' }
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers })
    if (url.includes('/rest/v1/shortlist_entries')) return route.fulfill({ headers, json: [{ player_id: PLAYER, added_at: '2026-12-01T00:00:00+00:00' }] })
    return route.fulfill({ headers, json: USER })
  })
}

async function signIn(page: Page) {
  const part = (o: object) => Buffer.from(JSON.stringify(o)).toString('base64url')
  const expires = Math.floor(Date.now() / 1000) + 3600
  const token = `${part({ alg: 'ES256', kid: 'k' })}.${part({ sub: USER.id, exp: expires })}.x`
  const session = { access_token: token, refresh_token: 'r', token_type: 'bearer', expires_in: 3600, expires_at: expires, user: USER }
  await page.addInitScript((s) => {
    localStorage.setItem('pl-dashboard.account', JSON.stringify(s))
    localStorage.setItem('pl-dashboard.mode', '{"version":1,"mode":"scout"}')
  }, session)
}

for (const p of PAGES) {
  for (const size of SIZES) {
    test(`account: ${p.name} at ${size.name}`, async ({ browser }) => {
      const context = await browser.newContext({
        baseURL: BASE, viewport: size, isMobile: size.touch, hasTouch: size.touch, reducedMotion: 'reduce',
      })
      const page = await context.newPage()
      const errors: string[] = []
      page.on('pageerror', (e) => errors.push(e.message))
      await answerSupabase(page)
      if (p.signedIn) await signIn(page)
      await page.goto(p.path)
      await page.getByRole('heading', { name: p.heading, exact: true }).waitFor()
      await p.then?.(page)
      await page.waitForLoadState('networkidle')
      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
      if (size.touch) {
        const small = await page.locator('main button:visible, main input:visible').evaluateAll((els) => els
          .filter((e) => e.getBoundingClientRect().height < 44 && !e.closest('table') && (e as HTMLInputElement).type !== 'checkbox').map((e) => e.outerHTML.slice(0, 90)))
        if (!p.path.startsWith('/map') && p.path !== '/') expect(small).toEqual([])
      }
      if (process.env.SCREENS_OUT) await page.screenshot({ path: `${process.env.SCREENS_OUT}/account-${p.name.replace(/\W+/g, '-')}-${size.name}.png`, fullPage: true })
      const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
      const report = violations.map((v) => `${v.id}: ${v.help}\n  ${v.nodes.map((n) => n.target.join(' ')).slice(0, 5).join('\n  ')}`)
      expect(report, report.join('\n')).toEqual([])
      expect(errors).toEqual([])
      await context.close()
    })
  }
}
