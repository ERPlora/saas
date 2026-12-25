// HUBS-F28 of hubs/WORKBOOK.md (hand the business over) on its screens, at the three sizes (390×844, 834×1112,
// 1440×900); the other flows of «the people of a business» are in hubs-people.spec.ts.
//
// The spec plays the Hub (`startHubDouble`, as panel/members.spec.ts): it sees the snapshot of each change; no Hub
// runs. Stripe does not run either (no keys in the e2e stack): what calls it runs in the server's own code with Stripe
// at its boundary (`withStripe`, the double of the Python tests), and the page plays Stripe.js and the one call that
// opens a payment (`playStripe` of stripe.ts). Each test has its own accounts (`e2e-hubs3-…@example.com`, their
// address proven) and its own business, created through the API as the panel creates it; the people join it through
// the operations (invite, then accept), never written by hand.
import { type Page } from '@playwright/test';

import { djangoPrintWarm } from './django';
import { expect, test } from './fixtures';
import { type HubDouble, startHubDouble } from './hub';
import { waitForMail } from './mail';
import { watchPageErrors } from './page-events';
import {
  type Account,
  account,
  browserOf,
  businessOf,
  joins,
  membersOf,
  PANEL,
  paintMail,
  removeOwnRows,
  roleInLastSnapshot,
  rowOf,
  shown,
} from './people';
import { rowAction, rowActionText, rowFields } from './row-actions';
import { captureAtEverySize, dialogInPlace, toast } from './screen';
import { apiPost } from './session';
import { gotoWithCheckout, payInStripe, playStripe } from './stripe';

const atEverySize = captureAtEverySize('APP-HUBS-3');
/** The row of a business in Subscriptions, on the page on screen. */
const subscriptionOf = (page: Page, id: string) => shown(page).locator(`[data-testid="subscriptions-row"][data-id="${id}"]`);

/**
 * `code` run in the server's own code with Stripe at its boundary: `double` (billing/tests/stripe_double.py, as the Python
 * tests) answers what Stripe would; the operations of hubs and billing are the real ones, on this run's database. The
 * warm Django runs it, and it outlives the snippet: Stripe's keys and client are put back as they were when it ends.
 */
async function withStripe(code: string[]): Promise<string> {
  return djangoPrintWarm(
    [
      'from unittest import mock',
      'from django.test import override_settings',
      'from billing import stripe_service',
      'from billing.tests.stripe_double import StripeDouble, item, subscription',
      'double = StripeDouble()',
      'with override_settings(STRIPE_SECRET_KEY="rk_test_double", STRIPE_PUBLISHABLE_KEY="pk_test_double"), mock.patch.object(stripe_service, "client", lambda: double):',
      ...code.map((line) => `    ${line}`),
    ].join('\n'),
  );
}

/**
 * The payer of business `id` is Stripe's `customer`, as opening a payment for it leaves it (`ensure_customer`, with
 * Stripe answering the new customer): a subscription's webhook never gives its customer to the payer.
 */
async function becomesCustomer(id: string, customer: string): Promise<void> {
  await withStripe([
    'from billing.services import stripe_customers',
    'from hubs.models import Hub',
    `double.answer("customers.create", {"id": "${customer}", "object": "customer"})`,
    `assert stripe_customers.ensure_customer(Hub.objects.get(pk="${id}")) == "${customer}", double.paths()`,
  ]);
}

/** Business `id` pays Starter monthly with the card of `customer`, as its checkout leaves it: the payment, then its webhook. */
async function paysStarter(id: string, customer: string, sub: string): Promise<void> {
  await becomesCustomer(id, customer);
  await djangoPrintWarm(
    [
      'from datetime import timedelta',
      'from django.utils import timezone',
      'from hubs.schemas.subscriptions import SubscriptionApplyIn',
      'from hubs.services import hub_callbacks, subscription_sync',
      'now = timezone.now()',
      `subscription_sync.subscription_apply(hub_callbacks.system_ctx_for("${id}"), SubscriptionApplyIn(hub_id="${id}", plan="starter", billing_interval="month", status="active", stripe_customer_id="${customer}", stripe_subscription_id="${sub}", current_period_start=now - timedelta(days=10), current_period_end=now + timedelta(days=20), cancel_at_period_end=False))`,
    ].join('\n'),
  );
}

/** `email` accepts the offer `transfer` (`hubs.ownership.accept`); Stripe answers that `sub` of `customer` no longer renews. */
async function accepts(email: string, transfer: string, customer: string, sub: string, checks: string[] = []): Promise<void> {
  await withStripe([
    'from django.contrib.auth import get_user_model',
    'from hubs.schemas.common import ByIdIn',
    'from hubs.services import ownership',
    'from hubs.tests.conftest import ctx_for',
    `double.answer("subscriptions.update", subscription("${sub}", customer="${customer}", items=[item("si_e2e_plan", "price_e2e_starter_month")], cancel_at_period_end=True))`,
    `ownership.ownership_accept(ctx_for(get_user_model().objects.get(email="${email}")), ByIdIn(id="${transfer}"))`,
    ...checks,
  ]);
}

/** The account of `person`, in Spanish. */
async function speaksSpanish(person: Account): Promise<void> {
  await djangoPrintWarm(
    ['from django.contrib.auth import get_user_model', `get_user_model().objects.filter(email="${person.email}").update(language="es")`].join('\n'),
  );
}

/** Whoever owns business `id`, signed in on `page`, offers it to its member `email`: the offer's id. */
async function offers(page: Page, id: string, email: string): Promise<string> {
  const member = await rowOf(page, id, email);
  const offered = await apiPost(page.request, '/api/hubs/ownership/transfer', { hub_id: id, member_id: member.id });
  expect(offered.status(), await offered.text()).toBe(200);
  return ((await offered.json()) as { id: string }).id;
}

let hub: HubDouble;

test.beforeAll(async () => {
  await removeOwnRows();
  hub = await startHubDouble();
});
test.afterAll(async () => {
  await hub?.close();
  await removeOwnRows();
});

test('HUBS-F28: the owner offers the business to a member, who accepts it on Businesses from the mail’s link', async ({ page, browser }) => {
  const errors = watchPageErrors(page);
  const owner = await account('hand-owner', 'Olga', 'Ruiz');
  const carlos = await account('hand-carlos', 'Carlos', 'Mora');
  const id = await businessOf(page, owner, 'Bar Manolo');
  await joins(page, browser, id, carlos, 'hub_admin');
  const member = await rowOf(page, id, carlos.email);

  await page.goto(`/dashboard/businesses/${id}/members`);
  await shown(page).getByTestId(`members-row-${member.id}-menu`).click();
  await page.locator('ion-popover.data-table__row-menu').getByTestId(`members-row-${member.id}-transfer`).click();
  const dialog = page.getByTestId('transfer-dialog');
  await atEverySize(page, 'HUBS-G82', async () => {
    await expect(dialog).toContainText('Transfer Bar Manolo');
    await expect(dialog).toContainText('A paid plan stays until the end of the period already paid; then the new owner pays it with their card, and the current one is not charged again.');
  });
  await expect(dialog.getByTestId('transfer-dialog-submit')).toHaveAttribute('aria-disabled', 'true');
  await page.getByTestId('transfer-dialog-input').locator('input').fill('Bar Manolo');
  const offeredAt = Date.now();
  await dialog.getByTestId('transfer-dialog-submit').click();
  await expect(page.getByText(`Offer sent to ${carlos.email}: they have 7 days to accept it`)).toBeVisible();
  await expect(shown(page).getByTestId('members-transfer')).toContainText(`Ownership offered to ${carlos.email}`);
  // A second offer while this one waits is refused.
  const again = await apiPost(page.request, '/api/hubs/ownership/transfer', { hub_id: id, member_id: member.id });
  expect(again.status()).toBe(409);

  // Carlos follows the mail's link: Businesses, with the offer on top.
  const link = await waitForMail(carlos.email, offeredAt, new RegExp(`${PANEL}/dashboard/businesses(?=\\s|$)`, 'm'));
  const { context, page: theirs, errors: theirErrors } = await browserOf(browser, carlos);
  await theirs.goto(link);
  const offer = shown(theirs).locator('[data-testid^="businesses-offer-"]');
  await atEverySize(theirs, 'HUBS-G82-accept', async () => {
    await expect(offer).toContainText(`${owner.email} offers you Bar Manolo`);
  });
  // An ✕ at the end of a notice also reads as closing it: declining asks first, and «Cancel» keeps the offer.
  await offer.getByTestId('offer-decline').click();
  const declining = theirs.getByTestId('offer-decline-dialog');
  await atEverySize(theirs, 'HUBS-G82-decline', async () => {
    await expect(declining).toContainText(`${owner.email} offers you the ownership of Bar Manolo. If you decline it, they will have to offer it again.`);
  });
  await declining.getByTestId('offer-decline-dialog-cancel').click();
  await expect(declining).toBeHidden();
  const acceptedAt = Date.now();
  await offer.getByTestId('offer-accept').click();
  await expect(theirs.getByText('You are now the owner of Bar Manolo')).toBeVisible();

  // The two roles swap: Carlos owns it, Olga stays as admin; the Hub hears it, and the outgoing owner is told
  // where to see what they still pay.
  const roles = Object.fromEntries((await membersOf(theirs, id)).map((one) => [one.email, one.role]));
  expect(roles).toEqual({ [owner.email]: 'hub_admin', [carlos.email]: 'hub_owner' });
  await expect.poll(() => roleInLastSnapshot(hub, id, carlos.email)).toBe('hub_owner');
  await waitForMail(owner.email, acceptedAt, new RegExp(`${PANEL}/dashboard/businesses/${id}(?=\\s|$)`, 'm'));
  await context.close();
  expect(theirErrors).toEqual([]);
  expect(errors).toEqual([]);
});

test('HUBS-F28: a business handed over on a paid plan: the new owner keeps it with their card, nothing charged today', async ({
  page,
  browser,
}) => {
  const errors = watchPageErrors(page);
  const owner = await account('paid-owner', 'Olga', 'Ruiz');
  const carlos = await account('paid-carlos', 'Carlos', 'Mora');
  const id = await businessOf(page, owner, 'Bar Manolo');
  await joins(page, browser, id, carlos, 'hub_admin');
  const stamp = Date.now();
  const [oldSub, oldCustomer, newSub, newCustomer] = [`sub_e2e_old_${stamp}`, `cus_e2e_olga_${stamp}`, `sub_e2e_new_${stamp}`, `cus_e2e_carlos_${stamp}`];
  await paysStarter(id, oldCustomer, oldSub);
  // She offers it to Carlos; he accepts, which stops her renewal in Stripe.
  await accepts(carlos.email, await offers(page, id, carlos.email), oldCustomer, oldSub, [
    'assert [call.params for call in double.calls_to("subscriptions.update")] == [{"cancel_at_period_end": True}], double.paths()',
  ]);
  // Olga, now an admin, no longer has it in Payment details, though the plan is on her card until its period ends:
  // its billing details and its card are managed by its owner.
  await page.goto('/dashboard/billing/payment');
  await expect(shown(page).getByTestId('payment-method-empty')).toBeVisible();
  await expect(shown(page).getByTestId('profile-error')).toHaveCount(0);

  // Carlos, now its owner, sees in Billing that the plan is on another account's card until its period ends.
  const { context, page: theirs, errors: theirErrors } = await browserOf(browser, carlos);
  await playStripe(theirs);
  const opened: unknown[] = [];
  await theirs.route('**/api/billing/plan/take-over', async (route) => {
    opened.push(route.request().postDataJSON());
    await becomesCustomer(id, newCustomer);
    await route.fulfill({ json: { flow: 'checkout', session_id: 'cs_test_e2e_keep', client_secret: 'cs_test_e2e_keep_secret', publishable_key: 'pk_test_e2e', preview: null } });
  });
  await theirs.goto('/dashboard/billing/subscriptions');
  await atEverySize(theirs, 'HUBS-G82-keep-plan', async () => {
    expect(await rowActionText(theirs, 'subscriptions', id, 'take_over')).toBe('Keep it with my card');
    await expect((await rowFields(subscriptionOf(theirs, id))).getByTestId('subscription-paid-by-another')).toHaveText('Paid with another account’s card');
  });

  // «Keep it with my card»: his details first (the payer is still Olga's), then the secure payment, nothing charged today.
  await rowAction(theirs, 'subscriptions', id, 'take_over');
  const modal = theirs.getByTestId('checkout-modal');
  await expect(modal).toContainText('Keep Starter with your card');
  await expect(modal.getByTestId('checkout-another-account')).toBeVisible();
  // «Use the business's data»: its name and country; the postal code is his.
  await theirs.getByTestId('details-same').click();
  await theirs.getByTestId('details-postal-code').locator('input').fill('28002');
  await modal.getByTestId('checkout-modal-submit').click();
  await expect(modal.getByTestId('stripe-double')).toBeVisible();
  await atEverySize(theirs, 'HUBS-G82-keep-plan-pay', async () => {
    await expect(modal.getByTestId('checkout-for')).toContainText('Bar Manolo · nothing is charged today: your card pays it from');
    await expect(modal.getByTestId('stripe-double')).toBeVisible();
  });
  expect(opened).toEqual([{ hub_id: id }]);
  await payInStripe(theirs);
  await expect(toast(theirs, /^Bar Manolo keeps Starter: your card pays it from /)).toBeVisible();
  await expect(theirs).toHaveURL(new RegExp(`/dashboard/businesses/${id}/summary`));

  // Stripe tells the checkout completed (the webhook): the business moves to his card, Olga's subscription ends now.
  await withStripe([
    'from billing.services import checkout_webhooks',
    `held = {"${newSub}": subscription("${newSub}", customer="${newCustomer}", items=[item("si_e2e_new", "price_e2e_starter_month")]), "${oldSub}": subscription("${oldSub}", customer="${oldCustomer}", items=[item("si_e2e_plan", "price_e2e_starter_month")], cancel_at_period_end=True)}`,
    'double.answer("subscriptions.retrieve", lambda call: held[call.args[0]])',
    'double.answer("subscriptions.cancel", lambda call: {**held[call.args[0]], "status": "canceled"})',
    `assert checkout_webhooks.checkout_completed({"id": "cs_test_e2e_keep", "mode": "subscription", "payment_status": "no_payment_required", "status": "complete", "subscription": "${newSub}", "customer": "${newCustomer}", "metadata": {"kind": "plan_takeover", "hub_id": "${id}", "replaces": "${oldSub}"}}) == "completed"`,
    `assert [call.args for call in double.calls_to("subscriptions.cancel")] == [("${oldSub}",)], double.paths()`,
  ]);
  await theirs.goto('/dashboard/billing/subscriptions');
  await expect(shown(theirs).getByTestId(`subscriptions-row-${id}-change_plan`)).toHaveText('Change plan');
  await expect(shown(theirs).getByTestId('subscription-paid-by-another')).toHaveCount(0);
  await atEverySize(theirs, 'HUBS-G82-kept', async () => {
    expect(await rowActionText(theirs, 'subscriptions', id, 'change_plan')).toBe('Change plan');
  });

  expect(theirErrors).toEqual([]);
  await context.close();
  expect(errors).toEqual([]);
});

test('HUBS-F28, in Spanish: «Mantenerlo con mi tarjeta» and the secure payment that charges nothing today', async ({ browser, page }) => {
  const errors = watchPageErrors(page);
  const owner = await account('paid-es-owner', 'Olga', 'Ruiz');
  const lucia = await account('paid-es-lucia', 'Lucía', 'Gil');
  const id = await businessOf(page, owner, 'Bar Manolo');
  await joins(page, browser, id, lucia, 'hub_admin');
  const stamp = Date.now();
  const [oldSub, oldCustomer] = [`sub_e2e_es_${stamp}`, `cus_e2e_es_${stamp}`];
  await paysStarter(id, oldCustomer, oldSub);
  await speaksSpanish(lucia);
  const offeredAt = Date.now();
  const transfer = await offers(page, id, lucia.email);
  // The offer of a paid business says until when it is paid and where she keeps it: her mail, in Spanish.
  await waitForMail(lucia.email, offeredAt, new RegExp(`${PANEL}/dashboard/billing/subscriptions(?=\\s|$)`, 'm'));
  await paintMail(browser, 'HUBS-G82-offer-mail-es', lucia.email, offeredAt, 'quiere traspasarte Bar Manolo', 'es');
  await accepts(lucia.email, transfer, oldCustomer, oldSub);

  const { context, page: theirs, errors: theirErrors } = await browserOf(browser, lucia, 'es-ES');
  await playStripe(theirs);
  await theirs.route('**/api/billing/plan/take-over', (route) =>
    route.fulfill({ json: { flow: 'checkout', session_id: 'cs_test_e2e_es', client_secret: 'cs_test_e2e_es_secret', publishable_key: 'pk_test_e2e', preview: null } }),
  );
  await theirs.goto('/dashboard/billing/subscriptions');
  await atEverySize(theirs, 'HUBS-G82-keep-plan-es', async () => {
    expect(await rowActionText(theirs, 'subscriptions', id, 'take_over')).toBe('Mantenerlo con mi tarjeta');
    await expect((await rowFields(subscriptionOf(theirs, id))).getByTestId('subscription-paid-by-another')).toHaveText('Se paga con la tarjeta de otra cuenta');
  });
  await rowAction(theirs, 'subscriptions', id, 'take_over');
  const modal = theirs.getByTestId('checkout-modal');
  await expect(modal).toContainText('Mantén Starter con tu tarjeta');
  // «Use the business's data»: its name and country; the postal code is his.
  await theirs.getByTestId('details-same').click();
  await theirs.getByTestId('details-postal-code').locator('input').fill('28002');
  await modal.getByTestId('checkout-modal-submit').click();
  await atEverySize(theirs, 'HUBS-G82-keep-plan-pay-es', async () => {
    await expect(modal.getByTestId('checkout-for')).toContainText('Bar Manolo · hoy no se cobra nada: tu tarjeta lo paga desde el');
    await expect(modal.getByTestId('stripe-double')).toBeVisible();
  });
  await context.close();
  expect(theirErrors).toEqual([]);
  expect(errors).toEqual([]);
});

test('HUBS-F28 and BILLING-F24, in Spanish: a Free business handed over leaves the previous owner’s Payment details', async ({ browser, page }) => {
  const errors = watchPageErrors(page);
  const olga = await account('free-pay-olga', 'Olga', 'Ruiz');
  const carlos = await account('free-pay-carlos', 'Carlos', 'Mora');
  const id = await businessOf(page, olga, 'Bar Manolo');
  await joins(page, browser, id, carlos, 'hub_admin');
  // «Upgrade to Starter»: her billing details, then the secure payment opened (her payer becomes a Stripe customer) and
  // closed without paying.
  const details = { hub_id: id, billing_name: 'Olga Ruiz SL', billing_country: 'ES', billing_postal_code: '28001' };
  const saved = await apiPost(page.request, '/api/hubs/billing-profile', details);
  expect(saved.status(), await saved.text()).toBe(200);
  const customer = `cus_e2e_free_${Date.now()}`;
  await becomesCustomer(id, customer);
  await speaksSpanish(olga);
  const { context, page: hers, errors: herErrors } = await browserOf(browser, olga, 'es-ES');
  await hers.goto('/dashboard/billing/payment');
  await expect(shown(hers).getByTestId('profile-name')).toHaveText('Olga Ruiz SL');

  await accepts(carlos.email, await offers(page, id, carlos.email), customer, `sub_e2e_free_${Date.now()}`);
  await hers.reload();
  await atEverySize(hers, 'BILLING-F24-handed-over-free-es', async () => {
    await expect(shown(hers).getByTestId('payment-profile-empty')).toContainText('Aún no hay: se piden con el primer pago');
    await expect(shown(hers).getByTestId('payment-method-empty')).toContainText('Método de pago');
    await expect(shown(hers).getByTestId('profile-error')).toHaveCount(0);
  });

  await context.close();
  expect(herErrors).toEqual([]);
  expect(errors).toEqual([]);
});

test('HUBS-F28 and BILLING-F01, in Spanish: upgrading a Free business received in a hand-over asks her details in Spain, never that another account paid it', async ({
  browser,
  page,
}) => {
  const errors = watchPageErrors(page);
  const olga = await account('free-up-olga', 'Olga', 'Ruiz');
  const lucia = await account('free-up-lucia', 'Lucía', 'Gil');
  const id = await businessOf(page, olga, 'Bar Manolo');
  await joins(page, browser, id, lucia, 'hub_admin');
  await speaksSpanish(lucia);
  const stamp = Date.now();
  await accepts(lucia.email, await offers(page, id, lucia.email), `cus_e2e_free_up_${stamp}`, `sub_e2e_free_up_${stamp}`);

  const { context, page: hers, errors: herErrors } = await browserOf(browser, lucia, 'es-ES');
  const started = await gotoWithCheckout(hers, `/dashboard/store/plans?business=${id}`);
  await hers.getByTestId('plan-starter').getByTestId('plan-upgrade').click();
  const modal = hers.getByTestId('checkout-modal');
  await expect(modal.getByTestId('details-name')).toBeVisible();
  await expect(modal.getByTestId('checkout-another-account')).toHaveCount(0);
  await expect(modal.getByTestId('details-country')).toHaveJSProperty('value', 'ES');
  await modal.getByTestId('details-name').locator('input').fill('Lucía Gil SL');
  await modal.getByTestId('details-address').locator('input').fill('Calle Mayor 1');
  await modal.getByTestId('details-city').locator('input').fill('Madrid');
  await modal.getByTestId('details-postal-code').locator('input').fill('28001');
  await atEverySize(hers, 'BILLING-F01-handed-over-free-upgrade-es', async () => {
    await dialogInPlace(hers, 'checkout-modal-submit');
    await expect(modal.getByTestId('checkout-modal-submit').locator('button')).toBeEnabled();
  });
  await modal.getByTestId('checkout-modal-submit').click();
  await expect(modal.getByTestId('stripe-double')).toBeVisible();
  expect(started).toEqual([{ hub_id: id, plan: 'starter', interval: 'month', promo_code: '' }]);

  await context.close();
  expect(herErrors).toEqual([]);
  expect(errors).toEqual([]);
});

test('HUBS-F28, in Spanish: a business handed over and given back is kept with the card that paid it, in Billing and in the Store', async ({
  browser,
  page,
}) => {
  const errors = watchPageErrors(page);
  const olga = await account('back-olga', 'Olga', 'Ruiz');
  const carlos = await account('back-carlos', 'Carlos', 'Mora');
  const id = await businessOf(page, olga, 'Bar Manolo');
  await joins(page, browser, id, carlos, 'hub_admin');
  const stamp = Date.now();
  const [sub, customer] = [`sub_e2e_back_${stamp}`, `cus_e2e_back_${stamp}`];
  await paysStarter(id, customer, sub);
  await speaksSpanish(olga);

  // Carlos accepts it, gives his billing details and, without paying anything, hands it back.
  await accepts(carlos.email, await offers(page, id, carlos.email), customer, sub);
  const { context: hisContext, page: his, errors: hisErrors } = await browserOf(browser, carlos);
  const details = { hub_id: id, billing_name: 'Carlos Mora SL', billing_country: 'ES', billing_postal_code: '28002' };
  const saved = await apiPost(his.request, '/api/hubs/billing-profile', details);
  expect(saved.status(), await saved.text()).toBe(200);
  await accepts(olga.email, await offers(his, id, olga.email), customer, sub);
  expect(hisErrors).toEqual([]);
  await hisContext.close();

  const { context, page: hers, errors: herErrors } = await browserOf(browser, olga, 'es-ES');
  // «Mantener el plan» runs in the server's own code with Stripe at its boundary.
  const kept: unknown[] = [];
  await hers.route('**/api/billing/plan/keep', async (route) => {
    kept.push(route.request().postDataJSON());
    const body = await withStripe([
      'from django.contrib.auth import get_user_model',
      'from billing.schemas.common import HubIn',
      'from billing.services import plan_changes',
      'from billing.tests.conftest import ctx_for',
      `double.answer("subscriptions.update", subscription("${sub}", customer="${customer}", items=[item("si_e2e_plan", "price_e2e_starter_month")]))`,
      `print(plan_changes.plan_keep(ctx_for(get_user_model().objects.get(email="${olga.email}")), HubIn(hub_id="${id}")).model_dump_json())`,
    ]);
    await route.fulfill({ contentType: 'application/json', body });
  });

  // The Store and Billing offer the same: keep the plan. Nobody says another account pays it.
  await hers.goto(`/dashboard/store/plans?business=${id}`);
  await atEverySize(hers, 'HUBS-F28-given-back-store-es', async () => {
    await expect(shown(hers).getByText(/Cancelado: Starter hasta el .* y después Gratis\./)).toBeVisible();
    await expect(shown(hers).getByText('Mantener el plan')).toBeVisible();
  });
  await hers.goto('/dashboard/billing/subscriptions');
  const anotherPays = async () => (await rowFields(subscriptionOf(hers, id))).getByTestId('subscription-paid-by-another');
  await atEverySize(hers, 'HUBS-F28-given-back-billing-es', async () => {
    expect(await rowActionText(hers, 'subscriptions', id, 'keep_plan')).toBe('Mantener el plan');
    await expect(await anotherPays()).toHaveCount(0);
  });

  await rowAction(hers, 'subscriptions', id, 'keep_plan');
  await expect(toast(hers, /Starter/)).toBeVisible();
  await expect(shown(hers).getByTestId(`subscriptions-row-${id}-change_plan`)).toHaveText('Cambiar plan');
  expect(kept).toEqual([{ hub_id: id }]);
  await atEverySize(hers, 'HUBS-F28-given-back-kept-es', async () => {
    await expect(await anotherPays()).toHaveCount(0);
  });

  await context.close();
  expect(herErrors).toEqual([]);
  expect(errors).toEqual([]);
});
