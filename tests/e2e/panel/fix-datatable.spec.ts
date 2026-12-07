// flow: none — regression test of the panel's lists
// The panel's lists take the `.panel-fill` height chain, the toolbar and the phone's heading from the shell's
// theme (`polish.css`, loaded by createShell); the SaaS keeps no sheet of its own (frontend/main.guards.test.ts).
// Invoices, in Chrome at 390, 834 and 1440 px, against the rows of billing_seed.py: the list fills the page
// between the topbar and the tabbar, its search and its heading stay, and its «Filters» popover
// (InvoiceFilters.vue: the SaaS keeps its own; DataTable's own funnel stays off) still filters. One scroll at
// every width: the page never scrolls at 834 and 1440 (the rows scroll inside), and on a phone nothing inside
// the list scrolls (the page does). Screenshots: one per width in the artifacts, the
// viewport as a person sees it (not `fullPage`), so a second scrollbar or a cut list shows, and `-filters` with
// the popover open.

import type { Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { runSeed } from './django';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot, VIEWPORTS } from './screen';
import { signIn } from './session';

const BILLING = qaAccount('BILLING', panelAccount('billing'));

// Nothing here writes: the filters live in the address.
test.beforeAll(() => runSeed('billing_seed.py', 'seed'));
test.afterAll(() => runSeed('billing_seed.py', 'clear'));
test.beforeEach(async ({ page }) => {
  await signIn(page.request, BILLING);
});

/**
 * How the list fills its page (as viewports.spec.ts reads it): whether the page itself scrolls, and how far
 * the list's bottom is from the bottom of the content box, less what sits under it in its `.panel-fill`
 * stacks and their gaps.
 */
async function listFill(page: Page): Promise<{ pageScrolls: boolean; offBy: number }> {
  return page.evaluate(() => {
    const shown = [...document.querySelectorAll('ion-router-outlet > .ion-page:not(.ion-page-hidden)')].at(-1) ?? document;
    const scroll = shown.querySelector('ion-content')?.shadowRoot?.querySelector<HTMLElement>('.inner-scroll');
    const table = shown.querySelector<HTMLElement>('.data-table--fill');
    if (!scroll || !table) throw new Error('no ion-content or no filled DataTable on screen');
    const end = scroll.getBoundingClientRect().bottom - parseFloat(getComputedStyle(scroll).paddingBottom);
    let under = 0;
    for (let node: HTMLElement | null = table; node?.parentElement?.classList.contains('panel-fill'); node = node.parentElement) {
      const gap = parseFloat(getComputedStyle(node.parentElement).rowGap) || 0;
      for (let next = node.nextElementSibling as HTMLElement | null; next; next = next.nextElementSibling as HTMLElement | null) {
        if (getComputedStyle(next).display !== 'none') under += next.getBoundingClientRect().height + gap;
      }
    }
    return {
      pageScrolls: scroll.scrollHeight > scroll.clientHeight + 1,
      offBy: Math.round(end - under - table.getBoundingClientRect().bottom),
    };
  });
}

/** What scrolls up and down inside the list (a second scroll under the page's): its elements' classes. */
async function nestedScrollers(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>('.ion-page:not(.ion-page-hidden) .data-table--fill, .ion-page:not(.ion-page-hidden) .data-table--fill *')]
      .filter((node) => ['auto', 'scroll'].includes(getComputedStyle(node).overflowY) && node.scrollHeight > node.clientHeight + 1)
      .map((node) => node.getAttribute('class') ?? node.tagName),
  );
}

/** The invoices whose number its cell cuts, past the cell or with «…»: the first column names the row at every width. */
async function cutNumbers(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>('.ion-page:not(.ion-page-hidden) [data-testid="invoices-row"] > th')]
      .filter((cell) => {
        const name = cell.querySelector<HTMLElement>('.invoice-number__name');
        return cell.scrollWidth > cell.clientWidth + 1 || (!!name && name.scrollWidth > name.clientWidth + 1);
      })
      .map((cell) => cell.textContent?.trim() ?? ''),
  );
}

async function openInvoices(page: Page, width: number): Promise<void> {
  await page.setViewportSize({ width, height: VIEWPORTS.find((v) => v.width === width)!.height });
  await page.goto('/dashboard/billing/invoices');
  await expect(page.getByTestId('invoices-row')).toHaveCount(4);
  await settled(page);
}

const heading = (page: Page) => page.locator('.data-table--fill .data-table__title-wrap');
const search = (page: Page) => page.locator('.data-table--fill .data-table__search');

for (const { width } of VIEWPORTS) {
  test(`Invoices at ${width} px: the list fills the page, its search and heading as before, «Filters» filters`, async ({ page }) => {
    const errors = watchPageErrors(page);
    await openInvoices(page, width);
    await expect(search(page)).toBeVisible();
    if (width === 390) {
      // The topbar and the tabbar name the list: a list with a search drops its heading on a phone, where the
      // list grows with its rows under what waits for a payment (one scroll, DataTable's own `fill`).
      await expect(heading(page)).toBeHidden();
      expect(await nestedScrollers(page), 'a second scroll inside the list at 390').toEqual([]);
    } else {
      await expect(heading(page)).toBeVisible();
      const fill = await listFill(page);
      expect(fill.pageScrolls, `the page scrolls at ${width}`).toBe(false);
      expect(Math.abs(fill.offBy), `the list ends ${fill.offBy}px short of the page at ${width}`).toBeLessThanOrEqual(2);
      // Its toolbar and its footer on screen: the rows scroll inside.
      await expect(page.locator('.data-table--fill .data-table__bar')).toBeInViewport();
      await expect(page.locator('.data-table--fill .data-table__pager')).toBeInViewport();
    }
    expect(await cutNumbers(page), `an invoice's number is cut at ${width}`).toEqual([]);
    await page.screenshot({ path: shot(`FIX-DATATABLE-SAAS-${width}`) });

    // «Filters»: the SaaS's own popover, kept in the address and counted on the button; DataTable's funnel (only for
    // filters of its own columns) stays off here.
    await expect(page.locator('.data-table--fill .data-table__filter-button')).toHaveCount(0);
    await expect(page.getByTestId('invoices-filters')).toBeVisible();
    const paid = await page.request.get('/api/billing/invoices?status=paid&limit=50');
    expect(paid.status()).toBe(200);
    const paidRows = ((await paid.json()) as { rows: unknown[] }).rows.length;
    expect(paidRows).toBeGreaterThan(0);
    expect(paidRows).toBeLessThan(4);
    await page.getByTestId('invoices-filters').click();
    await expect(page.getByTestId('invoices-filters-panel')).toBeVisible();
    await page.getByTestId('invoices-status').locator('ion-segment-button').filter({ hasText: 'Paid' }).click();
    await expect(page).toHaveURL(/status=paid/);
    await expect(page.getByTestId('invoices-filters-count')).toHaveText('1');
    await settled(page);
    await page.screenshot({ path: shot(`FIX-DATATABLE-SAAS-${width}-filters`) });
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('invoices-filters-panel')).toBeHidden();
    await expect(page.getByTestId('invoices-row')).toHaveCount(paidRows);
    expect(errors).toEqual([]);
  });
}

test('the check of the check: without the `.panel-fill` chain the list stops filling and the phone shows its heading; a scroll inside the list is seen', async ({ page }) => {
  const dropChain = () =>
    page.evaluate(() => {
      for (const stack of document.querySelectorAll('.panel-fill')) stack.classList.remove('panel-fill');
    });
  await openInvoices(page, 1440);
  await dropChain();
  expect(Math.abs((await listFill(page)).offBy)).toBeGreaterThan(2);
  await openInvoices(page, 390);
  await expect(heading(page)).toBeHidden();
  // A list whose rows scroll on their own (the double scroll) is what nestedScrollers reports.
  expect(await nestedScrollers(page)).toEqual([]);
  await page.evaluate(() => {
    const rows = document.querySelector<HTMLElement>('.ion-page:not(.ion-page-hidden) .data-table--fill .data-table__scroll');
    if (!rows) throw new Error('no rows on the phone');
    Object.assign(rows.style, { maxHeight: '60px', overflowY: 'auto' });
  });
  expect(await nestedScrollers(page)).not.toEqual([]);
  await dropChain();
  await expect(heading(page)).toBeVisible();
});
