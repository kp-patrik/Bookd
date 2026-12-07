import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: process.env.BOOKD_MOBILE_URL ?? 'http://localhost:8081',
    trace: 'on-first-retry',
    ...devices['Desktop Chrome'],
  },
  webServer: {
    command: 'npx expo start --web --port 8081',
    cwd: '../mobile',
    url: 'http://localhost:8081',
    reuseExistingServer: true,
    timeout: 120_000,
  },
  expect: { timeout: 5000 },
});
