// Account → API keys: the live `accounts.apikey.list` in a DataTable — name, prefix (`erps_live_…`), permissions
// (the server's labels), created, last used, «Expires» (an expired key marked) — with «New key» (NewKeyModal) and
// «Revoke» on each row, confirmed naming that key. Empty, it explains what a key is for and offers to create one —
// only with a real answer of the server: a failed load (an error, or no answer in time) is said with «Retry», never
// as «no keys».
// clock: data only — no code under test compares these dates with now.
import { DataTable } from '@erplora/ui/components';
import { clearLayout, columnHeaders, layOutBox, openRow, rowCells } from '@erplora/ui/testing/data-table';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Component } from 'vue';

vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  IonModal: (await import('../__tests__/ion-modal-stub')).IonModalStub,
}));
vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import {
  accessibleName,
  type ApiCall,
  errorFrame,
  flush,
  HELLO,
  keyList,
  LIVE_TIMEOUT_MS,
  mountPanel,
  subId,
} from '../__tests__/mount-panel';
import type { ApiKeyRowOut } from '../../../frontend/sdk-types/accounts-security';
import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import ApiKeysTable from './ApiKeysTable.vue';

function key(id: string, overrides: Partial<ApiKeyRowOut> = {}): ApiKeyRowOut {
  return {
    id,
    name: 'Contabilidad',
    prefix: 'erps_live_7Kq2abcd',
    scopes: ['billing.read'],
    created_at: '2026-09-03T08:00:00Z',
    last_used_at: '2026-10-13T08:00:00Z',
    expires_at: '2026-12-02T08:00:00Z',
    expired: false,
    ...overrides,
  };
}

const ACCOUNTING = key('k1');
const ZAPIER = key('k2', { name: 'Zapier', prefix: 'erps_live_m9Xaefgh', scopes: ['hubs.read', 'hubs.write'], last_used_at: null, expires_at: null });
const OLD = key('k3', { name: 'Old export', expired: true, expires_at: '2026-09-01T08:00:00Z' });

afterEach(() => {
  clearLayout();
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

async function setup(rows: ApiKeyRowOut[] = [ACCOUNTING, ZAPIER], api: (call: ApiCall) => Response | Promise<Response> = () => Response.json(ACCOUNTING)) {
  const s = await mountPanel(ApiKeysTable, { api });
  const stream = await s.live();
  await s.result(stream, 'accounts.apikey.list', keyList(rows));
  return { ...s, stream };
}

describe('ApiKeysTable', () => {
  it('lists the keys with their prefix, permissions, dates and expiry', async () => {
    const s = await setup([ACCOUNTING, ZAPIER, OLD]);
    const text = s.wrapper.text();
    expect(text).toContain('API keys');
    expect(text).toContain('erps_live_7Kq2abcd…');
    expect(text).toContain('Invoices · read');
    expect(text).toContain('Businesses · read, Businesses · write');
    expect(text).toContain('Never');
    expect(s.q('api-key-expired')?.textContent).toContain('Expired');
    expect(text).toContain('3 keys');
    // The permissions are not cut with «…» (DataTable clips a cell's span): they may wrap.
    const scopes = s.wrapper.findAll('[data-testid="api-key-scopes"]').map((cell) => [cell.element.tagName, cell.text()]);
    expect(scopes).toContainEqual(['DIV', 'Businesses · read, Businesses · write']);
  });

  it('names each key by its first column', async () => {
    const s = await setup();
    expect(columnHeaders(s.wrapper)).toEqual(['Name', 'Prefix', 'Permissions', 'Created', 'Last used', 'Expires']);
    expect(rowCells(s.wrapper, 'k2')[0]).toBe('Zapier');
  });

  it('on a phone the table shows each key with its expiry; the rest waits under its row', async () => {
    layOutBox(356, 390);
    const s = await setup();
    expect(columnHeaders(s.wrapper)).toEqual(['Name', 'Expires']);
    expect(Object.keys(await openRow(s.wrapper, 'k1'))).toEqual(['Prefix', 'Permissions', 'Created', 'Last used']);
  });

  it('on a tablet the key keeps its prefix, how its owner tells it apart, and the creation date leaves first', async () => {
    layOutBox(788, 820);
    const s = await setup();
    expect(columnHeaders(s.wrapper)).toEqual(['Name', 'Prefix', 'Permissions', 'Last used', 'Expires']);
  });

  it('fills the page between the topbar and the tabbar: rows scroll inside, toolbar and footer stay', async () => {
    const s = await setup();
    expect((s.wrapper.findComponent(DataTable as unknown as Component).props() as Record<string, unknown>).fill).toBe(true);
  });

  it('opens «New key» with the permissions the server offers', async () => {
    const s = await setup();
    s.q('api-keys-add')?.click();
    await flush();
    expect(s.q('new-key')?.querySelector('.ion-delegate-host')).not.toBeNull();
    expect(s.q('new-key-scope-hubs.write')).not.toBeNull();
  });

  it('paints «Revoke» as its icon alone, named and titled with its key, and no «rows per page»', async () => {
    const s = await setup();
    expect(s.q('api-keys-row-k2-revoke')?.textContent?.trim()).toBe('');
    expect(s.q('api-keys-row-k2-revoke')?.getAttribute('title')).toBe('Revoke: Zapier');
    expect([accessibleName(s.q('api-keys-row-k1-revoke')), accessibleName(s.q('api-keys-row-k2-revoke'))]).toEqual([
      'Revoke: Contabilidad',
      'Revoke: Zapier',
    ]);
    expect(document.querySelector('.data-table__page-size-select')).toBeNull();
  });

  it('revokes a key after a confirmation that names it', async () => {
    const s = await setup();
    s.q('api-keys-row-k2-revoke')?.click();
    await flush();
    expect(s.q('revoke-key')?.getAttribute('aria-label')).toBe('Revoke «Zapier»');
    expect(s.q('revoke-key')?.textContent).toContain('stops working at once');
    s.q('revoke-key-submit')?.click();
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/accounts/api-keys/revoke', { id: 'k2' }]]);
    expect(toastSuccess).toHaveBeenCalledWith('Key revoked: «Zapier»');
  });

  it('keeps a refusal of the revocation in its dialog', async () => {
    const s = await setup([ZAPIER], () => Response.json({ error: { code: 'not_found', message: 'That API key does not exist.' } }, { status: 404 }));
    s.q('api-keys-row-k2-revoke')?.click();
    await flush();
    s.q('revoke-key-submit')?.click();
    await flush();
    expect(s.q('revoke-key-error')?.textContent).toContain('That API key does not exist.');
  });

  it('links to the documentation of the API, which opens beside the panel', async () => {
    const s = await setup();
    const docs = s.q('api-keys-docs');
    expect(docs?.textContent?.trim()).toBe('API documentation');
    expect([docs?.getAttribute('href'), docs?.getAttribute('target'), docs?.getAttribute('rel')]).toEqual([
      '/api/docs',
      '_blank',
      'noopener',
    ]);
  });

  it('explains an empty list and offers the first key, without the toolbar', async () => {
    const s = await setup([]);
    expect(s.q('api-keys-empty')?.textContent).toContain('You have no keys yet');
    expect(s.q('api-keys-add')).toBeNull();
    expect(iconAction(s.q('api-keys-empty-new'))).toEqual(iconOnly('New key'));
    s.q('api-keys-empty-new')?.click();
    await flush();
    expect(s.q('new-key')?.querySelector('.ion-delegate-host')).not.toBeNull();
  });

  it('says a failed load with «Retry»', async () => {
    const s = await mountPanel(ApiKeysTable);
    const stream = await s.live();
    stream.push(errorFrame(subId(s.client, 'accounts.apikey.list'), 'server_error'));
    await flush();
    expect(s.q('api-keys-retry')).not.toBeNull();
    expect(s.q('api-keys-empty')).toBeNull();
  });

  it('says a failed load, not «no keys» nor a spinner, when no answer comes in time (stream down, no network)', async () => {
    const s = await mountPanel(ApiKeysTable);
    await s.live();
    await s.clock.advance(LIVE_TIMEOUT_MS);
    expect(s.q('api-keys-retry')).not.toBeNull();
    expect(s.wrapper.text()).toContain('We could not load your API keys');
    expect(s.wrapper.text()).toContain('We could not reach ERPlora. Check your connection and try again.');
    expect(s.q('api-keys-empty')).toBeNull();
    expect(s.q('api-keys-loading')).toBeNull();
  });

  it('«Retry» opens the stream again and lists the keys when they come', async () => {
    const s = await mountPanel(ApiKeysTable);
    await s.live();
    await s.clock.advance(LIVE_TIMEOUT_MS);
    const before = s.net.streams.length;
    s.q('api-keys-retry')?.click();
    await flush();
    expect(s.net.streams.length).toBe(before + 1);
    expect(s.q('api-keys-retry')).toBeNull();
    expect(s.q('api-keys-loading')).not.toBeNull();
    const stream = s.net.lastStream();
    stream.push(HELLO);
    await s.result(stream, 'accounts.apikey.list', keyList([ACCOUNTING]));
    expect(s.q('api-keys-loading')).toBeNull();
    expect(s.wrapper.text()).toContain('erps_live_7Kq2abcd…');
  });
});
