// The buyer's guides (/guides/, public/guides.py) in a real browser, under the public web's CSP with zero violations:
// the index links every guide, a guide reads whole with its questions, and the comparison's table scrolls inside its
// own box instead of making the page scroll sideways on a phone, in English and in Spanish. The captures stay in
// `.artifacts/guides/` for review.
import { expect, test } from './public-test';
import { captureAtEveryWidth, watch } from './public-web';

const PAGES = [
  { language: 'en', index: '/en/guides/', comparison: '/en/guides/how-to-compare-hospitality-pos/' },
  { language: 'es', index: '/es/guias/', comparison: '/es/guias/como-comparar-tpv-hosteleria/' },
];

for (const { language, index, comparison } of PAGES) {
  test(`the index leads to the fifteen guides and the comparison reads whole (${language})`, async ({ page }) => {
    const clean = await watch(page);
    await page.goto(index);

    const cards = page.locator('main a.ep-feature-card');
    await expect(cards).toHaveCount(15);
    await captureAtEveryWidth(page, { folder: 'guides', name: `index-${language}` });

    await page.locator(`main a[href="${comparison}"]`).click();
    await expect(page).toHaveURL(comparison);
    await expect(page.locator('main table')).toBeVisible();
    await expect(page.locator('main h3').first()).toBeVisible();
    await captureAtEveryWidth(page, { folder: 'guides', name: `comparison-${language}` });

    await page.getByRole('link', { name: language === 'es' ? 'Todas las guías' : 'All guides' }).click();
    await expect(page).toHaveURL(index);
    await clean(`the guides in ${language}`);
  });
}
