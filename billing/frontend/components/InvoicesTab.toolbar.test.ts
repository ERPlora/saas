// Billing → Invoices, its toolbar: the filters by business, status and year, the search by number and «Download» of
// the whole list.
import type { DataTableColumn } from '@erplora/ui/components';
import { listQueryOf } from '@erplora/ui/testing/data-table';
import { describe, expect, it, vi } from 'vitest';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { invoiceRow } from '../__tests__/billing-fixtures';
import { OPEN, PAID, ROWS, setup, setUpInvoicesTab } from '../__tests__/invoices-tab';
import { downloadedCells, downloadedFields, shownStatuses } from '../../../frontend/__tests__/list-download';
import { flush } from '../__tests__/mount-billing';

setUpInvoicesTab();

describe('InvoicesTab: filters and search', () => {
  type FilterField = { key: string; type: string; label: string; options?: Array<{ value: string; label: string }> };
  const fields = (s: Awaited<ReturnType<typeof setup>>) => s.prop<FilterField[]>('filterFields');
  /** What the table writes when the person applies filters (`route-query`): the list reads them from the address. */
  const filter = async (s: Awaited<ReturnType<typeof setup>>, filters: Record<string, string>) => {
    const query = s.router.currentRoute.value.query;
    const rest = Object.fromEntries(Object.entries(query).filter(([name]) => !['business', 'status', 'year'].includes(name)));
    await s.router.replace({ query: { ...rest, ...filters } });
    await flush();
  };

  it('filters by business (the ones the account owns or pays), status and year, behind the table’s own funnel', async () => {
    const s = await setup();
    await s.show();
    expect(fields(s).map((field) => [field.key, field.type, field.label])).toEqual([
      ['business', 'select', 'Business'],
      ['status', 'select', 'Status'],
      ['year', 'select', 'Year'],
    ]);
    expect(fields(s)[0].options).toEqual([
      { value: 'plaza', label: 'Bar La Plaza' },
      { value: 'cafe', label: 'Café Central' },
      { value: 'bakery', label: 'Panadería López' },
    ]);
    expect(fields(s)[1].options).toEqual([
      { value: 'paid', label: 'Paid' },
      { value: 'open', label: 'Not collected' },
    ]);
    expect(fields(s)[2].options?.[0]).toEqual({ value: String(new Date().getFullYear()), label: String(new Date().getFullYear()) });
    expect(s.testid('invoices-filters-toggle').exists()).toBe(true);

    await filter(s, { business: 'bakery', status: 'paid', year: '2026' });
    expect(s.router.currentRoute.value.query).toEqual({ business: 'bakery', status: 'paid', year: '2026' });
    expect(s.params()).toEqual([{ hub_id: 'bakery', status: 'paid', year: 2026, limit: 25, offset: 0 }]);
    expect(s.prop('filters')).toEqual({ business: 'bakery', status: 'paid', year: '2026' });
    expect(s.testid('invoices-filters-count').text()).toBe('3');

    await filter(s, { status: 'paid', year: '2026' });
    expect(s.router.currentRoute.value.query).toEqual({ status: 'paid', year: '2026' });
  });

  it('clearing the filters drops the business, the status and the year, and keeps the search', async () => {
    const s = await setup('/dashboard/billing/invoices?business=plaza&status=open&year=2026');
    await s.show([OPEN]);
    s.query.value = '0004';
    await flush();
    await filter(s, {});
    expect(s.router.currentRoute.value.query).toEqual({ search: '0004' });
    expect(s.params().at(-1)).toEqual({ search: '0004', limit: 25, offset: 0 });
  });

  it('opens on the business of the address (`?business=`), with its status', async () => {
    const s = await setup('/dashboard/billing/invoices?business=plaza&status=open');
    expect(s.params()).toEqual([{ hub_id: 'plaza', status: 'open', limit: 25, offset: 0 }]);
    await s.show([OPEN]);
    expect(s.prop('filters')).toEqual({ business: 'plaza', status: 'open' });
    expect(s.testid('invoices-unknown-business').exists()).toBe(false);
  });

  it('a business of the address that is not the account’s: every invoice, saying so', async () => {
    const s = await setup('/dashboard/billing/invoices?business=xyz');
    await s.show();
    expect(s.testid('invoices-unknown-business').text()).toBe('We could not find that business among yours: here are the invoices of all of them.');
    expect(s.params()).toEqual([{ limit: 25, offset: 0 }]);
    expect(s.prop('filters')).toEqual({});
  });

  it('the note of a business that is not the account’s goes once the person picks other filters', async () => {
    const s = await setup('/dashboard/billing/invoices?business=xyz');
    await s.show();
    expect(s.testid('invoices-unknown-business').exists()).toBe(true);
    s.table().vm.$emit('update:filters', { status: 'paid' });
    await flush();
    expect(s.testid('invoices-unknown-business').exists()).toBe(false);
  });

  it('searches by number on the server, from the first page', async () => {
    const s = await setup();
    await s.show();
    const bar = s.testid('invoices-search').element as HTMLElement & { value?: string };
    bar.value = '0012';
    bar.dispatchEvent(new CustomEvent('ionInput', { detail: { value: '0012' } }));
    await flush();
    expect(s.params()).toEqual([{ search: '0012', limit: 25, offset: 0 }]);
  });

  it('«Download» takes the whole list as the filters, the search and the order show it, without its page', async () => {
    const s = await setup('/dashboard/billing/invoices?business=bakery&year=2026');
    await s.show([PAID]);
    s.query.value = '0012';
    s.table().vm.$emit('sort-change', { sort: 'date', dir: 'desc' });
    await flush();
    expect(listQueryOf(s.wrapper)).toEqual({
      operation: 'billing.invoice.list',
      params: { hub_id: 'bakery', year: 2026, search: '0012', sort: '-date' },
    });
    expect(s.testid('invoices-csv').exists()).toBe(false);
  });

  it('each column downloads what it shows: the invoice’s name, its business and its status in words', async () => {
    const s = await setup();
    await s.show([PAID]);
    expect(downloadedFields(s.prop('columns'))).toEqual([
      'name',
      'date',
      'business.name',
      'total_cents',
      'payment_status_label',
    ]);
  });

  it('each status says the words its download writes, whatever the server says: one still being issued too', async () => {
    const s = await setup();
    const rows = [...ROWS, invoiceRow('00125', { payment_status: 'void', payment_status_label: 'Void' })].map((invoice) => ({
      ...invoice,
      payment_status_label: `${invoice.payment_status_label} (server)`,
    }));
    await s.show(rows);
    const status = s.prop<DataTableColumn[]>('columns').find((column) => column.key === 'status')!;
    expect(shownStatuses(s.wrapper)).toEqual(downloadedCells(status, rows));
  });
});
