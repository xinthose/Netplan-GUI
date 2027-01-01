import { expect, test } from '@playwright/test';

test('shows the app bar and commands page', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/commands');
  await expect(page.getByRole('heading', { name: 'Netplan GUI' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Log File Commands' })).toBeVisible();
  expect(errors).toEqual([]);
});

test('saves a DHCP MAC edit without applying it until confirmed', async ({ page }) => {
  const writes: string[] = [];
  const network = {
    eth0_mac: '02:00:00:00:00:01', eth0_dhcp: true, eth1_mac: '', eth1_dhcp: false, wifi_ssid: '',
    ...Object.fromEntries(['br0', 'eth0', 'eth1', 'wifi'].flatMap(name => [
      [name + '_addresses', []], [name + '_nameservers', []], [name + '_gateway', '']
    ]))
  };
  await page.route('**/api/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path === '/api/get_interfaces') return route.fulfill({ json: network });
    expect(request.method()).toBe('POST');
    expect(request.headers()['x-netplan-gui']).toBe('1');
    writes.push(path);
    if (path === '/api/submitEth1') {
      expect(request.postDataJSON()).toMatchObject({ mac: '02:00:00:00:00:02', dhcp: true, addresses: [] });
    }
    await route.fulfill({ json: { response: 'OK' } });
  });
  await page.goto('/network');
  const card = page.locator('.card').filter({ hasText: 'Ethernet 1' }).first();
  const mac = card.locator('kendo-maskedtextbox input').first();
  await expect(mac).toHaveValue('02:00:00:00:00:01');
  await mac.press('End');
  await mac.press('Backspace');
  const submit = card.getByRole('button', { name: 'Submit' });
  await expect(submit).toBeDisabled();
  await mac.press('2');
  await expect(submit).toBeEnabled();
  await submit.click();
  await expect.poll(() => [...writes]).toEqual(['/api/submitEth1']);
  const apply = page.getByRole('button', { name: 'Apply saved settings' });
  page.once('dialog', dialog => dialog.dismiss());
  await apply.click();
  expect(writes).toEqual(['/api/submitEth1']);
  page.once('dialog', dialog => dialog.accept());
  await apply.click();
  await expect.poll(() => [...writes]).toEqual(['/api/submitEth1', '/api/apply']);
});
