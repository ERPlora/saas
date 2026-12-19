// Billing (`/dashboard/billing/:tab`): the shell's page with its four sections in the footer tabbar, each at its
// own address. Billing is not selling: it shows on every surface (paying and changing plan are web only, inside
// each section). An unpaid invoice is not said here: the bell of the topbar says it on every screen.
import { AppPage, applySurface } from '@erplora/ui/shell';
import { afterEach, describe, expect, it } from 'vitest';

import { mountBilling } from '../__tests__/mount-billing';
import InvoicesTab from '../components/InvoicesTab.vue';
import OrdersTab from '../components/OrdersTab.vue';
import PaymentTab from '../components/PaymentTab.vue';
import SubscriptionsTab from '../components/SubscriptionsTab.vue';
import BillingPage from './BillingPage.vue';

afterEach(() => {
  applySurface('web');
  document.body.innerHTML = '';
});

const STUBS = { InvoicesTab: true, SubscriptionsTab: true, PaymentTab: true, OrdersTab: true };

async function page(tab: 'invoices' | 'subscriptions' | 'payment' | 'orders' = 'invoices', locale: 'en' | 'es' = 'en') {
  return mountBilling(BillingPage, { path: `/dashboard/billing/${tab}`, locale, props: { tab }, stubs: STUBS });
}

describe('BillingPage', () => {
  it('is the shell page «Billing» with Invoices · Subscriptions · Payment details · Orders in the footer', async () => {
    const s = await page();
    const frame = s.wrapper.findComponent(AppPage);
    expect(frame.props()).toMatchObject({ title: 'Billing', tabsLabel: 'Billing sections', contentLayout: 'detail-fill' });
    expect(frame.props('tabs')).toEqual([
      { id: 'invoices', label: 'Invoices', icon: 'ion:receipt-outline', to: '/dashboard/billing/invoices' },
      { id: 'subscriptions', label: 'Subscriptions', icon: 'ion:sync-outline', to: '/dashboard/billing/subscriptions' },
      { id: 'payment', label: 'Payment details', icon: 'ion:card-outline', to: '/dashboard/billing/payment' },
      { id: 'orders', label: 'Orders', icon: 'ion:cube-outline', to: '/dashboard/billing/orders' },
    ]);
  });

  it.each([
    ['invoices', 'detail-fill', true],
    ['subscriptions', 'detail-fill', true],
    ['payment', 'detail', false],
    ['orders', 'detail-fill', true],
  ] as const)('on %s the page is `%s`: a list fills the space between the topbar and the tabbar', async (tab, layout, fills) => {
    const s = await page(tab);
    expect(s.wrapper.findComponent(AppPage).props('contentLayout')).toBe(layout);
    expect(s.wrapper.get('.billing-stack').classes('panel-fill')).toBe(fills);
  });

  it('on Orders: the orders of the businesses the account owns, without the invoices’ note', async () => {
    const s = await page('orders');
    expect(s.wrapper.findComponent(OrdersTab).exists()).toBe(true);
    expect(s.wrapper.findComponent(InvoicesTab).exists()).toBe(false);
    expect(s.wrapper.find('[data-testid="billing-lead"]').exists()).toBe(false);
  });

  it('on Invoices: what this section is and the invoices, no notice of its own', async () => {
    const s = await page('invoices');
    expect(s.wrapper.get('[data-testid="billing-lead"]').text()).toBe(
      'What you pay ERPlora for all your businesses. The invoices of your sales are inside each business.',
    );
    expect(s.wrapper.get('.billing-stack').element.children).toHaveLength(2);
    expect(s.wrapper.findComponent(InvoicesTab).exists()).toBe(true);
    expect(s.wrapper.findComponent(SubscriptionsTab).exists()).toBe(false);
  });

  it.each([
    ['subscriptions', SubscriptionsTab],
    ['payment', PaymentTab],
  ] as const)('on %s: that section alone, without the lead', async (tab, section) => {
    const s = await page(tab);
    expect(s.wrapper.find('[data-testid="billing-lead"]').exists()).toBe(false);
    expect(s.wrapper.get('.billing-stack').element.children).toHaveLength(1);
    expect(s.wrapper.findComponent(section as never).exists()).toBe(true);
    expect(s.wrapper.findComponent(InvoicesTab).exists()).toBe(false);
  });

  it.each(['desktop', 'mobile', 'account'] as const)('on the %s surface it is there, every section too', async (surface) => {
    applySurface(surface);
    const s = await page('subscriptions');
    expect(s.wrapper.findComponent(AppPage).props('tabs')).toHaveLength(4);
    expect(s.wrapper.findComponent(SubscriptionsTab).exists()).toBe(true);
  });

  it('speaks Spanish', async () => {
    const s = await page('invoices', 'es');
    const frame = s.wrapper.findComponent(AppPage);
    expect(frame.props('title')).toBe('Facturación');
    expect((frame.props('tabs') as Array<{ label: string }>).map((tab) => tab.label)).toEqual(['Facturas', 'Suscripciones', 'Datos de pago', 'Pedidos']);
    expect(s.wrapper.get('[data-testid="billing-lead"]').text()).toBe(
      'Lo que pagas a ERPlora por todos tus negocios. Las facturas de tus ventas están dentro de cada negocio.',
    );
  });
});
