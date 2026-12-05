// Part 3 of billing: the screens of the Store's prices, the payment's result, its retry, the billing details, the
// portal and the purchase of an app, beside the flows of parts 1 and 2, at the three sizes
// (390×844, 834×1112, 1440×900), against the panel's own Django and the rows of
// billing_apps_seed.py. As billing-apps.spec.ts, Stripe does not run here: the operations that call it
// (`billing.checkout.start` and `.confirm`, `billing.portal.open`, `billing.payment_method.get`) are played at the
// API's edge, and Stripe.js is the double of stripe.ts (`playStripe`); everything else (the billing details saved
// included) is the real server. Each test names its flow of billing/WORKBOOK.md in its title.
import type { Page } from '@playwright/test';

import type { PaymentMethodRowOut } from '../../../frontend/sdk-types/billing-subscriptions';
import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { expect, seededAndSignedIn, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { captureAtEverySize, dialogInPlace, toast, toasts } from './screen';
import { addAppInCheckout, gotoWithCheckout, payInStripe, playStripePortal, STRIPE_PORTAL_URL } from './stripe';

seededAndSignedIn('billing_apps_seed.py', qaAccount('BILLING_APPS', panelAccount('billing-apps')));
const atEverySize = captureAtEverySize('APP-BILLING-3');

/** `billing.payment_method.get` (it asks Stripe for the card) answers one payer of `businessId`. */
async function playPayer(page: Page, businessId: string, payer: Pick<PaymentMethodRowOut, 'billed' | 'card'>): Promise<void> {
  const method: PaymentMethodRowOut = {
    businesses: [{ id: businessId, name: 'Panadería López' }],
    ...payer,
    unavailable: false,
    last_failure: null,
  };
  await page.route('**/api/billing/payment-method', (route) => route.fulfill({ json: { methods: [method] } }));
}

test.describe('billing part 3: the screens of the old pricing, payment, billing details and purchase', () => {
  test('BILLING-F08: the plans of the Store, with their monthly and their annual price', async ({ page }) => {
    const errors = watchPageErrors(page);
    const cafe = await businessIdOf(page.request, 'Café Central');
    await page.goto(`/dashboard/store/plans?business=${cafe}`);
    const starter = page.getByTestId('plan-starter');
    await expect(starter.getByTestId('plan-upgrade')).toBeVisible();
    const monthly = (await starter.getByTestId('plan-price').innerText()).trim();
    await page.getByTestId('store-period-year').click();
    await expect(starter.getByTestId('plan-price')).not.toHaveText(monthly);
    await atEverySize(page, 'BILLING-G19', async () => {
      await expect(page.getByTestId('plan-free').getByTestId('plan-current')).toBeVisible();
      await expect(starter.getByTestId('plan-price')).toBeVisible();
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F09: back from paying a plan, the business says it is on it', async ({ page }) => {
    const errors = watchPageErrors(page);
    const cafe = await businessIdOf(page.request, 'Café Central');
    await gotoWithCheckout(page, `/dashboard/store/plans?business=${cafe}`);
    await page.getByTestId('plan-starter').getByTestId('plan-upgrade').click();
    await expect(page.getByTestId('checkout-modal').getByTestId('stripe-double')).toBeVisible();
    // The business's page comes late, as on a slow machine (saas#341): its module is held until the dialog says
    // «Paying…» and no notice is left. A notice said before the page is there (its element is in the page by then)
    // has run out when the page arrives; one said on the page is not there yet, and the hold lets it come at once.
    let held = 0;
    await page.route(/\/hubs\/frontend\/pages\/BusinessPage\.vue$/, async (route) => {
      held += 1;
      await expect(page.getByTestId('checkout-paying')).toBeVisible();
      await expect(toasts(page)).toHaveCount(0);
      await route.continue();
    });
    await payInStripe(page);
    await expect(page).toHaveURL(new RegExp(`/dashboard/businesses/${cafe}/summary$`));
    expect(held).toBe(1);
    await expect(toast(page, 'Café Central is now on Starter')).toBeVisible();
    await atEverySize(page, 'BILLING-G20', async () => {
      await expect(page.getByTestId('summary-plan')).toBeVisible();
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F10: a payment closed before paying opens again with the same choice', async ({ page }) => {
    const errors = watchPageErrors(page);
    const cafe = await businessIdOf(page.request, 'Café Central');
    const started = await gotoWithCheckout(page, `/dashboard/store/plans?business=${cafe}`);
    const upgrade = page.getByTestId('plan-starter').getByTestId('plan-upgrade');
    const dialog = page.getByTestId('checkout-modal');
    await upgrade.click();
    await expect(dialog.getByTestId('stripe-double')).toBeVisible();
    await page.getByTestId('checkout-modal-close').click();
    await expect(dialog).toBeHidden();
    await upgrade.click();
    await atEverySize(
      page,
      'BILLING-G21',
      async () => {
        await expect(dialog.getByTestId('stripe-double')).toBeVisible();
        await expect(dialog.getByTestId('checkout-for')).toHaveText('For Café Central · renews every month');
      },
      false,
    );
    // The same choice twice: the server answers it with the same payment (billing/tests/test_checkout.py).
    expect(started).toEqual([
      { hub_id: cafe, plan: 'starter', interval: 'month', promo_code: '' },
      { hub_id: cafe, plan: 'starter', interval: 'month', promo_code: '' },
    ]);
    expect(errors).toEqual([]);
  });

  test('BILLING-F01: the billing details are edited and saved, for the next invoices', async ({ page }) => {
    const errors = watchPageErrors(page);
    await page.goto('/dashboard/billing/payment');
    await expect(page.getByTestId('profile-name')).toHaveText('Panadería López S.L.');
    await page.getByTestId('profile-edit').click();
    await atEverySize(
      page,
      'BILLING-G26',
      async () => {
        await dialogInPlace(page, 'billing-profile-submit');
      },
      false,
    );
    await page.getByTestId('details-city').locator('input').fill('Getafe');
    await page.getByTestId('billing-profile-submit').click();
    await expect(toast(page, 'Billing details saved')).toBeVisible();
    await expect(page.getByTestId('billing-profile-submit')).toBeHidden();
    expect(errors).toEqual([]);
  });

  test('BILLING-F24: «Change card» opens Stripe’s page of that payer', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await playPayer(page, bakery, { billed: true, card: { brand: 'visa', last4: '4242', exp_month: 8, exp_year: 2028 } });
    const opened = await playStripePortal(page);
    await page.goto('/dashboard/billing/payment');
    const change = page.getByTestId('payment-change');
    await atEverySize(page, 'BILLING-G27', async () => {
      await expect(page.getByTestId('payment-card')).toHaveText('Visa •••• 4242');
      await expect(change).toHaveAttribute('title', 'Change card');
    });
    await change.click();
    await page.waitForURL(STRIPE_PORTAL_URL);
    expect(opened).toEqual([{ hub_id: bakery }]);
    expect(errors).toEqual([]);
  });

  test('BILLING-F24: before the first payment there is no card to change', async ({ page }) => {
    // The billing details were saved and the payment closed unpaid: the payer is a Stripe customer with no card,
    // and its business is still on Free.
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await playPayer(page, bakery, { billed: false, card: null });
    await page.goto('/dashboard/billing/payment');
    await atEverySize(page, 'BILLING-G29', async () => {
      await expect(page.getByTestId('payment-card')).toHaveText('No card saved yet.');
      await expect(page.getByTestId('profile-name').or(page.getByTestId('profile-empty'))).toBeVisible();
    });
    for (const id of ['payment-card-detail', 'payment-change', 'payment-secure']) {
      await expect(page.getByTestId(id), id).toHaveCount(0);
    }
    expect(errors).toEqual([]);
  });

  test('BILLING-F32: a business on Free buys a paid app in the secure checkout', async ({ page }) => {
    const errors = watchPageErrors(page);
    const cafe = await businessIdOf(page.request, 'Café Central');
    const started = await addAppInCheckout(page, cafe, 'e2e_apps_bookings');
    const dialog = page.getByTestId('checkout-modal');
    await atEverySize(
      page,
      'BILLING-G28',
      async () => {
        await expect(dialog.getByTestId('stripe-double')).toBeVisible();
      },
      false,
    );
    expect(started).toEqual([expect.objectContaining({ hub_id: cafe, module: 'e2e_apps_bookings' })]);
    expect(errors).toEqual([]);
  });
});
