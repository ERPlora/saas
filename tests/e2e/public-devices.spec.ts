// The devices page (/devices/, public/devices.py) in a real browser, under the public web's CSP with zero
// violations: it names the classes of tablet, the receipt printers and the cash drawers that work with ERPlora, sends a phone and a
// Windows computer to the app's downloads, every purchase link is a store's search that opens in a new tab (nothing
// is clicked here: the stores are other companies' websites), the menus reach the page, and it speaks Spanish. The
// captures stay in `.artifacts/devices/` for review.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

import type { Page } from '@playwright/test';

import { expect, test } from './public-test';
import { ARTIFACTS, watch } from './public-web';

const SHOTS = join(ARTIFACTS, 'devices');
const WIDTHS = [390, 768, 1440];
const TABLETS = ['Lenovo, 12 inches', 'TECLAST, 14 inches', 'DOOGEE, 14 inches'];
const PRINTERS = [
  'iggual TP7001 RJ45',
  'iggual TP8002',
  'iggual TP9000',
  'Epson TM-T20IV Ethernet',
  'Epson TM-m50II',
  'Epson TM-T88VII',
  'Citizen CT-E351 Ethernet',
  'iggual TP EASY 80 WiFi',
];
const DRAWERS = ['iggual IRON-15', 'iggual IRON-50', 'iggual IRON-HD'];

/** The page loaded at each width, captured whole as `devices-<language>-<width>.png`. */
async function captureAtEveryWidth(page: Page, language: string) {
  mkdirSync(SHOTS, { recursive: true });
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    // A fresh load at each width: a full-page capture of a resized page repeats its top.
    await page.reload();
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await page.screenshot({ path: join(SHOTS, `devices-${language}-${width}.png`), fullPage: true });
  }
}

test('the page lists the tablets, the printers and the drawers and links each one to the stores\' search', async ({ page }) => {
  const clean = await watch(page);
  await page.goto('/devices/');

  await expect(page.getByRole('heading', { level: 1 })).toHaveText('What to buy to use ERPlora.');
  for (const name of [...TABLETS, ...PRINTERS, ...DRAWERS]) {
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  await expect(page.locator('#receipt-printers [data-group="wifi"]').getByRole('heading')).toHaveText(['iggual TP EASY 80 WiFi']);
  await expect(page.locator('#cash-drawer [data-group="suggested"]').getByRole('heading')).toHaveText(DRAWERS);
  await expect(page.locator('#tablets a[href*="amazon.es/s?k="]')).toHaveCount(TABLETS.length);
  await expect(page.locator('#phone a[href="/app/download/android/"]')).toBeVisible();
  await expect(page.locator('#phone').getByRole('heading', { name: 'Open your hub in the browser' })).toBeVisible();
  await expect(page.locator('#computer a[href="/app/download/windows/"]')).toBeVisible();

  const storeLinks = page.locator('main a[href*="amazon.es"], main a[href*="pccomponentes.com"]');
  const urls = await storeLinks.evaluateAll((anchors) => anchors.map((anchor) => (anchor as HTMLAnchorElement).href));
  expect(urls.length).toBeGreaterThan(0);
  for (const url of urls) {
    expect(url, url).toMatch(/^https:\/\/www\.amazon\.es\/s\?k=|^https:\/\/www\.pccomponentes\.com\/search\/\?query=/);
  }
  for (const link of await storeLinks.all()) {
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  }

  await expect(page.locator('#remote-support').getByRole('link', { name: 'Open WhatsApp' })).toBeVisible();
  await expect(page.locator('#remote-support').getByRole('link', { name: 'Quick Assist' })).toBeVisible();
  await expect(page.locator('#remote-support').getByRole('link', { name: 'Chrome Remote Desktop' })).toBeVisible();

  await captureAtEveryWidth(page, 'en');
  await clean('/devices/ in English');
});

test('the menus and the app page lead to it', async ({ page }) => {
  const clean = await watch(page);
  // Reduced motion: the scroll reveal shows the hardware block at once, so the capture has it.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/app/');
  mkdirSync(SHOTS, { recursive: true });
  await page.locator('#hardware').screenshot({ path: join(SHOTS, 'app-hardware-en.png') });

  await page.locator('#hardware').getByRole('link', { name: /which tablets, printers and cash drawers to buy/ }).click();

  await expect(page).toHaveURL(/\/devices\/$/);
  await expect(page.locator('nav.ep-navbar a[href="/devices/"]')).toBeVisible();
  await expect(page.locator('footer.ep-footer a[href="/devices/"]')).toBeVisible();
  const menu = await page.locator('nav.ep-navbar a').evaluateAll((anchors) => anchors.map((a) => (a as HTMLAnchorElement).pathname));
  expect(menu.indexOf('/apps/')).toBeLessThan(menu.indexOf('/devices/'));
  expect(menu.indexOf('/devices/')).toBeLessThan(menu.indexOf('/pricing/'));
  await clean('the app page to /devices/');
});

test.describe('in Spanish', () => {
  test.use({ locale: 'es-ES' });

  test('the page speaks Spanish', async ({ page }) => {
    const clean = await watch(page);
    await page.goto('/devices/');

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Qué comprar para usar ERPlora.');
    await expect(page.getByRole('heading', { name: 'Lenovo, 12 pulgadas', exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Cualquier teléfono con Android 7 o superior y Google Play.' })).toBeVisible();
    await expect(page.locator('#phone').getByRole('heading', { name: 'Abre tu hub en el navegador' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Cualquier ordenador con Windows 10 o superior.' })).toBeVisible();
    await expect(page.locator('#receipt-printers').getByText('Con WiFi', { exact: true })).toBeVisible();
    await expect(page.locator('#cash-drawer').getByText('Sugeridos por nosotros', { exact: true })).toBeVisible();
    await expect(page.locator('#remote-support').getByRole('link', { name: 'Abrir WhatsApp' })).toBeVisible();
    await captureAtEveryWidth(page, 'es');
    await clean('/devices/ in Spanish');
  });
});
