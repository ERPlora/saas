// Buying for a business Stripe does not bill yet: Stripe's Embedded Checkout inside our dialog, after the payer's
// details. A failure is always said, with «Retry», never a silent spinner.
// Stripe cannot run here: `window.Stripe` is a double (`__tests__/stripe-double.ts`).
// clock: data only — no code under test compares these dates with now.
import { applySurface } from '@erplora/ui/shell';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { h, reactive } from 'vue';
import type { Router } from 'vue-router';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));
vi.mock('../stripe-js', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../stripe-js')>()),
  loadStripeJs: vi.fn(),
}));

/** Ionic renders an inline modal's content only once it presents it (`ionMount`), and that can come after the
 *  answers the dialog waits for. With `held`, the dialog's content comes when the test calls `present()`. */
const presentation = vi.hoisted(() => {
  const waiting: Array<() => void> = [];
  return {
    held: false,
    waiting,
    present: () => waiting.splice(0).forEach((show) => show()),
  };
});

vi.mock('@ionic/vue', async (importOriginal) => {
  const { IonModalStub } = await import('../../../hubs/frontend/__tests__/ion-modal-stub');
  const { defineComponent, h: render, shallowRef } = await import('vue');
  const IonModal = defineComponent({
    name: 'IonModalPresentedLate',
    inheritAttrs: false,
    props: { isOpen: { type: Boolean, default: false }, backdropDismiss: { type: Boolean, default: true } },
    setup(props, { attrs, slots }) {
      const presented = shallowRef(!presentation.held);
      if (!presented.value) presentation.waiting.push(() => (presented.value = true));
      return () =>
        render(IonModalStub, { ...attrs, isOpen: props.isOpen && presented.value, backdropDismiss: props.backdropDismiss }, slots);
    },
  });
  return { ...(await importOriginal<typeof import('@ionic/vue')>()), IonModal };
});

import { toastSuccess } from '@erplora/ui/shell';

import { EMPTY_PROFILE, happy, MODULE, PLAN, PROFILE, SESSION, setup, TAKE_OVER, takeOver } from '../__tests__/checkout-modal';
import { apiError, flush, ionProps } from '../__tests__/mount-billing';
import { stripeDouble, type StripeDouble } from '../__tests__/stripe-double';
import { loadStripeJs } from '../stripe-js';
import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import BillingDetailsForm from './BillingDetailsForm.vue';

let stripe: StripeDouble;

beforeEach(() => {
  stripe = stripeDouble();
  vi.mocked(loadStripeJs).mockImplementation(() => Promise.resolve(stripe.factory as never));
});

afterEach(() => {
  presentation.held = false;
  presentation.waiting.length = 0;
  vi.mocked(toastSuccess).mockClear();
  vi.mocked(loadStripeJs).mockReset();
  applySurface('web');
  document.body.innerHTML = '';
});

/**
 * Stripe completes the payment while the business's page is still on its way: the navigation it starts waits until
 * the returned `arrive()` lets it through.
 */
async function completeWhileThePageIsOnItsWay(router: Router): Promise<() => Promise<void>> {
  let letThrough = (): void => undefined;
  router.beforeResolve(() => new Promise<void>((resolve) => (letThrough = resolve)));
  stripe.complete();
  await flush();
  return async () => {
    letThrough();
    await flush();
  };
}

describe('CheckoutModal', () => {
  it('with the payer on file, opens Stripe’s Embedded Checkout for the plan at the billing chosen', async () => {
    const s = await setup();
    expect(s.calls().map((c) => [c.method, c.path, c.body ?? c.query])).toEqual([
      ['GET', '/api/hubs/billing-profile', { hub_id: 'cafe' }],
      ['POST', '/api/billing/checkout/start', { hub_id: 'cafe', plan: 'starter', interval: 'year', promo_code: 'SPRING' }],
    ]);
    expect(s.q('checkout-modal')?.getAttribute('aria-label')).toBe('Upgrade to Starter');
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('For Café Central · renews every year');
    expect(s.q('checkout-invoice-to')?.textContent?.replace(/\s+/g, ' ').trim()).toContain('Café Central SL · ESB12345678');
    expect(s.q('checkout-invoice-to')?.tagName).toBe('ION-ITEM');
    expect(s.q('checkout-change-details')?.tagName).toBe('ION-BUTTON');
    expect(s.q('checkout-change-details')?.querySelector('ion-icon')).not.toBeNull();
    expect(iconAction(s.q('checkout-change-details'))).toEqual(iconOnly('Change the billing details'));
    expect(stripe.keys).toEqual(['pk_test_double']);
    expect(stripe.secrets).toEqual(['cs_test_1_secret_x']);
    expect(stripe.checkouts[0].mountedOn).toBe(s.q('checkout-stripe'));
  });

  it('a module is named in the title and bought monthly, without the plan’s promo code', async () => {
    const s = await setup(happy, MODULE);
    expect(s.q('checkout-modal')?.getAttribute('aria-label')).toBe('Add Bookings');
    expect(s.calls()[1].body).toEqual({ hub_id: 'cafe', module: 'booking', interval: 'month' });
  });

  it.each([
    ['a plan bought monthly', { ...PLAN, interval: 'month' }, { hub_id: 'cafe', plan: 'starter', interval: 'month', promo_code: 'SPRING' }],
    ['a module bought yearly', { ...MODULE, interval: 'year' }, { hub_id: 'cafe', module: 'booking', interval: 'year' }],
  ] as const)('opens the payment of %s at that billing', async (_what, purchase, body) => {
    const s = await setup(happy, purchase);
    expect(s.calls()[1].body).toEqual(body);
  });

  it('once Stripe completes the payment: «Paying…», the checkout destroyed, the business’s page and what happened', async () => {
    const s = await setup();
    stripe.complete();
    await s.wrapper.vm.$nextTick();
    expect(s.q('checkout-paying')?.textContent?.trim()).toBe('Paying…');
    await flush();
    expect(stripe.checkouts[0].destroyed).toBe(true);
    expect(toastSuccess).toHaveBeenCalledWith('Café Central is now on Starter');
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
    expect(s.open.value).toBe(false);
  });

  it('says what happened once the business’s page has taken over, never while that page is still on its way', async () => {
    const s = await setup();
    const arrive = await completeWhileThePageIsOnItsWay(s.router);
    expect(s.q('checkout-paying')?.textContent?.trim()).toBe('Paying…');
    expect(toastSuccess).not.toHaveBeenCalled();
    await arrive();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
    expect(s.open.value).toBe(false);
    expect(toastSuccess).toHaveBeenCalledWith('Café Central is now on Starter');
  });

  it('names the business paid for, though the Store behind moves to another one while that business’s page is on its way', async () => {
    // Left behind in the stack, the Store loses its `?business=` and picks another business for its dialog.
    const shown = reactive({ business: { id: 'cafe', name: 'Café Central' } });
    const s = await setup(happy, PLAN, shown);
    const arrive = await completeWhileThePageIsOnItsWay(s.router);
    shown.business = { id: 'norte', name: 'Bar Norte' };
    await flush();
    await arrive();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
    expect(toastSuccess).toHaveBeenCalledWith('Café Central is now on Starter');
  });

  it('keeping a handed-over plan: its own checkout, nothing charged today, paid from the end of the paid period', async () => {
    const s = await setup(takeOver, TAKE_OVER);
    expect(s.calls().map((c) => [c.method, c.path, c.body ?? c.query])).toEqual([
      ['GET', '/api/hubs/billing-profile', { hub_id: 'cafe' }],
      ['POST', '/api/billing/plan/take-over', { hub_id: 'cafe' }],
    ]);
    expect(s.q('checkout-modal')?.getAttribute('aria-label')).toBe('Keep Starter with your card');
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('For Café Central · nothing is charged today: your card pays it from Nov 1, 2026');
    expect(stripe.secrets).toEqual(['cs_test_1_secret_x']);
  });

  it('once kept: what happened and the business’s page', async () => {
    const s = await setup(takeOver, TAKE_OVER);
    stripe.complete();
    await flush();
    expect(toastSuccess).toHaveBeenCalledWith('Café Central keeps Starter: your card pays it from Nov 1, 2026');
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
  });

  it('keeping it, in Spanish', async () => {
    const s = await setup(takeOver, TAKE_OVER, {}, 'es');
    expect(s.q('checkout-modal')?.getAttribute('aria-label')).toBe('Mantén Starter con tu tarjeta');
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('Para Café Central · hoy no se cobra nada: tu tarjeta lo paga desde el 1 nov 2026');
    stripe.complete();
    await flush();
    expect(toastSuccess).toHaveBeenCalledWith('Café Central mantiene Starter: tu tarjeta lo paga desde el 1 nov 2026');
  });

  it('keeping it asks the new owner’s details first when the payer is still the previous owner’s', async () => {
    const s = await setup(({ path }) => (path === '/api/hubs/billing-profile' ? Response.json({ ...EMPTY_PROFILE, paid_by_another_account: true }) : takeOver({ path } as never)), TAKE_OVER);
    expect(s.q('checkout-another-account')).not.toBeNull();
    expect(s.calls().filter((c) => c.method === 'POST')).toEqual([]);
  });

  it('a tax ID refused on continuing stops being marked as soon as it is corrected', async () => {
    const refusal = 'Enter a valid tax ID for the country of the payer.';
    const s = await setup(({ path, method }) => {
      if (path !== '/api/hubs/billing-profile') return Response.json(SESSION);
      return method === 'GET' ? Response.json({ ...PROFILE, billing_country: '' }) : apiError(422, 'invalid_payload', 'Check the highlighted details.', { tax_id: refusal });
    });
    const form = () => s.wrapper.findComponent(BillingDetailsForm);
    s.q('details-country')?.dispatchEvent(new CustomEvent('ionChange', { detail: { value: 'ES' } }));
    await flush();
    s.q('checkout-modal-submit')?.click();
    await flush();
    await flush();
    expect(form().props('fieldErrors')).toEqual({ tax_id: refusal });
    s.q('details-tax-id')?.dispatchEvent(new Event('input', { bubbles: true }));
    await flush();
    expect(form().props('fieldErrors')).toEqual({});
  });

  it('keeping it refused by the server is said in the person’s words, with «Retry»', async () => {
    const s = await setup(
      ({ path }) =>
        path === '/api/hubs/billing-profile'
          ? Response.json(PROFILE)
          : apiError(409, 'billing.nothing_to_take_over', 'This business’s plan is already paid with your card.'),
      TAKE_OVER,
    );
    expect(s.q('checkout-error')?.textContent).toContain('This business’s plan is already paid with your card.');
    expect(s.q('checkout-retry')).not.toBeNull();
    expect(stripe.checkouts).toEqual([]);
  });

  it('keeping it when the server says the payer is still another account’s goes back to the details', async () => {
    const s = await setup(
      ({ path }) =>
        path === '/api/hubs/billing-profile'
          ? Response.json(PROFILE)
          : apiError(409, 'billing.payer_required', 'Say who pays for this business first.'),
      TAKE_OVER,
    );
    expect(s.q('details-postal-code')).not.toBeNull();
    expect(s.q('checkout-modal-error')?.textContent).toContain('Say who pays for this business first.');
    expect(stripe.checkouts).toEqual([]);
  });

  it('a module bought says it turns on by itself', async () => {
    const s = await setup(happy, MODULE);
    stripe.complete();
    await flush();
    expect(toastSuccess).toHaveBeenCalledWith('Bookings added to Café Central: it turns on in a few seconds');
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
  });

  it('without the payer’s details, asks them first, saves them and then pays', async () => {
    let saved: unknown;
    const s = await setup(({ path, method, body }) => {
      if (path === '/api/hubs/billing-profile' && method === 'GET') return Response.json(EMPTY_PROFILE);
      if (path === '/api/hubs/billing-profile') {
        saved = body;
        return Response.json({ ...PROFILE, ...(body as object) });
      }
      return Response.json(SESSION);
    });
    expect(s.q('details-name')).not.toBeNull();
    expect(stripe.checkouts).toEqual([]);
    expect((s.q('checkout-modal-submit') as unknown as { disabled: boolean }).disabled).toBe(true);
    for (const [id, value] of [['name', 'Café Central SL'], ['postal-code', '28001']]) {
      s.q(`details-${id}`)?.dispatchEvent(new CustomEvent('ionInput', { detail: { value } }));
    }
    s.q('details-country')?.dispatchEvent(new CustomEvent('ionChange', { detail: { value: 'ES' } }));
    await flush();
    expect(s.q('checkout-modal-submit')?.textContent?.trim()).toBe('Continue to payment');
    s.q('checkout-modal-submit')?.click();
    await flush();
    await flush();
    expect(saved).toEqual({
      hub_id: 'cafe',
      billing_name: 'Café Central SL',
      tax_id: '',
      billing_address: '',
      billing_city: '',
      billing_postal_code: '28001',
      billing_country: 'ES',
      billing_email: '',
      same_as_business: false,
    });
    expect(stripe.checkouts).toHaveLength(1);
  });

  it('a payer that is another account’s is asked again', async () => {
    const s = await setup(({ path }) => (path === '/api/hubs/billing-profile' ? Response.json({ ...EMPTY_PROFILE, paid_by_another_account: true }) : Response.json(SESSION)));
    expect(s.q('checkout-another-account')?.textContent).toContain('Another account paid for this business until now');
  });

  it('a place the tax cannot be worked out for sends back to the details, with the server’s reason', async () => {
    const s = await setup(({ path }) =>
      path === '/api/hubs/billing-profile'
        ? Response.json(PROFILE)
        : apiError(409, 'billing.billing_location_required', 'Say where the payer is: the tax depends on it.'),
    );
    expect(s.q('details-postal-code')).not.toBeNull();
    expect(s.q('checkout-modal-error')?.textContent).toContain('Say where the payer is: the tax depends on it.');
    expect(stripe.checkouts).toEqual([]);
  });

  it.each([
    ['billing.country_not_sold', 'For now ERPlora only sells to payers billed in Spain: change the billing details.'],
    ['billing.business_required', 'In the Canary Islands, Ceuta and Melilla we only sell to businesses and professionals: add the tax ID of the payer.'],
  ])('a payer the server does not sell to (%s) is sent back to the details, with its reason', async (code, reason) => {
    const s = await setup(({ path }) => (path === '/api/hubs/billing-profile' ? Response.json(PROFILE) : apiError(409, code, reason)));
    expect(s.q('details-country')).not.toBeNull();
    expect(s.q('checkout-modal-error')?.textContent).toContain(reason);
    expect(stripe.checkouts).toEqual([]);
  });

  it('«Change» goes back to the details and lets the checkout go', async () => {
    const s = await setup();
    s.q('checkout-change-details')?.click();
    await flush();
    expect(stripe.checkouts[0].destroyed).toBe(true);
    expect(s.q('details-name')).not.toBeNull();
  });

  it('«Change» shows the payer on file in the form', async () => {
    const s = await setup();
    s.q('checkout-change-details')?.click();
    await flush();
    const value = (id: string) => ionProps({ element: s.q(`details-${id}`)! }, 'value').value;
    expect(['name', 'tax-id', 'address', 'city', 'postal-code'].map(value)).toEqual(['Café Central SL', 'ESB12345678', 'Calle Mayor 1', 'Madrid', '28001']);
  });

  it('while Stripe.js loads, its place waits in the dialog and nothing says «could not open»', async () => {
    let loaded: (factory: never) => void = () => undefined;
    vi.mocked(loadStripeJs).mockImplementationOnce(() => new Promise((resolve) => (loaded = resolve)));
    const s = await setup();
    expect(s.q('checkout-stripe')).not.toBeNull();
    expect(s.q('checkout-error')).toBeNull();
    loaded(stripe.factory as never);
    await flush();
    expect(s.q('checkout-error')).toBeNull();
    expect(stripe.checkouts[0].mountedOn).toBe(s.q('checkout-stripe'));
  });

  it('Stripe.js that does not load is said, and «Retry» tries again (never a silent spinner)', async () => {
    vi.mocked(loadStripeJs).mockImplementationOnce(() => Promise.reject(new Error('Stripe.js could not be loaded')));
    const s = await setup();
    expect(s.q('checkout-error')?.textContent).toContain('We could not open the secure payment');
    expect(s.q('checkout-error')?.textContent).toContain('Nothing was charged. Check your connection and try again.');
    s.q('checkout-retry')?.click();
    await flush();
    await flush();
    expect(stripe.checkouts).toHaveLength(1);
  });

  it('«Retry» waits for Stripe.js again without the earlier failure on screen', async () => {
    vi.mocked(loadStripeJs).mockImplementationOnce(() => Promise.reject(new Error('Stripe.js could not be loaded')));
    const s = await setup();
    vi.mocked(loadStripeJs).mockImplementationOnce(() => new Promise(() => undefined));
    s.q('checkout-retry')?.click();
    await flush();
    expect(s.q('checkout-error')).toBeNull();
    expect(s.q('checkout-stripe')).not.toBeNull();
  });

  it.each([
    ['the server’s checkout', 'start', () => Response.json(SESSION), [[true, false]]],
    ['the server’s refusal', 'start', () => apiError(503, 'billing.payments_unavailable', 'Payments are not available right now.'), [[true, false]]],
    ['Stripe’s checkout', 'stripe', () => stripe.factory, [[true, false], [false, true]]],
    ['Stripe.js failing to load', 'stripe', () => Promise.reject(new Error('Stripe.js could not be loaded')), [[true, false]]],
  ] as const)('%s for an attempt left behind is dropped: closed and opened again, the dialog pays once', async (_what, late, answer, checkouts) => {
    let release = (): void => undefined;
    const held = new Promise<void>((resolve) => (release = resolve)).then(answer as () => unknown);
    if (late === 'stripe') vi.mocked(loadStripeJs).mockImplementationOnce(() => held as never);
    let starts = 0;
    const s = await setup(({ path }) => (late === 'start' && path === '/api/billing/checkout/start' && ++starts === 1 ? (held as Promise<Response>) : happy({ path } as never)));
    s.open.value = false;
    await flush();
    s.open.value = true;
    await flush();
    release();
    await flush();
    expect(s.q('checkout-error')).toBeNull();
    expect(stripe.checkouts.map((c) => [c.mountedOn === s.q('checkout-stripe'), c.destroyed])).toEqual(checkouts);
  });

  it('a checkout Stripe refuses to mount is said too', async () => {
    stripe.failNext(new Error('Invalid client secret'));
    const s = await setup();
    expect(s.q('checkout-error')?.textContent).toContain('We could not open the secure payment');
  });

  it('a refusal of the server is said in the person’s words', async () => {
    const s = await setup(({ path }) => (path === '/api/hubs/billing-profile' ? Response.json(PROFILE) : apiError(503, 'billing.payments_unavailable', 'Payments are not available right now.')));
    expect(s.q('checkout-error')?.textContent).toContain('Payments are not available right now.');
  });

  it('a business that already pays goes back to the Store, which asks the price again', async () => {
    const s = await setup(({ path }) =>
      path === '/api/hubs/billing-profile'
        ? Response.json(PROFILE)
        : Response.json({ flow: 'confirm', session_id: null, client_secret: null, publishable_key: null, preview: { amount_due_cents: 1, tax_cents: 0, currency: 'eur', proration_date: 1, charge_starts_at: null } }),
    );
    expect(s.stale).toHaveBeenCalled();
    expect(s.open.value).toBe(false);
    expect(stripe.checkouts).toEqual([]);
  });

  it.each([
    ['a payment to confirm (even with a secret and a key)', { ...SESSION, flow: 'confirm' }],
    ['a checkout without its secret', { ...SESSION, client_secret: null }],
    ['a checkout without its key', { ...SESSION, publishable_key: null }],
  ])('%s opens nothing in Stripe: back to the Store, which asks the price again', async (_what, session) => {
    const s = await setup(({ path }) => Response.json(path === '/api/hubs/billing-profile' ? PROFILE : session));
    expect(s.stale).toHaveBeenCalled();
    expect(stripe.checkouts).toEqual([]);
  });

  describe('when Stripe answers before Ionic has rendered the dialog’s content', () => {
    beforeEach(() => {
      presentation.held = true;
    });

    it('the checkout waits for its place and mounts there as soon as the dialog shows it: never «could not open»', async () => {
      const s = await setup();
      expect(stripe.secrets).toEqual(['cs_test_1_secret_x']);
      expect(s.q('checkout-stripe')).toBeNull();
      presentation.present();
      await flush();
      expect(s.q('checkout-error')).toBeNull();
      expect(stripe.checkouts).toHaveLength(1);
      expect(stripe.checkouts[0].mountedOn).toBe(s.q('checkout-stripe'));
      expect(stripe.checkouts[0].destroyed).toBe(false);
    });

    it.each([
      ['Stripe.js that does not load', () => vi.mocked(loadStripeJs).mockImplementationOnce(() => Promise.reject(new Error('Stripe.js could not be loaded')))],
      ['a checkout Stripe refuses', () => stripe.failNext(new Error('Invalid client secret'))],
    ])('%s is still said, with «Retry», once the dialog shows it', async (_failure, fail) => {
      fail();
      const s = await setup();
      presentation.present();
      await flush();
      expect(s.q('checkout-error')?.textContent).toContain('We could not open the secure payment');
      expect(s.q('checkout-retry')).not.toBeNull();
      expect(stripe.checkouts).toEqual([]);
    });

    it('closed before its content came, the checkout is let go and nothing is mounted later', async () => {
      const s = await setup();
      s.open.value = false;
      await flush();
      presentation.present();
      await flush();
      expect(stripe.checkouts[0].destroyed).toBe(true);
      expect(stripe.checkouts[0].mountedOn).toBeNull();
    });
  });

  it('closing the dialog lets the checkout go', async () => {
    const s = await setup();
    s.open.value = false;
    await flush();
    expect(stripe.checkouts[0].destroyed).toBe(true);
  });

  it('when the card of the same payer was declined, says whose and to pay with another', async () => {
    const s = await setup(happy, PLAN, { declinedFor: 'Bar La Plaza' });
    expect(s.q('checkout-declined')?.textContent).toContain('The card that pays for Bar La Plaza was declined: pay with another one.');
  });

  it('shows the notice the Store gives it next to the card it asks for (the discount of a promo code)', async () => {
    const s = await setup(happy, PLAN, {}, 'en', { notice: () => h('p', { 'data-testid': 'store-notice' }, 'Free for 6 months') });
    expect(s.q('store-notice')?.textContent).toBe('Free for 6 months');
    expect(s.q('checkout-invoice-to')).not.toBeNull();
  });

  it('without a declined card of that payer, it says nothing about cards', async () => {
    const s = await setup();
    expect(s.q('checkout-declined')).toBeNull();
  });

  it('off the web it starts nothing: the apps sell nothing', async () => {
    applySurface('desktop');
    const s = await setup();
    expect(s.calls().filter((c) => c.path.startsWith('/api/billing'))).toEqual([]);
    expect(loadStripeJs).not.toHaveBeenCalled();
  });
});
