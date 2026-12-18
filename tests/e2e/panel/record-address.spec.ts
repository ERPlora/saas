// A record of the panel opened from its list has an address of its own, as in the Hub: a business's page (from
// Businesses) and an invoice's page (from Invoices). At every size each one comes back after a reload, copies its
// address with «Copy link», which says so in a toast, opens from that link in a new tab, and its Back goes to the list:
// from a link with no list behind it, in place of the page instead of as a new entry.
// flow: HUBS-F21
// flow: BILLING-F36
import type { Locator, Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { expect, seededAndSignedInWarm, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { rowAction } from './row-actions';
import { captureAtEverySize, toast } from './screen';

seededAndSignedInWarm('billing_seed.py', qaAccount('BILLING', panelAccount('billing')));
const atEverySize = captureAtEverySize('RECORD-ADDRESS');

test.beforeEach(async ({ context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
});

/** The page Ionic shows: it keeps the ones left behind in the DOM, hidden. */
const shown = (page: Page): Locator => page.locator('ion-router-outlet > .ion-page:not(.ion-page-hidden)').last();
const entries = (page: Page): Promise<number> => page.evaluate(() => window.history.length);

/** «Copy link» copies the address on view and says so. On a narrow page the bar keeps it in its «⋮». */
async function copiesItsLink(page: Page, button: string): Promise<void> {
  const copy = page.locator(`[data-testid=${button}]:visible`);
  if (!(await copy.isVisible())) await shown(page).getByTestId('topbar-more').click();
  await copy.click();
  await expect(toast(page, 'Link copied')).toBeVisible();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe(page.url());
}

/** A record that opens as its own page from a row of its list. */
interface InItsPage {
  list: string;
  /** The address of the list, where the record's Back lands. */
  listPath: RegExp;
  recordPath: RegExp;
  /** Opens the record from its row. */
  open: (page: Page) => Promise<void>;
  row: (page: Page) => Locator;
  /** What the record's page shows once it is there. */
  shows: (page: Page) => Locator;
  copy: string;
  shot: string;
}

async function opensAsItsPage(page: Page, record: InItsPage): Promise<void> {
  const errors = watchPageErrors(page);
  await atEverySize(
    page,
    record.shot,
    async () => {
      await page.goto(record.list);
      await record.open(page);
      await expect(page).toHaveURL(record.recordPath);
      await page.reload();
      await expect(record.shows(page)).toBeVisible();
    },
    {
      checks: () => copiesItsLink(page, record.copy),
      after: async () => {
        const shared = await page.context().newPage();
        await shared.setViewportSize(page.viewportSize() ?? { width: 1440, height: 900 });
        await shared.goto(page.url());
        await expect(record.shows(shared)).toBeVisible();
        const before = await entries(shared);
        await shown(shared).getByTestId('topbar-back').click();
        await expect(shared).toHaveURL(record.listPath);
        await expect(record.row(shared)).toBeVisible();
        expect(await entries(shared)).toBe(before);
        await shared.close();

        await page.goBack();
        await expect(page).toHaveURL(record.listPath);
        await expect(record.row(page)).toBeVisible();
      },
    },
  );
  expect(errors).toEqual([]);
}

test('HUBS-F21: a business’s page comes back on a reload and from its link, which «Copy link» copies; Back goes to Businesses', async ({ page }) => {
  const id = await businessIdOf(page.request, 'Panadería López');
  const row = (tab: Page) => shown(tab).locator(`[data-testid=businesses-row][data-id="${id}"]`);
  await opensAsItsPage(page, {
    list: '/dashboard/businesses',
    listPath: /\/dashboard\/businesses$/,
    recordPath: new RegExp(`/dashboard/businesses/${id}/summary$`),
    open: (tab) => row(tab).getByTestId('business-name').click(),
    row,
    shows: (tab) => shown(tab).getByTestId('business-header'),
    copy: 'business-copy-link',
    shot: 'business',
  });
});

test('BILLING-F36: an invoice’s page comes back on a reload and from its link, which «Copy link» copies; Back goes to Invoices', async ({ page }) => {
  const listed = await page.request.get('/api/billing/invoices?limit=1');
  expect(listed.status(), 'GET /api/billing/invoices').toBe(200);
  const [{ id }] = ((await listed.json()) as { rows: Array<{ id: string }> }).rows;
  await opensAsItsPage(page, {
    list: '/dashboard/billing/invoices',
    listPath: /\/dashboard\/billing\/invoices$/,
    recordPath: new RegExp(`/dashboard/billing/invoices/${id}$`),
    open: (tab) => rowAction(tab, 'invoices', id, 'view'),
    row: (tab) => shown(tab).locator(`[data-testid=invoices-row][data-id="${id}"]`),
    shows: (tab) => shown(tab).getByTestId('invoice-title'),
    copy: 'invoice-copy-link',
    shot: 'invoice',
  });
});
