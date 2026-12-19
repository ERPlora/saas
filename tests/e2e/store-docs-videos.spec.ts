// The short video of a task in an app's documentation (/apps/<id>/docs/, PUBLIC-F23), in a real browser under the public
// web's own policy: the Hub's player sits right under the task's title and asks Google for nothing until it is tapped,
// then the video plays on the page. YouTube is played by the test: what matters is when the page goes there and with
// what.
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Page } from '@playwright/test';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';

const APP = 'e2e_store_docs';
const TASK = 'Cobrar una venta';
const VIDEO = { en: 'kJiHgFeDcBa', es: 'aBcDeFgHiJk' } as const;
const YOUTUBE = /^https?:\/\/([a-z0-9-]+\.)*(youtube|youtube-nocookie|ytimg|googlevideo|ggpht)\.com\//;
const ARTIFACTS = join(dirname(fileURLToPath(import.meta.url)), '.artifacts', 'store-docs-videos');
const SIZES = { desktop: [1440, 900], tablet: [820, 1180], phone: [375, 667] } as const;

/** Every request of the page to YouTube, answered by the test, and every violation of the policy. */
async function watchYouTube(page: Page) {
  const asked: string[] = [];
  const violations: string[] = [];
  await page.route(YOUTUBE, (route) => {
    asked.push(route.request().url());
    return route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>player</title><p>The video plays</p>' });
  });
  page.on('console', (message) => {
    if (/content security policy|refused to/i.test(message.text())) violations.push(message.text());
  });
  page.on('request', (request) => {
    if (request.url().includes('/csp-report/')) violations.push(request.postData() ?? '');
  });
  return { asked, violations };
}

for (const language of ['en', 'es'] as const) {
  test(`a task's video loads from YouTube only once tapped, and plays on the page (${language})`, async ({
    browser,
    baseURL,
  }) => {
    const context = await browser.newContext({ baseURL, locale: language === 'es' ? 'es-ES' : 'en-GB' });
    const page = await context.newPage();
    const youtube = await watchYouTube(page);

    await page.goto(`/apps/${APP}/docs/`);
    const heading = page.getByRole('heading', { level: 3, name: TASK });
    const player = page.locator(`h3:has-text("${TASK}") + [data-youtube-video]`);
    const poster = player.getByRole('button', { name: `${language === 'es' ? 'Reproducir' : 'Play'} ${TASK}` });
    await expect(heading).toBeVisible();
    await expect(poster).toBeVisible();
    await page.waitForLoadState('networkidle');
    expect(youtube.asked).toEqual([]);

    await poster.click();
    await expect(page.frameLocator(`iframe[title="${TASK}"]`).getByText('The video plays')).toBeVisible();

    expect(youtube.asked).toHaveLength(1);
    const played = new URL(youtube.asked[0]);
    expect(played.origin + played.pathname).toBe(`https://www.youtube-nocookie.com/embed/${VIDEO[language]}`);
    expect(played.searchParams.get('hl')).toBe(language);
    expect(youtube.violations).toEqual([]);
    await context.close();
  });
}

for (const [size, [width, height]] of Object.entries(SIZES)) {
  for (const colorScheme of ['light', 'dark'] as const) {
    test(`a task's video fits the documentation on a ${size} (${colorScheme})`, async ({ browser, baseURL }) => {
      const context = await browser.newContext({ baseURL, locale: 'es-ES', viewport: { width, height }, colorScheme });
      const page = await context.newPage();
      await watchYouTube(page);
      await page.goto(`/apps/${APP}/docs/`);
      const poster = page.locator(`h3:has-text("${TASK}") + [data-youtube-video]`).getByRole('button');
      await expect(poster).toBeVisible();
      await poster.scrollIntoViewIfNeeded();

      const box = (await poster.boundingBox())!;
      expect(box.width / box.height).toBeCloseTo(16 / 9, 1);
      // Inside the text the video keeps the text's rhythm: apart from the title above it and from the steps below it.
      const title = (await page.getByRole('heading', { level: 3, name: TASK }).boundingBox())!;
      const steps = (await page.getByText('Pasos:', { exact: true }).boundingBox())!;
      const holder = (await page.locator(`h3:has-text("${TASK}") + [data-youtube-video]`).boundingBox())!;
      expect(holder.y - (title.y + title.height)).toBeGreaterThanOrEqual(8);
      expect(steps.y - (holder.y + holder.height)).toBeGreaterThanOrEqual(12);
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(width);
      expect(await horizontalOverflow(page)).toBe(0);

      mkdirSync(ARTIFACTS, { recursive: true });
      await page.screenshot({ path: join(ARTIFACTS, `${size}-${colorScheme}.png`), fullPage: true });
      await context.close();
    });
  }
}
