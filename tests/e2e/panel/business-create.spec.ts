// Creating a business in Chrome: the empty Businesses holds the sign-up form; the address follows the
// name; after «Create my business» the dialog shows the preparation and the row appears «Preparing»
// through the live list; when the Hub reports it ready (here the spec plays the Hub: a signed
// `POST /internal/hubs/{id}/ready`, as the Hub sends it) the dialog says it is ready and the row is «Active».
// The panel's Django (project.ts) sends its calls to the Hub nowhere: a Hub running locally never
// provisions this throwaway business (no orphan database), and the SaaS keeps the registry pending as
// when the Hub is away.
import type { Locator, Page } from '@playwright/test';

import { panelAccount, provenAccount, removeAccountsOf } from './accounts';
import { businessIdOf, holdBusinessCreation, readyBusinessOn, seedPanel } from './businesses';
import { expect, test } from './fixtures';
import { internalSecret, reportBusinessReady } from './hub';
import { watchPageErrors } from './page-events';
import { catalogueText, sidewaysScroll, VIEWPORTS } from './screen';
import { signIn } from './session';

/** The accounts of the address-wrapping test (saas#293), removed after the run. */
const PREFIX = 'e2e-create-host-';
const PASSWORD = 'e2e-create-host-password';

test.beforeAll(() => seedPanel());
// What reportBusinessReady signs with, read here and not inside a test (hub.ts, internalSecret).
test.beforeAll(() => internalSecret());
test.afterAll(() => {
  seedPanel('clear');
  removeAccountsOf(PREFIX);
});

test('create → Preparing → the Hub reports it ready → Ready', async ({ page }) => {
  const errors = watchPageErrors(page);
  await signIn(page.request, panelAccount('creator'));
  await page.goto('/dashboard/businesses');
  await expect(page.getByTestId('businesses-empty')).toContainText('Create your first business');

  await page.getByTestId('create-name').locator('input').fill('Pastelería Dulce E2E');
  await expect(page.getByTestId('create-address')).toContainText('Your address will be pasteleria-dulce-e2e');
  await page.getByTestId('create-submit').click();

  await expect(page.getByTestId('create-modal')).toContainText('Preparing Pastelería Dulce E2E');
  await expect(page.getByTestId('create-modal')).toContainText('Business created');
  const row = page.getByTestId('businesses-row').filter({ hasText: 'Pastelería Dulce E2E' });
  await expect(row).toContainText('Preparing');

  await reportBusinessReady(page.request, await businessIdOf(page.request, 'Pastelería Dulce E2E'));

  await expect(page.getByTestId('create-modal')).toContainText('Your business is ready');
  await expect(page.getByTestId('create-modal-open')).toBeVisible();
  await page.getByTestId('create-modal-close-list').click();
  await expect(row).toContainText('Active');
  expect(errors).toEqual([]);
});

// saas#1114 (HUBS-F04): the live list can bring the new business before the answer to «Create my business» and take
// the form off the screen (as the account's Free one in the dialog, as a row in the empty Businesses, as the one business
// on the entry). Here that answer is held until the new business is listed: each place still goes on to its preparation.
async function freshAccount(page: Page, name: string): Promise<void> {
  const email = `${PREFIX}${name}-${Date.now()}@example.com`;
  provenAccount(email, PASSWORD);
  await signIn(page.request, { email, password: PASSWORD });
}

test('HUBS-F04: in the dialog, the new business listed before its answer still ends in its preparation', async ({ page }) => {
  const errors = watchPageErrors(page);
  await freshAccount(page, 'dialog');
  await readyBusinessOn(page.request, 'Paid Corner E2E', 'starter');
  await page.goto('/dashboard/businesses');
  await expect(page.getByTestId('businesses-row').filter({ hasText: 'Paid Corner E2E' })).toBeVisible();

  const release = await holdBusinessCreation(page);
  await page.getByTestId('businesses-add').click();
  await page.getByTestId('create-name').locator('input').fill('Listed First E2E');
  await page.getByTestId('create-modal-submit').click();
  await expect(page.getByTestId('businesses-row').filter({ hasText: 'Listed First E2E' })).toBeVisible();
  release();

  await expect(page.getByTestId('create-modal')).toContainText('Preparing Listed First E2E');
  await expect(page.getByTestId('create-free-limit')).toHaveCount(0);
  await expect(page.getByTestId('create-modal-close')).not.toHaveAttribute('disabled');
  expect(errors).toEqual([]);
});

test('HUBS-F04: in the empty Businesses, the new business listed before its answer still opens its preparation', async ({ page }) => {
  const errors = watchPageErrors(page);
  await freshAccount(page, 'empty');
  await page.goto('/dashboard/businesses');
  await expect(page.getByTestId('businesses-empty')).toBeVisible();

  const release = await holdBusinessCreation(page);
  await page.getByTestId('create-name').locator('input').fill('Empty List E2E');
  await page.getByTestId('create-submit').click();
  await expect(page.getByTestId('businesses-row').filter({ hasText: 'Empty List E2E' })).toBeVisible();
  release();

  await expect(page.getByTestId('create-modal')).toContainText('Preparing Empty List E2E');
  expect(errors).toEqual([]);
});

test('HUBS-F04: on the entry, the new business listed before its answer still shows its preparation', async ({ page }) => {
  const errors = watchPageErrors(page);
  await freshAccount(page, 'entry');
  await page.goto('/launch');
  await expect(page.getByRole('heading', { name: 'Create your business' })).toBeVisible();

  const release = await holdBusinessCreation(page);
  await page.getByTestId('create-name').locator('input').fill('Entry First E2E');
  await page.getByTestId('create-submit').click();
  await expect(page.getByTestId('create-name')).toHaveCount(0);
  release();

  await expect(page.getByRole('heading', { name: 'Preparing Entry First E2E' })).toBeVisible();
  expect(errors).toEqual([]);
});

/** The painted lines of `host`'s text, one entry per line box (each character measured where it lands). */
function paintedLines(host: Locator): Promise<string[]> {
  return host.evaluate((element) => {
    const lines: { top: number; text: string }[] = [];
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      for (let index = 0; index < (node.textContent ?? '').length; index += 1) {
        const range = document.createRange();
        range.setStart(node, index);
        range.setEnd(node, index + 1);
        const top = Math.round(range.getBoundingClientRect().top);
        const line = lines.find((candidate) => Math.abs(candidate.top - top) < 2);
        if (line) line.text += node.textContent![index];
        else lines.push({ top, text: node.textContent![index] });
      }
    }
    return lines.sort((a, b) => a.top - b.top).map((line) => line.text);
  });
}

// saas#293 (HUBS-F01): on a phone the address «Create your business» proposes broke at the hyphen («casa- / lucia.…»), as
// if it were two addresses. Like the launcher's own addresses (HostName) it breaks only after a dot, and
// only when it does not fit on a line of its own: a two-word name's address stays on one line at 390 px, the longest a
// name proposes (a 30-character base) stays inside the hint. In both languages (the account's language wins on the panel).
const NAMES = [
  { name: 'Casa Lucía', host: /^casa-lucia(-\d+)?\./, oneLineOnPhone: true },
  { name: 'Peluquería y Estética Hermanas Fernández', host: /^peluqueria-y-estetica-hermanas(-\d+)?\./, oneLineOnPhone: false },
] as const;

for (const language of ['en', 'es'] as const) {
  test(`HUBS-F01 (${language}): the proposed address breaks only after a dot, on one line on a phone`, async ({ page }) => {
    const errors = watchPageErrors(page);
    const email = `${PREFIX}${language}-${Date.now()}@example.com`;
    provenAccount(email, PASSWORD, language);
    await signIn(page.request, { email, password: PASSWORD });
    await page.goto('/launch');
    await expect(page.getByRole('heading', { name: catalogueText('hubs', language, 'hubs.launch.first.title') })).toBeVisible();
    const hint = page.getByTestId('create-address');
    const host = hint.locator('.mono');

    for (const { name, host: proposed, oneLineOnPhone } of NAMES) {
      await page.setViewportSize(VIEWPORTS[2]);
      await page.getByTestId('create-name').locator('input').fill(name);
      await expect(host).toHaveText(proposed);
      const address = (await host.textContent())!;
      await expect(hint).toHaveText(catalogueText('hubs', language, 'hubs.create.address', { host: address }));

      for (const size of VIEWPORTS) {
        const where = `${name} at ${size.width} px`;
        await page.setViewportSize(size);
        const lines = await paintedLines(host);
        expect(lines.join(''), where).toBe(address);
        for (const line of lines.slice(0, -1)) expect(line, `${where}: a line of ${JSON.stringify(lines)}`).toMatch(/\.$/);
        if (oneLineOnPhone && size.width === 390) expect(lines, `${where}: the address on one line`).toHaveLength(1);
        const [hostBox, hintBox] = [await host.boundingBox(), await hint.boundingBox()];
        expect(hostBox!.x + hostBox!.width, `${where}: inside the hint`).toBeLessThanOrEqual(hintBox!.x + hintBox!.width + 0.5);
        expect(await sidewaysScroll(page), where).toEqual([]);
      }
    }
    expect(errors).toEqual([]);
  });
}
