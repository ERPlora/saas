// The panel's notices come from the shell's one stack of toasts: the newest in front, an error with its «Close», a
// repeated save that says «Preferences saved» once (the repeat takes the place of the notice still on screen), and the
// stack above the section tabbar of the screen, at the three sizes. Four saves of «Notices from my businesses», held
// back and let go one after another, make three notices: the first refused with no connection, the second saved, the
// third refused by a proxy's error page; the fourth, saved again, comes while the pointer holds the stack open.
import type { Page, Route } from '@playwright/test';

import { expect, test } from './fixtures';
import { settled, shot, toast, toasts, VIEWPORTS } from './screen';

const SAVED = 'Preferences saved';
const OFFLINE = 'We could not reach ERPlora. Check your connection and try again.';
const UNEXPECTED = 'Something went wrong in ERPlora. Try again in a few minutes.';

/** Holds every save of the preferences until the spec lets it go; loading them still goes through. */
async function holdSaves(page: Page): Promise<Route[]> {
  const held: Route[] = [];
  await page.route(/\/api\/accounts\/preferences$/, async (route) => {
    if (route.request().method() === 'GET') await route.continue();
    else held.push(route);
  });
  return held;
}

/** A toast scaled down behind the front one measures a hair under 1 (0.9999998) while wholly on screen. */
const WHOLE = 0.999;

/** Every toast's box ends inside the window and above the tabbar's top. */
async function expectAboveTabbar(page: Page, width: number): Promise<void> {
  const tabbar = await page.locator('ion-footer.section-tabbar').filter({ has: page.getByTestId('tab-preferences') }).boundingBox();
  expect(tabbar, `the section tabbar at ${width} px`).not.toBeNull();
  for (const notice of await toasts(page).all()) {
    await expect.soft(notice, `a toast whole on screen at ${width} px`).toBeInViewport({ ratio: WHOLE });
    const box = await notice.boundingBox();
    expect.soft(box && tabbar && box.y + box.height <= tabbar.y, `a toast above the tabbar at ${width} px: ${JSON.stringify({ box, tabbar })}`).toBe(true);
  }
}

test('four saves, three notices: the newest in front, a repeated save said once, the errors with «Close», above the tabbar, in the three sizes', async ({
  signedInPage: page,
}) => {
  const held = await holdSaves(page);
  for (const viewport of VIEWPORTS) {
    await page.setViewportSize(viewport);
    await page.goto('/dashboard/account/preferences');
    const alerts = page.getByTestId('preferences-hub-alerts');
    await expect(alerts).toBeVisible();
    await settled(page);
    for (let save = 0; save < 4; save++) await alerts.click();
    await expect.poll(() => held.length).toBe(4);
    const [offline, saved, proxied, savedAgain] = held.splice(0);
    await offline.abort('internetdisconnected');
    await expect(toast(page, OFFLINE)).toHaveAttribute('data-tone', 'error');
    await saved.continue();
    await expect(toast(page, SAVED)).toHaveAttribute('data-tone', 'success');
    await proxied.fulfill({ status: 502, contentType: 'text/html', body: '<html><body>502 Bad Gateway</body></html>' });
    await expect(toast(page, UNEXPECTED)).toHaveAttribute('data-tone', 'error');
    await expect(toasts(page, 'success').getByRole('button', { name: 'Close' })).toHaveCount(0);
    await expect(toasts(page, 'error').getByRole('button', { name: 'Close' })).toHaveCount(2);
    await settled(page);
    await expectAboveTabbar(page, viewport.width);

    // Under the pointer the stack opens into a list and stops its clocks, so nothing leaves while the repeat comes: it
    // says «Preferences saved» in the place of the one on screen, and nothing new comes to the front.
    await toasts(page).first().hover();
    const answered = page.waitForEvent('requestfinished', (request) => request === savedAgain.request());
    await savedAgain.continue();
    await answered;
    await settled(page);
    await expect(toasts(page)).toHaveCount(3);
    await expect(toasts(page).nth(0)).toHaveText(UNEXPECTED);
    await expect(toasts(page).nth(1)).toHaveText(SAVED);
    await expect(toasts(page).nth(2)).toHaveText(OFFLINE);
    await expectAboveTabbar(page, viewport.width);
    await page.screenshot({ path: shot(`PANEL-TOAST-STACK-${viewport.width}`) });

    // An error's «Close» can be pressed, and nothing waited to take its place.
    await toast(page, OFFLINE).getByRole('button', { name: 'Close' }).click();
    await expect(toasts(page).filter({ hasText: OFFLINE })).toHaveCount(0);
    await expect(toasts(page)).toHaveCount(2);
    await expect(toasts(page, 'success')).toHaveText(SAVED);
  }
});
