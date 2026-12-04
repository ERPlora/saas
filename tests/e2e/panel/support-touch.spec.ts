// SUPPORT-F01 by touch, on Chrome on an Android tablet held sideways. While a box has the cursor there, Ionic keeps room
// for the on-screen keyboard under the page's content; the keyboard closes on tapping «Send», so the box has to let the
// cursor go or it stays halfway up the screen, over an empty band, with the message just sent out of sight.
// Accounts of this spec: `e2e-support-touch-…`.
import type { Locator, Page } from '@playwright/test';

import { createAccountWarm, removeAccountsWarm } from './accounts';
import { expect, test } from './fixtures';
import { signIn } from './session';

const PREFIX = 'e2e-support-touch-';
const PASSWORD = 'Centeno-y-masa-madre-26';

/** Ionic only keeps the keyboard's room in a phone's or a tablet's browser, which it tells by the user agent. */
const ANDROID_TABLET =
  'Mozilla/5.0 (Linux; Android 14; TB370FU) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';

test.use({ hasTouch: true, userAgent: ANDROID_TABLET, viewport: { width: 1280, height: 800 } });
test.beforeAll(() => removeAccountsWarm(PREFIX));
test.afterAll(() => removeAccountsWarm(PREFIX));

/** The panel page on screen (hidden pages stay in the DOM). */
const shown = (page: Page): Locator => page.locator('ion-router-outlet > .ion-page:not(.ion-page-hidden)').last();

async function rectOf(locator: Locator): Promise<{ top: number; bottom: number }> {
  const rect = await locator.boundingBox();
  if (!rect) throw new Error(`${String(locator)} is not on screen`);
  return { top: rect.y, bottom: rect.y + rect.height };
}

/** How far the box is from the bottom of the screen. */
async function gapUnderTheBox(page: Page): Promise<number> {
  const { bottom } = await rectOf(shown(page).getByTestId('support-chat-input'));
  return Math.round((page.viewportSize()?.height ?? 0) - bottom);
}

test('SUPPORT-F01 by touch: after sending, the box stays at the bottom and the message sent is on screen', async ({
  page,
}) => {
  const me = await createAccountWarm(`${PREFIX}${Date.now()}@example.com`, PASSWORD, { language: 'en' });
  await signIn(page.request, me);
  await page.goto('/dashboard/support');
  const chat = shown(page);
  await expect(chat.getByTestId('support-chat-empty')).toBeVisible();
  expect(await page.evaluate(() => matchMedia('(pointer: coarse)').matches)).toBe(true);
  const atRest = await gapUnderTheBox(page);

  // While it brings the box into view, Ionic lays a copy of it on top.
  const textarea = chat.getByTestId('support-chat-input').locator('textarea:not(.cloned-input)');
  await textarea.tap();
  await textarea.fill('The printer stops.');
  await chat.getByTestId('support-chat-send').tap();
  const sent = chat.getByTestId('support-chat-message');
  await expect(sent).toHaveCount(1);
  await expect(textarea).toHaveValue('');

  await expect.poll(() => gapUnderTheBox(page)).toBe(atRest);
  await expect(textarea).not.toBeFocused();
  const message = await rectOf(sent);
  expect(message.top).toBeGreaterThanOrEqual((await rectOf(chat.locator('ion-header'))).bottom);
  expect(message.bottom).toBeLessThanOrEqual((await rectOf(chat.getByTestId('support-chat-input'))).top);
});
