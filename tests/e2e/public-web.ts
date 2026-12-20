// What the specs of the public web share (public-web.spec.ts, public-web-menu.spec.ts, public-faq.spec.ts,
// public-devices.spec.ts, public-guides.spec.ts): where their captures go and how a page is captured at the width of a
// phone, a tablet and a desktop, the industries in the database and the watch on CSP violations and page errors.
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Page } from '@playwright/test';

import { djangoEnv } from './django-env';
import { horizontalOverflow } from './horizontal-overflow';
import { expect } from './public-test';

const HERE = dirname(fileURLToPath(import.meta.url));
export const ARTIFACTS = join(HERE, '.artifacts');
/** The widths of a phone, a tablet and a desktop. */
export const WIDTHS = [390, 820, 1440];

/** `.artifacts/<folder>/`, created if it is missing: where a spec leaves its captures for review. */
export function shotsFolder(folder: string): string {
  const path = join(ARTIFACTS, folder);
  mkdirSync(path, { recursive: true });
  return path;
}

/** The page reloaded at each width, with its heading and nothing scrolling sideways, then what `check` adds, captured
 * whole as `.artifacts/<folder>/<name>-<width>.png`. */
export async function captureAtEveryWidth(
  page: Page,
  shot: { folder: string; name: string },
  check?: (page: Page) => Promise<void>,
) {
  const folder = shotsFolder(shot.folder);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    // A fresh load at each width: a full-page capture of a resized page repeats its top.
    await page.reload();
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await check?.(page);
    expect(await horizontalOverflow(page), `${shot.name} at ${width}px`).toBe(0);
    await page.screenshot({ path: join(folder, `${shot.name}-${width}.png`), fullPage: true });
  }
}

/** The industries are the taxonomy every deploy seeds (saas-migrate runs seed_taxonomy): the same here. */
export function seedIndustries() {
  execFileSync('uv', ['run', 'python', 'manage.py', 'seed_taxonomy'], { cwd: join(HERE, '..', '..'), env: djangoEnv(true) });
}

/** Each row of plan cards on the page: every card's height and how far its button ends above the card's foot. */
export function planCardRows(page: Page) {
  return page.evaluate(() => {
    const rows = new Set([...document.querySelectorAll('.ep-pricing-card')].map((card) => card.closest('.grid')));
    return [...rows].map((row) =>
      [...(row?.querySelectorAll('.ep-pricing-card') ?? [])].map((card) => {
        const box = card.getBoundingClientRect();
        const button = card.querySelector('.ep-pricing-card__cta')?.getBoundingClientRect();
        return { height: Math.round(box.height), buttonGap: button ? Math.round(box.bottom - button.bottom) : null };
      }),
    );
  });
}

/** Every plan card of a row as tall as the others, with its button at the same distance from the foot. */
export async function expectPlanCardsLinedUp(page: Page, where: string) {
  const rows = await planCardRows(page);
  expect(rows.length, `${where}: no row of plan cards`).toBeGreaterThan(0);
  for (const row of rows) {
    expect(new Set(row.map((card) => card.height)).size, `${where}: card heights ${JSON.stringify(row)}`).toBe(1);
    expect(new Set(row.map((card) => card.buttonGap)).size, `${where}: button positions ${JSON.stringify(row)}`).toBe(1);
  }
}

/** Every CSP violation and page error, however the browser reports it (as demo-door.spec.ts). */
export async function watch(page: Page) {
  const reports: string[] = [];
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/csp-report/')) reports.push(request.postData() ?? '');
  });
  page.on('console', (message) => {
    if (/content security policy|trusted ?type|refused to/i.test(message.text())) consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => pageErrors.push(String(error)));
  await page.addInitScript(() => {
    const w = window as unknown as { __csp: string[] };
    w.__csp = [];
    document.addEventListener('securitypolicyviolation', (event) =>
      w.__csp.push(`${event.violatedDirective} ${event.blockedURI}`),
    );
  });
  return async (where: string) => {
    const violations = await page.evaluate(() => (window as unknown as { __csp: string[] }).__csp);
    expect({ violations, reports, consoleErrors, pageErrors }, where).toEqual({
      violations: [],
      reports: [],
      consoleErrors: [],
      pageErrors: [],
    });
  };
}
