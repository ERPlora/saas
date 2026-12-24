// The frequently asked questions of the public web of erplora.com, on «Pricing» and on the page of a business type:
// an open answer lines up with the text of its question and leaves air above and below.
// flow: PUBLIC-F02 PUBLIC-F05
import type { Page } from '@playwright/test';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';
import { seedIndustries, watch } from './public-web';

test.use({ locale: 'en-GB', reducedMotion: 'reduce' });

test.beforeAll(seedIndustries);

const VIEWPORTS = [
  { width: 375, height: 667 },
  { width: 820, height: 1180 },
  { width: 1280, height: 665 },
  { width: 1440, height: 900 },
];

/** Where the open answer's text sits against its question and against the edges of its own box. */
async function openAnswer(page: Page) {
  return page.locator('ion-accordion.accordion-expanded').evaluate((accordion) => {
    const text = (element: Element) => {
      const range = document.createRange();
      range.selectNodeContents(element);
      return range.getBoundingClientRect();
    };
    const answer = accordion.querySelector('[slot="content"]')!;
    const box = answer.getBoundingClientRect();
    const words = text(answer);
    return {
      fromQuestion: Math.abs(words.left - text(accordion.querySelector('ion-label')!).left),
      above: words.top - box.top,
      below: box.bottom - words.bottom,
      right: box.right - words.right,
    };
  });
}

for (const [flow, path] of [
  ['PUBLIC-F02', '/en/pricing/'],
  ['PUBLIC-F05', '/en/industries/hair_salon/'],
] as const) {
  test(`${flow} an open answer lines up with its question on ${path}`, async ({ page }) => {
    const clean = await watch(page);
    for (const viewport of VIEWPORTS) {
      await page.setViewportSize(viewport);
      await page.goto(path);
      const second = page.locator('ion-accordion').nth(1);
      await second.locator('ion-item').click();
      await expect(second).toHaveClass(/\baccordion-expanded\b/);
      await expect(page.locator('ion-accordion.accordion-expanded')).toHaveCount(1);

      const where = `${path} at ${viewport.width}x${viewport.height}`;
      const answer = await openAnswer(page);
      expect(answer.fromQuestion, where).toBeLessThanOrEqual(1);
      expect(answer.above, where).toBeGreaterThanOrEqual(12);
      expect(answer.below, where).toBeGreaterThanOrEqual(12);
      expect(answer.right, where).toBeGreaterThanOrEqual(12);
      expect(await horizontalOverflow(page), where).toBe(0);
    }
    await clean(path);
  });
}
