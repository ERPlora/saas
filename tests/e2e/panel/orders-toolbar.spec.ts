// BILLING-F43 · Billing › Orders at the three sizes, in Spanish: nothing in the list's toolbar is painted over its title.
// The business picker is as wide as the business's name, so the business is renamed through several lengths. The title
// is measured by its letters, not by its box: a box squeezed under its word let «Descargar» cover «Pedidos».
import type { Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { expect, seededAndSignedIn, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot } from './screen';
import { apiPost } from './session';

const SIZES = [
  { width: 375, height: 667 },
  { width: 820, height: 1180 },
  { width: 1440, height: 900 },
] as const;

const NAMES = ['Café Central', 'Café Central Sol', 'Café Central del Sol', 'Café Central de la Plaza', 'Café Central de la Plaza Mayor de Madrid'];

seededAndSignedIn('products_seed.py', qaAccount('PRODUCTS', panelAccount('products')));

/** The toolbar's items painted over the letters of the title and its count, by test id or class. */
async function itemsOverTitle(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const shown = [...document.querySelectorAll('ion-router-outlet > .ion-page:not(.ion-page-hidden)')].at(-1) ?? document;
    const bar = shown.querySelector('[data-testid="orders-business"]')?.closest('.data-table__bar-main');
    const title = bar?.querySelector('.data-table__title-wrap');
    if (!bar || !title) throw new Error('no titled toolbar with the business picker on screen');
    const walker = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
    const letters: DOMRect[] = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.textContent?.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      letters.push(range.getBoundingClientRect());
    }
    const crosses = (box: DOMRect) =>
      letters.some((text) => box.left < text.right && text.left < box.right && box.top < text.bottom && text.top < box.bottom);
    return [...bar.children]
      .filter((node) => node !== title && node.getBoundingClientRect().width > 0)
      .filter((node) => crosses(node.getBoundingClientRect()))
      .map((node) => node.getAttribute('data-testid') ?? node.className);
  });
}

test('BILLING-F43: nothing in the toolbar of Pedidos covers its title, whatever the business is called and at every size', async ({ page }) => {
  const errors = watchPageErrors(page);
  await page.goto('/dashboard/billing/orders');
  const business = await businessIdOf(page.request, 'Café Central');
  const covered: string[] = [];
  for (const [index, name] of NAMES.entries()) {
    const renamed = await apiPost(page.request, '/api/hubs/businesses/update', { id: business, name });
    expect(renamed.status(), `rename to ${name}`).toBe(200);
    await page.setViewportSize(SIZES[0]);
    await page.goto('/dashboard/billing/orders');
    await expect(page.getByTestId('orders-empty')).toBeVisible();
    await expect(page.getByTestId('orders-business')).toContainText(name);
    for (const size of SIZES) {
      await page.setViewportSize(size);
      await settled(page);
      await page.screenshot({ path: shot(`orders-toolbar-${size.width}x${size.height}-${index}`) });
      const over = await itemsOverTitle(page);
      if (over.length) covered.push(`${size.width}x${size.height} «${name}»: ${over.join(', ')}`);
    }
  }
  expect(covered).toEqual([]);
  expect(errors).toEqual([]);
});
