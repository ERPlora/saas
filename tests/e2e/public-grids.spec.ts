// The grids of the public web lay out the columns their classes ask for at each size: a narrower screen's rule
// never beats a wider one's, so the desktop gets its 3 or 4 columns and the tablet and the phone keep theirs.
// flow: PUBLIC-F01 PUBLIC-F10
import type { Page } from '@playwright/test';

import { expect, test } from './public-test';

const SIZES = [
  { width: 375, height: 667 },
  { width: 820, height: 1180 },
  { width: 1440, height: 900 },
] as const;

/** Each grid, where it lives and its columns at 375, 820 and 1440 px. */
const GRIDS = [
  { name: 'the apps of the home', path: '/en/', grid: '#modulos .grid', columns: [1, 2, 3] },
  { name: 'the app steps of the home', path: '/en/', grid: '#app .grid', columns: [1, 2, 4] },
  { name: 'the industries of Collaborate', path: '/en/collaborate/', grid: 'main .grid.grid-cols-2', columns: [2, 3, 4] },
] as const;

/** The columns the browser laid the grid out in: every track it resolved, implicit ones included. */
function columnsOf(page: Page, selector: string) {
  return page.locator(selector).evaluate((grid) => getComputedStyle(grid).gridTemplateColumns.split(' ').length);
}

test.use({ locale: 'en-GB', reducedMotion: 'reduce' });

for (const { name, path, grid, columns } of GRIDS) {
  test(`${name} take ${columns.join(', ')} columns at ${SIZES.map((size) => size.width).join(', ')} px`, async ({
    page,
  }) => {
    const seen: number[] = [];
    for (const size of SIZES) {
      await page.setViewportSize(size);
      await page.goto(path);
      await expect(page.locator(grid)).toBeVisible();
      seen.push(await columnsOf(page, grid));
    }
    expect(seen).toEqual(columns);
  });
}
