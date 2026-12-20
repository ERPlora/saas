// Buying a physical product: Stripe's Embedded Checkout inside our dialog, opened with the order the Store started from
// the product's «Buy» (or on the payer's details when the server asked for them). Every failure is said with «Retry».
// Stripe cannot run here: `window.Stripe` is a double (`__tests__/stripe-double.ts`).
import { applySurface } from '@erplora/ui/shell';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { h, ref } from 'vue';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));
vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));
vi.mock('../stripe-js', async (original) => (await import('../__tests__/stripe-double')).stripeJsWithLoadSpy(original));

import { toastSuccess } from '@erplora/ui/shell';

import { EMPTY_PROFILE, playStripeJsEachTest, PROFILE } from '../__tests__/checkout-modal';
import { apiError, describeCall, flush, mountBilling } from '../__tests__/mount-billing';
import type { ProductStart } from '../product-orders';
import BillingDetailsForm from './BillingDetailsForm.vue';
import ProductCheckoutModal from './ProductCheckoutModal.vue';

const stripe = playStripeJsEachTest();

const DOCK = { slug: 'dock', name: 'The ERPlora dock', price_cents: 4500 };
const SESSION = { order_id: 'o1', session_id: 'cs_test_1', client_secret: 'cs_test_1_secret', publishable_key: 'pk_test_1' };
const AGAIN = { ...SESSION, session_id: 'cs_test_2', client_secret: 'cs_test_2_secret' };
const LOCATION = { code: 'billing.billing_location_required', message: 'Say where the business is billed.', status: 409 };

type Api = (call: ReturnType<typeof describeCall>) => Response | Promise<Response>;
const happy: Api = ({ path }) => (path === '/api/hubs/billing-profile' ? Response.json(PROFILE) : Response.json(AGAIN));

async function setup(start: ProductStart = { session: SESSION }, api: Api = happy, locale: 'en' | 'es' = 'en') {
  const open = ref(true);
  const Host = {
    render: () =>
      h(ProductCheckoutModal, {
        business: { id: 'cafe', name: 'Café Central' },
        product: DOCK,
        start,
        open: open.value,
        'onUpdate:open': (value: boolean) => (open.value = value),
      }),
  };
  const m = await mountBilling(Host, { locale, api: (call) => api(describeCall(call)) });
  await flush();
  await flush();
  return { ...m, open, starts: () => m.calls().filter((c) => c.path === '/api/billing/orders/start') };
}

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  applySurface('web');
  document.body.innerHTML = '';
});

describe('ProductCheckoutModal', () => {
  it('with the order started, says what and for whom, and mounts Stripe’s checkout of its session', async () => {
    const s = await setup();
    expect(s.q('product-checkout')?.getAttribute('aria-label')).toBe('Buy The ERPlora dock');
    expect(s.q('checkout-for')?.textContent?.replace(/\s/g, ' ').trim()).toBe('For Café Central · €45.00 + VAT, shipping included');
    expect(s.q('checkout-invoice-to')?.textContent).toContain('Café Central SL · ESB12345678');
    expect(s.calls().map((c) => [c.method, c.path, c.query])).toEqual([['GET', '/api/hubs/billing-profile', { hub_id: 'cafe' }]]);
    expect(stripe.keys).toEqual(['pk_test_1']);
    expect(stripe.secrets).toEqual(['cs_test_1_secret']);
    expect(stripe.checkouts[0]?.mountedOn).toBe(s.q('checkout-stripe'));
    expect(s.wrapper.text()).toContain('By paying you accept the Terms.');
  });

  it('once Stripe takes the payment: «Paying…», then the orders of the business, as Stripe comes back to them', async () => {
    const s = await setup();
    stripe.complete();
    await flush();
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/billing/orders?business=cafe&checkout=cs_test_1');
    expect(s.open.value).toBe(false);
    expect(toastSuccess).not.toHaveBeenCalled();
  });

  it('opened on the payer’s details the server asked for: says why, saves them and then pays', async () => {
    const s = await setup({ refused: LOCATION as never }, ({ method, path }) => {
      if (path === '/api/hubs/billing-profile') return Response.json(method === 'POST' ? PROFILE : EMPTY_PROFILE);
      return Response.json(AGAIN);
    });
    expect(s.wrapper.findComponent(BillingDetailsForm).exists()).toBe(true);
    expect(s.q('product-checkout-error')?.textContent).toContain('Say where the business is billed.');
    expect(stripe.keys).toEqual([]);
    const form = s.wrapper.findComponent(BillingDetailsForm);
    form.vm.$emit('update:modelValue', { ...form.props('modelValue'), billing_name: 'Café Central SL', billing_country: 'ES', billing_postal_code: '28001' });
    await flush();
    s.q('product-checkout-submit')!.click();
    await flush();
    await flush();
    expect(s.starts().map((c) => c.body)).toEqual([{ hub_id: 'cafe', product: 'dock' }]);
    expect(stripe.secrets).toEqual(['cs_test_2_secret']);
    expect(stripe.checkouts[0]?.mountedOn).toBe(s.q('checkout-stripe'));
  });

  it('a refusal after the details that they do not answer is said in the dialog, in the server’s words, with «Retry»', async () => {
    const said = 'We only ship to mainland Spain and the Balearic Islands, so this product is not sold to this billing address.';
    let refuse = true;
    const s = await setup({ refused: LOCATION as never }, ({ path }) => {
      if (path === '/api/hubs/billing-profile') return Response.json(PROFILE);
      return refuse ? apiError(409, 'billing.product_not_shipped_there', said) : Response.json(AGAIN);
    });
    s.q('product-checkout-submit')!.click();
    await flush();
    await flush();
    expect(s.q('checkout-error')?.textContent).toContain(said);
    refuse = false;
    s.q('checkout-retry')!.click();
    await flush();
    await flush();
    expect(s.starts()).toHaveLength(2);
    expect(stripe.secrets).toEqual(['cs_test_2_secret']);
  });

  it('Stripe.js that does not load is said, and «Retry» starts the order again', async () => {
    stripe.failNext(new Error('Stripe.js could not be loaded'));
    const s = await setup();
    expect(s.q('checkout-error')?.textContent).toContain('Nothing was charged');
    s.q('checkout-retry')!.click();
    await flush();
    await flush();
    expect(s.starts()).toHaveLength(1);
    expect(stripe.secrets).toEqual(['cs_test_2_secret']);
  });

  it('a payer that does not load is said with «Retry»', async () => {
    const s = await setup({ session: SESSION }, ({ path }) =>
      path === '/api/hubs/billing-profile' ? apiError(503, 'service_unavailable', 'The service is down.') : Response.json(AGAIN),
    );
    expect(s.q('checkout-error')?.textContent).toContain('The service is down.');
    expect(stripe.keys).toEqual([]);
  });

  it('«Change» goes back to the details and lets the checkout go', async () => {
    const s = await setup();
    s.q('checkout-change-details')!.click();
    await flush();
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
    expect(s.wrapper.findComponent(BillingDetailsForm).props('modelValue')).toMatchObject({ billing_name: 'Café Central SL' });
  });

  it('closing the dialog lets the checkout go', async () => {
    const s = await setup();
    s.open.value = false;
    await flush();
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
  });

  it('off the web it starts nothing: the apps sell nothing', async () => {
    applySurface('mobile');
    const s = await setup();
    expect(s.calls()).toEqual([]);
    expect(stripe.keys).toEqual([]);
  });

  it('speaks Spanish', async () => {
    const s = await setup({ session: SESSION }, happy, 'es');
    expect(s.q('product-checkout')?.getAttribute('aria-label')).toBe('Comprar The ERPlora dock');
    expect(s.q('checkout-for')?.textContent?.replace(/\s/g, ' ').trim()).toBe('Para Café Central · 45,00 € + IVA, envío incluido');
    expect(s.wrapper.text()).toContain('Al pagar aceptas los Términos.');
  });
});
