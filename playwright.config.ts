import { defineConfig } from '@playwright/test';

const port = process.env['E2E_PORT'] || '44273';
const baseURL = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: './e2e/src',
  outputDir: './.angular/playwright',
  use: { baseURL, channel: 'chrome' },
  webServer: {
    command: `npm start -- --host 127.0.0.1 --ssl=false --port ${port}`,
    url: baseURL,
    timeout: 120000,
  },
});
