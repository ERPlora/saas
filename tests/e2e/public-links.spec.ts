// The ways from the home into the business types and the guides (PUBLIC-F01, PUBLIC-F05) in a real browser, in both
// languages: the strip under the hero, the footer's column, the guides that close the home and the guide of a business
// type. The captures stay in `.artifacts/links/` for review.
import type { Page } from '@playwright/test';

import { expect, test } from './public-test';
import { captureAtEveryWidth, seedIndustries, watch } from './public-web';

test.beforeAll(seedIndustries);

const PAGES = [
  { language: 'en', home: '/en/', bar: '/en/industries/bar/', guide: '/en/guides/free-bar-pos-verifactu/' },
  { language: 'es', home: '/es/', bar: '/es/sectores/bar/', guide: '/es/guias/tpv-gratis-bar-verifactu/' },
];

/** The footer's links that run past the right edge of their column: the page clips them, so it never scrolls sideways. */
function pastItsFooterColumn(page: Page) {
  return page.locator('footer .ep-footer__column a').evaluateAll((links) =>
    links
      .filter((link) => link.getBoundingClientRect().right > (link.parentElement?.getBoundingClientRect().right ?? 0) + 1)
      .map((link) => link.textContent),
  );
}

for (const { language, home, bar, guide } of PAGES) {
  test(`the home leads to a business type and from it to its guide (${language})`, async ({ page }) => {
    const clean = await watch(page);
    await page.goto(home);
    await expect(page.locator(`footer a[href="${bar}"]`)).toBeVisible();
    await expect(page.locator(`#guides a[href="${guide}"]`)).toBeVisible();
    await captureAtEveryWidth(page, { folder: 'links', name: `home-${language}` }, async (p) => {
      expect(await pastItsFooterColumn(p)).toEqual([]);
    });

    await page.locator(`.ep-logo-cloud a[href="${bar}"]`).click();
    await expect(page).toHaveURL(bar);
    await captureAtEveryWidth(page, { folder: 'links', name: `bar-${language}` });

    await page.locator(`main a[href="${guide}"]`).click();
    await expect(page).toHaveURL(guide);
    await clean(`the links in ${language}`);
  });
}
