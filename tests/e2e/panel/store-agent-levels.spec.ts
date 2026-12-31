// The agent's capacity levels in the Store (`/dashboard/store/modules`), in Chrome against the panel's own Django and
// the rows of store_seed.py, with the two levels the migrations leave put on sale as staff would. A business that pays
// sees them after the apps and buys one in its own dialog, with its proration; one its plan already reaches says
// «Included in your plan»; one it has can be cancelled; a business on Free is not offered them. The answers of the
// operations that reach Stripe are played at the browser's boundary, as in store.spec.ts.
import type { Locator, Page } from '@playwright/test';

import { overflowingBoxes } from '../horizontal-overflow';
import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { djangoPrint, runSeed } from './django';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot, toast } from './screen';
import { signIn } from './session';
import { gotoWithCharge } from './stripe';

const STORE = qaAccount('STORE', panelAccount('store'));
/** The three sizes every screen of the panel is looked at in: desktop, tablet and a small phone. */
const SIZES = [
  { width: 1440, height: 900 },
  { width: 820, height: 1180 },
  { width: 375, height: 667 },
];
const BAKERY = 'Panadería López';

/** Puts the levels on sale with their Stripe prices, as staff do in the admin, or back off sale without them. */
function levelsOnSale(onSale: boolean): void {
  const price = (interval: string) => (onSale ? `f"price_{level.slug}_${interval}"` : '""');
  djangoPrint(
    [
      'from apps.models import Module',
      'for level in Module.objects.filter(agent_replies_per_month__gt=0):',
      `    level.is_active = ${onSale ? 'True' : 'False'}`,
      `    level.stripe_price_id_monthly = ${price('month')}`,
      `    level.stripe_price_id_annual = ${price('year')}`,
      '    level.save()',
    ].join('\n'),
  );
}

/** Leaves the seeded bakery on the plan `slug`, as a paid change would (nothing reaches Stripe nor the Hub). */
function bakeryOn(slug: string): void {
  djangoPrint(
    [
      'from hubs.models import Plan, Subscription',
      `Subscription.objects.filter(hub__name="${BAKERY}", hub__slug__startswith="e2e-store-").update(plan=Plan.objects.get(slug="${slug}"))`,
    ].join('\n'),
  );
}

/** Gives the bakery the level `slug` as Stripe bills it, or takes it away. */
function bakeryHasLevel(slug: string, has: boolean): void {
  djangoPrint(
    [
      'from hubs.models import Subscription, SubscriptionItem',
      `subscription = Subscription.objects.get(hub__name="${BAKERY}", hub__slug__startswith="e2e-store-")`,
      has
        ? `SubscriptionItem.objects.create(subscription=subscription, module_slug="${slug}", stripe_item_id="si_${slug}")`
        : `SubscriptionItem.objects.filter(subscription=subscription, module_slug="${slug}").delete()`,
    ].join('\n'),
  );
}

/** The Store at each of the three sizes with the card `focus` on screen (Ionic scrolls inside the page) and nothing
 *  scrolling sideways, saved as `store-agent-levels-<key>-<WxH>`. */
async function captureSizes(page: Page, key: string, focus: Locator): Promise<void> {
  for (const size of SIZES) {
    await page.setViewportSize(size);
    await settled(page);
    expect(await overflowingBoxes(page, 1), `${key} at ${size.width}`).toEqual([]);
    await focus.scrollIntoViewIfNeeded();
    await settled(page);
    await page.screenshot({ path: shot(`store-agent-levels-${key}-${size.width}x${size.height}`) });
  }
  await page.setViewportSize(SIZES[0]);
}

test.beforeAll(() => {
  runSeed('store_seed.py', 'seed');
  levelsOnSale(true);
});
test.afterAll(() => {
  levelsOnSale(false);
  runSeed('store_seed.py', 'clear');
});

test.describe('store: the agent’s capacity levels', () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page.request, STORE);
  });

  test('a paying business buys a level in its own dialog, with its proration, and then it is «Activating…»', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, BAKERY);
    await gotoWithCharge(page, `/dashboard/store/modules?business=${bakery}`, 3871, 672);
    const confirmed: unknown[] = [];
    await page.route('**/api/billing/checkout/confirm', async (route) => {
      confirmed.push(route.request().postDataJSON());
      await route.fulfill({
        json: { hub_id: bakery, plan: 'starter', billing_interval: 'month', status: 'active', cancel_at_period_end: false, current_period_end: null, trial_end: null, modules: [{ slug: 'agent_5000', source: 'purchase', valid_until: null }] },
      });
    });
    const level = page.getByTestId('module-agent_5000');
    await expect(level.getByTestId('module-name')).toHaveText('Agent: 5,000 replies a month');
    await expect(level.getByTestId('module-price')).toHaveText('€79.99/month + VAT');
    await expect(page.getByTestId('module-agent_10000').getByTestId('module-name')).toHaveText('Agent: 10,000 replies a month');
    await captureSizes(page, 'on-sale', level);
    await level.getByTestId('module-add').click();
    const dialog = page.getByTestId('proration-modal');
    await expect(dialog.getByTestId('proration-row')).toHaveText([/Today \(prorated\)\s*€31\.99 \+ VAT/, /VAT\s*€6\.72/, /Total today\s*€38\.71/, /€79\.99\/month \+ VAT/]);
    await dialog.getByTestId('proration-modal-submit').click();
    await expect(toast(page, `Agent: 5,000 replies a month added to ${BAKERY}: it turns on in a few seconds`)).toBeVisible();
    await expect(level.getByTestId('module-activating')).toHaveText(new RegExp(`Activating… in ${BAKERY}`));
    await expect(level.getByTestId('module-add')).toHaveCount(0);
    expect(confirmed).toEqual([expect.objectContaining({ hub_id: bakery, module: 'agent_5000' })]);
    expect(errors).toEqual([]);
  });

  test('a level the plan already reaches is «Included in your plan», and the bigger one is still sold', async ({ page }) => {
    bakeryOn('max');
    try {
      const bakery = await businessIdOf(page.request, BAKERY);
      await page.goto(`/dashboard/store/modules?business=${bakery}`);
      await expect(page.getByTestId('module-agent_5000').getByTestId('module-included')).toHaveText('Included in your plan');
      await expect(page.getByTestId('module-agent_5000').getByTestId('module-add')).toHaveCount(0);
      await expect(page.getByTestId('module-agent_10000').getByTestId('module-add')).toBeVisible();
      await captureSizes(page, 'included', page.getByTestId('module-agent_5000'));
    } finally {
      bakeryOn('starter');
    }
  });

  test('a level the business has is had, and can be cancelled', async ({ page }) => {
    bakeryHasLevel('agent_5000', true);
    try {
      const bakery = await businessIdOf(page.request, BAKERY);
      await page.goto(`/dashboard/store/modules?business=${bakery}`);
      const level = page.getByTestId('module-agent_5000');
      await expect(level.getByTestId('module-owned')).toBeVisible();
      await expect(level.getByTestId('module-cancel')).toBeVisible();
      await captureSizes(page, 'bought', level);
    } finally {
      bakeryHasLevel('agent_5000', false);
    }
  });

  test('a business on Free is not offered a level', async ({ page }) => {
    const cafe = await businessIdOf(page.request, 'Café Central');
    await page.goto(`/dashboard/store/modules?business=${cafe}`);
    await expect(page.getByTestId('module-e2e_bookings')).toBeVisible();
    await expect(page.getByTestId('module-agent_5000')).toHaveCount(0);
    await expect(page.getByTestId('module-agent_10000')).toHaveCount(0);
  });
});
