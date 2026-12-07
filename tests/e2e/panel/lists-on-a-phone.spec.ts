// flow: none — regression test of the panel's lists
// The panel's six lists (Businesses, Team, Invoices, Subscriptions, Sessions and API keys) in Chrome, in English and in
// Spanish: on a phone each row keeps its name and, beside it, the datum that matters most (a status, the last use or
// the expiry); the rest waits under the row. Subscriptions keeps its leading action instead, a button that never folds.
// At every size no status is broken inside a word. Screenshots at 390, 820 and 1280 px, and at 390 with the first row
// open.
import type { Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { businessIdOf, seedPanel } from './businesses';
import { runSeed } from './django';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot, sidewaysScroll } from './screen';
import { apiPost, signIn } from './session';

const BILLING = qaAccount('BILLING', panelAccount('billing'));
const SIZES = [
  { width: 390, height: 844 },
  { width: 820, height: 1180 },
  { width: 1280, height: 900 },
] as const;

interface List {
  name: string;
  account: () => { email: string; password: string };
  /** The page's address, once what it lists exists. */
  path: (page: Page) => Promise<string>;
  row: string;
  /** The columns in the table on a phone. */
  phone: Record<'en' | 'es', string[]>;
  /** What else the list must show right on a phone. */
  onPhone?: (page: Page) => Promise<void>;
}

/** How far each business's name starts from where its cell's content starts, in px: a name that takes two lines
 *  starts at the edge as the others do, the one that opens the business (a button) too. */
async function namesIndent(page: Page): Promise<number[]> {
  return page.getByTestId('business-name').evaluateAll((names) =>
    names.map((name) => {
      const cell = name.closest('th') as HTMLElement;
      const text = document.createRange();
      text.selectNodeContents(name);
      const first = [...text.getClientRects()].reduce((left, rect) => Math.min(left, rect.left), Number.POSITIVE_INFINITY);
      return Math.round(first - cell.getBoundingClientRect().left - parseFloat(getComputedStyle(cell).paddingLeft));
    }),
  );
}

const LISTS: List[] = [
  {
    name: 'businesses',
    account: () => panelAccount('several'),
    path: async () => '/dashboard/businesses',
    row: 'businesses-row',
    phone: { en: ['Business', 'Status'], es: ['Negocio', 'Estado'] },
    onPhone: async (page) => expect(await namesIndent(page)).toEqual([0, 0, 0, 0]),
  },
  {
    name: 'members',
    account: () => panelAccount('several'),
    path: async (page) => `/dashboard/businesses/${await businessIdOf(page.request, 'Panadería López')}/members`,
    row: 'members-row',
    phone: { en: ['Name', 'Status'], es: ['Nombre', 'Estado'] },
  },
  {
    name: 'invoices',
    account: () => BILLING,
    path: async () => '/dashboard/billing/invoices',
    row: 'invoices-row',
    phone: { en: ['Invoice', 'Status'], es: ['Factura', 'Estado'] },
  },
  {
    name: 'subscriptions',
    account: () => BILLING,
    path: async () => '/dashboard/billing/subscriptions',
    row: 'subscriptions-row',
    phone: { en: ['Business'], es: ['Negocio'] },
  },
  {
    name: 'sessions',
    account: () => panelAccount('several'),
    path: async () => '/dashboard/account/security',
    row: 'sessions-row',
    phone: { en: ['Device', 'Last used'], es: ['Dispositivo', 'Último uso'] },
  },
  {
    name: 'api-keys',
    account: () => panelAccount('several'),
    path: async (page) => {
      const made = await apiPost(page.request, '/api/accounts/api-keys', { name: 'Gestoría Martínez', scopes: ['hubs.read'], expires_in_days: 90 });
      expect(made.status(), await made.text()).toBe(201);
      return '/dashboard/account/api-keys';
    },
    row: 'api-keys-row',
    phone: { en: ['Name', 'Expires'], es: ['Nombre', 'Caduca'] },
  },
];

test.beforeAll(() => {
  seedPanel();
  runSeed('billing_seed.py', 'seed');
});
test.afterAll(() => {
  seedPanel('clear');
  runSeed('billing_seed.py', 'clear');
});

/** The headers of the columns in the table on screen: the arrow's «+N» and the actions are not columns. */
async function columnHeaders(page: Page): Promise<string[]> {
  return page
    .locator('.ion-page:not(.ion-page-hidden) .data-table__table > thead th.data-table__cell--header:not(.data-table__cell--expand):not(.data-table__cell--actions)')
    .allInnerTexts()
    .then((texts) => texts.map((text) => text.trim()));
}

/** The status labels in the table narrower than their widest word, so broken or cut inside it: a status column keeps
 *  at least the widest word of its labels in both languages. */
async function brokenLabels(page: Page): Promise<string[]> {
  return page.locator('.ion-page:not(.ion-page-hidden) .data-table__table tbody .status-pill__label').evaluateAll((labels) =>
    labels.flatMap((label) => {
      const box = label as HTMLElement;
      const shown = box.getBoundingClientRect().width;
      const before = box.style.cssText;
      // Not shrunk by the pill around it: alone, as wide as its widest word.
      box.style.flex = 'none';
      box.style.width = 'min-content';
      const word = box.getBoundingClientRect().width;
      box.style.cssText = before;
      return shown + 0.5 < word ? [box.textContent?.trim() ?? ''] : [];
    }),
  );
}

for (const lang of ['en', 'es'] as const) {
  for (const list of LISTS) {
    test(`${list.name} (${lang}): on a phone the name and what matters most; the rest under the row`, async ({ page }) => {
      const errors = watchPageErrors(page);
      await signIn(page.request, list.account());
      const language = await apiPost(page.request, '/api/accounts/preferences', { language: lang });
      expect(language.status(), await language.text()).toBe(200);
      const path = await list.path(page);
      for (const size of SIZES) {
        await page.setViewportSize(size);
        await page.goto(path);
        await expect(page.getByTestId(list.row).first()).toBeVisible();
        await settled(page);
        expect(await sidewaysScroll(page), `${list.name} at ${size.width}`).toEqual([]);
        expect(await brokenLabels(page), `a status broken inside a word at ${size.width}`).toEqual([]);
        await page.screenshot({ path: shot(`LISTS-${list.name}-${size.width}-${lang}`) });
        if (size.width !== 390) continue;
        expect(await columnHeaders(page)).toEqual(list.phone[lang]);
        await list.onPhone?.(page);
        await page.getByTestId(list.row).first().locator('.data-table__expand').click();
        await expect(page.locator('.data-table__child').first()).toBeVisible();
        await settled(page);
        await page.screenshot({ path: shot(`LISTS-${list.name}-390-open-${lang}`) });
      }
      expect(errors).toEqual([]);
    });
  }
}
