// Businesses: the columns of the table, the same at every size. Each business is named by the first column, its name
// the link to its page; a narrowing table keeps the status longest and takes the web address away first, and what
// leaves waits under the row.
// clock: data only — no code under test compares these dates with now.
import { clearLayout, columnHeaders, layOutBox, openRow, rowCells } from '@erplora/ui/testing/data-table';
import { afterEach, describe, expect, it } from 'vitest';

import { business } from '../__tests__/businesses';
import { accessibleName, describeCall, mountHubs } from '../__tests__/mount-hubs';
import BusinessListPage from './BusinessListPage.vue';

const row = (id: string, name: string, extra: Record<string, unknown> = {}) =>
  business(id, name, { last_opened_at: '2026-10-13T09:12:00Z', can: { open: true, manage: true, restore: false, delete: true }, ...extra });
const ROWS = [
  row('bakery', 'Panadería López'),
  row('cafe', 'Café Central', { status: 'preparing', status_label: 'Preparing', can_open: false, open_blocked_reason: 'preparing', last_opened_at: null }),
  row('salon', 'Peluquería Ana', {
    role: 'hub_manager',
    role_label: 'Manager',
    plan: { slug: 'free', name: 'Free' },
    can: { open: true, manage: false, restore: false, delete: false },
  }),
];
const page = { rows: ROWS, total: ROWS.length, limit: 50, offset: 0, invitations: [], ownership_offers: [] };

async function setup() {
  const m = await mountHubs(BusinessListPage, {
    path: '/dashboard/businesses',
    api: (call) => (describeCall(call).path === '/api/catalog/business-types' ? Response.json({ business_types: [] }) : Response.json({})),
  });
  await m.result(await m.live(), 'hubs.business.list', page);
  return m;
}

afterEach(() => {
  clearLayout();
  document.body.innerHTML = '';
});

describe('BusinessListPage: its columns', () => {
  it('names each business by the first column, its name the link to its page', async () => {
    const s = await setup();
    expect(columnHeaders(s.wrapper)).toEqual(['Business', 'Web address', 'Status', 'Plan', 'Role', 'Last used']);
    expect(['bakery', 'cafe', 'salon'].map((id) => rowCells(s.wrapper, id)[0])).toEqual(['Panadería López', 'Café Central', 'Peluquería Ana']);
    expect(s.wrapper.find('[data-testid="businesses-row"][data-id="bakery"] > th [data-testid="business-name"]').exists()).toBe(true);
  });

  it('on a phone the table shows each business with its status; the rest waits under its row', async () => {
    layOutBox(356, 390);
    const s = await setup();
    expect(columnHeaders(s.wrapper)).toEqual(['Business', 'Status']);
    expect(Object.keys(await openRow(s.wrapper, 'bakery'))).toEqual(['Web address', 'Plan', 'Role', 'Last used']);
  });

  it('on a tablet only the web address leaves the table', async () => {
    layOutBox(788, 820);
    const s = await setup();
    expect(columnHeaders(s.wrapper)).toEqual(['Business', 'Status', 'Plan', 'Role', 'Last used']);
  });

  it('a business never used says «—» for its last use', async () => {
    const s = await setup();
    expect(rowCells(s.wrapper, 'cafe').at(-1)).toBe('—');
    expect(rowCells(s.wrapper, 'bakery').at(-1)).toMatch(/^Oct 13, 2026/);
  });

  it('the row’s main button is the enter arrow alone; its name and title add the business', async () => {
    const s = await setup();
    const open = s.wrapper.get('[data-testid="businesses-row-bakery-open"]');
    expect([open.text(), accessibleName(open), open.attributes('title')]).toEqual(['', 'Open: Panadería López', 'Open: Panadería López']);
  });
});
