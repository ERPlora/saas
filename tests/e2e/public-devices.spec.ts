// The devices page (/devices/, public/devices.py) in a real browser, under the public web's CSP with zero
// violations: the photo of the kit loads next to the title without making the page scroll sideways, it names the
// tablets we use and the receipt printers that work with ERPlora, the ERPlora dock shows its price, that it is
// coming and its two pictures inside its card in the light and the dark theme, the phone block shows how to add the
// hub to the home screen in Chrome and in Safari, it sends the device that prints and a Windows computer to the app's
// downloads, every purchase link is a store's search that opens in a new tab (nothing is clicked here: the stores
// are other companies' websites), the menus reach the page, and it speaks Spanish. The captures stay in
// `.artifacts/devices/` for review.
import { join } from 'node:path';

import type { Page } from '@playwright/test';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';
import { WIDTHS, captureAtEveryWidth, shotsFolder, watch } from './public-web';

const SHOTS = 'devices';
const TABLETS = ['TECLAST T70', 'Lenovo Idea Tab Plus'];
const PRINTERS = [
  'Epson TM-T20IV Ethernet',
  'Epson TM-m30III',
  'Citizen CT-E351 Ethernet',
  'iggual TP8002',
  'iggual TP7001 RJ45',
  'iggual TP9000',
  'iggual TP EASY 80 WiFi',
];

/** The kit photo has loaded, fits the width of the page and nothing scrolls sideways. */
async function expectTheKitPhotoInsideThePage(page: Page) {
  const photo = page.locator('.ep-hero__media img');
  await expect(photo).toBeVisible();
  expect(await photo.evaluate((img) => (img as HTMLImageElement).complete && (img as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  const box = await photo.boundingBox();
  const width = page.viewportSize()?.width ?? 0;
  expect(box && box.x >= 0 && box.x + box.width <= width).toBe(true);
  expect(await horizontalOverflow(page)).toBe(0);
}

/** The two pictures of the dock have loaded inside its card, and nothing scrolls sideways. */
async function expectTheDockPicturesInsideTheCard(page: Page) {
  const card = page.locator('#dock .ep-product-card');
  const pictures = card.locator('img');
  await expect(pictures).toHaveCount(2);
  for (const picture of await pictures.all()) {
    await picture.scrollIntoViewIfNeeded();
    await expect
      .poll(() => picture.evaluate((img) => (img as HTMLImageElement).complete && (img as HTMLImageElement).naturalWidth))
      .toBeGreaterThan(0);
    const [box, cardBox] = [await picture.boundingBox(), await card.boundingBox()];
    expect(box && cardBox && box.x >= cardBox.x && box.x + box.width <= cardBox.x + cardBox.width).toBe(true);
  }
  expect(await horizontalOverflow(page)).toBe(0);
}

test('the page lists the tablets and the printers and links each one to the stores\' search', async ({ page }) => {
  const clean = await watch(page);
  await page.goto('/en/devices/');

  await expect(page.getByRole('heading', { level: 1 })).toHaveText('What to buy to use ERPlora.');
  for (const name of [...TABLETS, ...PRINTERS]) {
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  await expect(page.locator('#tablets a[href*="amazon.es/s?k="]')).toHaveCount(TABLETS.length);
  await expect(page.locator('#tablets a[href*="es.aliexpress.com/wholesale?SearchText="]')).toHaveCount(1);
  await expect(page.locator('#dock').getByRole('heading', { name: 'ERPlora dock', exact: true })).toBeVisible();
  await expect(page.locator('#dock').getByText('Available soon', { exact: true })).toBeVisible();
  await expect(page.locator('#dock').getByText('€45 + VAT', { exact: true })).toBeVisible();
  const printerGroups = page.locator('#receipt-printers [data-group]');
  expect(await printerGroups.evaluateAll((grids) => grids.map((grid) => (grid as HTMLElement).dataset.group))).toEqual([
    'recommended',
    'compatible',
  ]);
  await expect(page.locator('#receipt-printers a[href*="amazon.es/s?k="]')).toHaveCount(PRINTERS.length);
  await expect(page.locator('#cash-drawer a[href="https://www.amazon.es/s?k=iggual+IRON"]')).toBeVisible();
  await expect(page.locator('main a[href*="iggual.com"]')).toHaveCount(0);
  await expect(page.locator('#phone a[href="/en/app/download/android/"]')).toBeVisible();
  for (const guide of ['On Android (Chrome)', 'On iPhone (Safari)']) {
    await expect(page.locator('#phone').getByRole('heading', { name: guide, exact: true })).toBeVisible();
  }
  await expect(page.locator('#phone ol li')).toHaveCount(9);
  await expect(page.locator('#computer a[href="/en/app/download/windows/"]')).toBeVisible();

  const storeLinks = page.locator('main a[href*="amazon.es"], main a[href*="pccomponentes.com"], main a[href*="aliexpress.com"]');
  const urls = await storeLinks.evaluateAll((anchors) => anchors.map((anchor) => (anchor as HTMLAnchorElement).href));
  expect(urls.length).toBeGreaterThan(0);
  for (const url of urls) {
    expect(url, url).toMatch(
      /^https:\/\/www\.amazon\.es\/s\?k=|^https:\/\/www\.pccomponentes\.com\/search\/\?query=|^https:\/\/es\.aliexpress\.com\/wholesale\?SearchText=/,
    );
  }
  for (const link of await storeLinks.all()) {
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  }

  await expect(page.locator('#remote-support').getByRole('link', { name: 'Open WhatsApp' })).toBeVisible();
  await expect(page.locator('#remote-support').getByRole('link', { name: 'Quick Assist' })).toBeVisible();
  await expect(page.locator('#remote-support').getByRole('link', { name: 'Chrome Remote Desktop' })).toBeVisible();

  await captureAtEveryWidth(page, { folder: SHOTS, name: 'devices-en' }, expectTheKitPhotoInsideThePage);
  await clean('/devices/ in English');
});

test('the menus and the app page lead to it', async ({ page }) => {
  const clean = await watch(page);
  // Reduced motion: the scroll reveal shows the hardware block at once, so the capture has it.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/en/app/');
  await page.locator('#hardware').screenshot({ path: join(shotsFolder(SHOTS), 'app-hardware-en.png') });

  await page.locator('#hardware').getByRole('link', { name: /which tablets, printers and cash drawers to buy/ }).click();

  await expect(page).toHaveURL(/\/devices\/$/);
  await expect(page.locator('nav.ep-navbar a[href="/en/devices/"]')).toBeVisible();
  await expect(page.locator('footer.ep-footer a[href="/en/devices/"]')).toBeVisible();
  const menu = await page.locator('nav.ep-navbar a').evaluateAll((anchors) => anchors.map((a) => (a as HTMLAnchorElement).pathname));
  expect(menu.indexOf('/en/apps/')).toBeLessThan(menu.indexOf('/en/devices/'));
  expect(menu.indexOf('/en/devices/')).toBeLessThan(menu.indexOf('/en/pricing/'));
  await clean('the app page to /devices/');
});

test.describe('in Spanish', () => {
  test.use({ locale: 'es-ES' });

  test('the page speaks Spanish', async ({ page }) => {
    const clean = await watch(page);
    await page.goto('/es/dispositivos/');

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Qué comprar para usar ERPlora.');
    await expect(page.locator('#tablets').getByText('12,1 pulgadas · 8 GB de RAM o más', { exact: true })).toBeVisible();
    await expect(page.locator('#dock').getByText('Disponible pronto', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Cualquier teléfono con un navegador actualizado.' })).toBeVisible();
    await expect(page.locator('#phone').getByText('Toca «Añadir a pantalla de inicio».', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Cualquier ordenador con Windows 10 o superior.' })).toBeVisible();
    await expect(page.locator('#receipt-printers').getByText('Recomendadas: se enchufan y funcionan')).toBeVisible();
    await expect(page.locator('#receipt-printers').getByText('Compatibles: la app de ERPlora las configura')).toBeVisible();
    await expect(page.locator('#remote-support').getByRole('link', { name: 'Abrir WhatsApp' })).toBeVisible();
    await captureAtEveryWidth(page, { folder: SHOTS, name: 'devices-es' }, expectTheKitPhotoInsideThePage);
    await clean('/devices/ in Spanish');
  });

  test('the dock shows itself whole and its underside inside its card, in light and in dark', async ({ page }) => {
    const clean = await watch(page);
    const shots = shotsFolder(SHOTS);
    for (const colorScheme of ['light', 'dark'] as const) {
      // Reduced motion: the scroll reveal shows the block at once, so the capture has it.
      await page.emulateMedia({ colorScheme, reducedMotion: 'reduce' });
      for (const width of WIDTHS) {
        await page.setViewportSize({ width, height: 900 });
        await page.goto('/es/dispositivos/');
        await expect(page.locator('#dock').getByRole('img', { name: 'Render del dock de ERPlora con sus imanes.' })).toBeAttached();
        await expectTheDockPicturesInsideTheCard(page);
        await page.locator('#dock').screenshot({ path: join(shots, `dock-${colorScheme}-${width}.png`) });
      }
    }
    await clean('the pictures of the dock');
  });
});
