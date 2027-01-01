import { expect, test } from '@playwright/test';

test('shows the app bar and commands page', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/commands');
  await expect(page.getByRole('heading', { name: 'Netplan GUI' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Log File Commands' })).toBeVisible();
  expect(errors).toEqual([]);
});
