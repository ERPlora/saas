// «Keep the plan» and a module's «Keep» in the Store, in Chrome against the panel's own Django and the rows of
// store_seed.py: two quick taps send one request and give one notice, and while it is on its way the button waits
// with a spinner. The answer to the keep is held at the browser's boundary: on the server it would reach Stripe,
// which cannot run here.
import type { Locator, Page, Route } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { djangoPrint, runSeed } from './django';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { captureAtEverySize, toasts } from './screen';
import { signIn } from './session';

test.beforeAll(() => runSeed('store_seed.py', 'seed'));
test.afterAll(() => runSeed('store_seed.py', 'clear'));

const STORE = qaAccount('STORE', panelAccount('store'));
const capture = captureAtEverySize('store-keep');

/** Cancels the seeded business `name`'s plan, or undoes it, as «Cancel plan» would (nothing reaches Stripe). */
function setCancelled(name: string, cancelled: boolean): void {
  djangoPrint(
    `from hubs.models import Subscription\nSubscription.objects.filter(hub__name="${name}", hub__slug__startswith="e2e-store-").update(cancel_at_period_end=${cancelled ? 'True' : 'False'})`,
  );
}

/** Holds every request to `path` until `release()` answers them all with `answer`. */
async function hold(page: Page, path: string, answer: unknown) {
  const held: Route[] = [];
  await page.route(`**${path}`, (route) => void held.push(route));
  return { count: () => held.length, release: () => Promise.all(held.map((route) => route.fulfill({ json: answer }))) };
}

/** Taps the `<kind>-keep` button of `card` twice in a row and checks that it waits, with its spinner, at every size. */
async function doubleTapAndWait(page: Page, card: Locator, kind: 'plan' | 'module'): Promise<void> {
  const button = card.getByTestId(`${kind}-keep`);
  await button.dblclick();
  await capture(
    page,
    kind,
    async () => {
      // ion-button's own native button (in its shadow) is what the browser disables.
      await expect(button.locator('button')).toBeDisabled();
      await expect(button.locator('ion-spinner')).toBeVisible();
    },
    { of: card },
  );
}

test.describe('store: keeping takes one tap', () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page.request, STORE);
  });

  test('two quick taps on «Keep the plan» keep it once, and the button waits meanwhile', async ({ page }) => {
    const errors = watchPageErrors(page);
    setCancelled('Panadería López', true);
    try {
      const bakery = await businessIdOf(page.request, 'Panadería López');
      const keep = await hold(page, '/api/billing/plan/keep', {
        hub_id: bakery,
        plan: 'starter',
        billing_interval: 'month',
        status: 'active',
        cancel_at_period_end: false,
        current_period_end: '2027-01-05T12:00:00Z',
        trial_end: null,
        modules: [],
      });
      await page.goto(`/dashboard/store/plans?business=${bakery}`);
      await doubleTapAndWait(page, page.getByTestId('plan-starter'), 'plan');
      expect(keep.count()).toBe(1);
      await keep.release();
      await expect(toasts(page).filter({ hasText: 'Starter is kept' })).toHaveCount(1);
      await expect(page.getByTestId('plan-keep')).toHaveCount(0);
      expect(keep.count()).toBe(1);
      expect(errors).toEqual([]);
    } finally {
      setCancelled('Panadería López', false);
    }
  });

  test('two quick taps on a cancelled module’s «Keep» keep it once, and its button waits meanwhile', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    const keep = await hold(page, '/api/billing/module/keep', {
      hub_id: bakery,
      plan: 'starter',
      billing_interval: 'month',
      status: 'active',
      cancel_at_period_end: false,
      current_period_end: '2027-01-05T12:00:00Z',
      trial_end: null,
      modules: [{ slug: 'e2e_loyalty', source: 'purchase', valid_until: null }],
    });
    await page.goto(`/dashboard/store/modules?business=${bakery}`);
    const loyalty = page.getByTestId('module-e2e_loyalty');
    await doubleTapAndWait(page, loyalty, 'module');
    expect(keep.count()).toBe(1);
    await keep.release();
    await expect(toasts(page).filter({ hasText: 'E2E Loyalty is kept' })).toHaveCount(1);
    await expect(loyalty.getByTestId('module-owned')).toBeVisible();
    expect(keep.count()).toBe(1);
    expect(errors).toEqual([]);
  });
});
