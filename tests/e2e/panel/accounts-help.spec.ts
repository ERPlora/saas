// «Help» of the user menu (accounts/WORKBOOK.md, ACCOUNTS-F25): the Help center is a page of the public web (PUBLIC-F15),
// which the panel's router does not have, so the entry is a link that loads it in another tab while the panel stays
// where it was. Accounts of this spec: `e2e-acc8h-…`.
import { createAccountWarm, removeAccountsWarm } from './accounts';
import { expect, test } from './fixtures';
import { closeOverlays, openUserMenu } from './language-review';
import { watchPageErrors } from './page-events';
import { captureAtEverySize } from './screen';
import { signIn } from './session';

const atEverySize = captureAtEverySize('APP-ACCOUNTS-8');

const PREFIX = 'e2e-acc8h-';
const PASSWORD = 'Centeno-y-masa-madre-26';
const LABELS = { en: 'Help', es: 'Ayuda' } as const;

test.beforeAll(() => removeAccountsWarm(PREFIX));
test.afterAll(() => removeAccountsWarm(PREFIX));

for (const lang of ['es', 'en'] as const) {
  test(`ACCOUNTS-F25 (${lang}): «Help» of the user menu opens the Help center in another tab, and the panel stays`, async ({
    page,
    context,
  }) => {
    const errors = watchPageErrors(page);
    const me = await createAccountWarm(`${PREFIX}${lang}-${Date.now()}@example.com`, PASSWORD, { language: lang });
    await signIn(page.request, me);
    await page.goto('/dashboard/account/profile');

    const help = page.getByTestId('user-menu-help');
    await atEverySize(page, `ACCOUNTS-F25-help-${lang}`, async () => {
      await closeOverlays(page);
      await openUserMenu(page);
      await expect(help).toHaveText(LABELS[lang]);
    });

    await closeOverlays(page);
    await openUserMenu(page);
    const [tab] = await Promise.all([context.waitForEvent('page'), help.click()]);
    await tab.waitForLoadState('load');
    expect(new URL(tab.url()).pathname).toMatch(/^\/(en\/help|es\/ayuda)\/$/);
    await expect(tab).toHaveTitle(/ · ERPlora$/);
    await expect(tab.locator('main')).toBeVisible();
    await expect(page).toHaveURL(/\/dashboard\/account\/profile$/);
    expect(errors).toEqual([]);
  });
}
