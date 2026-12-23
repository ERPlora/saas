// Billing › Orders: the paid and shipped orders of the business chosen in the list's toolbar, live, newest first, in
// the panel's one table — product, status, date of the payment, amount without VAT, shipping address, tracking and
// when it left — with its download, and every state said (loading, none yet, a list that does not load).
// clock: data only — no code under test compares these dates with now.
import { DataTable, type DataTableColumn } from '@erplora/ui/components';
import { clearLayout, columnHeaders, layOutBox, listQueryOf, openRow, rowCells } from '@erplora/ui/testing/data-table';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { type Component, h, ref } from 'vue';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { errorFrame, resultFrame } from '../../../hubs/frontend/__tests__/mount-hubs';
import type { OrderOut } from '../../../frontend/sdk-types/billing-products';
import { BAKERY, CAFE } from '../__tests__/fixtures';
import { flush, mountBilling } from '../__tests__/mount-billing';
import OrdersTable from './OrdersTable.vue';
import { downloadedCells, shownStatuses } from '../../../frontend/__tests__/list-download';

const SHIPPING = { name: 'Ana', line1: 'Calle Mayor 1', line2: '', postal_code: '28001', city: 'Madrid', state: '', country: 'ES', phone: '+34600000000' };
const PRODUCT = { slug: 'dock', name: 'The ERPlora dock', price_cents: 4500 };
const order = (id: string, extra: Partial<OrderOut> = {}): OrderOut => ({
  id,
  product: PRODUCT,
  status: 'paid',
  net_cents: 4500,
  paid_at: '2026-12-10T10:00:00Z',
  shipped_at: null,
  tracking: '',
  shipping: SHIPPING,
  ...extra,
});
const SHIPPED = order('o2', { status: 'shipped', shipped_at: '2026-12-12T09:00:00Z', tracking: 'PK123456ES' });
const page = (rows: OrderOut[]) => ({ rows, total: rows.length, limit: 25, offset: 0 });

afterEach(() => {
  document.body.innerHTML = '';
});

async function setup(locale: 'en' | 'es' = 'en') {
  const business = ref('cafe');
  const Host = {
    render: () =>
      h(OrdersTable, { businesses: [BAKERY, CAFE], business: business.value, 'onUpdate:business': (id: string) => (business.value = id) }),
  };
  const m = await mountBilling(Host, { locale, path: '/dashboard/billing/orders' });
  const call = await m.live();
  const subscription = () => m.client.stream.subscriptions('billing.order.list')[0];
  const push = async (data: unknown) => {
    call.push(resultFrame(subscription().id, data, 1));
    await flush();
  };
  const table = () => m.wrapper.findComponent(DataTable as unknown as Component);
  const prop = <T = unknown>(name: string) => (table().props() as Record<string, unknown>)[name] as T;
  return { ...m, call, business, push, table, prop, params: () => m.client.stream.subscriptions('billing.order.list').map((sub) => sub.params) };
}

describe('OrdersTable', () => {
  it('follows the orders of the business chosen, a page at a time, and downloads them as they show', async () => {
    const s = await setup();
    expect(s.params()).toEqual([{ hub_id: 'cafe', limit: 25, offset: 0 }]);
    await s.push(page([order('o1'), SHIPPED]));
    expect(s.table().props()).toMatchObject({ serverSide: true, fill: true, title: 'Orders', total: 2, testid: 'orders', routeQuery: true });
    expect(listQueryOf(s.wrapper)).toEqual({ operation: 'billing.order.list', params: { hub_id: 'cafe' } });
    expect(columnHeaders(s.wrapper)).toEqual(['Product', 'Status', 'Paid on', 'Amount (VAT excl.)', 'Shipping address', 'Tracking', 'Shipped on']);
  });

  it('says each order: its product, status, date, amount, address, tracking and when it left', async () => {
    const s = await setup();
    await s.push(page([order('o1'), SHIPPED]));
    expect(rowCells(s.wrapper, 'o1')).toEqual(['The ERPlora dock', 'Paid', 'Dec 10, 2026', '€45.00', 'Calle Mayor 1, 28001 Madrid', '—', '—']);
    expect(rowCells(s.wrapper, 'o2')).toEqual(['The ERPlora dock', 'Shipped', 'Dec 10, 2026', '€45.00', 'Calle Mayor 1, 28001 Madrid', 'PK123456ES', 'Dec 12, 2026']);
  });

  it('the download writes the address’ parts and the status in words', async () => {
    const s = await setup();
    await s.push(page([order('o1')]));
    const columns = s.prop<Array<{ key: string; exportKey?: string; exportOnly?: boolean; exportOptions?: unknown }>>('columns');
    expect(columns.map((c) => c.exportKey ?? c.key)).toEqual([
      'product.name', 'status', 'paid_at', 'net_cents', 'shipping.line1', 'shipping.postal_code', 'shipping.city', 'tracking', 'shipped_at',
    ]);
    expect(columns.find((c) => c.key === 'status')?.exportOptions).toEqual([
      { value: 'paid', label: 'Paid' },
      { value: 'shipped', label: 'Shipped' },
    ]);
  });

  it('each status says the words its download writes', async () => {
    const s = await setup('es');
    const rows = [order('o1'), SHIPPED];
    await s.push(page(rows));
    const status = s.prop<DataTableColumn[]>('columns').find((column) => column.key === 'status')!;
    expect(shownStatuses(s.wrapper)).toEqual(downloadedCells(status, rows));
  });

  it('on a phone each order keeps its status and its amount; the rest waits under its row', async () => {
    layOutBox(356, 390);
    try {
      const s = await setup();
      await s.push(page([SHIPPED]));
      expect(columnHeaders(s.wrapper)).toEqual(['Product', 'Status', 'Amount (VAT excl.)']);
      expect(Object.keys(await openRow(s.wrapper, 'o2'))).toEqual(['Paid on', 'Shipping address', 'Tracking', 'Shipped on']);
    } finally {
      clearLayout();
    }
  });

  it('another business in the toolbar is followed instead, from its first page', async () => {
    const s = await setup();
    await s.push(page([order('o1')]));
    const picker = s.wrapper.find('[data-testid="orders-business"]');
    expect((picker.element as HTMLElement & { interface?: string }).interface ?? picker.attributes('interface')).toBe('popover');
    expect(s.wrapper.findAll('[data-testid="orders-business"] ion-select-option').map((o) => o.text())).toEqual(['Panadería López', 'Café Central']);
    picker.element.dispatchEvent(new CustomEvent('ionChange', { detail: { value: 'bakery' } }));
    await flush();
    expect(s.business.value).toBe('bakery');
    expect(s.params().at(-1)).toEqual({ hub_id: 'bakery', limit: 25, offset: 0 });
  });

  it('without orders, says so and leads to the Store’s products', async () => {
    const s = await setup();
    await s.push(page([]));
    expect(s.wrapper.find('[data-testid="orders-empty"]').text()).toContain('No orders yet');
    expect(s.wrapper.find('[data-testid="orders-empty-products"]').attributes('routerlink')).toBe('/dashboard/store/products?business=cafe');
  });

  it('a list that does not load is said, never «No orders yet»', async () => {
    const s = await setup();
    s.call.push(errorFrame(s.client.stream.subscriptions('billing.order.list')[0].id, 'internal_error'));
    await flush();
    expect(s.prop('error')).toBe('msg internal_error');
    expect(s.wrapper.find('[data-testid="orders-empty"]').exists()).toBe(false);
  });

  it('speaks Spanish', async () => {
    const s = await setup('es');
    await s.push(page([SHIPPED]));
    expect(columnHeaders(s.wrapper)).toEqual(['Producto', 'Estado', 'Pagado el', 'Importe (sin IVA)', 'Dirección de envío', 'Seguimiento', 'Enviado el']);
    expect(rowCells(s.wrapper, 'o2')?.[1]).toBe('Enviado');
  });
});
