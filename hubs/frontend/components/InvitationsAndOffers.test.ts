// What waits above the businesses list for the account's answer, on its own: a notice per pending invitation and
// per ownership offer. Accepting runs its command here; declining an invitation is handed to the page, which holds
// the confirmation, and declining an offer asks for its own here.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { h } from 'vue';

vi.mock('@erplora/ui/shell', async (original) => (await import('../__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import { INVITATION, OFFER } from '../__tests__/businesses';
import { apiError, flush, mountHubs } from '../__tests__/mount-hubs';
import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import InvitationsAndOffers from './InvitationsAndOffers.vue';

// The decline of an offer opens a dialog, which only presents itself in a real browser.
vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  IonModal: (await import('../__tests__/ion-modal-stub')).IonModalStub,
}));

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

const answered = (call: { url: string }) => Response.json(call.url.includes('/ownership/') ? { id: 't1', hub: OFFER.hub, status: 'accepted' } : {});
const declineDialog = () => document.querySelector<HTMLElement>('[data-testid="offer-decline-dialog"]');
const confirmDecline = () => document.querySelector<HTMLElement>('[data-testid="offer-decline-dialog-submit"]')!.click();

async function setup(invitations: unknown[], offers: unknown[], api: (call: { url: string }) => Response = answered, locale: 'en' | 'es' = 'en') {
  const declined = vi.fn();
  const Host = { render: () => h(InvitationsAndOffers, { invitations: invitations as never, offers: offers as never, onDecline: declined }) };
  const m = await mountHubs(Host, { api, locale });
  const notices = () => m.wrapper.findAll('[data-testid^="businesses-"]').map((notice) => notice.attributes('data-testid'));
  return { ...m, declined, notices };
}

describe('InvitationsAndOffers', () => {
  it('shows a notice per invitation and per offer, invitations first, and nothing without any', async () => {
    const s = await setup([INVITATION, { ...INVITATION, id: 'm2', invited_by: '' }], [OFFER]);
    expect(s.notices()).toEqual(['businesses-invitation-m1', 'businesses-invitation-m2', 'businesses-offer-t1']);
    const withoutInviter = s.wrapper.get('[data-testid="businesses-invitation-m2"]').text();
    expect([withoutInviter.includes('Pedro Sanz'), withoutInviter.includes('Employee')]).toEqual([false, true]);
    const none = await setup([], []);
    expect(none.notices()).toEqual([]);
  });

  it('each answer is its icon, named with what it does', async () => {
    const s = await setup([INVITATION], [OFFER]);
    const answers = ['invitation-accept', 'invitation-decline', 'offer-accept', 'offer-decline'];
    expect(answers.map((id) => iconAction(s.wrapper.get(`[data-testid="${id}"]`).element))).toEqual(
      ['Accept and enter', 'Decline', 'Accept the ownership', 'Decline'].map(iconOnly),
    );
  });

  it('«Decline» on an invitation hands it to the page and runs nothing', async () => {
    const s = await setup([INVITATION], []);
    await s.wrapper.get('[data-testid="invitation-decline"]').trigger('click');
    await flush();
    expect(s.declined.mock.calls).toEqual([[INVITATION]]);
    expect(s.calls()).toEqual([]);
  });

  it('accepting an ownership offer runs hubs.ownership.accept and says so', async () => {
    const s = await setup([], [OFFER]);
    await s.wrapper.get('[data-testid="offer-accept"]').trigger('click');
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/hubs/ownership/accept', { id: 't1' }]]);
    expect(toastSuccess).toHaveBeenCalledWith('You are now the owner of Bar del Mar');
  });

  // An ✕ at the end of a notice reads as closing the notice: pressed so, it must not give the business up.
  it('«Decline» on an ownership offer asks first, naming who offers what, and runs nothing', async () => {
    const s = await setup([], [OFFER]);
    await s.wrapper.get('[data-testid="offer-decline"]').trigger('click');
    await flush();
    expect(s.calls()).toEqual([]);
    expect(declineDialog()?.getAttribute('aria-label')).toBe('Decline the ownership');
    expect(declineDialog()?.textContent).toContain('pedro@example.com offers you the ownership of Bar del Mar. If you decline it, they will have to offer it again.');
    expect(toastSuccess).not.toHaveBeenCalled();
  });

  it('confirming it runs hubs.ownership.decline, says so and closes', async () => {
    const s = await setup([], [OFFER], answered, 'es');
    await s.wrapper.get('[data-testid="offer-decline"]').trigger('click');
    await flush();
    expect(declineDialog()?.textContent).toContain('pedro@example.com te ofrece la propiedad de Bar del Mar. Si la rechazas, tendrá que ofrecértela otra vez.');
    confirmDecline();
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/hubs/ownership/decline', { id: 't1' }]]);
    expect(toastSuccess).toHaveBeenCalledWith('Oferta rechazada');
    expect(declineDialog()?.querySelector('.ion-delegate-host') ?? null).toBeNull();
  });

  it('a refusal to decline stays in the dialog', async () => {
    const s = await setup([], [OFFER], () => apiError(409, 'hubs.transfer_already_answered', 'This transfer was already answered.'));
    await s.wrapper.get('[data-testid="offer-decline"]').trigger('click');
    await flush();
    confirmDecline();
    await flush();
    expect(declineDialog()?.textContent).toContain('This transfer was already answered.');
    expect(toastSuccess).not.toHaveBeenCalled();
  });
});
