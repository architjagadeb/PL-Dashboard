import { expect, test } from '@playwright/test'

// On a touch screen every shadcn button is at least 44px tall.
test.skip(!process.env.SCREENS_BASE, 'set SCREENS_BASE')

test('buttons are 44px tall on touch screens', async ({ browser }) => {
  const context = await browser.newContext({ baseURL: process.env.SCREENS_BASE, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  const page = await context.newPage()
  for (const route of ['/', '/next?star=9', '/leaders', '/players', '/players/9', '/players/9/trends', '/map', '/compare?ids=9,111', '/shortlist']) {
    await page.goto(route)
    await page.waitForLoadState('networkidle')
    const short = await page.$$eval('[data-slot="button"]', (els) => els
      .filter((el) => (el as HTMLElement).offsetParent !== null)
      .map((el) => ({ text: el.textContent || el.getAttribute('aria-label'), h: Math.round(el.getBoundingClientRect().height) }))
      .filter((b) => b.h < 44))
    expect(short, route).toEqual([])
  }
  await context.close()
})
