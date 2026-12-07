// The flows of «the plan and its money» (billing/WORKBOOK.md) on their screens, at
// the three sizes (390×844, 834×1112, 1440×900), against the panel's own Django and the rows of
// billing_seed.py. As billing.spec.ts and store.spec.ts, Stripe does not run here: the operations that call it
// (`billing.plan.cancel`, `.keep`, `billing.checkout.start`, `billing.portal.open`) are played at the API's edge;
// everything else is the real server. Each test names its flow of billing/WORKBOOK.md in its title.
import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { djangoPrintWarm } from './django';
import { expect, seededAndSignedInWarm, test } from './fixtures';
import { featureNotice, primary, secondary } from './notices';
import { watchPageErrors } from './page-events';
import { rowAction, rowActionText } from './row-actions';
import { captureAtEverySize, shot, toast } from './screen';
import { gotoWithCharge, playStripePortal, STRIPE_PORTAL_URL } from './stripe';

seededAndSignedInWarm('billing_seed.py', qaAccount('BILLING', panelAccount('billing')));
const atEverySize = captureAtEverySize('APP-BILLING-1');

test.describe('billing flows', () => {
  test('BILLING-F01: «Payment details» says who ERPlora invoices for the businesses, and edits it', async ({ page }) => {
    const errors = watchPageErrors(page);
    await page.goto('/dashboard/billing/payment');
    await atEverySize(page, 'BILLING-G82', async () => {
      await expect(page.getByTestId('profile-name').first()).toBeVisible();
      await expect(page.getByTestId('profile-edit').first()).toBeVisible();
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F07: the Plan card of a business leads to the Store, «Upgrade plan» on Free and «Change plan» paying', async ({ page }) => {
    const errors = watchPageErrors(page);
    const cafe = await businessIdOf(page.request, 'Café Central');
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await page.goto(`/dashboard/businesses/${cafe}/summary`);
    const store = page.getByTestId('summary-plan-store');
    await atEverySize(page, 'BILLING-G84', async () => {
      await expect(page.getByTestId('summary-plan')).toBeVisible();
      await expect(store).toHaveText('Upgrade plan');
    });
    await store.click();
    await expect(page).toHaveURL(new RegExp(`/dashboard/store/plans\\?business=${cafe}$`));
    await page.goto(`/dashboard/businesses/${bakery}/summary`);
    await expect(page.getByTestId('summary-plan-store')).toHaveText('Change plan');
    expect(errors).toEqual([]);
  });

  test('BILLING-F08: a business on Free sees «Upgrade» on every paid plan of the Store', async ({ page }) => {
    const errors = watchPageErrors(page);
    const cafe = await businessIdOf(page.request, 'Café Central');
    await page.goto(`/dashboard/store/plans?business=${cafe}`);
    await atEverySize(page, 'BILLING-G87', async () => {
      await expect(page.getByTestId('plan-starter').getByTestId('plan-upgrade')).toBeVisible();
      await expect(page.getByTestId('plan-standard').getByTestId('plan-upgrade')).toBeVisible();
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F11: a paying business sees its plan as current and changes to another with its proration', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await gotoWithCharge(page, `/dashboard/store/plans?business=${bakery}`, 1452, 252);
    await atEverySize(page, 'BILLING-G88', async () => {
      await expect(page.getByTestId('plan-starter').getByTestId('plan-current')).toBeVisible();
      await expect(page.getByTestId('plan-standard').getByTestId('plan-change')).toBeVisible();
    });
    await page.getByTestId('plan-standard').getByTestId('plan-change').click();
    const dialog = page.getByTestId('proration-modal');
    await expect(dialog.getByTestId('proration-row').first()).toBeVisible();
    await page.screenshot({ path: shot('APP-BILLING-1-BILLING-G88-proration-1440') });
    expect(errors).toEqual([]);
  });

  test('BILLING-F11: the switch to annual says on its button what it charges now, as any change of plan', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await gotoWithCharge(page, `/dashboard/store/plans?business=${bakery}`, 32659, 5668);
    await page.getByTestId('store-period-year').click();
    await page.getByTestId('plan-starter').getByTestId('plan-switch').click();
    await atEverySize(page, 'BILLING-G88-annual', async () => {
      await expect(page.getByTestId('annual-modal-submit')).toHaveText('Pay €326.59 and change');
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F13 and BILLING-F14: «Cancel plan» ends it with its period, and «Keep the plan» undoes it', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    const asked: string[] = [];
    const answer = (cancelAtPeriodEnd: boolean) => ({
      hub_id: bakery, plan: 'starter', billing_interval: 'month', status: 'active', cancel_at_period_end: cancelAtPeriodEnd,
      current_period_end: new Date(Date.now() + 20 * 86_400_000).toISOString(), trial_end: null, modules: [],
    });
    await page.route('**/api/billing/plan/cancel', async (route) => {
      asked.push('cancel');
      await route.fulfill({ json: answer(true) });
    });
    await page.route('**/api/billing/plan/keep', async (route) => {
      asked.push('keep');
      await route.fulfill({ json: answer(false) });
    });
    await page.goto('/dashboard/billing/subscriptions');
    const row = page.locator(`[data-testid="subscriptions-row"][data-id="${bakery}"]`);
    await atEverySize(page, 'BILLING-G55', async () => {
      await expect(row).toBeVisible();
    });
    await page.getByTestId(`subscriptions-row-${bakery}-menu`).click();
    await page.getByTestId(`subscriptions-row-${bakery}-cancel_plan`).click();
    const dialog = page.getByTestId('cancel-plan');
    await expect(dialog).toContainText('Panadería López · Starter');
    await page.screenshot({ path: shot('APP-BILLING-1-BILLING-G55-dialog-1440') });
    await page.getByTestId('cancel-plan-submit').click();
    await expect(toast(page, /Panadería López/)).toBeVisible();
    await expect(dialog).toBeHidden();
    expect(asked).toEqual(['cancel']);
    // «Keep the plan» is what the server offers once the plan ends with its period (the seed marks it so).
    await djangoPrintWarm(`from hubs.models import Subscription;print(Subscription.objects.filter(hub_id='${bakery}').update(cancel_at_period_end=True))`);
    await page.goto('/dashboard/billing/subscriptions');
    await atEverySize(page, 'BILLING-G56', async () => {
      expect(await rowActionText(page, 'subscriptions', bakery, 'keep_plan')).toBe('Keep the plan');
    });
    await rowAction(page, 'subscriptions', bakery, 'keep_plan');
    await expect.poll(() => asked).toEqual(['cancel', 'keep']);
    expect(errors).toEqual([]);
  });

  test('BILLING-F13: «Downgrade to Free» in the Store opens the same «Cancel plan», with the people and the modules of the business', async ({ page }) => {
    const errors = watchPageErrors(page);
    const bakery = await businessIdOf(page.request, 'Panadería López');
    await page.goto(`/dashboard/store/plans?business=${bakery}`);
    await page.getByTestId('plan-free').getByTestId('plan-downgrade').click();
    const dialog = page.getByTestId('cancel-plan');
    await atEverySize(page, 'BILLING-G55-store', async () => {
      await expect(dialog).toContainText('Panadería López · Starter');
      await expect(dialog).toContainText('E2E Bill Bookings turns off on');
      await expect(dialog).toContainText('Panadería López has 1 person, within that limit: nothing changes for the team.');
    });
    await page.getByTestId('cancel-plan-cancel').click();
    await expect(dialog).toBeHidden();
    expect(errors).toEqual([]);
  });

  // Paying it (the invoice page at Stripe, «Invoice paid» back) is billing.spec.ts's «Pay» test.
  test('BILLING-F16 and BILLING-F17: an unpaid plan is said in the bell business by business, with its way to pay', async ({ page }) => {
    const errors = watchPageErrors(page);
    await page.goto('/dashboard/billing/invoices');
    await atEverySize(page, 'BILLING-G54', async () => {
      // The bank declined the card: «Change card» is the way out, «Pay» waits for another card.
      const declined = await featureNotice(page, 'Bar La Plaza');
      await expect(primary(declined)).toHaveText('Change card');
      await expect(secondary(declined)).toHaveCount(0);
    });
    await atEverySize(page, 'BILLING-G58', async () => {
      // A soft failure: «Pay» pays it again, and the business works again.
      const soft = await featureNotice(page, 'Bar Norte');
      await expect(primary(soft)).toHaveText('Pay the invoice · €36.29');
      await expect(primary(soft)).toBeEnabled();
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F22: «Invoices» lists the invoices of every business it pays', async ({ page }) => {
    const errors = watchPageErrors(page);
    await page.goto('/dashboard/billing/invoices');
    await atEverySize(page, 'BILLING-G69', async () => {
      await expect(page.getByTestId('invoices-row').first()).toBeVisible();
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F23: «Subscriptions» has one row per business with what it pays', async ({ page }) => {
    const errors = watchPageErrors(page);
    await page.goto('/dashboard/billing/subscriptions');
    await atEverySize(page, 'BILLING-G70', async () => {
      await expect(page.getByTestId('subscriptions-row')).toHaveCount(3);
    });
    expect(errors).toEqual([]);
  });

  test('BILLING-F24: «Change card» opens the Stripe portal of that payer', async ({ page }) => {
    const errors = watchPageErrors(page);
    const opened = await playStripePortal(page);
    await page.goto('/dashboard/billing/invoices');
    await atEverySize(page, 'BILLING-G71', async () => {
      await expect(primary(await featureNotice(page, 'Bar La Plaza'))).toHaveText('Change card');
    });
    await primary(await featureNotice(page, 'Bar La Plaza')).click();
    await page.waitForURL(STRIPE_PORTAL_URL);
    expect(opened).toEqual([{ hub_id: await businessIdOf(page.request, 'Bar La Plaza') }]);
    expect(errors).toEqual([]);
  });
});
