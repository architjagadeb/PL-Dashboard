import { defineConfig } from '@playwright/test'

// Screenshots and accessibility scans. BR-11: point SCREENS_BASE only at a dev server whose API
// serves the synthetic test database, never the real one.
export default defineConfig({
  testDir: 'e2e',
  testMatch: '*.e2e.ts',
  outputDir: process.env.SCREENS_OUT ? `${process.env.SCREENS_OUT}/results` : 'e2e/.results',
  reporter: 'line',
  use: { baseURL: process.env.SCREENS_BASE, colorScheme: 'dark' },
})
