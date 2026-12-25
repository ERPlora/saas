// The stacked tables of the phone: each value carries the name of its column, and a name longer than its room takes a
// second line, in a row that grows with it. It is never cut with «…»: there is nothing to tap to read the rest.
// flow: PUBLIC-F02
import type { Page } from '@playwright/test';

import { expect, test } from './public-test';

const PHONE = { width: 375, height: 667 };
const PAGES = ['/es/precios/', '/en/pricing/'] as const;

/** The names painted in the page's stacked tables, and those of them that are cut or spill out of their row. */
function columnNames(page: Page) {
  return page.locator('.ep-table-stack td[data-title]').evaluateAll((cells) => {
    const whole = (cell: Element) => {
      const name = getComputedStyle(cell, '::before');
      const copy = document.createElement('div');
      for (const property of ['font', 'letterSpacing', 'whiteSpace', 'overflowWrap', 'width'] as const) {
        copy.style[property] = name[property];
      }
      copy.textContent = cell.getAttribute('data-title');
      document.body.append(copy);
      const { scrollWidth, clientWidth, offsetHeight } = copy;
      copy.remove();
      const { paddingTop } = getComputedStyle(cell);
      return scrollWidth <= clientWidth && parseFloat(paddingTop) + offsetHeight <= cell.clientHeight;
    };
    const names = cells.map((cell) => cell.getAttribute('data-title') ?? '');
    return { names, cut: names.filter((_, index) => !whole(cells[index])) };
  });
}

test.use({ viewport: PHONE, reducedMotion: 'reduce' });

for (const path of PAGES) {
  test(`every name of the stacked tables of ${path} reads whole on a phone`, async ({ page }) => {
    await page.goto(path);
    await page.evaluate(() => document.fonts.ready);

    const { names, cut } = await columnNames(page);

    expect(names).not.toEqual([]);
    expect(cut).toEqual([]);
  });
}
