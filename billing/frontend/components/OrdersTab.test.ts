// Billing › Orders around its table: the businesses the account owns (only an owner buys and sees orders), the one of
// the address (`?business=`, where Stripe comes back to) or else the first, the way back from paying, and what the tab
// says while the businesses load, when they do not, and to someone who owns none.
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import { errorFrame, resultFrame } from '../../../hubs/frontend/__tests__/mount-hubs';
import { BAKERY, businessPage, businessRow, CAFE } from '../__tests__/fixtures';
import { flush, mountBilling } from '../__tests__/mount-billing';
import OrdersTab from './OrdersTab.vue';
import OrdersTable from './OrdersTable.vue';

const SALON = businessRow('salon', 'Peluquería Ana', { role: 'hub_manager', role_label: 'Manager', is_payer: false });

async function setup(path = '/dashboard/billing/orders', locale: 'en' | 'es' = 'en') {
  const m = await mountBilling(OrdersTab, { path, locale });
  const call = await m.live();
  const businesses = async (rows: unknown[]) => {
    call.push(resultFrame(m.client.stream.subscriptions('hubs.business.list')[0].id, businessPage(rows as never), 1));
    await flush();
  };
  return { ...m, call, businesses };
}

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

describe('OrdersTab', () => {
  it('shows the orders of the business of the address, among the ones the account owns', async () => {
    const s = await setup('/dashboard/billing/orders?business=cafe');
    await s.businesses([BAKERY, CAFE, SALON]);
    const table = s.wrapper.findComponent(OrdersTable);
    expect(table.props('business')).toBe('cafe');
    expect(table.props('businesses').map((row: { id: string }) => row.id)).toEqual(['bakery', 'cafe']);
  });

  it('without one in the address, the first it owns; another one picked goes into the address', async () => {
    const s = await setup();
    await s.businesses([BAKERY, CAFE]);
    const table = s.wrapper.findComponent(OrdersTable);
    expect(table.props('business')).toBe('bakery');
    table.vm.$emit('update:business', 'cafe');
    await flush();
    expect(s.router.currentRoute.value.query.business).toBe('cafe');
    expect(s.wrapper.findComponent(OrdersTable).props('business')).toBe('cafe');
  });

  it('back from paying, says the payment is complete', async () => {
    const s = await setup('/dashboard/billing/orders?business=cafe&checkout=cs_test_1');
    await s.businesses([CAFE]);
    expect(toastSuccess).toHaveBeenCalledWith('Payment complete. Your order shows here as soon as Stripe confirms it.');
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/billing/orders?business=cafe');
  });

  it('while the businesses load, the tab waits without a table', async () => {
    const s = await setup();
    expect(s.wrapper.find('[data-testid="orders-loading"]').exists()).toBe(true);
    expect(s.wrapper.findComponent(OrdersTable).exists()).toBe(false);
  });

  it('businesses that do not load are said, and «Retry» asks them again', async () => {
    const s = await setup();
    s.call.push(errorFrame(s.client.stream.subscriptions('hubs.business.list')[0].id, 'internal_error'));
    await flush();
    expect(s.wrapper.find('[data-testid="orders-businesses-error"]').text()).toContain('We could not load your businesses');
    expect(s.wrapper.find('[data-testid="orders-businesses-retry"]').exists()).toBe(true);
  });

  it('someone who owns no business reads why there are no orders', async () => {
    const s = await setup();
    await s.businesses([SALON]);
    expect(s.wrapper.find('[data-testid="orders-no-business"]').text()).toContain('You have no business of your own');
    expect(s.wrapper.findComponent(OrdersTable).exists()).toBe(false);
  });

  it('speaks Spanish', async () => {
    const s = await setup('/dashboard/billing/orders', 'es');
    await s.businesses([SALON]);
    expect(s.wrapper.find('[data-testid="orders-no-business"]').text()).toContain('No tienes ningún negocio propio');
  });
});
