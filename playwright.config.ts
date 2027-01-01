import { defineConfig } from '@playwright/test';

const baseURL = 'http://127.0.0.1:4200';

export default defineConfig({
  testDir: './e2e/src',
  outputDir: './.angular/playwright',
  use: { baseURL, channel: 'chrome' },
  webServer: {
    command: 'npm start -- --host 127.0.0.1',
    url: baseURL,
    timeout: 120000,
  },
});
