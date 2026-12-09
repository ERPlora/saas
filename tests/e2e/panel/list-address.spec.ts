// A list of the panel keeps what the person sees in the address (the DataTable's `route-query`): Billing → Invoices,
// searched and sorted by a column, comes back as it was left after a reload and when its link is opened in another
// tab, at 1280, 820 and 390.
import type { Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { expect, seededAndSignedInWarm, test } from './fixtures';
import { shot } from './screen';

const BILLING = qaAccount('BILLING', panelAccount('billing'));

seededAndSignedInWarm('billing_seed.py', BILLING);

const SIZES = [
  { label: '1280', width: 1280, height: 860 },
  { label: '820', width: 820, height: 1180 },
  { label: '390', width: 390, height: 844 },
];

const rows = (page: Page) => page.getByTestId('invoices-row');
const order = (page: Page) => rows(page).evaluateAll((all) => all.map((row) => row.getAttribute('data-id')));

/** The rows' order once the list's answer arrived: the same in two reads a second apart (the old rows stay on screen
 *  while the new order is asked). */
async function settledOrder(page: Page): Promise<(string | null)[]> {
  let last = '';
  await expect
    .poll(async () => {
      const now = JSON.stringify(await order(page));
      const still = now === last;
      last = now;
      return still;
    }, { intervals: [1000] })
    .toBe(true);
  return JSON.parse(last) as (string | null)[];
}

test('Invoices searched and sorted come back as they were after a reload and from their link', async ({ page, context }) => {
  for (const size of SIZES) {
    await page.setViewportSize({ width: size.width, height: size.height });
    await page.goto('/dashboard/billing/invoices');
    await expect(rows(page).first()).toBeVisible();
    await page.getByTestId('invoices-search').locator('input').fill('E2E');
    await expect(page).toHaveURL(/[?&]search=E2E\b/);
    await page.locator('th .data-table__sort', { hasText: 'Invoice' }).click();
    await page.locator('th .data-table__sort', { hasText: 'Invoice' }).click();
    await expect(page).toHaveURL(/[?&]sort=number\b/);
    await expect(page).toHaveURL(/[?&]dir=desc\b/);
    const left = await settledOrder(page);

    await page.reload();
    await expect(rows(page).first()).toBeVisible();
    await expect(page.getByTestId('invoices-search').locator('input')).toHaveValue('E2E');
    await expect.poll(() => order(page)).toEqual(left);

    const shared = await context.newPage();
    await shared.setViewportSize({ width: size.width, height: size.height });
    await shared.goto(page.url());
    await expect(rows(shared).first()).toBeVisible();
    await expect(shared.getByTestId('invoices-search').locator('input')).toHaveValue('E2E');
    await expect.poll(() => order(shared)).toEqual(left);
    await shared.close();
  }
  // The list as its address leaves it, at the sizes the screens are checked at.
  for (const [width, height] of [[1440, 900], [820, 1180], [375, 667]]) {
    await page.setViewportSize({ width, height });
    await page.reload();
    await expect(page.getByTestId('invoices-search').locator('input')).toHaveValue('E2E');
    await settledOrder(page);
    await page.screenshot({ path: shot(`LIST-ADDRESS-invoices-${width}x${height}`) });
  }
});
