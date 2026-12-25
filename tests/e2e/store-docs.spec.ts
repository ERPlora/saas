// The documentation tab of an app (/apps/<id>/docs/) paints its ```mermaid``` diagram under the
// public web's CSP with ZERO violations. Mermaid writes its SVG with inline styles, and
// frontend/public.ts loads it only when the page has a `pre.mermaid`. Violations are caught three
// ways: the `securitypolicyviolation` event, the console and the reports the browser would POST to
// /csp-report/. If this fails, make the narrowest change (one directive, only on the documentation
// pages) in public/csp.py.
//
// The second spec drives the store's search in a real browser: `ion-searchbar` inside a GET form,
// which no server test can submit. The third measures a table wider than a phone: it scrolls
// sideways inside its own box, and on a desktop it still fills the text. The fourth, a long address
// in a sentence: on a phone it wraps inside the text, while in a table and on a desktop it stays whole.
// The fifth, the names of the required apps on a phone: each one is read whole. The sixth, the manual's
// titles inside its card: sized like any other text of the web, each one above the text under it.
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Locator, Page } from '@playwright/test';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';

const APP = 'e2e_store_docs';
const ARTIFACTS = join(dirname(fileURLToPath(import.meta.url)), '.artifacts');

type Violation = { directive: string; blocked: string; sample: string };

/** Every CSP violation of the page, however the browser reports it. */
async function watchCsp(page: Page) {
  const reports: string[] = [];
  const cspConsole: string[] = [];
  const pageErrors: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/csp-report/')) reports.push(request.postData() ?? '');
  });
  page.on('console', (message) => {
    if (/content security policy|trusted ?type|refused to/i.test(message.text())) cspConsole.push(message.text());
  });
  page.on('pageerror', (error) => pageErrors.push(String(error)));
  await page.addInitScript(() => {
    const w = window as unknown as { __csp: unknown[] };
    w.__csp = [];
    document.addEventListener('securitypolicyviolation', (event) =>
      w.__csp.push({ directive: event.violatedDirective, blocked: event.blockedURI, sample: event.sample }),
    );
  });
  return {
    reports,
    cspConsole,
    pageErrors,
    violations: () => page.evaluate(() => (window as unknown as { __csp: Violation[] }).__csp),
  };
}

function shot(name: string): string {
  mkdirSync(ARTIFACTS, { recursive: true });
  return join(ARTIFACTS, `${name}.png`);
}

test('the documentation tab paints its Mermaid diagram with no CSP violation', async ({ page }) => {
  const csp = await watchCsp(page);

  const response = await page.goto(`/en/apps/${APP}/docs/`);

  expect(response?.status()).toBe(200);
  const policy = response?.headers()['content-security-policy'] ?? '';
  // The public web's own policy (public/csp.py), enforced: no 'strict-dynamic', no Trusted Types.
  expect(policy).toContain("style-src 'self' 'unsafe-inline'");
  expect(policy).not.toContain('strict-dynamic');
  expect(policy).not.toContain('require-trusted-types-for');

  const diagram = page.locator('pre.mermaid svg');
  await expect(diagram).toBeVisible();
  await expect(page.locator('pre.mermaid')).toContainText('Ticket abierto');
  await expect(page.locator('pre.mermaid')).toContainText('Factura VeriFactu');
  // The English page serves the Spanish document with its notice.
  await expect(page.getByText('This documentation is only available in Spanish.')).toBeVisible();
  await expect(page.locator('article.ep-store-docs[lang="es"]')).toBeVisible();

  await page.waitForTimeout(1500); // late violations (lazy chunks, fonts, styles)
  await page.screenshot({ path: shot('store-docs--mermaid'), fullPage: true });

  expect(await csp.violations()).toEqual([]);
  expect(csp.reports).toEqual([]);
  expect(csp.cspConsole).toEqual([]);
  expect(csp.pageErrors).toEqual([]);
});

test('the store searches from its searchbar and opens the app', async ({ page }) => {
  const csp = await watchCsp(page);

  await page.goto('/en/apps/');
  const search = page.locator('ion-searchbar[name="q"] input');
  await search.fill('E2E Store');
  await search.press('Enter');

  await expect(page).toHaveURL(/\/apps\/\?q=E2E\+Store$/);
  const card = page.locator(`a.ep-product-card[href="/en/apps/${APP}/"]`);
  await expect(card).toBeVisible();
  await page.screenshot({ path: shot('store-list--search'), fullPage: true });
  await card.click();

  await expect(page).toHaveURL(new RegExp(`/apps/${APP}/$`));
  await expect(page.locator('h1.ep-hero__title')).toHaveText('E2E Store Docs');
  await page.getByRole('link', { name: 'Documentation' }).click();
  await expect(page.locator('pre.mermaid svg')).toBeVisible();

  expect(await csp.violations()).toEqual([]);
  expect(csp.reports).toEqual([]);
  expect(csp.pageErrors).toEqual([]);
});

test('a table wider than a phone scrolls inside its own box and fills the text on a desktop', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto(`/en/apps/${APP}/docs/`);
  const box = page.locator('article.ep-store-docs .ep-table-scroll');
  await expect(box).toBeAttached();
  await box.scrollIntoViewIfNeeded();

  // The card around the manual cuts nothing: the table's own box is what scrolls.
  const card = page.locator('ion-card.ep-store-card');
  expect(await card.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
  expect(await box.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true);
  // Scrolled to its end, the last column is inside the box, where it can be read.
  await box.evaluate((element) => element.scrollTo({ left: element.scrollWidth }));
  const last = await box.locator('th', { hasText: 'Empleado' }).boundingBox();
  const frame = await box.boundingBox();
  expect(last && frame && last.x >= frame.x && last.x + last.width <= frame.x + frame.width + 1).toBe(true);
  await page.screenshot({ path: shot('store-docs--wide-table-375'), fullPage: true });

  // On a desktop the table fills the text, 1rem below the paragraph before it, as it always did.
  await page.setViewportSize({ width: 1440, height: 900 });
  const desktop = await page.locator('article.ep-store-docs').evaluate((article) => {
    const table = article.querySelector('.ep-table-scroll > table') as Element;
    const before = table.parentElement?.previousElementSibling as Element;
    return {
      article: article.getBoundingClientRect().width,
      table: table.getBoundingClientRect().width,
      gap: table.getBoundingClientRect().top - before.getBoundingClientRect().bottom,
      rem: parseFloat(getComputedStyle(document.documentElement).fontSize),
    };
  });
  expect(desktop.table).toBe(desktop.article);
  expect(desktop.gap).toBeCloseTo(desktop.rem, 0);
});

/** How many lines an inline element runs over. */
function lineCount(element: Locator): Promise<number> {
  return element.evaluate((node) => new Set([...node.getClientRects()].map((rect) => Math.round(rect.top))).size);
}

test('a long address in the text wraps inside the card on a phone and stays whole where it fits', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto(`/en/apps/${APP}/docs/`);
  const article = page.locator('article.ep-store-docs');
  const inText = article.locator('p > code', { hasText: '/book/' });
  const plain = article.locator('li', { hasText: 'developers.google.com' });
  const inTable = article.locator('.ep-table-scroll td > code');
  await inText.scrollIntoViewIfNeeded();

  // On a phone an address, in code or in plain text, wraps over lines instead of running past the card.
  const edges = await inText.evaluate((code) => ({
    code: code.getBoundingClientRect().right,
    text: (code.closest('article') as Element).getBoundingClientRect().right,
  }));
  expect(edges.code).toBeLessThanOrEqual(edges.text + 0.5);
  expect(await lineCount(inText)).toBeGreaterThan(1);
  expect(await plain.evaluate((item) => item.scrollWidth - item.clientWidth)).toBeLessThanOrEqual(0);
  await page.screenshot({ path: shot('store-docs--long-code-375'), fullPage: true });
  // In a table it stays on one line: the table's own box is what scrolls.
  expect(await lineCount(inTable)).toBe(1);

  // On a desktop, where it fits, it stays on one line.
  await page.setViewportSize({ width: 1440, height: 900 });
  expect(await lineCount(inText)).toBe(1);
});

type TextStyle = { size: number; weight: number; margin: string; font: string };

test('the manual in its card reads like any other text of the web, each title above its text', async ({ page }) => {
  await page.goto(`/en/apps/${APP}/docs/`);
  await expect(page.locator('ion-card.ep-store-card ion-card-content.hydrated')).toBeVisible();

  // The same titles and paragraph as the manual renders them, in the card's manual and in a text outside any card.
  const read = await page.locator('.ep-store-docs-page').evaluate((docsPage) => {
    const manual = '<h2>Flujos</h2><h3>Cobrar una venta</h3><h4>Detalle</h4><p>Pulsa «Cobrar».</p>';
    const styles = (parent: Element): TextStyle[] => {
      const box = parent.appendChild(document.createElement('div'));
      box.innerHTML = manual;
      return [...box.children].map((element) => {
        const style = getComputedStyle(element);
        return {
          size: parseFloat(style.fontSize),
          weight: Number(style.fontWeight),
          margin: `${style.marginTop} ${style.marginBottom}`,
          font: style.fontFamily,
        };
      });
    };
    const text = docsPage.appendChild(document.createElement('div'));
    text.className = 'ep-prose';
    return { card: styles(docsPage.querySelector('article.ep-store-docs') as Element), web: styles(text) };
  });

  expect(read.card).toEqual(read.web);
  const [h2, h3, h4, paragraph] = read.card;
  expect(h2.size).toBeGreaterThan(h3.size);
  expect(h3.size).toBeGreaterThan(h4.size);
  expect(h4.size).toBeGreaterThanOrEqual(paragraph.size);
  for (const title of [h2, h3, h4]) expect(title.weight).toBeGreaterThanOrEqual(600);

  // The card's padding is the room around its text: the first title and the last paragraph add no margin to it.
  const edges = await page.locator('article.ep-store-docs').evaluate((article) => {
    article.innerHTML = '<h2>Flujos</h2><p>Pulsa «Cobrar».</p>';
    return [
      getComputedStyle(article.firstElementChild as Element).marginTop,
      getComputedStyle(article.lastElementChild as Element).marginBottom,
    ];
  });
  expect(edges).toEqual(['0px', '0px']);
});

for (const locale of ['en-GB', 'es-ES']) {
  test(`the name of a required app is read whole on a phone (${locale})`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ baseURL, locale, viewport: { width: 375, height: 667 } });
    const page = await context.newPage();
    // The address without a prefix sends each browser to its language.
    await page.goto(`/apps/${APP}/`);
    const label = page.locator('.ep-store-required ion-item.hydrated ion-label');
    await expect(label).toContainText(locale === 'es-ES' ? 'E2E Impuestos' : 'E2E Customers');

    // ion-label clips what does not fit: a word wider than the label loses its end.
    expect(await label.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
    await page.screenshot({ path: shot(`store-required--${locale}-375`), fullPage: true });
    await context.close();
  });
}

// Phone, tablet and desktop: nothing wider than the screen, in English and Spanish.
for (const width of [390, 834, 1440]) {
  test(`the store's pages fit ${width} px`, async ({ page, context }) => {
    await page.setViewportSize({ width, height: 900 });
    for (const language of ['en', 'es']) {
      // The language cookie of the public web, which the addresses without a prefix follow.
      await context.addCookies([{ name: '_lang', value: language, url: test.info().project.use.baseURL as string }]);
      for (const [name, path] of [
        ['list', '/apps/'],
        ['overview', `/apps/${APP}/`],
        ['docs', `/apps/${APP}/docs/`],
      ]) {
        await page.goto(path);
        await expect(page.locator('h1').first()).toBeVisible();
        if (name === 'docs') await expect(page.locator('pre.mermaid svg')).toBeVisible();
        const overflow = await horizontalOverflow(page);
        expect(overflow, `${path} (${language}) overflows ${width} px`).toBeLessThanOrEqual(0);
        await page.screenshot({ path: shot(`store-${name}--${language}-${width}`), fullPage: true });
      }
    }
  });
}
