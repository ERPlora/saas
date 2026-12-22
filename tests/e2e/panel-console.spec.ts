// The panel as production serves it: the bundle of `pnpm build`, whose chunks may run Ionic before the shell, unlike
// the dev server of the `panel` project. ACCOUNTS-F47: a page opened by its address leaves no error in the console, and
// its fields keep their box.
import { expect, test } from './public-test';

const SIZES = { desktop: [1440, 900], tablet: [820, 1180], phone: [375, 667] } as const;

for (const [name, [width, height]] of Object.entries(SIZES)) {
  test(`opens the sign-in with no console error and its fields boxed on a ${name}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const errors: string[] = [];
    page.on('console', (message) => {
      // The browser itself logs the 401 with which the session says nobody is signed in.
      if (message.type() === 'error' && !message.text().startsWith('Failed to load resource')) errors.push(message.text());
    });
    page.on('pageerror', (error) => errors.push(String(error)));

    await page.goto('/launch');
    for (const field of ['login-email', 'login-password']) {
      await expect(page.getByTestId(field).locator('.input-outline-start'), field).toHaveCSS('border-top-style', 'solid');
    }
    expect(errors).toEqual([]);
  });
}
