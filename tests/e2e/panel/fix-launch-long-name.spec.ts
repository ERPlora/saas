// flow: ACCOUNTS-F28
// The entry with one business whose name is long: on a phone the whole name reads, wrapped over as many lines as it
// needs (also a name with nowhere to break but inside the word), and on the wider sizes it stays on the one line it
// fits. Accounts of the spec itself, created through the API as the panel creates them.
import { type Page } from '@playwright/test';

import { createAccountWarm, removeAccountsWarm } from './accounts';
import { readyBusinessOn } from './businesses';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot, sidewaysScroll } from './screen';
import { signIn } from './session';

const PREFIX = 'e2e-launchname-';
const PASSWORD = 'Panadero-de-la-esquina-26';
// 29 characters: wider than the card's text box on a 375 px phone, so it must wrap to be read whole.
const LONG_NAME = 'Panadería López de la Esquina';
// 31 characters with no space: nowhere to break but inside the word.
const ONE_WORD = 'PanaderíaLópezDeLaEsquinaGrande';
const SIZES = [
  { width: 375, height: 667 },
  { width: 820, height: 1180 },
  { width: 1440, height: 900 },
] as const;

test.beforeAll(() => removeAccountsWarm(PREFIX));
test.afterAll(() => removeAccountsWarm(PREFIX));

/** How each business name on screen is laid out: the lines it takes and the pixels of it hidden past its box. */
function nameLayout(page: Page): Promise<Array<{ name: string; lines: number; hidden: number }>> {
  return page.evaluate(() => {
    const shown = [...document.querySelectorAll('ion-router-outlet > .ion-page:not(.ion-page-hidden)')].at(-1) ?? document;
    return [...shown.querySelectorAll<HTMLElement>('[data-testid="launch-business"] h2')].map((h2) => {
      const lineHeight = parseFloat(getComputedStyle(h2).lineHeight);
      return {
        name: h2.textContent?.trim() ?? '',
        lines: Math.round(h2.getBoundingClientRect().height / lineHeight),
        hidden: Math.max(0, Math.round(h2.scrollWidth - h2.clientWidth)),
      };
    });
  });
}

/** A fresh account speaking Spanish with one ready business called `name`, signed in on the page's context. */
async function accountWithOneBusiness(page: Page, tag: string, name: string): Promise<void> {
  const email = `${PREFIX}${tag}-${Date.now()}@example.com`;
  await createAccountWarm(email, PASSWORD, { language: 'es', firstName: 'Laura', lastName: 'Martín' });
  await signIn(page.request, { email, password: PASSWORD });
  await readyBusinessOn(page.request, name, 'free');
}

test('a long business name reads whole on a phone and stays on one line where it fits', async ({ page }) => {
  const errors = watchPageErrors(page);
  await accountWithOneBusiness(page, 'spaced', LONG_NAME);
  for (const size of SIZES) {
    await page.setViewportSize(size);
    await page.goto('/launch');
    const heading = page.getByTestId('launch-business').locator('h2');
    await expect(heading).toHaveText(LONG_NAME);
    await settled(page);
    const [layout] = await nameLayout(page);
    expect(layout?.hidden ?? -1, `the name hides pixels at ${size.width}×${size.height}`).toBe(0);
    // On the phone it wraps over two lines or more; where it fits it stays on one, as before.
    const lines = layout?.lines ?? 0;
    if (size.width === 375) expect(lines, `the name wraps at ${size.width}×${size.height}`).toBeGreaterThanOrEqual(2);
    else expect(lines, `the name stays on one line at ${size.width}×${size.height}`).toBe(1);
    expect(await sidewaysScroll(page), `/launch scrolls sideways at ${size.width} px`).toEqual([]);
    await page.screenshot({ path: shot(`fix-launch-long-name-${size.width}x${size.height}`) });
  }
  expect(errors).toEqual([]);
});

test('a name with nowhere to break still reads whole on a phone', async ({ page }) => {
  const errors = watchPageErrors(page);
  await accountWithOneBusiness(page, 'oneword', ONE_WORD);
  await page.setViewportSize(SIZES[0]);
  await page.goto('/launch');
  await expect(page.getByTestId('launch-business').locator('h2')).toHaveText(ONE_WORD);
  await settled(page);
  const [layout] = await nameLayout(page);
  expect(layout?.hidden ?? -1, 'the one-word name hides pixels at 375×667').toBe(0);
  expect(layout?.lines ?? 0, 'the one-word name wraps at 375×667').toBeGreaterThanOrEqual(2);
  expect(await sidewaysScroll(page), '/launch scrolls sideways at 375 px').toEqual([]);
  await page.screenshot({ path: shot('fix-launch-long-name-oneword-375x667') });
  expect(errors).toEqual([]);
});
