// What the second audit of the real panel found, checked in Chrome without a window:
//   - the AA theme (`createShell({ contrast: 'aa' })`): the primary, «Retry» on its pink, the links and
//     the hints read ≥ 4.5:1, light and dark (text colour against the colours painted under it);
//   - «Skip to content» inside a landmark of its own, pointing at an element that exists;
//   - at 390 px a business's title is not cut; a manager's deep link says it has no permission;
//     an address that does not exist speaks of the panel, leads to Businesses and offers support;
//   - the one-Free-business limit before the form; a Free business is offered the plans sold at
//     sign-up, and the Store opens on a business that can buy; unpaid invoices have no PDF;
//   - the grouped notice of Businesses in Billing's order, with amounts; a deleted business is
//     recovered from the launcher; «View the invoices» is a 44 px target on a phone.
// Screenshots at 390, 834 and 1440 px, light and dark, go to `$SHOTS_DIR` (/tmp/panel-fix3 by default).
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

import type { Locator, Page } from '@playwright/test';

import { panelAccount } from './accounts';
import { businessIdOf, seedPanel } from './businesses';
import { runSeed } from './django';
import { expect, test } from './fixtures';
import { bell, expectBell, featureNotice } from './notices';
import { watchPageErrors } from './page-events';
import { expectNoSidewaysScroll, settled, VIEWPORTS } from './screen';
import { apiPost, signIn, signInAs } from './session';

const SHOTS_DIR = process.env.SHOTS_DIR ?? '/tmp/panel-fix3';
mkdirSync(SHOTS_DIR, { recursive: true });

/** WCAG 2.x AA for normal text. */
const AA = 4.5;

test.beforeAll(() => {
  seedPanel();
  runSeed('billing_seed.py', 'seed');
});
test.afterAll(() => {
  seedPanel('clear');
  runSeed('billing_seed.py', 'clear');
});

/** The page on screen (Ionic keeps the ones it left in the outlet, hidden). */
const shown = (page: Page) => page.locator('ion-router-outlet > .ion-page:not(.ion-page-hidden)').last();

/**
 * The contrast of an element's text against what is painted under it: its colour (an Ionic button's: its native
 * button's, in its shadow) over the background colours of it and of its ancestors (across shadow roots), composed
 * down to the first opaque one, else the theme's page background. Colours are read through a canvas, so
 * `color-mix()`/`oklab()` values count as painted.
 */
async function contrastOf(target: Locator): Promise<number> {
  return target.evaluate((host) => {
    const el = (host.shadowRoot?.querySelector<HTMLElement>('.button-native') ?? host) as HTMLElement;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
    const rgba = (css: string): [number, number, number, number] => {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = '#000';
      ctx.fillStyle = css;
      ctx.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
      return [r, g, b, a / 255];
    };
    const over = (top: number[], under: number[]): number[] => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
    const layers: number[][] = [];
    let node: Element | null = el;
    while (node) {
      const color = rgba(getComputedStyle(node).backgroundColor);
      if (color[3] > 0) layers.push(color);
      if (color[3] >= 1) break;
      node = node.parentElement ?? ((node.getRootNode() as ShadowRoot).host ?? null);
    }
    const page = rgba(getComputedStyle(document.documentElement).getPropertyValue('--ion-background-color').trim() || '#fff');
    const background = layers.reduceRight<number[]>((under, layer) => over(layer, under), page);
    const text = over(rgba(getComputedStyle(el).color), background);
    const luminance = (c: number[]) => {
      const [r, g, b] = c.slice(0, 3).map((v) => {
        const s = v / 255;
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const [hi, lo] = [luminance(text), luminance(background)].sort((a, b) => b - a);
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
  });
}

test.describe('the AA theme', () => {
  for (const scheme of ['light', 'dark'] as const) {
    test(`the primary, «Retry», the outlined buttons and the hints read ≥ 4.5:1 (${scheme})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme });
      const measured: Record<string, number> = {};
      await signIn(page.request, panelAccount('several'));
      await page.goto('/dashboard/businesses');
      await expect(shown(page).getByTestId('businesses-row').first()).toBeVisible();
      await expect(page.locator('html')).toHaveAttribute('data-ep-contrast', 'aa');
      await settled(page);
      measured['primary «Create business»'] = await contrastOf(shown(page).getByTestId('businesses-add'));
      await page.goto('/launch');
      await expect(page.getByTestId('launch-panel')).toBeVisible();
      await settled(page);
      measured['outlined «Go to the panel»'] = await contrastOf(page.getByTestId('launch-panel'));

      // «Retry» of the panel's error notice, on its pink (`/api/live` refused).
      const bakery = await businessIdOf(page.request, 'Panadería López');
      await page.route(/\/api\/live\?/, (route) =>
        route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: { code: 'service_unavailable', message: 'Down.' } }) }),
      );
      await page.goto(`/dashboard/businesses/${bakery}/summary`);
      await expect(shown(page).getByTestId('business-retry')).toBeVisible();
      await settled(page);
      measured['«Retry» on the error notice'] = await contrastOf(shown(page).getByTestId('business-retry'));
      await page.unroute(/\/api\/live\?/);

      await signInAs(page, panelAccount('billing'));
      await page.goto('/dashboard/billing/invoices');
      await expect(shown(page).getByTestId('invoices-row').first()).toBeVisible();
      await settled(page);
      measured['the table’s «Download»'] = await contrastOf(shown(page).getByTestId('invoices-download').or(shown(page).getByTestId('invoices-list-actions')));
      measured['the table’s «Filters» funnel'] = await contrastOf(shown(page).getByTestId('invoices-filters-toggle'));
      const plaza = await businessIdOf(page.request, 'Bar La Plaza');
      await page.goto(`/dashboard/store/plans?business=${plaza}`);
      const hint = shown(page).getByTestId('plan-hint').first();
      await expect(hint).toBeVisible();
      await settled(page);
      measured['plan hint «Pay the pending invoice first»'] = await contrastOf(hint);

      console.log(`contrast (${scheme}):`, JSON.stringify(measured));
      for (const [what, ratio] of Object.entries(measured)) expect(ratio, `${what} (${scheme})`).toBeGreaterThanOrEqual(AA);
    });
  }
});

test.describe('the chrome', () => {
  test('«Skip to content» lives in a landmark of its own and points at an element that exists', async ({ page }) => {
    await signIn(page.request, panelAccount('several'));
    await page.goto('/dashboard/businesses');
    await expect(shown(page).getByTestId('businesses-row').first()).toBeVisible();
    const skip = await page.evaluate(() => {
      const first = document.body.firstElementChild;
      const link = document.getElementById('skip-to-content') as HTMLAnchorElement | null;
      const target = link?.getAttribute('href')?.slice(1) ?? '';
      return { tag: first?.tagName, label: first?.getAttribute('aria-label'), inside: !!link && !!first?.contains(link), target: !!document.getElementById(target) };
    });
    expect(skip).toEqual({ tag: 'NAV', label: 'Shortcuts', inside: true, target: true });
    await page.keyboard.press('Tab');
    await expect(page.locator('#skip-to-content')).toBeFocused();
  });

  test('at 390 px a business’s title is whole; a manager’s deep link says it has no permission', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await signIn(page.request, panelAccount('several'));
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await page.goto(`/dashboard/businesses/${bakery}/members`);
    await expect(shown(page).getByTestId('business-header')).toBeVisible();
    await settled(page);
    const title = await shown(page)
      .locator('.app-topbar ion-title')
      .evaluate((el) => {
        const box = el.shadowRoot?.querySelector<HTMLElement>('.toolbar-title') ?? (el as HTMLElement);
        return { text: el.textContent?.trim().replace(/\s+/g, ' '), cut: box.scrollWidth > box.clientWidth + 1 };
      });
    // The name and the section on screen («Panadería López Members»), whole.
    expect(title).toEqual({ text: 'Panadería López Members', cut: false });
    await page.screenshot({ path: join(SHOTS_DIR, 'business-members-390-light.png') });

    const ana = await businessIdOf(page.request, 'Peluquería Ana');
    await page.goto(`/dashboard/businesses/${ana}/members`);
    const error = shown(page).getByTestId('business-error');
    await expect(error).toContainText('You do not have permission to manage this business');
    await expect(error).toContainText('Your role does not allow it. If you need it, ask the owner.');
    await expect(error).not.toContainText('connection');
    await expect(shown(page).getByTestId('business-retry')).toHaveCount(0);
    await page.screenshot({ path: join(SHOTS_DIR, 'business-forbidden-390-light.png') });
  });

  test('an address that does not exist speaks of the panel, offers support and leads to Businesses', async ({ page }) => {
    await signIn(page.request, panelAccount('several'));
    // «Contact Support» writes to the same address as the entrance's error page (PUBLIC-F18).
    await page.goto('/login/error?code=invalid_hub');
    const support = await page.getByRole('link', { name: 'Contact Support' }).getAttribute('href');
    expect(support).toMatch(/^mailto:.+@/);
    await page.goto('/dashboard/no-such-page');
    const notFound = shown(page).getByTestId('not-found');
    await expect(notFound).toContainText('The address you opened is not part of the panel.');
    await expect(notFound).not.toContainText('hub');
    await expect(notFound.getByRole('link', { name: 'Contact Support' })).toHaveAttribute('href', support!);
    for (const viewport of [...VIEWPORTS, { width: 1280, height: 665 }]) {
      await page.setViewportSize(viewport);
      await expectNoSidewaysScroll(page, `not found at ${viewport.width}`);
      await expect(shown(page).getByTestId('not-found-support')).toBeInViewport({ ratio: 1 });
    }
    await shown(page).getByTestId('not-found-home').click();
    await expect(page).toHaveURL(/\/dashboard\/businesses$/);
  });
});

test.describe('creating and buying', () => {
  test('with its Free business taken, «Create business» says so before any form and leads to its plan', async ({ page }) => {
    const errors = watchPageErrors(page);
    await signIn(page.request, panelAccount('several'));
    await page.goto('/dashboard/businesses');
    await shown(page).getByTestId('businesses-add').click();
    const limit = page.getByTestId('create-free-limit');
    await expect(limit).toContainText('You already have a free business');
    await expect(limit).toContainText('yours is Café Central');
    await expect(page.getByTestId('create-name')).toHaveCount(0);
    await settled(page);
    await page.screenshot({ path: join(SHOTS_DIR, 'businesses-create-limit-1280-light.png') });
    const cafe = await businessIdOf(page.request, 'Café Central');
    await page.getByTestId('create-free-limit-store').click();
    await expect(page).toHaveURL(new RegExp(`/dashboard/store/plans\\?business=${cafe}$`));
    expect(errors).toEqual([]);
  });

  test('a Free business is offered the plans sold at sign-up; the Store opens on one that can buy', async ({ page }) => {
    await signIn(page.request, panelAccount('billing'));
    await page.goto('/dashboard/store/plans');
    await expect(shown(page).getByTestId('store-plans')).toBeVisible();
    // Bar La Plaza and Bar Norte owe an invoice: not the business it opens on.
    await expect(shown(page).getByTestId('store-unpaid')).toHaveCount(0);
    const cafe = await businessIdOf(page.request, 'Café Central');
    await page.goto(`/dashboard/store/plans?business=${cafe}`);
    await expect(shown(page).getByTestId('plan-name')).toHaveText(['Free', 'Starter', 'Standard']);
    await expect(shown(page).getByTestId('store-plans-later')).toHaveText('Pro, Enterprise, and Max: available after moving to Starter.');
    // The server refuses an upgrade-only plan to a Free business too.
    const refused = await apiPost(page.request, '/api/billing/checkout/start', { hub_id: cafe, plan: 'pro', interval: 'month' });
    expect(refused.status()).toBe(409);
    expect(((await refused.json()) as { error: { code: string } }).error.code).toBe('billing.plan_upgrade_only');
  });

  test('unpaid invoices have no PDF; the bell has them, the most urgent first, with its amount', async ({ page }) => {
    await signIn(page.request, panelAccount('billing'));
    await page.goto('/dashboard/billing/invoices');
    await expect(shown(page).getByTestId('invoices-row').first()).toBeVisible();
    const unpaid = shown(page).locator('[data-testid="invoices-row"]').filter({ hasText: /Not collected/ });
    await expect(unpaid).toHaveCount(2);
    for (const row of await unpaid.all()) await row.locator('ion-checkbox').click();
    await expect(shown(page).getByTestId('invoices-pdf-selected')).toHaveText('0');
    await expect(shown(page).getByRole('button', { name: 'Download PDF (0)' })).toBeVisible();
    await expect(shown(page).getByTestId('invoices-selection-note')).toHaveText(
      '2 selected invoices are unpaid: an unpaid invoice has no PDF until it is paid.',
    );
    // Bar La Plaza's grace ends first: it leads, with what it owes; Bar Norte follows in a row.
    const first = await featureNotice(page, 'Bar La Plaza');
    await expect(first.locator('.action-featured__figure')).toHaveText('€36.29');
    await expect(page.getByTestId('action-row')).toHaveText([/^Bar Norte has an unpaid invoice/]);
  });

  test('a deleted business is recovered from the launcher', async ({ page }) => {
    const errors = watchPageErrors(page);
    await signIn(page.request, panelAccount('one'));
    const bakery = await businessIdOf(page.request, 'Panadería López');
    const deleted = await apiPost(page.request, '/api/hubs/businesses/delete', { id: bakery, confirm_name: 'Panadería López' });
    expect(deleted.status(), await deleted.text()).toBe(200);
    await page.goto('/launch');
    const recover = page.getByTestId('recover-business');
    await expect(recover).toHaveAttribute('title', 'Recover business');
    await expect(page.getByTestId('launch-open')).toHaveCount(0);
    await settled(page);
    await page.screenshot({ path: join(SHOTS_DIR, 'launch-deleted-1280-light.png') });
    await recover.click();
    await expect(page.getByTestId('launch-open')).toBeVisible();
    expect(errors).toEqual([]);
  });

  test('the bell with the unpaid invoices is a 44 px target on a phone', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await signIn(page.request, panelAccount('billing'));
    await page.goto('/dashboard/billing/subscriptions');
    await expectBell(page, 2);
    const box = await bell(page).boundingBox();
    expect(box && box.height >= 44 && box.width >= 44).toBe(true);
  });
});

test.describe('screenshots for the supervisor', () => {
  const SCREENS: Array<[string, string, string, string]> = [
    ['launch', 'several', '/launch', 'launch-business'],
    ['businesses', 'billing', '/dashboard/businesses', 'businesses-row'],
    ['business-summary', 'several', 'bakery:summary', 'business-header'],
    ['store-plans-free', 'billing', 'cafe:store', 'store-plans'],
    ['billing-invoices', 'billing', '/dashboard/billing/invoices', 'invoices-row'],
  ];
  for (const scheme of ['light', 'dark'] as const) {
    test(`390, 834 and 1440 px (${scheme})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme });
      let account = '';
      for (const [name, who, where, ready] of SCREENS) {
        if (who !== account) {
          await signInAs(page, panelAccount(who));
          account = who;
        }
        let path = where;
        if (where === 'bakery:summary') path = `/dashboard/businesses/${await businessIdOf(page.request, 'Panadería López')}/summary`;
        if (where === 'cafe:store') path = `/dashboard/store/plans?business=${await businessIdOf(page.request, 'Café Central')}`;
        for (const width of [390, 834, 1440]) {
          await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
          await page.goto(path);
          await expect(shown(page).getByTestId(ready).first()).toBeVisible();
          await settled(page);
          await page.screenshot({ path: join(SHOTS_DIR, `${name}-${width}-${scheme}.png`) });
        }
      }
    });
  }
});
