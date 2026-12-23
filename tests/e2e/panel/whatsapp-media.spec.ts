// flow: WHATSAPP-F07 — a customer's attachment that erplora.com cannot serve, opened in the browser as the Hub's inbox
// opens it: signed out, the tab goes through the sign-in and comes back to the attachment, which then says why on the
// site's error page in the person's language, never the JSON a program asks for.
import { type Browser, type Page } from '@playwright/test';

import { createAccountWarm, removeAccountsWarm } from './accounts';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { captureAtEverySize } from './screen';
import { signInThroughPage } from './session';

const atEverySize = captureAtEverySize('WHATSAPP-F07');

const PREFIX = 'e2e-wa-media-';
const PASSWORD = 'Adjunto-que-ya-no-esta-26';
/** No attachment has this id: what a person of another business, or one Meta no longer has, reads too. */
const ATTACHMENT = '/whatsapp/media/0199e7c2-0000-7000-8000-000000000999';

/** A browser of its own, without an erplora.com session, in Spanish. */
async function spanishBrowser(browser: Browser, baseURL: string): Promise<Page> {
  const context = await browser.newContext({ baseURL, locale: 'es-ES', extraHTTPHeaders: { 'Accept-Language': 'es-ES' } });
  return context.newPage();
}

test.beforeAll(() => removeAccountsWarm(PREFIX));
test.afterAll(() => removeAccountsWarm(PREFIX));

test('WHATSAPP-F07 · an attachment that cannot be opened says so on a page in Spanish, after signing in', async ({
  browser,
  baseURL,
}) => {
  const ana = await createAccountWarm(`${PREFIX}${Date.now()}@example.com`, PASSWORD, { firstName: 'Ana' });
  const page = await spanishBrowser(browser, baseURL!);
  const errors = watchPageErrors(page);

  await page.goto(ATTACHMENT);
  await expect(page).toHaveURL(`/launch?next=${ATTACHMENT}`);
  await signInThroughPage(page, ana);
  await expect(page).toHaveURL(ATTACHMENT);

  const answer = await page.reload();
  expect(answer?.status()).toBe(404);
  await atEverySize(page, 'attachment-not-available', async () => {
    await expect(page.locator('h1')).toHaveText('No se puede abrir este adjunto');
    await expect(page.locator('main')).toContainText('Este adjunto no está disponible.');
    await expect(page.getByRole('link', { name: 'Inicio' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Contactar Soporte' })).toBeVisible();
  });
  await expect(page.locator('body')).not.toContainText('whatsapp.media_not_found');
  expect(errors).toEqual([]);
});
