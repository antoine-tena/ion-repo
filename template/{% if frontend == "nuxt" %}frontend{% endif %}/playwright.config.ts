import { defineConfig, devices } from '@playwright/test'

// PORT when 3000 is taken: a server already there is reused, even another project's.
const PORT = Number(process.env.PORT ?? 3000)
const BASE_URL = `http://localhost:${PORT}`
// The first page asked of the development server is compiled then.
const TEST_TIMEOUT_MS = 60_000
const SERVER_START_TIMEOUT_MS = 180_000

export default defineConfig({
  testDir: './test/e2e',
  timeout: TEST_TIMEOUT_MS,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: BASE_URL,
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: {
    command: `pnpm dev --port ${PORT}`,
    url: BASE_URL,
    reuseExistingServer: !process.env.CI,
    timeout: SERVER_START_TIMEOUT_MS,
  },
})
