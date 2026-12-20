// Store › Products: the physical products on sale for the business chosen above, «Buy» starting the order right from
// its card (the payment opens with its session; what stops it is said under that button), the public web's buy link,
// and every state said: loading, nothing on sale, a list that does not load.
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));
vi.mock('../stripe-js', async (original) => (await import('../__tests__/stripe-double')).stripeJsWithLoadSpy(original));

import { playStripeJsEachTest, PROFILE } from '../__tests__/checkout-modal';
import { apiError, describeCall, flush, mountBilling } from '../__tests__/mount-billing';
import ProductCheckoutModal from './ProductCheckoutModal.vue';
import ProductsTab from './ProductsTab.vue';

const stripe = playStripeJsEachTest();

const DOCK = { slug: 'dock', name: 'The ERPlora dock', price_cents: 4500 };
const SESSION = { order_id: 'o1', session_id: 'cs_test_1', client_secret: 'cs_test_1_secret', publishable_key: 'pk_test_1' };
const CAFE = { id: 'cafe', name: 'Café Central' };

type Api = (call: ReturnType<typeof describeCall>) => Response | Promise<Response>;
const api =
  (products: unknown[] = [DOCK], start: () => Response = () => Response.json(SESSION)): Api =>
  ({ path }) => {
    if (path === '/api/billing/products') return Response.json({ products });
    if (path === '/api/hubs/billing-profile') return Response.json(PROFILE);
    return start();
  };

async function setup(handler: Api = api(), props: Record<string, unknown> = {}, path = '/dashboard/store/products', locale: 'en' | 'es' = 'en') {
  const m = await mountBilling(ProductsTab, { props: { business: CAFE, blocked: false, ...props }, api: (call) => handler(describeCall(call)), path, locale });
  await flush();
  await flush();
  return { ...m, starts: () => m.calls().filter((c) => c.path === '/api/billing/orders/start') };
}

afterEach(() => {
  document.body.innerHTML = '';
});

describe('ProductsTab', () => {
  it('shows each product on sale as its card', async () => {
    const s = await setup();
    expect(s.qa('product-name').map((el) => el.textContent?.trim())).toEqual(['The ERPlora dock']);
    expect(s.q('products-loading')).toBeNull();
  });

  it('«Buy» starts the order of the business and the payment opens with its session', async () => {
    const s = await setup();
    s.q('product-buy')!.click();
    await flush();
    await flush();
    expect(s.starts().map((c) => c.body)).toEqual([{ hub_id: 'cafe', product: 'dock' }]);
    const dialog = s.wrapper.findComponent(ProductCheckoutModal);
    expect(dialog.props()).toMatchObject({ open: true, business: CAFE, product: DOCK, start: { session: SESSION } });
    expect(stripe.secrets).toEqual(['cs_test_1_secret']);
  });

  it('what stops the purchase is said under that product’s button, not in a dialog', async () => {
    const said = 'This product is not on sale.';
    const s = await setup(api([DOCK], () => apiError(409, 'billing.product_not_on_sale', said)));
    s.q('product-buy')!.click();
    await flush();
    expect(s.q('product-refusal')?.textContent).toContain(said);
    expect(s.wrapper.findComponent(ProductCheckoutModal).exists()).toBe(false);
  });

  it('a business with an unpaid invoice has «Buy» off (the Store says where to pay above)', async () => {
    const s = await setup(api(), { blocked: true });
    expect(s.q('product-buy')?.disabled).toBe(true);
  });

  it('with nothing on sale, says so', async () => {
    const s = await setup(api([]));
    expect(s.q('products-empty')?.textContent).toContain('No products on sale right now');
  });

  it('waits for the business before it shows anything to buy', async () => {
    const s = await setup(api(), { business: null });
    expect(s.q('products-loading')).not.toBeNull();
    expect(s.q('product-buy')).toBeNull();
  });

  it('a list that does not load is said with «Retry», which asks it again', async () => {
    let down = true;
    const s = await setup((call) => (down ? apiError(503, 'service_unavailable', 'Down') : api()(call)));
    expect(s.q('products-error')?.textContent).toContain('We could not load the products');
    down = false;
    s.q('products-retry')!.click();
    await flush();
    expect(s.qa('product-name')).toHaveLength(1);
  });

  it('the public web’s buy link opens that purchase by itself, and the address loses it', async () => {
    const s = await setup(api(), {}, '/dashboard/store/products?buy=dock&business=cafe');
    await flush();
    expect(s.starts().map((c) => c.body)).toEqual([{ hub_id: 'cafe', product: 'dock' }]);
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/store/products?business=cafe');
    expect(s.wrapper.findComponent(ProductCheckoutModal).props('open')).toBe(true);
  });

  it('speaks Spanish', async () => {
    const s = await setup(api([]), {}, '/dashboard/store/products', 'es');
    expect(s.q('products-empty')?.textContent).toContain('Ahora no hay productos a la venta');
  });
});
