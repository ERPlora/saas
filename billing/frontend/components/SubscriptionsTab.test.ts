// Billing → Subscriptions: one row per business Stripe bills, with ONLY the actions the server computed, in its
// order. Changing, keeping and cancelling are web only; inside the apps a sentence says where to do it.
// clock: data only — no code under test compares these dates with now.
import { DataTable, type DataTableColumn } from '@erplora/ui/components';
import { applySurface } from '@erplora/ui/shell';
import { clearLayout, columnHeaders, layOutBox, listQueryOf, openRow, rowCells } from '@erplora/ui/testing/data-table';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Component } from 'vue';

vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));
vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { toastError, toastSuccess } from '@erplora/ui/shell';

import { LIVE_TIMEOUT_MS } from '../../../frontend/live-state';
import { errorFrame, HELLO, resultFrame } from '../../../hubs/frontend/__tests__/mount-hubs';
import { subscriptionPage, subscriptionRow } from '../__tests__/billing-fixtures';
import { APPS, PLANS, plan } from '../__tests__/fixtures';
import { accessibleName, apiError, closeRowMenu, describeCall, flush, mountBilling, type StreamCall } from '../__tests__/mount-billing';
import CancelPlanDialog from './CancelPlanDialog.vue';
import CheckoutModal from './CheckoutModal.vue';
import SubscriptionsTab from './SubscriptionsTab.vue';
import { downloadedCells, downloadedFields, shownStatuses } from '../../../frontend/__tests__/list-download';

const viewport = (size: { width: number; height: number }) =>
  (window as unknown as { happyDOM: { setViewport(v: { width: number; height: number }): void } }).happyDOM.setViewport(size);

beforeEach(() => viewport({ width: 1440, height: 900 }));

afterEach(() => {
  clearLayout();
  viewport({ width: 1024, height: 768 });
  applySurface('web');
  vi.mocked(toastSuccess).mockClear();
  vi.mocked(toastError).mockClear();
  document.body.innerHTML = '';
});

const BAKERY_SUB = subscriptionRow('bakery', 'Panadería López', {
  modules: [
    { slug: 'booking', name: 'Booking', interval: 'month', price_cents: 900, source: 'purchase', valid_until: null },
    { slug: 'loyalty', name: 'Loyalty', interval: 'month', price_cents: 600, source: 'purchase', valid_until: '2026-10-31T10:00:00Z' },
  ],
  next_invoice: { date: '2026-11-01T10:00:00Z', total_cents: 4718, currency: 'EUR' },
});
const PLAZA_SUB = subscriptionRow('plaza', 'Bar La Plaza', {
  status: 'past_due',
  status_label: 'Payment pending',
  unpaid_invoice_id: 'i9',
  next_invoice: { date: '2026-11-10T10:00:00Z', total_cents: 3629, currency: 'EUR' },
  actions: ['view_invoice', 'cancel_plan', 'view_invoices'],
  can: { take_over: false, change_plan: false, cancel_plan: true, keep_plan: false, view_invoice: true, view_invoices: true },
});
const CANCELLING = subscriptionRow('bakery', 'Panadería López', {
  cancelling: true,
  ends_at: '2026-11-01T10:00:00Z',
  next_invoice: null,
  actions: ['keep_plan', 'view_invoices'],
  can: { take_over: false, change_plan: true, cancel_plan: false, keep_plan: true, view_invoice: false, view_invoices: true },
});
/** A business deleted with its plan: the server says the business's status, as its own page does, and no next invoice. */
const DELETED = subscriptionRow('bakery', 'Panadería López', {
  plan: { slug: 'free', name: 'Free', interval: 'month', price_cents: 0 },
  status: 'deleting',
  status_label: 'Being deleted',
  cancel_requested: true,
  next_invoice: null,
  actions: ['view_invoices'],
  can: { take_over: false, change_plan: false, cancel_plan: false, keep_plan: false, view_invoice: false, view_invoices: true },
});
/** A business handed over with its plan still on the previous owner's card: it ends with its period. */
const HANDED_OVER = subscriptionRow('bakery', 'Panadería López', {
  cancelling: true,
  ends_at: '2026-11-01T10:00:00Z',
  next_invoice: null,
  paid_by_another_account: true,
  actions: ['take_over', 'view_invoices'],
  can: { take_over: true, change_plan: false, cancel_plan: false, keep_plan: false, view_invoice: false, view_invoices: true },
});

function api(call: ReturnType<typeof describeCall>): Response {
  if (call.path === '/api/apps') return Response.json(APPS);
  if (call.path === '/api/plans') return Response.json({ ...PLANS, plans: [...PLANS.plans, plan('basic', 'Basic', '14.99', '149.90')] });
  if (call.path === '/api/hubs/businesses/detail') return Response.json({ id: call.query.id, seats: { used: 2, limit: null } });
  if (call.path === '/api/hubs/billing-profile') {
    // A business handed over: its payer is still the previous owner's, so the new owner says who pays first.
    const empty = { billing_name: '', tax_id: '', billing_address: '', billing_city: '', billing_postal_code: '', billing_country: '', billing_email: '' };
    return Response.json({ hub_id: call.query.hub_id, ...empty, same_as_business: false, paid_by_another_account: true });
  }
  return Response.json({});
}

async function setup(locale: 'en' | 'es' = 'en', answer: (call: ReturnType<typeof describeCall>) => Response = api) {
  const s = await mountBilling(SubscriptionsTab, { locale, api: (call) => answer(describeCall(call)) });
  const call: StreamCall = await s.live();
  const push = async (op: string, data: unknown, rev = 1) => {
    call.push(resultFrame(s.client.stream.subscriptions(op as never)[0].id, data, rev));
    await flush();
  };
  const table = () => s.wrapper.findComponent(DataTable as unknown as Component);
  const prop = <T = unknown>(name: string) => (table().props() as Record<string, unknown>)[name] as T;
  const testid = (id: string) => s.wrapper.find(`[data-testid="${id}"]`);
  const show = async (rows = [BAKERY_SUB, PLAZA_SUB], rev = 1) => {
    await push('billing.subscription.list', subscriptionPage(rows), rev);
  };
  /** The cells of the `index`-th row on screen, as `rowCells` reads them (spaces collapsed, the no-break one too). */
  const cells = (index: number) => rowCells(s.wrapper, s.wrapper.findAll('[data-testid="subscriptions-row"]')[index].attributes('data-id') ?? '');
  const actionsOf = (id: string) => s.wrapper.findAll(`[data-testid^="subscriptions-row-${id}-"]`).map((b) => b.attributes('data-testid')!.slice(`subscriptions-row-${id}-`.length));
  return { ...s, call, push, table, prop, testid, show, cells, actionsOf };
}

describe('SubscriptionsTab: the list', () => {
  it('on a phone the table shows each business and its status; its actions wait in «⋮», each with its icon and words', async () => {
    layOutBox(356, 390);
    const s = await setup();
    await s.show();
    expect(columnHeaders(s.wrapper)).toEqual(['Business', 'Status']);
    // The arrow that opens the row and its «⋮»: no button of its own.
    expect(s.actionsOf('bakery')).toEqual(['expand', 'menu']);
    expect(Object.keys(await openRow(s.wrapper, 'bakery'))).toEqual(['Plan', 'Modules', 'Next invoice']);
    await s.testid('subscriptions-row-bakery-menu').trigger('click');
    await flush();
    const change = s.testid('subscriptions-row-bakery-change_plan');
    expect(change.text()).toBe('Change plan');
    expect(change.find('ion-icon, .hub-icon, svg').exists()).toBe(true);
  });

  it('follows one row per business Stripe bills, a page of the server at a time (on a phone, past its 100 rows too), named by its business, with the names of the modules', async () => {
    const s = await setup();
    const params = () => s.client.stream.subscriptions('billing.subscription.list').map((sub) => sub.params);
    expect(params()).toEqual([{ limit: 50, offset: 0 }]);
    await s.show();
    expect(s.table().props()).toMatchObject({ title: 'Subscriptions', testid: 'subscriptions', serverSide: true, searchable: true, total: 2 });
    expect(columnHeaders(s.wrapper)).toEqual(['Business', 'Plan', 'Modules', 'Next invoice', 'Status']);
    expect(s.calls().map((c) => [c.path, c.query])).toEqual([
      ['/api/apps', { premium: 'true' }],
      ['/api/plans', {}],
    ]);
    expect((s.prop<(n: number) => string>('entityLabel'))(2)).toBe('subscriptions');
    [1, 2].forEach(() => s.table().vm.$emit('loadMore'));
    await flush();
    expect(params()).toEqual([{ limit: 100, offset: 0 }, { limit: 50, offset: 100 }]);
  });

  it('searches by business and sorts by business, next invoice or status on the server, from the first page', async () => {
    const s = await setup();
    await s.show();
    const params = () => s.client.stream.subscriptions('billing.subscription.list').map((sub) => sub.params);
    const sortable = s.prop<Array<{ key: string; sortable?: boolean }>>('columns').filter((c) => c.sortable).map((c) => c.key);
    expect(sortable).toEqual(['name', 'next_invoice', 'status']);

    s.table().vm.$emit('update:search', 'plaza');
    await flush();
    expect(params().at(-1)).toEqual({ limit: 50, offset: 0, search: 'plaza' });

    s.table().vm.$emit('sortChange', { sort: 'next_invoice', dir: 'desc' });
    await flush();
    expect(params().at(-1)).toEqual({ limit: 50, offset: 0, search: 'plaza', sort: '-next_invoice' });
    expect([s.prop('sort'), s.prop('sortDir')]).toEqual(['next_invoice', 'desc']);
    // «Download» takes the whole list as it is searched and sorted, each column what it shows in words or as an amount.
    expect(listQueryOf(s.wrapper)).toEqual({ operation: 'billing.subscription.list', params: { search: 'plaza', sort: '-next_invoice' } });
    expect(downloadedFields(s.prop('columns'))).toEqual(['business.name', 'plan.name', 'modules.name', 'next_invoice.total_cents', 'status_label']);
  });

  it('says each plan and module at its net price, the next invoice with VAT, and the status', async () => {
    const s = await setup();
    await s.show();
    expect(s.cells(0).slice(0, 5)).toEqual([
      'Panadería López',
      'Starter€29.99/month + VAT',
      'Bookings · €9.00/month + VATLoyalty · €6.00/month + VAT (until Oct 31, 2026)',
      'Nov 1, 2026 · €47.18with VAT',
      'Active',
    ]);
    expect(s.cells(1).slice(0, 5)).toEqual(['Bar La Plaza', 'Starter€29.99/month + VAT', '—', 'Nov 10, 2026 · €36.29with VAT', 'Payment pending']);
    // «Payment pending» is red, as the banner that explains it.
    const tones = s.wrapper.findAll('[data-testid="subscriptions-row"]').map((row) => row.get('.status-pill').attributes('data-tone'));
    expect(tones).toEqual(['success', 'danger']);
    expect(s.wrapper.find('[data-testid="subscription-until"]').classes()).toContain('nowrap');
  });

  it('a deleted business is being deleted, with the pill of its own page, no next invoice and nothing to change', async () => {
    const s = await setup();
    await s.show([DELETED]);
    expect(s.cells(0).slice(3, 5)).toEqual(['—', 'Being deleted']);
    expect(s.wrapper.get('[data-testid="subscriptions-row"] .status-pill').attributes('data-tone')).toBe('danger');
    expect(s.actionsOf('bakery')).toEqual(['view_invoices']);
  });

  it('each status says the words its download writes, whatever the server says; a cancelled plan is Free from the end of the period', async () => {
    const s = await setup();
    const rows = [PLAZA_SUB, DELETED, { ...CANCELLING, business: { id: 'plan', name: 'Bar Plan' } }].map((row) => ({ ...row, status_label: `${row.status_label} (server)` }));
    await s.show(rows);
    expect(shownStatuses(s.wrapper)).toEqual(downloadedCells(s.prop<DataTableColumn[]>('columns')[4], rows));
    expect(s.cells(2)[3]).toBe('Free from Nov 1, 2026');
  });

  it('annual to monthly on the same plan says, as the Store, that the billing is what changes', async () => {
    const s = await setup();
    await s.show([subscriptionRow('bakery', 'Panadería López', { plan: { slug: 'starter', name: 'Starter', interval: 'year', price_cents: 29990 }, scheduled_change: { plan: 'starter', interval: 'month', starts_at: '2026-11-01T10:00:00Z' } })]);
    expect(s.testid('subscription-scheduled').text()).toBe('Downgrade scheduled: Starter billed annually until Nov 1, 2026, then monthly.');
  });

  it('a discount for months says until when it lasts, and the next invoice takes it off', async () => {
    const s = await setup();
    const terms = { percent_off: 100, amount_off_cents: null, currency: 'eur', duration: 'repeating' as const, duration_in_months: 6, applies_to: { kind: 'plans' as const, plans: [], intervals: ['month' as const] } };
    const carried = { discount: { code: 'testers', ends_at: '2027-05-16T10:00:00Z', terms }, next_invoice: { date: '2026-11-01T00:00:00Z', total_cents: 0, currency: 'EUR' } };
    await s.show([subscriptionRow('bakery', 'Panadería López', carried)]);
    expect(s.testid('subscription-discount').text()).toBe('Free until May 16, 2027');
    expect(s.cells(0)[3]).toContain('€0.00');
  });

  it('a discount forever says so', async () => {
    const s = await setup();
    const terms = { percent_off: 15, amount_off_cents: null, currency: 'eur', duration: 'forever' as const, duration_in_months: null, applies_to: { kind: 'plans' as const, plans: [], intervals: ['month' as const, 'year' as const] } };
    await s.show([subscriptionRow('bakery', 'Panadería López', { discount: { code: 'loyal', ends_at: null, terms } })]);
    expect(s.testid('subscription-discount').text()).toBe('15% off forever');
  });

  it('without a discount it says nothing about one', async () => {
    const s = await setup();
    await s.show([BAKERY_SUB]);
    expect(s.wrapper.find('[data-testid="subscription-discount"]').exists()).toBe(false);
  });

  it('one leading action per row, its icon and its words; with a «⋮» (Cancel plan), «View invoices» goes in it too', async () => {
    const s = await setup();
    await s.show([BAKERY_SUB, PLAZA_SUB]);
    expect(s.prop<Array<Record<string, unknown>>>('actions').map((a) => [a.id, !!a.pinned, !!a.menuOnly, a.icon ?? null, !!a.showLabel])).toEqual([
      ['view_invoice', false, false, 'ion:document-outline', true],
      ['take_over', false, false, 'ion:card-outline', true],
      ['keep_plan', false, false, 'ion:arrow-undo-outline', true],
      ['change_plan', false, false, 'ion:swap-horizontal-outline', true],
      ['view_invoices', false, false, 'ion:receipt-outline', false],
      ['view_invoices_menu', false, true, 'ion:receipt-outline', false],
      ['cancel_plan', false, true, 'ion:close-circle-outline', false],
    ]);
    // An unpaid row keeps «View the invoice» and the rest in «⋮»; an active one, «Change plan».
    expect(s.actionsOf('bakery')).toEqual(['change_plan', 'menu']);
    expect(s.actionsOf('plaza')).toEqual(['view_invoice', 'menu']);
    expect(s.testid('subscriptions-row-bakery-change_plan').text()).toBe('Change plan');
    expect(s.testid('subscriptions-row-plaza-view_invoice').text()).toBe('View the invoice');
    await s.testid('subscriptions-row-bakery-menu').trigger('click');
    await flush();
    expect(s.testid('subscriptions-row-bakery-view_invoices_menu').text()).toBe('View invoices');
    expect(s.testid('subscriptions-row-bakery-cancel_plan').text()).toBe('Cancel plan');
  });

  it('each action tells a screen reader which business it is for, its short words first, also inside «⋮»', async () => {
    const s = await setup();
    await s.show([BAKERY_SUB, PLAZA_SUB]);
    const name = (id: string) => accessibleName(s.testid(`subscriptions-row-${id}`));
    expect([name('bakery-change_plan'), name('plaza-view_invoice')]).toEqual(['Change plan: Panadería López', 'View the invoice: Bar La Plaza']);
    const inMenu: (string | null)[] = [];
    for (const row of ['bakery', 'plaza']) {
      await s.testid(`subscriptions-row-${row}-menu`).trigger('click');
      await flush();
      inMenu.push(name(`${row}-cancel_plan`));
      await closeRowMenu(s.wrapper);
    }
    expect(inMenu).toEqual(['Cancel plan: Panadería López', 'Cancel plan: Bar La Plaza']);
  });

  it('without a «⋮» (nothing to cancel), «View invoices» stays a button next to the fixed one: the icon of Invoices, named', async () => {
    const s = await setup();
    await s.show([CANCELLING]);
    expect(s.actionsOf('bakery')).toEqual(['keep_plan', 'view_invoices']);
    expect(s.testid('subscriptions-row-bakery-keep_plan').text()).toBe('Keep the plan');
    const invoices = s.testid('subscriptions-row-bakery-view_invoices');
    expect(invoices.text()).toBe('');
    expect([accessibleName(invoices), invoices.attributes('title')]).toEqual(['View invoices: Panadería López', 'View invoices: Panadería López']);
  });

  it('«Change plan» opens the Store with that business; «View invoices» and «View the invoice», Invoices filtered', async () => {
    const s = await setup();
    await s.show();
    await s.testid('subscriptions-row-bakery-change_plan').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/store/plans?business=bakery');
    await s.testid('subscriptions-row-bakery-menu').trigger('click');
    await flush();
    await s.testid('subscriptions-row-bakery-view_invoices_menu').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/billing/invoices?business=bakery');
    await s.testid('subscriptions-row-plaza-view_invoice').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/billing/invoices?business=plaza&status=open');
  });

  it('the list fills the page between the topbar and the tabbar: rows scroll inside, toolbar and footer stay', async () => {
    const s = await setup();
    await s.show();
    expect(s.prop('fill')).toBe(true);
  });

  it('«Cancel plan» opens its dialog for that business, with its modules’ names, Free and that it owes', async () => {
    const s = await setup();
    const module = { interval: 'month', price_cents: 900, source: 'purchase', valid_until: null } as const;
    await s.show([{ ...PLAZA_SUB, modules: [{ slug: 'booking', name: 'Booking', ...module }, { slug: 'retired', name: 'retired', ...module }] }]);
    await s.testid('subscriptions-row-plaza-menu').trigger('click');
    await flush();
    await s.testid('subscriptions-row-plaza-cancel_plan').trigger('click');
    await flush();
    const dialog = s.wrapper.findComponent(CancelPlanDialog);
    expect(dialog.props('open')).toBe(true);
    expect(dialog.props('target')).toEqual({
      business: PLAZA_SUB.business,
      planName: 'Starter',
      endsAt: PLAZA_SUB.next_invoice!.date,
      modules: ['Bookings', 'retired'],
      owes: true,
    });
    expect(dialog.props('freePlan')).toMatchObject({ slug: 'free', max_users: 3, max_devices: 1 });
  });

  it('a business handed over with its plan on the previous owner’s card: «Keep it with my card» leads and the row says whose card pays it', async () => {
    const s = await setup();
    await s.show([HANDED_OVER]);
    expect(s.actionsOf('bakery')).toEqual(['take_over', 'view_invoices']);
    expect(s.testid('subscriptions-row-bakery-take_over').text()).toBe('Keep it with my card');
    expect(s.cells(0)[3]).toBe('Free from Nov 1, 2026Paid with another account’s card');
    expect(s.testid('subscription-paid-by-another').exists()).toBe(true);
  });

  it('«Keep it with my card» opens the secure payment of that plan, billed from the end of the paid period', async () => {
    const s = await setup();
    await s.show([HANDED_OVER]);
    await s.testid('subscriptions-row-bakery-take_over').trigger('click');
    await flush();
    const modal = s.wrapper.findComponent(CheckoutModal);
    expect(modal.props('business')).toEqual({ id: 'bakery', name: 'Panadería López' });
    expect(modal.props('purchase')).toEqual({ kind: 'takeover', slug: 'starter', name: 'Starter', interval: 'month', from: '2026-11-01T10:00:00Z' });
    expect(modal.props('open')).toBe(true);
    expect(s.calls().filter((c) => c.method === 'POST')).toEqual([]);
  });

  it('inside the apps it is not offered: keeping a plan is paying, web only', async () => {
    applySurface('mobile');
    const s = await setup();
    await s.show([HANDED_OVER]);
    expect(s.actionsOf('bakery')).toEqual(['view_invoices']);
  });

  it('«Keep the plan» undoes the cancellation and says so', async () => {
    const s = await setup('en', (call) => (call.path === '/api/billing/plan/keep' ? Response.json({}) : api(call)));
    await s.show([CANCELLING]);
    await s.testid('subscriptions-row-bakery-keep_plan').trigger('click');
    await flush();
    expect(s.calls().filter((c) => c.method === 'POST')).toEqual([{ method: 'POST', path: '/api/billing/plan/keep', body: { hub_id: 'bakery' }, query: {} }]);
    expect(toastSuccess).toHaveBeenCalledWith('Panadería López stays on Starter');
  });

  it('a downgrade that waits leads with «Keep the plan», «Cancel plan» in its «⋮», and keeping it says so', async () => {
    const waiting = subscriptionRow('bakery', 'Panadería López', {
      plan: { slug: 'standard', name: 'Standard', interval: 'month', price_cents: 5999 },
      scheduled_change: { plan: 'starter', interval: 'month', starts_at: '2026-11-01T10:00:00Z' },
      actions: ['keep_plan', 'change_plan', 'cancel_plan', 'view_invoices'],
      can: { take_over: false, change_plan: true, cancel_plan: true, keep_plan: true, view_invoice: false, view_invoices: true },
    });
    const s = await setup('en', (call) => (call.path === '/api/billing/plan/keep' ? Response.json({}) : api(call)));
    await s.show([waiting]);
    expect(s.testid('subscription-scheduled').text()).toBe('Downgrade scheduled: Standard until Nov 1, 2026, then Starter.');
    expect(s.actionsOf('bakery')).toEqual(['keep_plan', 'menu']);
    expect(s.testid('subscriptions-row-bakery-keep_plan').text()).toBe('Keep the plan');
    await s.testid('subscriptions-row-bakery-keep_plan').trigger('click');
    await flush();
    expect(s.calls().filter((c) => c.method === 'POST')).toEqual([{ method: 'POST', path: '/api/billing/plan/keep', body: { hub_id: 'bakery' }, query: {} }]);
    expect(toastSuccess).toHaveBeenCalledWith('Panadería López stays on Standard');
  });

  it('a refused «Keep the plan» says why', async () => {
    const s = await setup('en', (call) =>
      call.path === '/api/billing/plan/keep' ? apiError(409, 'billing.invoice_unpaid', 'Pay the pending invoice first.') : api(call),
    );
    await s.show([CANCELLING]);
    await s.testid('subscriptions-row-bakery-keep_plan').trigger('click');
    await flush();
    expect(toastError).toHaveBeenCalledWith('Pay the pending invoice first.');
  });

  it.each(['desktop', 'mobile', 'account'] as const)('on the %s surface it shows the subscriptions, without changing them, and says where', async (surface) => {
    applySurface(surface);
    const s = await setup();
    await s.show();
    expect(s.actionsOf('bakery')).toEqual(['view_invoices']);
    expect(s.actionsOf('plaza')).toEqual(['view_invoice', 'view_invoices']);
    expect(s.testid('subscriptions-row-plaza-view_invoice').text()).toBe('View the invoice');
    expect(s.testid('subscriptions-app-hint').text()).toBe(
      surface === 'account'
        ? 'This account was opened from the app: plans are not changed nor cancelled from here.'
        : 'To change or cancel a plan, go to erplora.com in your browser.',
    );
    expect(s.wrapper.findComponent(CancelPlanDialog).exists()).toBe(false);
  });

  it('without paid plans it says all are on Free, and offers the plans on the web', async () => {
    const s = await setup();
    await s.show([]);
    expect(s.testid('subscriptions-empty').text()).toContain('All your businesses are on Free');
    expect(s.testid('subscriptions-empty').text()).toContain('Without a paid plan there is no subscription and nothing is charged.');
    expect(s.testid('subscriptions-empty-plans').attributes('routerlink')).toBe('/dashboard/store/plans');
  });

  it('a search that finds no business says so and offers to show them all, never «All your businesses are on Free»', async () => {
    const s = await setup();
    await s.show();
    s.table().vm.$emit('update:search', 'zzz');
    await flush();
    await s.show([], 2);
    expect(s.testid('subscriptions-empty').exists()).toBe(false);
    expect(s.testid('subscriptions-no-results').text()).toContain('No business matches the search');
    await s.testid('subscriptions-show-all').trigger('click');
    await flush();
    expect(s.client.stream.subscriptions('billing.subscription.list').map((sub) => sub.params).at(-1)).toEqual({ limit: 50, offset: 0 });
  });

  it('speaks Spanish', async () => {
    const s = await setup('es', (call) => (call.path === '/api/apps' ? Response.json({ apps: [{ ...APPS.apps[0], name: 'Reservas' }, { ...APPS.apps[1], name: 'Fidelización' }] }) : api(call)));
    await s.show([{ ...BAKERY_SUB, status_label: 'Activa' }]);
    expect(s.prop('title')).toBe('Suscripciones');
    expect(s.cells(0).slice(0, 5)).toEqual([
      'Panadería López',
      'Starter29,99 €/mes + IVA',
      'Reservas · 9,00 €/mes + IVAFidelización · 6,00 €/mes + IVA (hasta el 31 oct 2026)',
      '1 nov 2026 · 47,18 €con IVA',
      'Activa',
    ]);
  });
});

describe('SubscriptionsTab: a handed-over business, in Spanish', () => {
  it('«Mantenerlo con mi tarjeta» and whose card pays it', async () => {
    const s = await setup('es');
    await s.show([HANDED_OVER]);
    expect(s.testid('subscriptions-row-bakery-take_over').text()).toBe('Mantenerlo con mi tarjeta');
    expect(s.testid('subscription-paid-by-another').text()).toBe('Se paga con la tarjeta de otra cuenta');
  });
});

describe('SubscriptionsTab: a list that does not load says so, never «All your businesses are on Free»', () => {
  const state = (s: Awaited<ReturnType<typeof setup>>) => ({
    error: s.prop<string | undefined>('error'),
    loading: s.prop<boolean>('loading'),
    retry: s.testid('subscriptions-retry').exists(),
    empty: s.testid('subscriptions-empty').exists(),
  });

  it('a query that fails: the reason and «Retry», not the empty state', async () => {
    const s = await setup();
    s.call.push(errorFrame(s.client.stream.subscriptions('billing.subscription.list')[0].id, 'internal_error'));
    await flush();
    expect(state(s)).toEqual({ error: 'msg internal_error', loading: false, retry: true, empty: false });
  });

  it('nothing in time: an error with «Retry», never a spinner for ever', async () => {
    const s = await setup();
    // The time limit counts from the mount (opening the stream already took 150 ms of it).
    await s.clock.advance(LIVE_TIMEOUT_MS - 1 - s.clock.now());
    expect(s.prop('loading')).toBe(true);
    await s.clock.advance(1);
    expect(state(s)).toEqual({ error: 'Check your connection and try again.', loading: false, retry: true, empty: false });
  });

  it('the stream refused (/api/live answers 503): it could not load, it does not say every business is on Free', async () => {
    const s = await mountBilling(SubscriptionsTab, { api: (call) => api(describeCall(call)) });
    s.liveDown.value = true;
    await s.clock.advance(150);
    expect(s.wrapper.find('[data-testid="subscriptions-retry"]').exists()).toBe(true);
    expect(s.wrapper.find('[data-testid="subscriptions-empty"]').exists()).toBe(false);
    expect(s.wrapper.text()).not.toContain('All your businesses are on Free');
  });

  it('«Retry» opens the stream again and shows the subscriptions that come', async () => {
    const s = await setup();
    await s.clock.advance(LIVE_TIMEOUT_MS);
    const before = s.net.streams.length;
    await s.testid('subscriptions-retry').trigger('click');
    await flush();
    await s.clock.advance(150);
    expect(s.net.streams.length).toBe(before + 1);
    expect(s.prop('loading')).toBe(true);
    const again = s.net.lastStream();
    again.push(HELLO);
    again.push(resultFrame(s.client.stream.subscriptions('billing.subscription.list')[0].id, subscriptionPage([BAKERY_SUB, PLAZA_SUB]), 1));
    await flush();
    expect(s.wrapper.findAll('[data-testid="subscriptions-row"]')).toHaveLength(2);
    expect(s.prop('error')).toBeUndefined();
  });

  it('says it in Spanish', async () => {
    const s = await setup('es');
    await s.clock.advance(LIVE_TIMEOUT_MS);
    expect(s.prop('error')).toBe('Comprueba tu conexión y vuelve a intentarlo.');
    expect(s.prop<Record<string, string>>('labels')).toMatchObject({ loadError: 'No hemos podido cargar tus suscripciones', retry: 'Reintentar' });
  });
});
