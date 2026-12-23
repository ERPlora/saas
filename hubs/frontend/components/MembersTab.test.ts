// The Members of a business: the live
// `hubs.member.list` in a server-side DataTable with name, email, role, status and
// last access; per row ONLY the actions the server computed (`actions`): a member's «Change role» and «Remove», an
// invitation's «Resend» and «Cancel invitation», and the rest in «⋮»; «Invite» when the
// account may invite; the places of the plan, a pending ownership offer with «Withdraw», and what
// each role may do.
// clock: data only — no code under test compares these dates with now.
import { DataTable, type DataTableColumn } from '@erplora/ui/components';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Component } from 'vue';

vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  IonModal: (await import('../__tests__/ion-modal-stub')).IonModalStub,
}));
vi.mock('@erplora/ui/shell', async (original) => (await import('../__tests__/module-mocks')).shellWithToastSpies(original));

import { toastError, toastSuccess } from '@erplora/ui/shell';

import { LIVE_TIMEOUT_MS } from '../../../frontend/live-state';
import { accessibleName, apiError, BYE, closeRowMenu, describeCall, errorFrame, flush, mountHubs, subId } from '../__tests__/mount-hubs';
import { member } from '../__tests__/members';
import InviteModal from './InviteModal.vue';
import MembersTab from './MembersTab.vue';
import TransferDialog from './TransferDialog.vue';
import { downloadedCells, downloadedFields, shownStatuses } from '../../../frontend/__tests__/list-download';

// The DataTable's test helpers: its columns, a row's cells and a row's actions wherever they are.
import { clearLayout, columnHeaders, layOutBox, listQueryOf, offeredRowActions, openRow, rowCells } from '@erplora/ui/testing/data-table';
import { WINDOWS_TO_150 } from '../../../frontend/__tests__/list-windows';

const BUSINESS = {
  id: 'h1',
  name: 'Panadería López',
  is_platform: false,
  status: 'active',
  pending_transfer: null,
  can: { open: true, manage_members: true, manage_settings: true, manage_billing: true, transfer: true, delete: true },
};
const ROWS = [
  member('laura', { name: 'Laura Martín', role: 'hub_owner', role_label: 'Owner', is_me: true, actions: [], assignable_roles: [], last_opened_at: '2026-10-13T09:00:00Z' }),
  member('carlos', { name: 'Carlos Ruiz', role: 'hub_admin', role_label: 'Admin', actions: ['change_role', 'remove', 'transfer'] }),
  member('jorge', {
    name: 'jorge@example.com',
    email: 'jorge@example.com',
    status: 'pending',
    status_label: 'Pending',
    joined_at: null,
    accepted_at: null,
    invited_at: '2026-10-11T10:00:00Z',
    actions: ['change_role', 'resend', 'cancel'],
  }),
];
const page = (rows = ROWS, extra: Record<string, unknown> = {}) => ({
  rows,
  total: rows.length,
  limit: 50,
  offset: 0,
  seats: { used: 3, limit: 5 },
  free_roles: ['hub_accountant'],
  invitable_roles: ['hub_admin', 'hub_manager', 'hub_employee', 'hub_accountant'],
  ...extra,
});

afterEach(() => {
  clearLayout();
  vi.mocked(toastSuccess).mockClear();
  vi.mocked(toastError).mockClear();
  document.body.innerHTML = '';
});

async function setup(business: Record<string, unknown> = {}, api: (c: ReturnType<typeof describeCall>) => Response = () => Response.json({})) {
  const m = await mountHubs(MembersTab, { props: { id: 'h1', business: { ...BUSINESS, ...business } }, api: (call) => api(describeCall(call)) });
  const call = await m.live();
  const table = () => m.wrapper.findComponent(DataTable as unknown as Component);
  const prop = <T = unknown>(name: string) => (table().props() as Record<string, unknown>)[name] as T;
  const testid = (id: string) => m.wrapper.find(`[data-testid="${id}"]`);
  const q = (id: string) => document.querySelector(`[data-testid="${id}"]`) as HTMLElement | null;
  const actionsOf = (id: string) =>
    m.wrapper.findAll(`[data-testid^="members-row-${id}-"]`).map((b) => b.attributes('data-testid')!.slice(`members-row-${id}-`.length));
  return { ...m, call, table, prop, testid, q, actionsOf, show: (result: unknown, rev?: number) => m.result(call, 'hubs.member.list', result, rev) };
}

describe('MembersTab: before the business answers', () => {
  it('asks for the list with the business’s id alone, so it rides the page’s first stream', async () => {
    const m = await mountHubs(MembersTab, { props: { id: 'h1' } });
    const call = await m.live();
    expect(call.subs.map((sub) => [sub.op, sub.params])).toEqual([['hubs.member.list', { hub_id: 'h1', limit: 50, offset: 0 }]]);
  });

  it('shows nothing until the business is there (its offer and its dialogs need it); then the list as it came', async () => {
    const m = await mountHubs(MembersTab, { props: { id: 'h1' } });
    const call = await m.live();
    await m.result(call, 'hubs.member.list', page());
    expect(m.wrapper.find('.members-stack').exists()).toBe(false);
    await m.wrapper.setProps({ business: BUSINESS });
    expect(m.wrapper.findAll('[data-testid="members-row"]')).toHaveLength(3);
    expect(m.net.streams).toHaveLength(1);
  });
});

describe('MembersTab: the list', () => {
  it('follows hubs.member.list of the business in a server-side table titled «Team»', async () => {
    const s = await setup();
    expect(s.client.stream.subscriptions('hubs.member.list').map((sub) => sub.params)).toEqual([{ hub_id: 'h1', limit: 50, offset: 0 }]);
    await s.show(page());
    // The list counts the invited too: its count is of the people of the team, not of members («Members 5» with 4
    // members and 1 invitation).
    expect(s.table().props()).toMatchObject({ serverSide: true, title: 'Team', total: 3, addable: true, testid: 'members' });
    expect(s.prop<(count: number) => string>('entityLabel')).toEqual({ one: 'person', many: 'people' });
    expect(columnHeaders(s.wrapper)).toEqual(['Name', 'Email', 'Role', 'Status', 'Last access']);
  });

  it('on a phone the table shows each person with their status; the rest waits under the row', async () => {
    layOutBox(356, 390);
    const s = await setup();
    await s.show(page());
    expect(columnHeaders(s.wrapper)).toEqual(['Name', 'Status']);
    expect(Object.keys(await openRow(s.wrapper, 'laura'))).toEqual(['Email', 'Role', 'Last access']);
  });

  it('marks the account’s own row, paints the statuses, and the invitation’s date', async () => {
    const s = await setup();
    await s.show(page());
    const rows = s.wrapper.findAll('[data-testid="members-row"]');
    expect(rows[0].get('[data-testid="member-you"]').text()).toBe('You');
    expect(rows[1].find('[data-testid="member-you"]').exists()).toBe(false);
    expect(rows.map((r) => r.get('.status-pill').text())).toEqual(['Active', 'Active', 'Pending']);
    expect(rows[2].get('[data-testid="member-last"]').text()).toMatch(/^Invited on Oct 11, 2026/);
    // Not the span DataTable clips with «…»: the date may take a second line.
    expect(rows[2].get('[data-testid="member-last"]').element.tagName).toBe('DIV');
  });

  it('gives the table its actions (an invitation’s own two first, «Transfer ownership» only in «⋮») and its columns', async () => {
    const s = await setup();
    await s.show(page());
    expect(s.prop<Array<Record<string, unknown>>>('actions').map((a) => [a.id, !!a.menuOnly])).toEqual([
      ['resend', false],
      ['cancel', false],
      ['change_role', false],
      ['remove', false],
      ['transfer', true],
    ]);
    // Each person is named by the first column, «You» on the account's own.
    expect(['laura', 'jorge'].map((id) => rowCells(s.wrapper, id)[0])).toEqual(['Laura MartínYou', 'jorge@example.com']);
    expect(s.prop('entityLabel')).toEqual({ one: 'person', many: 'people' });
    expect(s.wrapper.find('.row-action').exists()).toBe(false);
  });

  it('offers only the actions the server computed: a member «Change role» and «Remove», an invitation «Resend» and «Cancel invitation», the rest in «⋮»', async () => {
    const s = await setup();
    await s.show(page());
    expect(offeredRowActions(s.wrapper, 'laura')).toEqual([]);
    expect(offeredRowActions(s.wrapper, 'carlos')).toEqual(['change_role', 'remove', 'transfer']);
    expect(offeredRowActions(s.wrapper, 'jorge')).toEqual(['resend', 'cancel', 'change_role']);
    expect(s.actionsOf('laura')).toEqual([]);
    expect(s.actionsOf('carlos')).toEqual(['change_role', 'remove', 'menu']);
    expect(s.actionsOf('jorge')).toEqual(['resend', 'cancel', 'menu']);
    await s.testid('members-row-carlos-menu').trigger('click');
    await flush();
    expect(s.wrapper.find('[data-testid="members-row-carlos-transfer"]').element.tagName).toBe('ION-ITEM');
    expect(s.wrapper.find('[data-testid="members-row-carlos-transfer"]').text()).toBe('Transfer ownership');
  });

  it('without the right to invite (no invitable roles) there is no «Invite»', async () => {
    const s = await setup();
    await s.show(page(ROWS, { invitable_roles: [] }));
    expect(s.prop('addable')).toBe(false);
  });

  it('says the places of the plan, and what each role may do', async () => {
    const s = await setup();
    await s.show(page());
    expect(s.testid('members-seats').text()).toBe('3 of 5 places on the plan');
    expect(s.testid('members-roles').text()).toContain('What can each one do?');
    expect(s.testid('members-roles').text()).toContain('Owner: everything, also the plan, transferring and deleting the business.');
    expect(s.testid('members-roles').text()).toContain('Accountant: the accountancy firm that keeps the books.');
    expect(s.testid('members-roles').text()).toContain('it takes no place on the plan.');
  });

  it('says what each role may do in ERPlora’s own business, which has no plan and is never deleted', async () => {
    const s = await setup({ is_platform: true });
    await s.show(page(ROWS, { seats: { used: 2, limit: null } }));
    expect(s.wrapper.findAll('.roles-line').map((line) => line.text())).toEqual([
      'Owner: everything, also transferring the business.',
      'Admin: the team, the modules and the settings.',
      'Manager and employee: they work inside the business. Employees who only use a PIN at the till are managed inside the business.',
      'Accountant: the accountancy firm that keeps the books. It only reads sales and invoices, with their taxes, and downloads the invoices.',
    ]);
    expect(s.testid('members-seats').exists()).toBe(false);
  });

  it.each([
    [false, 'hubs.members.inviteModal.freeRole', 'hubs.members.transfer.consequenceBilling'],
    [true, null, null],
  ])('its dialogs speak of the plan only where there is one (is_platform: %s)', async (is_platform, freeRole, billing) => {
    const s = await setup({ is_platform });
    await s.show(page());
    expect(s.wrapper.findComponent(InviteModal).props('freeRoleText')).toBe(freeRole);
    expect(s.wrapper.findComponent(TransferDialog).props('billingText')).toBe(billing);
  });

  it('an error is the table’s, with «Retry»', async () => {
    const s = await setup();
    s.call.push(errorFrame(subId(s.client, 'hubs.member.list'), 'server_error'));
    await flush();
    expect(s.prop('error')).toBe('msg server_error');
    expect(s.prop<Record<string, string>>('labels').loadError).toBe('We could not load the members');
  });
});

describe('MembersTab: a clean page', () => {
  it('the stream gone before any answer: loading, then the table’s error with «Retry», never an empty list', async () => {
    const s = await setup();
    s.call.push(BYE);
    await flush();
    expect(s.prop('loading')).toBe(true);
    await s.clock.advance(LIVE_TIMEOUT_MS);
    expect(s.prop('loading')).toBe(false);
    expect(s.prop('error')).toBe('Check your connection and try again.');
    const streams = s.net.streams.length;
    s.table().vm.$emit('retry');
    await s.clock.advance(1);
    expect(s.net.streams.length).toBeGreaterThan(streams);
    expect(s.prop('loading')).toBe(true);
  });

  it('the list fills its section: a `.panel-fill` stack that grows in the page, the table with `fill`', async () => {
    const s = await setup();
    await s.show(page());
    expect(s.prop('fill')).toBe(true);
    expect(s.wrapper.element.classList.contains('panel-fill')).toBe(true);
    expect(s.table().element.parentElement).toBe(s.wrapper.element);
  });

  it('asks for rows per page only when there are more members than the shortest page', async () => {
    const s = await setup();
    await s.show(page());
    expect(s.prop('pageSizeChooser')).toBe(false);
    await s.show(page(ROWS, { total: 11 }), 2);
    expect(s.prop('pageSizeChooser')).toBe(true);
  });

  it('sorts by every column on the server: a header asks again from the first page', async () => {
    const s = await setup();
    await s.show(page());
    const sortable = s.prop<Array<{ key: string; sortable?: boolean }>>('columns').filter((c) => c.sortable).map((c) => c.key);
    expect(sortable).toEqual(['name', 'email', 'role', 'status', 'last_opened_at']);

    s.table().vm.$emit('sortChange', { sort: 'role', dir: 'asc' });
    await flush();

    const params = s.client.stream.subscriptions('hubs.member.list').map((sub) => sub.params);
    expect(params.at(-1)).toEqual({ hub_id: 'h1', limit: 50, offset: 0, sort: 'role' });
    expect([s.prop('sort'), s.prop('sortDir')]).toEqual(['role', 'asc']);
  });

  it('on a phone the end of the scroll keeps growing past the server’s 100 rows, another live window from the 100th', async () => {
    const s = await setup();
    await s.show(page(ROWS, { total: 260 }));
    for (let n = 0; n < 2; n += 1) s.table().vm.$emit('loadMore');
    await flush();
    expect(s.client.stream.subscriptions('hubs.member.list').map((sub) => sub.params)).toEqual(WINDOWS_TO_150.map((window) => ({ hub_id: 'h1', ...window })));
  });

  it('«Download» takes the whole team of the business, its role and its status in words', async () => {
    const s = await setup();
    await s.show(page());
    expect(listQueryOf(s.wrapper)).toEqual({ operation: 'hubs.member.list', params: { hub_id: 'h1' } });
    expect(downloadedFields(s.prop('columns'))).toEqual(['name', 'email', 'role_label', 'status_label', 'last_opened_at']);
  });

  it('each status says the words its download writes, whatever the server says', async () => {
    const s = await setup();
    const rows = ROWS.map((row) => ({ ...row, status_label: `${row.status_label} (server)` }));
    await s.show(page(rows));
    const status = s.prop<DataTableColumn[]>('columns').find((column) => column.key === 'status')!;
    expect(shownStatuses(s.wrapper)).toEqual(downloadedCells(status, rows));
  });
});

describe('MembersTab: actions', () => {
  it('every row action tells a screen reader whom it affects, its short words first, also inside «⋮»', async () => {
    const s = await setup();
    await s.show(page());
    const label = (id: string) => accessibleName(s.testid(id));
    expect(label('members-row-carlos-change_role')).toBe('Change role: Carlos Ruiz');
    expect(s.testid('members-row-carlos-change_role').attributes('title')).toBe('Change role: Carlos Ruiz');
    expect(label('members-row-carlos-remove')).toBe('Remove: Carlos Ruiz');
    expect(label('members-row-jorge-resend')).toBe('Resend: jorge@example.com');
    expect(label('members-row-jorge-cancel')).toBe('Cancel invitation: jorge@example.com');
    const inMenu: string[][] = [];
    for (const [row, action] of [['carlos', 'transfer'], ['jorge', 'change_role']]) {
      await s.testid(`members-row-${row}-menu`).trigger('click');
      await flush();
      const item = s.testid(`members-row-${row}-${action}`);
      inMenu.push([item.text(), label(`members-row-${row}-${action}`) ?? '']);
      await closeRowMenu(s.wrapper);
    }
    expect(inMenu).toEqual([
      ['Transfer ownership', 'Transfer ownership: Carlos Ruiz'],
      ['Change role', 'Change role: jorge@example.com'],
    ]);
  });

  it('a lost connection on «Resend» is said in the person’s language', async () => {
    const s = await setup({}, () => Promise.reject(new TypeError('Failed to fetch')) as never);
    await s.show(page());
    await s.testid('members-row-jorge-resend').trigger('click');
    await flush();
    expect(toastError).toHaveBeenCalledWith('We could not reach ERPlora. Check your connection and try again.');
  });

  it('«Invite» opens the invitation dialog', async () => {
    const s = await setup();
    await s.show(page());
    await s.testid('members-add').trigger('click');
    await flush();
    expect(s.q('invite-modal')?.getAttribute('aria-label')).toBe('Invite to Panadería López');
    expect(s.wrapper.findComponent(InviteModal).props('freeRoles')).toEqual(['hub_accountant']);
  });

  it('«Change role», «Remove», «Cancel invitation» and «Transfer ownership» open their dialogs', async () => {
    const s = await setup();
    await s.show(page());
    await s.testid('members-row-carlos-change_role').trigger('click');
    await flush();
    expect(s.q('role-modal')?.getAttribute('aria-label')).toBe('Change the role of Carlos Ruiz');
    await s.testid('members-row-carlos-remove').trigger('click');
    await flush();
    expect(s.q('remove-dialog')?.getAttribute('aria-label')).toBe('Remove Carlos Ruiz');
    await s.testid('members-row-jorge-cancel').trigger('click');
    await flush();
    expect(s.q('remove-dialog')?.getAttribute('aria-label')).toBe('Cancel the invitation');
    await s.testid('members-row-carlos-menu').trigger('click');
    await flush();
    await s.testid('members-row-carlos-transfer').trigger('click');
    await flush();
    expect(s.q('transfer-dialog')?.getAttribute('aria-label')).toBe('Transfer Panadería López');
  });

  it('«Resend» sends the invitation again and says to whom', async () => {
    const s = await setup({}, (c) => (c.path === '/api/hubs/members/resend' ? Response.json(ROWS[2]) : Response.json({})));
    await s.show(page());
    await s.testid('members-row-jorge-resend').trigger('click');
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/hubs/members/resend', { id: 'jorge' }]]);
    expect(toastSuccess).toHaveBeenCalledWith('Invitation sent again to jorge@example.com');
  });

  it('a refused «Resend» is said', async () => {
    const s = await setup({}, () => apiError(409, 'hubs.business_deleted', 'This business was deleted.'));
    await s.show(page());
    await s.testid('members-row-jorge-resend').trigger('click');
    await flush();
    expect(toastError).toHaveBeenCalledWith('This business was deleted.');
  });

  it('a pending ownership offer is said, and the owner withdraws it', async () => {
    const s = await setup(
      { pending_transfer: { id: 't1', to_email: 'carlos@example.com', expires_at: '2026-10-20T10:00:00Z' } },
      (c) => (c.path === '/api/hubs/ownership/cancel' ? Response.json({ id: 't1', status: 'cancelled' }) : Response.json({})),
    );
    await s.show(page());
    expect(s.testid('members-transfer').text()).toContain('Ownership offered to carlos@example.com');
    await s.testid('members-transfer-cancel').trigger('click');
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/hubs/ownership/cancel', { id: 't1' }]]);
    expect(toastSuccess).toHaveBeenCalledWith('Offer withdrawn');
  });

  it('speaks Spanish', async () => {
    const s = await mountHubs(MembersTab, { props: { id: 'h1', business: BUSINESS }, locale: 'es' });
    const call = await s.live();
    await s.result(call, 'hubs.member.list', page());
    expect(accessibleName(s.wrapper.get('[data-testid="members-row-carlos-change_role"]'))).toBe('Cambiar rol: Carlos Ruiz');
    expect(s.wrapper.find('[data-testid="members-seats"]').text()).toBe('3 de 5 plazas del plan');
  });
});
