import { defineConfig } from '@playwright/test'

// Screenshots and accessibility scans. Run them with `npm run e2e` (scripts/e2e-synthetic.mjs), which
// starts an API on the synthetic test database and sets SCREENS_BASE and SCREENS_OUT. BR-11: never point
// SCREENS_BASE at a server whose API serves the real database.
export default defineConfig({
  testDir: 'e2e',
  testMatch: '*.e2e.ts',
  outputDir: process.env.SCREENS_OUT ? `${process.env.SCREENS_OUT}/results` : 'e2e/.results',
  reporter: 'line',
  use: { baseURL: process.env.SCREENS_BASE, colorScheme: 'light' },
})
