// flow: HUBS-F09
// The list of businesses without rows to show, in Chrome. Empty, its sign-up form stays between the toolbar and the
// footer of the table at every size, also on a tablet held sideways (1280×665), where it is taller than its room and
// scrolls there from its heading to its last line. And a business is found by the address its row shows.
import { type Page } from '@playwright/test';

import { removeAccountsWarm, signInNewAccount } from './accounts';
import { readyBusinessOn } from './businesses';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { catalogueText, settled, shot, sidewaysScroll } from './screen';

const PREFIX = 'e2e-list-empty-';
const PASSWORD = 'Masa-madre-y-centeno-26';
const SIZES = [
  { width: 1280, height: 665 },
  { width: 820, height: 1180 },
  { width: 375, height: 667 },
  { width: 1440, height: 900 },
] as const;

test.beforeAll(() => removeAccountsWarm(PREFIX));
test.afterAll(() => removeAccountsWarm(PREFIX));

/** What of the empty list's content is painted over the toolbar or the footer of its table, with the pixels it takes. */
function overTheTable(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const shown = [...document.querySelectorAll('ion-router-outlet > .ion-page:not(.ion-page-hidden)')].at(-1) ?? document;
    const empty = shown.querySelector('[data-testid="businesses-empty"]')!;
    const room = empty.parentElement!;
    const clipped = getComputedStyle(room).overflowY !== 'visible';
    const painted = (clipped ? room : empty).getBoundingClientRect();
    const bar = shown.querySelector('.data-table__bar')!.getBoundingClientRect();
    const foot = shown.querySelector('.data-table__pager')!.getBoundingClientRect();
    const found: string[] = [];
    if (painted.top < bar.bottom - 0.5) found.push(`toolbar: ${Math.round(bar.bottom - painted.top)} px`);
    if (painted.bottom > foot.top + 0.5) found.push(`footer: ${Math.round(painted.bottom - foot.top)} px`);
    return found;
  });
}

for (const { language, locale } of [
  { language: 'en', locale: 'en-US' },
  { language: 'es', locale: 'es-ES' },
] as const) {
  test.describe(`in ${language}`, () => {
    test.use({ locale });

    test('the empty list keeps its sign-up form between its toolbar and its footer, whole within reach', async ({ page }) => {
      const errors = watchPageErrors(page);
      await signInNewAccount(page.request, `${PREFIX}${language}-${Date.now()}@example.com`, PASSWORD, { language });
      await page.setViewportSize(SIZES[0]);
      await page.goto('/dashboard/businesses');
      const empty = page.getByTestId('businesses-empty');
      const heading = empty.getByRole('heading', { name: catalogueText('hubs', language, 'hubs.list.empty.heading') });
      await expect(heading).toBeVisible();

      for (const size of SIZES) {
        const where = `${size.width}×${size.height}`;
        await page.setViewportSize(size);
        await settled(page);
        expect(await overTheTable(page), `the form covers the table at ${where}`).toEqual([]);
        await expect(heading, where).toBeInViewport({ ratio: 1 });
        expect(await sidewaysScroll(page), where).toEqual([]);
        await page.screenshot({ path: shot(`hubs-list-empty-${size.width}x${size.height}-${language}`) });

        for (const last of [page.getByTestId('create-submit'), empty.getByText(catalogueText('hubs', language, 'hubs.list.empty.invited'))]) {
          await last.scrollIntoViewIfNeeded();
          await expect(last, where).toBeInViewport({ ratio: 1 });
        }
        expect(await overTheTable(page), `scrolled to its end, the form covers the table at ${where}`).toEqual([]);
        await page.screenshot({ path: shot(`hubs-list-empty-end-${size.width}x${size.height}-${language}`) });
        await heading.scrollIntoViewIfNeeded();
      }
      expect(errors).toEqual([]);
    });
  });
}

test('a business is found by the whole address its row shows', async ({ page }) => {
  await signInNewAccount(page.request, `${PREFIX}search-${Date.now()}@example.com`, PASSWORD, { language: 'en' });
  // Each business is born on Free, which an account holds once: the first moves to a paid plan.
  await readyBusinessOn(page.request, 'Bar Manolo', 'starter');
  await readyBusinessOn(page.request, 'Peluquería Ana', 'free');
  await page.setViewportSize(SIZES[0]);
  await page.goto('/dashboard/businesses');
  const rows = page.getByTestId('businesses-row');
  await expect(rows).toHaveCount(2);
  const address = (await rows.filter({ hasText: 'Bar Manolo' }).getByTestId('business-host').innerText()).trim();
  expect(address).toMatch(/^bar-manolo\S*\.\S+$/);

  await page.getByTestId('businesses-search').locator('input').fill(address);

  await expect(rows).toHaveCount(1);
  await expect(rows).toContainText('Bar Manolo');
  await page.screenshot({ path: shot('hubs-list-search-by-address') });
});
