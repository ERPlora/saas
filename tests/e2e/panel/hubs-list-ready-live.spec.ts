// flow: HUBS-F09
// A business that becomes ready while its owner has Businesses open: its row turns «Active» by itself, and its «Open»
// is announced as available at once, to a screen reader too, without reloading the list.
import { removeAccountsWarm, signInNewAccount } from './accounts';
import { djangoPrintWarm } from './django';
import { expect, test } from './fixtures';
import { shown } from './people';
import { watchPageErrors } from './page-events';
import { apiPost } from './session';

const PREFIX = 'e2e-list-ready-';
const PASSWORD = 'Masa-madre-y-centeno-26';
const NAME = 'Horno Listo E2E';

test.beforeAll(() => removeAccountsWarm(PREFIX));
test.afterAll(() => removeAccountsWarm(PREFIX));

test('a business that becomes ready while the list is open is announced as ready to open, without reloading', async ({ page }) => {
  test.skip(!!process.env.E2E_REAL_HUB, 'the real Hub makes the business ready at once; this needs it «Preparing» first');
  const errors = watchPageErrors(page);
  await signInNewAccount(page.request, `${PREFIX}${Date.now()}@example.com`, PASSWORD, { language: 'en' });
  const created = await apiPost(page.request, '/api/hubs/businesses', { name: NAME, country: 'ES' });
  expect(created.status(), await created.text()).toBe(201);
  const { id } = (await created.json()) as { id: string };

  await page.goto('/dashboard/businesses');
  const row = shown(page).getByTestId('businesses-row').filter({ hasText: NAME });
  await expect(row).toContainText('Preparing');
  const open = row.getByRole('button', { name: `Open: ${NAME}`, exact: true });
  await expect(open).toBeDisabled();

  // What the Hub's «ready» call runs, so the list hears it as it would from the Hub.
  await djangoPrintWarm(
    [
      'from uuid import UUID',
      'from hubs.schemas.hub_callbacks import MarkReadyIn',
      'from hubs.services.hub_callbacks import business_mark_ready, system_ctx_for',
      `business_mark_ready(system_ctx_for(UUID(${JSON.stringify(id)})), MarkReadyIn(id=${JSON.stringify(id)}))`,
    ].join('\n'),
  );

  await expect(row).toContainText('Active');
  await expect(open).toBeEnabled();
  expect(errors).toEqual([]);
});
