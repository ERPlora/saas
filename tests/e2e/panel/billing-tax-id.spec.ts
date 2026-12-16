// flow: BILLING-F01
// The tax ID of «Billing details» (`/dashboard/billing/payment`), against the panel's own Django and the rows of
// billing_seed.py: a Spanish one whose control digit is wrong is marked while it is typed and refused on saving, and
// the mark goes once it is corrected.
import { panelAccount, qaAccount } from './accounts';
import { expect, seededAndSignedInWarm, test } from './fixtures';
import { afterADoubleTap, captureAtEverySize, dialogInPlace, toast } from './screen';

seededAndSignedInWarm('billing_seed.py', qaAccount('BILLING', panelAccount('billing')));
const atEverySize = captureAtEverySize('billing-tax-id');

test('BILLING-F01: a Spanish tax ID with the wrong control digit is never «valid» nor saved', async ({ page }) => {
  const refusal = 'Enter a valid tax ID for the country of the payer.';
  await page.goto('/dashboard/billing/payment');
  await page.getByTestId('profile-edit').click();
  const taxId = page.getByTestId('details-tax-id');
  const status = page.getByTestId('vies-status');
  await expect(status).toHaveText('Valid tax ID.');

  await taxId.locator('input').fill('B12345670');
  await expect(taxId.locator('.error-text')).toHaveText(refusal);
  await expect(status).toHaveCount(0);
  await atEverySize(page, 'wrong', () => dialogInPlace(page, 'billing-profile-submit'), false);

  const saving = page.waitForResponse((response) => response.url().endsWith('/api/hubs/billing-profile') && response.request().method() === 'POST');
  await page.getByTestId('billing-profile-submit').click();
  expect((await saving).status()).toBe(422);
  await expect(page.getByTestId('billing-profile-error')).toHaveText('Check the highlighted details.');
  await expect(taxId.locator('.error-text')).toHaveText(refusal);

  await taxId.locator('input').fill('B12345674');
  await expect(status).toHaveText('Valid tax ID.');
  await expect(taxId).not.toHaveClass(/ion-invalid/);
  await afterADoubleTap(page);
  await page.getByTestId('billing-profile-submit').click();
  await expect(toast(page, 'Billing details saved')).toBeVisible();
  await expect(page.locator('.kv')).toContainText('B12345674');
});
