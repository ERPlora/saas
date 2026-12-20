// The buyer's guides (/guides/, public/guides.py) in a real browser, under the public web's CSP with zero violations:
// the index links every guide, a guide reads whole with its questions, and the comparison's table scrolls inside its
// own box instead of making the page scroll sideways on a phone, in English and in Spanish. The captures stay in
// `.artifacts/guides/` for review.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

import type { Page } from '@playwright/test';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';
import { ARTIFACTS, watch } from './public-web';

const SHOTS = join(ARTIFACTS, 'guides');
const WIDTHS = [390, 820, 1440];
const PAGES = [
  { language: 'en', index: '/guides/', comparison: '/guides/how-to-compare-hospitality-pos/' },
  { language: 'es', index: '/es/guias/', comparison: '/es/guias/como-comparar-tpv-hosteleria/' },
];

/** The page at each width, nothing scrolling sideways, captured whole as `<name>-<width>.png`. */
async function captureAtEveryWidth(page: Page, name: string) {
  mkdirSync(SHOTS, { recursive: true });
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    await page.reload();
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    expect(await horizontalOverflow(page), `${name} at ${width}px`).toBe(0);
    await page.screenshot({ path: join(SHOTS, `${name}-${width}.png`), fullPage: true });
  }
}

for (const { language, index, comparison } of PAGES) {
  test(`the index leads to the six guides and the comparison reads whole (${language})`, async ({ page }) => {
    const clean = await watch(page);
    await page.goto(index);

    const cards = page.locator('main a.ep-feature-card');
    await expect(cards).toHaveCount(6);
    await captureAtEveryWidth(page, `index-${language}`);

    await page.locator(`main a[href="${comparison}"]`).click();
    await expect(page).toHaveURL(comparison);
    await expect(page.locator('main table')).toBeVisible();
    await expect(page.locator('main h3').first()).toBeVisible();
    await captureAtEveryWidth(page, `comparison-${language}`);

    await page.getByRole('link', { name: language === 'es' ? 'Todas las guías' : 'All guides' }).click();
    await expect(page).toHaveURL(index);
    await clean(`the guides in ${language}`);
  });
}
