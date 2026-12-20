// Store › Products inside the shop: the same business picker and unpaid notice as Plans and Modules, then the products
// on sale for the business chosen. What the products need is the business, never the plans' prices.
import { describe, expect, it, vi } from 'vitest';

vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));
vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { apiError, flush } from '../__tests__/mount-billing';
import { setUpStoreShop, setup } from '../__tests__/store-shop';
import ProductsTab from './ProductsTab.vue';

setUpStoreShop();

const DOCK = { slug: 'dock', name: 'The ERPlora dock', price_cents: 4500 };
const onSale = ({ path }: { path: string }) => (path === '/api/billing/products' ? Response.json({ products: [DOCK] }) : undefined);

describe('StoreShop › Products', () => {
  it('sells the products to the business chosen above, under its picker', async () => {
    const s = await setup({ tab: 'products', businessId: 'cafe', answer: onSale });
    expect(s.el('store-business').exists()).toBe(true);
    expect(s.wrapper.findComponent(ProductsTab).props()).toEqual({ business: expect.objectContaining({ id: 'cafe' }), blocked: false });
    expect(s.el('store-plans').exists()).toBe(false);
    expect(s.el('store-modules').exists()).toBe(false);
    await flush();
    expect(s.all('product-name').map((el) => el.text())).toEqual(['The ERPlora dock']);
  });

  it('a business with an unpaid invoice is blocked from buying, with the notice above', async () => {
    const s = await setup({ tab: 'products', businessId: 'plaza', answer: onSale });
    expect(s.wrapper.findComponent(ProductsTab).props('blocked')).toBe(true);
    expect(s.el('store-unpaid').exists()).toBe(true);
  });

  it('prices of the plans that do not load do not hide the products', async () => {
    const s = await setup({
      tab: 'products',
      businessId: 'cafe',
      answer: (call) => (call.path === '/api/plans' ? apiError(503, 'service_unavailable', 'Down') : onSale(call)),
    });
    await flush();
    expect(s.el('store-error').exists()).toBe(false);
    expect(s.all('product-name')).toHaveLength(1);
  });
});
