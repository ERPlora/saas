// The video of an app on its page (/apps/<id>/, PUBLIC-F23, PUBLIC-F38) and the short video of a task in its
// documentation (/apps/<id>/docs/, right under the task's title), in a real browser under the public web's own policy:
// the page shows the Hub's player and asks Google for nothing until it is tapped, then the video plays on the page.
// YouTube is played by the test: what matters here is when the page goes there and with what.
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Page } from '@playwright/test';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';

const APP = 'e2e_store_docs';
const APP_WITHOUT_VIDEO = 'e2e_store_base';
const VIDEO = { en: 'uFhhYJm3Mr8', es: 'DOqTuM2fCJE' } as const;
const TASK = 'Cobrar una venta';
const TASK_VIDEO = { en: 'kJiHgFeDcBa', es: 'aBcDeFgHiJk' } as const;
const YOUTUBE = /^https?:\/\/([a-z0-9-]+\.)*(youtube|youtube-nocookie|ytimg|googlevideo|ggpht)\.com\//;
const ARTIFACTS = join(dirname(fileURLToPath(import.meta.url)), '.artifacts', 'store-video');
const SIZES = { desktop: [1440, 900], tablet: [820, 1180], phone: [375, 667] } as const;

/** Every request of the page to YouTube, answered by the test, and every violation of the policy. */
async function watchYouTube(page: Page) {
  const asked: { url: string; referer: string | undefined }[] = [];
  const violations: string[] = [];
  await page.route(YOUTUBE, (route) => {
    asked.push({ url: route.request().url(), referer: route.request().headers().referer });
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
  test(`the video loads from YouTube only once tapped, and plays on the page (${language})`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ baseURL, locale: language === 'es' ? 'es-ES' : 'en-GB' });
    const page = await context.newPage();
    const youtube = await watchYouTube(page);
    const title = language === 'es' ? 'Cómo funciona E2E Documentación' : 'How E2E Store Docs works';

    // The address without a prefix sends each browser to its language.
    await page.goto(`/apps/${APP}/`);
    const poster = page.getByRole('button', { name: `${language === 'es' ? 'Reproducir' : 'Play'} ${title}` });
    await expect(poster).toBeVisible();
    await expect(poster.locator('ion-icon svg')).toHaveCount(1);
    await page.waitForLoadState('networkidle');
    expect(youtube.asked).toEqual([]);

    await poster.click();
    await expect(page.frameLocator(`iframe[title="${title}"]`).getByText('The video plays')).toBeVisible();

    expect(youtube.asked).toHaveLength(1);
    const played = new URL(youtube.asked[0].url);
    expect(played.origin + played.pathname).toBe(`https://www.youtube-nocookie.com/embed/${VIDEO[language]}`);
    expect(played.searchParams.get('hl')).toBe(language);
    // YouTube refuses to play without knowing the site; the page's address goes no further than that.
    expect(youtube.asked[0].referer).toBe(new URL('/', baseURL).href);
    expect(page.url()).toContain(`/${language}/apps/${APP}/`);
    expect(youtube.violations).toEqual([]);
    await context.close();
  });
}

test('without JavaScript the video is a link that opens it on YouTube', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, locale: 'en-GB', javaScriptEnabled: false });
  const page = await context.newPage();

  await page.goto(`/en/apps/${APP}/`);

  const link = page.getByRole('link', { name: 'How E2E Store Docs works' });
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute('href', `https://www.youtube.com/watch?v=${VIDEO.en}`);
  await expect(page.getByText('The video opens on YouTube.')).toBeVisible();
  await context.close();
});

test("without JavaScript, a task's video in the documentation says it opens on YouTube as the app's page does", async ({
  browser,
  baseURL,
}) => {
  const context = await browser.newContext({ baseURL, locale: 'en-GB', javaScriptEnabled: false });
  const page = await context.newPage();
  const caption = async (path: string, holder: string) => {
    await page.goto(path);
    return page.locator(`${holder} .ep-youtube-video__caption`).evaluate((element) => {
      const style = getComputedStyle(element);
      return { size: style.fontSize, margin: style.margin };
    });
  };

  const onThePage = await caption(`/en/apps/${APP}/`, '[data-youtube-video]');
  expect(await caption(`/en/apps/${APP}/docs/`, `h3:has-text("${TASK}") + [data-youtube-video]`)).toEqual(onThePage);
  await context.close();
});

test('the player takes the place of the link without moving the page', async ({ browser, baseURL }) => {
  const heights: number[] = [];
  for (const javaScriptEnabled of [false, true]) {
    const context = await browser.newContext({ baseURL, locale: 'en-GB', javaScriptEnabled });
    const page = await context.newPage();
    await page.goto(`/en/apps/${APP}/`);
    const holder = page.locator('[data-youtube-video]');
    if (javaScriptEnabled) await expect(holder.getByRole('button')).toBeVisible();
    heights.push((await holder.boundingBox())!.height);
    await context.close();
  }

  expect(Math.abs(heights[0] - heights[1])).toBeLessThanOrEqual(2);
});

test('an app without a video has no player and its page admits no frame of YouTube', async ({ page }) => {
  const response = await page.goto(`/en/apps/${APP_WITHOUT_VIDEO}/`);

  await expect(page.locator('[data-youtube-video]')).toHaveCount(0);
  expect(response?.headers()['content-security-policy']).not.toContain('youtube');
});

for (const language of ['en', 'es'] as const) {
  test(`a task's video in the documentation loads from YouTube only once tapped, and plays on the page (${language})`, async ({
    browser,
    baseURL,
  }) => {
    const context = await browser.newContext({ baseURL, locale: language === 'es' ? 'es-ES' : 'en-GB' });
    const page = await context.newPage();
    const youtube = await watchYouTube(page);

    await page.goto(`/apps/${APP}/docs/`);
    const poster = taskVideo(page).getByRole('button', { name: `${language === 'es' ? 'Reproducir' : 'Play'} ${TASK}` });
    await expect(poster).toBeVisible();
    await page.waitForLoadState('networkidle');
    expect(youtube.asked).toEqual([]);

    await poster.click();
    await expect(page.frameLocator(`iframe[title="${TASK}"]`).getByText('The video plays')).toBeVisible();

    expect(youtube.asked).toHaveLength(1);
    const played = new URL(youtube.asked[0].url);
    expect(played.origin + played.pathname).toBe(`https://www.youtube-nocookie.com/embed/${TASK_VIDEO[language]}`);
    expect(played.searchParams.get('hl')).toBe(language);
    expect(youtube.violations).toEqual([]);
    await context.close();
  });
}

/** The player right under the title of the documentation's task. */
function taskVideo(page: Page) {
  return page.locator(`h3:has-text("${TASK}") + [data-youtube-video]`);
}

/** Inside the documentation's text the video keeps the text's rhythm: apart from its title and from its steps. Read in
 * one go, since the diagram above it may still be pushing the text down. */
async function expectApartFromTheText(page: Page) {
  const [above, below] = await taskVideo(page).evaluate((holder) => {
    const box = holder.getBoundingClientRect();
    const title = holder.previousElementSibling!.getBoundingClientRect();
    const steps = holder.nextElementSibling!.getBoundingClientRect();
    return [box.top - title.bottom, steps.top - box.bottom];
  });
  expect(above).toBeGreaterThanOrEqual(8);
  expect(below).toBeGreaterThanOrEqual(12);
}

const PAGES = {
  page: { path: `/es/apps/${APP}/`, video: (page: Page) => page.locator('[data-youtube-video]') },
  documentation: { path: `/es/apps/${APP}/documentacion/`, video: taskVideo },
} as const;

for (const [name, { path, video }] of Object.entries(PAGES)) {
  for (const [size, [width, height]] of Object.entries(SIZES)) {
    for (const colorScheme of ['light', 'dark'] as const) {
      test(`the video fits the ${name} on a ${size} (${colorScheme})`, async ({ browser, baseURL }) => {
        const context = await browser.newContext({ baseURL, locale: 'es-ES', viewport: { width, height }, colorScheme });
        const page = await context.newPage();
        await watchYouTube(page);
        await page.goto(path);
        const poster = video(page).getByRole('button');
        await expect(poster).toBeVisible();
        await poster.scrollIntoViewIfNeeded();

        const box = (await poster.boundingBox())!;
        expect(box.width / box.height).toBeCloseTo(16 / 9, 1);
        expect(box.x).toBeGreaterThanOrEqual(0);
        expect(box.x + box.width).toBeLessThanOrEqual(width);
        expect(await horizontalOverflow(page)).toBe(0);
        if (name === 'documentation') await expectApartFromTheText(page);

        mkdirSync(ARTIFACTS, { recursive: true });
        await page.screenshot({ path: join(ARTIFACTS, `${name}-${size}-${colorScheme}.png`), fullPage: true });
        await context.close();
      });
    }
  }
}
