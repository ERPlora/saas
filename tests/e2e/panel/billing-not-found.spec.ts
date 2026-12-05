// BILLING-F36 in Chrome against the panel's own Django and the rows of billing_seed.py: the address of an invoice of
// another account, opened by an account that neither pays it nor owns its business. The server answers its live query
// with `not_found`; the page says the invoice is not found, never «check your connection», and offers no «Retry».
import { createAccountWarm, panelAccount, qaAccount, removeAccountsWarm } from './accounts';
import { expect, seededAndSignedInWarm, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot, sidewaysScroll } from './screen';
import { signInAs } from './session';

const BILLING = qaAccount('BILLING', panelAccount('billing'));
const PREFIX = 'e2e-invoice-stranger-';

seededAndSignedInWarm('billing_seed.py', BILLING);
test.afterAll(() => removeAccountsWarm(PREFIX));

test('BILLING-F36: an invoice of another account is not found, without «Retry», at every size', async ({ page }) => {
  const listed = await page.request.get('/api/billing/invoices?limit=1');
  expect(listed.status()).toBe(200);
  const [invoice] = ((await listed.json()) as { rows: Array<{ id: string }> }).rows;

  const stranger = await createAccountWarm(`${PREFIX}${Date.now()}@example.com`, 'Centeno-y-masa-madre-26', { language: 'es' });
  await signInAs(page, stranger);
  const errors = watchPageErrors(page);
  const refused = await page.request.get(`/api/billing/invoices/detail?id=${invoice.id}`);
  expect(refused.status()).toBe(404);
  expect(((await refused.json()) as { error: { code: string } }).error.code).toBe('not_found');

  await page.goto(`/dashboard/billing/invoices/${invoice.id}`);
  const notice = page.getByTestId('invoice-error');
  await expect(notice).toContainText('No encontramos esta factura');
  await expect(notice).toContainText('Puede que no exista o que no tengas acceso.');
  await expect(notice).not.toContainText('conexión');
  await expect(page.getByTestId('invoice-retry')).toHaveCount(0);

  for (const [width, height] of [[1440, 900], [820, 1180], [375, 667]] as const) {
    await page.setViewportSize({ width, height });
    await settled(page);
    expect(await sidewaysScroll(page), `${width}x${height}`).toEqual([]);
    await page.screenshot({ path: shot(`billing-invoice-not-found-${width}x${height}`), fullPage: true });
  }

  await page.getByTestId('topbar-back').click();
  await expect(page).toHaveURL(/\/dashboard\/billing\/invoices$/);
  expect(errors).toEqual([]);
});
