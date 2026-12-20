// The physical products the Store sells and the orders they become: what is on sale (asked again in another
// language), buying one (its session, or what stops it next to its button), the public web's buy link and the way
// back from paying.
// clock: data only — no code under test compares these dates with now.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { defineComponent, shallowRef } from 'vue';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import type { ProductOut } from '../../frontend/sdk-types/billing-products';
import { apiError, describeCall, flush, mountBilling } from './__tests__/mount-billing';
import { orderTone, shippingAddress, useBuyLink, useCheckoutReturn, useProductList, useProductPurchase } from './product-orders';

const DOCK: ProductOut = { slug: 'dock', name: 'The ERPlora dock', price_cents: 4500 };
const SESSION = { order_id: 'o1', session_id: 'cs_test_1', client_secret: 'cs_test_1_secret', publishable_key: 'pk_test_1' };
const CAFE = { id: 'cafe', name: 'Café Central' };

type Api = (call: ReturnType<typeof describeCall>) => Response | Promise<Response>;
const onSale: Api = ({ path }) => (path === '/api/billing/products' ? Response.json({ products: [DOCK] }) : Response.json(SESSION));

async function host<T>(use: () => T, api: Api = onSale, path = '/', locale: 'en' | 'es' = 'en') {
  let used!: T;
  const Host = defineComponent({
    setup() {
      used = use();
      return () => null;
    },
  });
  const m = await mountBilling(Host, { api: (call) => api(describeCall(call)), path, locale });
  await flush();
  return { ...m, used };
}

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

describe('orders, as the list says them', () => {
  it('an address in one line: street, postal code and city, and the province when there is one', () => {
    const shipping = { name: 'Ana', line1: 'Calle Mayor 1', line2: '2º B', postal_code: '28001', city: 'Madrid', state: '', country: 'ES', phone: '' };
    expect(shippingAddress(shipping)).toBe('Calle Mayor 1, 2º B, 28001 Madrid');
    expect(shippingAddress({ ...shipping, line2: '', state: 'Illes Balears', city: 'Palma', postal_code: '07001' })).toBe(
      'Calle Mayor 1, 07001 Palma, Illes Balears',
    );
  });

  it('a paid order waits for its shipment; a shipped one is done', () => {
    expect(orderTone('paid')).toBe('info');
    expect(orderTone('shipped')).toBe('success');
  });
});

describe('useProductList', () => {
  it('asks what is on sale, and asks it again in another language (the names are the server’s)', async () => {
    const s = await host(() => useProductList());
    expect(s.used.products.value).toEqual([DOCK]);
    s.i18n.global.locale.value = 'es';
    await flush();
    expect(s.calls().filter((c) => c.path === '/api/billing/products')).toHaveLength(2);
  });

  it('a list that does not load is said, and «Retry» asks it again', async () => {
    let down = true;
    const s = await host(() => useProductList(), (call) => (down ? apiError(503, 'service_unavailable', 'Down') : onSale(call)));
    expect([s.used.products.value, s.used.failed.value]).toEqual([null, true]);
    down = false;
    await s.used.retry();
    expect([s.used.products.value, s.used.failed.value]).toEqual([[DOCK], false]);
  });
});

describe('useProductPurchase', () => {
  it('buying starts the order of the business and opens its payment with the session', async () => {
    const s = await host(() => useProductPurchase(() => CAFE));
    const buying = s.used.buy(DOCK);
    expect(s.used.buying.value).toBe('dock');
    await buying;
    expect(s.calls().at(-1)).toMatchObject({ method: 'POST', path: '/api/billing/orders/start', body: { hub_id: 'cafe', product: 'dock' } });
    expect(s.used.buying.value).toBeNull();
    expect(s.used.open.value).toBe(true);
    expect(s.used.opened.value).toEqual({ product: DOCK, start: { session: SESSION } });
  });

  it('a refusal the payer’s details answer opens the payment on them, with the reason', async () => {
    const s = await host(() => useProductPurchase(() => CAFE), () => apiError(409, 'billing.billing_location_required', 'Say where you are.'));
    await s.used.buy(DOCK);
    expect(s.used.opened.value?.start).toMatchObject({ refused: { code: 'billing.billing_location_required', message: 'Say where you are.' } });
    expect(s.used.refusals.value).toEqual({});
  });

  it('anything else that stops it is said next to that product’s button, in the server’s words, and nothing opens', async () => {
    const said = 'We only ship to mainland Spain and the Balearic Islands, so this product is not sold to this billing address.';
    const s = await host(() => useProductPurchase(() => CAFE), () => apiError(409, 'billing.product_not_shipped_there', said));
    await s.used.buy(DOCK);
    expect(s.used.refusals.value).toEqual({ dock: said });
    expect(s.used.open.value).toBe(false);
  });

  it('a call that never got an answer is said with the panel’s own sentence', async () => {
    const s = await host(() => useProductPurchase(() => CAFE), () => Promise.reject(new TypeError('Failed to fetch')));
    await s.used.buy(DOCK);
    expect(s.used.refusals.value.dock).toBeTruthy();
    expect(s.used.refusals.value.dock).not.toContain('Failed to fetch');
  });

  it('what stopped it belongs to that business: another one starts clean', async () => {
    const business = shallowRef(CAFE);
    const s = await host(() => useProductPurchase(() => business.value), () => apiError(409, 'billing.product_not_on_sale', 'Not on sale.'));
    await s.used.buy(DOCK);
    expect(s.used.refusals.value).toEqual({ dock: 'Not on sale.' });
    business.value = { id: 'bakery', name: 'Bakery' };
    await flush();
    expect(s.used.refusals.value).toEqual({});
  });

  it('one purchase at a time, and none without a business', async () => {
    const business = shallowRef<typeof CAFE | null>(CAFE);
    const s = await host(() => useProductPurchase(() => business.value));
    const first = s.used.buy(DOCK);
    await s.used.buy(DOCK);
    await first;
    business.value = null;
    await s.used.buy(DOCK);
    expect(s.calls().filter((c) => c.path === '/api/billing/orders/start')).toHaveLength(1);
  });
});

describe('useBuyLink', () => {
  async function linked(path: string, products: ProductOut[] | null = [DOCK], business: typeof CAFE | null = CAFE) {
    const buy = vi.fn();
    const list = shallowRef(products);
    const owner = shallowRef(business);
    const s = await host(() => useBuyLink(list, () => owner.value, buy), onSale, path);
    return { ...s, buy, list, owner };
  }

  it('opens the purchase of the product it names, and the address loses it so a reload does not buy again', async () => {
    const s = await linked('/dashboard/store/products?buy=dock&business=cafe');
    expect(s.buy).toHaveBeenCalledWith(DOCK);
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/store/products?business=cafe');
  });

  it('waits for what is on sale and for the business before it buys', async () => {
    const s = await linked('/dashboard/store/products?buy=dock', null, null);
    expect(s.buy).not.toHaveBeenCalled();
    s.list.value = [DOCK];
    await flush();
    expect(s.buy).not.toHaveBeenCalled();
    s.owner.value = CAFE;
    await flush();
    expect(s.buy).toHaveBeenCalledOnce();
  });

  it('a product that is not on sale only shows the tab', async () => {
    const s = await linked('/dashboard/store/products?buy=tablet');
    expect(s.buy).not.toHaveBeenCalled();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/store/products');
  });

  it('does nothing on another screen', async () => {
    const s = await linked('/dashboard/billing/invoices?buy=dock');
    expect(s.buy).not.toHaveBeenCalled();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/billing/invoices?buy=dock');
  });
});

describe('useCheckoutReturn', () => {
  it('back from paying, says once that the payment is complete, and the address loses the session', async () => {
    const s = await host(() => useCheckoutReturn(), onSale, '/dashboard/billing/orders?business=cafe&checkout=cs_test_1');
    expect(toastSuccess).toHaveBeenCalledWith('Payment complete. Your order shows here as soon as Stripe confirms it.');
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/billing/orders?business=cafe');
  });

  it('speaks Spanish', async () => {
    await host(() => useCheckoutReturn(), onSale, '/dashboard/billing/orders?checkout=cs_test_1', 'es');
    expect(toastSuccess).toHaveBeenCalledWith('Pago completado. Tu pedido sale aquí en cuanto Stripe lo confirme.');
  });

  it('says nothing without a payment to come back from', async () => {
    await host(() => useCheckoutReturn(), onSale, '/dashboard/billing/orders?business=cafe');
    expect(toastSuccess).not.toHaveBeenCalled();
  });
});
