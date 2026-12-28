// The invitation (`/invitation` from the email, `/invitations/:id` from a banner; mockups
// `invitation.html`): a centred card with every invitation waiting for the account's answer (the one
// asked for first), each with «Accept and enter» and «Decline»; none (expired, used, another email) →
// «This invitation is no longer valid», with the panel and «Create my own business»; the one accepted
// here → part of the business, with «Open».
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  IonModal: (await import('../__tests__/ion-modal-stub')).IonModalStub,
}));
vi.mock('@erplora/ui/shell', async (original) => (await import('../__tests__/module-mocks')).shellWithToastSpies(original));

import { LIVE_TIMEOUT_MS } from '../../../frontend/live-state';
import { business } from '../__tests__/businesses';
import { apiError, BYE, describeCall, enterView, errorFrame, flush, ionProps, type MountOptions, mountHubs, subId } from '../__tests__/mount-hubs';
import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import InvitationPage from './InvitationPage.vue';
import { navigation } from '../open-business';
import { toastError } from '@erplora/ui/shell';

const invitation = (id: string, name: string, extra: Record<string, unknown> = {}) => ({
  id,
  hub: { id: `h-${id}`, slug: id, name },
  role: 'hub_manager',
  role_label: 'Manager',
  invited_by: 'Carlos Ruiz',
  invited_at: null,
  expires_at: null,
  message: '',
  ...extra,
});
const ANA = invitation('m1', 'Peluquería Ana');
/** Ana's business, as the acceptance answers it. */
const JOINED = business('h-m1', 'Peluquería Ana', { role: 'hub_manager', role_label: 'Manager' });
const NORTE = invitation('m2', 'Bar Norte', { invited_by: 'Pedro Sanz', role: 'hub_employee', role_label: 'Employee' });

afterEach(() => {
  vi.restoreAllMocks();
  document.body.innerHTML = '';
  document.title = '';
});

async function setup(invitations: unknown[] | null, options: MountOptions = {}) {
  vi.spyOn(navigation, 'assign').mockImplementation(() => undefined);
  const m = await mountHubs(InvitationPage, {
    path: '/invitation',
    api: (call) => {
      const c = describeCall(call);
      if (c.path === '/api/hubs/invitations/accept') return Response.json(JOINED);
      if (c.path === '/api/hubs/businesses/open') return Response.json({ url: 'http://bakery.localhost:8000/auth/login?next=/' });
      return Response.json({});
    },
    ...options,
  });
  const call = await m.live();
  if (invitations) await m.result(call, 'hubs.invitation.list_mine', { invitations });
  const testid = (id: string) => m.wrapper.find(`[data-testid="${id}"]`);
  const title = () => m.wrapper.get('ion-card-title').text();
  /** The live list again, with these invitations waiting. */
  let rev = 1;
  const waiting = (...rows: unknown[]) => m.result(call, 'hubs.invitation.list_mine', { invitations: rows }, ++rev);
  const accept = async (id = 'm1') => {
    await testid(`invitation-${id}`).get('[data-testid="invitation-accept"]').trigger('click');
    await flush();
  };
  return { ...m, call, testid, title, waiting, accept };
}

/** The person looks at the tab again, after the business opened in a window of its own. */
async function backToTheTab(): Promise<void> {
  document.dispatchEvent(new Event('visibilitychange'));
  await flush();
}

describe('InvitationPage', () => {
  it('follows the account’s invitations and shows each one with who invites and as what', async () => {
    const s = await setup([ANA]);
    expect(s.client.stream.subscriptions('hubs.invitation.list_mine')).toHaveLength(1);
    expect(s.title()).toBe('You have been invited');
    expect(s.wrapper.get('.shell-lead').text()).toBe('Someone gave you access to their business. Accept to enter.');
    const card = s.testid('invitation-m1');
    expect(card.get('h2').text()).toBe('Peluquería Ana');
    expect(card.get('.invite-by').text()).toBe('Carlos Ruiz invites you · Manager');
    // Nobody leaves a business by themselves (no such action, as in Square or Toast): the foot says who
    // can take the access away, not a «leave» the panel does not have.
    expect(s.testid('invitation-foot').text()).toBe('The owner or an admin of the business can take this access away.');
    expect(document.title).toBe('You have been invited - ERPlora');
  });

  it('puts the invitation asked for first', async () => {
    const s = await setup([ANA, NORTE], { path: '/invitations/m2', props: { id: 'm2' } });
    expect(s.wrapper.findAll('[data-testid^="invitation-m"]').map((c) => c.get('h2').text())).toEqual(['Bar Norte', 'Peluquería Ana']);
  });

  it('«Accept and enter» accepts and enters the business', async () => {
    const s = await setup([ANA]);
    await s.testid('invitation-m1').get('[data-testid="invitation-accept"]').trigger('click');
    await flush();
    expect(s.calls().map((c) => c.path)).toEqual(['/api/hubs/invitations/accept', '/api/hubs/businesses/open']);
  });

  it('«Decline» asks first', async () => {
    const s = await setup([ANA]);
    await s.testid('invitation-m1').get('[data-testid="invitation-decline"]').trigger('click');
    await flush();
    expect(document.querySelector('[data-testid="decline-dialog"]')?.textContent).toContain('Carlos Ruiz invited you to Peluquería Ana.');
  });

  it('nothing waiting (or not the one asked for): no longer valid, the panel or one’s own business', async () => {
    const s = await setup([NORTE], { path: '/invitations/m9', props: { id: 'm9' } });
    expect(s.title()).toBe('This invitation is no longer valid');
    expect(s.wrapper.get('.shell-lead').text()).toBe('It expired or was already used.');
    expect(s.testid('invitation-expired').text()).toContain('Ask whoever invited you to send it again, to the email you sign in with: laura@example.com.');
    await s.testid('invitation-panel').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.path).toBe('/dashboard/businesses');
    await s.testid('invitation-create-own').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.path).toBe('/launch');
  });

  it('accepted here, it leaves the list and is never «no longer valid»: entering, then part of the business', async () => {
    const s = await setup([ANA]);
    await s.accept();
    await s.waiting();
    expect(s.testid('invitation-expired').exists()).toBe(false);
    expect(s.title()).toBe('You are now part of Peluquería Ana');
    const open = s.testid('launch-open');
    expect(iconAction(open.element)).toEqual(iconOnly('Opening Peluquería Ana…'));
    expect(ionProps(open, 'disabled')).toEqual({ disabled: true });

    await backToTheTab();
    expect(s.title()).toBe('You are now part of Peluquería Ana');
    expect(iconAction(s.testid('launch-open').element)).toEqual(iconOnly('Open Peluquería Ana'));
    await s.testid('launch-open').trigger('click');
    await flush();
    expect(s.calls().map((c) => c.path)).toEqual(['/api/hubs/invitations/accept', '/api/hubs/businesses/open', '/api/hubs/businesses/open']);
    expect(navigation.assign).toHaveBeenCalledTimes(2);
  });

  it('out of the list before the acceptance is answered: still entering', async () => {
    let answer!: (response: Response) => void;
    const s = await setup([ANA], { api: () => new Promise<Response>((resolve) => (answer = resolve)) });
    await s.accept();
    await s.waiting();
    expect(s.testid('invitation-expired').exists()).toBe(false);
    expect(s.title()).toBe('You have been invited');
    await backToTheTab();
    expect(ionProps(s.testid('invitation-m1').get('[data-testid="invitation-accept"]'), 'disabled')).toEqual({ disabled: true });
    answer(Response.json({ ...JOINED, can_open: false }));
    await flush();
    expect(s.router.currentRoute.value.path).toBe('/dashboard/businesses');
  });

  it('a business that does not open yet: part of it, with the way to the panel', async () => {
    const s = await setup([ANA], { api: () => Response.json({ ...JOINED, status: 'preparing', can_open: false }) });
    await s.accept();
    await s.waiting();
    expect(s.title()).toBe('You are now part of Peluquería Ana');
    expect(s.testid('launch-open').exists()).toBe(false);
    expect(s.testid('invitation-create-own').exists()).toBe(false);
    expect(s.testid('invitation-panel').exists()).toBe(true);
  });

  it('the other invitations go on waiting under the business just joined', async () => {
    const s = await setup([ANA, NORTE]);
    await s.accept();
    expect(s.testid('invitation-m1').exists()).toBe(false);
    expect(s.testid('launch-open').exists()).toBe(true);
    await backToTheTab();
    await s.waiting(NORTE);
    expect(s.title()).toBe('You are now part of Peluquería Ana');
    expect(s.testid('invitation-m2').get('h2').text()).toBe('Bar Norte');
  });

  it.each([{ path: '/invitation', props: {} }, { path: '/invitations/m2', props: { id: 'm2' } }])(
    'a second one accepted in the same tab ($path): its own card is entering, never the first business nor «no longer valid»',
    async ({ path, props }) => {
      let answer!: (response: Response) => void;
      const s = await setup([ANA, NORTE], {
        path,
        props,
        api: (call) => {
          if (describeCall(call).path === '/api/hubs/businesses/open') return Response.json({ url: 'http://bakery.localhost:8000/' });
          return new Promise<Response>((resolve) => (answer = resolve));
        },
      });
      await s.accept('m1');
      answer(Response.json(JOINED));
      await flush();
      await s.waiting(NORTE);
      await backToTheTab();

      await s.accept('m2');
      await s.waiting();
      expect(s.testid('invitation-expired').exists()).toBe(false);
      const accepting = s.testid('invitation-m2').get('[data-testid="invitation-accept"]');
      expect(ionProps(accepting, 'disabled')).toEqual({ disabled: true });
      const first = s.testid('launch-open');
      if (first.exists()) {
        expect(iconAction(first.element)).toEqual(iconOnly('Open Peluquería Ana'));
        expect(ionProps(first, 'disabled')).toEqual({ disabled: true });
      }

      answer(Response.json(business('h-m2', 'Bar Norte')));
      await flush();
      expect(s.title()).toBe('You are now part of Bar Norte');
      expect(iconAction(s.testid('launch-open').element)).toEqual(iconOnly('Opening Bar Norte…'));
    },
  );

  it('withdrawn or expired while the page is open: no longer valid', async () => {
    const s = await setup([ANA]);
    await s.waiting();
    expect(s.title()).toBe('This invitation is no longer valid');
    expect(s.testid('invitation-expired').exists()).toBe(true);
  });

  it('another invitation asked for afterwards, not waiting: no longer valid, whatever was accepted before', async () => {
    const s = await setup([ANA], { path: '/invitations/m1', props: { id: 'm1' } });
    await s.accept();
    await s.waiting();
    await backToTheTab();
    await s.wrapper.setProps({ id: 'm9' });
    expect(s.title()).toBe('This invitation is no longer valid');
  });

  it('an acceptance refused says why, and the invitation is still there to answer', async () => {
    const s = await setup([ANA], { api: () => apiError(409, 'hubs.seat_limit', 'This business has no seat left on its plan.') });
    await s.accept();
    expect(toastError).toHaveBeenCalledWith('This business has no seat left on its plan.');
    expect(s.title()).toBe('You have been invited');
    expect(ionProps(s.testid('invitation-m1').get('[data-testid="invitation-accept"]'), 'disabled')).toEqual({ disabled: false });
    await s.waiting();
    expect(s.testid('invitation-expired').exists()).toBe(true);
  });

  it('loading: a spinner; an error: why, and «Retry»', async () => {
    const s = await setup(null);
    expect(s.testid('invitation-loading').exists()).toBe(true);
    s.call.push(errorFrame(subId(s.client, 'hubs.invitation.list_mine'), 'server_error'));
    await flush();
    expect(s.testid('invitation-error').text()).toContain('We could not load your invitations.');
    expect(s.testid('invitation-retry').exists()).toBe(true);
  });

  it('the stream gone before any answer: an error with «Retry» after the time limit, never a spinner for ever', async () => {
    const s = await setup(null);
    s.call.push(BYE);
    await flush();
    expect(s.testid('invitation-loading').exists()).toBe(true);
    await s.clock.advance(LIVE_TIMEOUT_MS);
    expect(s.testid('invitation-loading').exists()).toBe(false);
    expect(s.testid('invitation-error').text()).toContain('We could not load your invitations.');
    expect(s.testid('invitation-expired').exists()).toBe(false);
    const streams = s.net.streams.length;
    await s.testid('invitation-retry').trigger('click');
    await s.clock.advance(1);
    expect(s.net.streams.length).toBeGreaterThan(streams);
  });

  it('names the tab again each time it is shown (Ionic reuses the page)', async () => {
    const s = await setup([ANA]);
    document.title = 'Other page';
    enterView(s.wrapper);
    expect(document.title).toBe('You have been invited - ERPlora');
  });

  it('speaks Spanish', async () => {
    const s = await setup([ANA], { locale: 'es' });
    expect(s.title()).toBe('Te han invitado');
    expect(s.testid('invitation-m1').get('.invite-by').text()).toBe('Te invita Carlos Ruiz · Manager');
    expect(iconAction(s.testid('invitation-m1').get('[data-testid="invitation-accept"]').element)).toEqual(iconOnly('Aceptar y entrar'));
    expect(iconAction(s.testid('invitation-m1').get('[data-testid="invitation-decline"]').element)).toEqual(iconOnly('Rechazar'));
    await s.accept();
    expect(s.title()).toBe('Ya formas parte de Peluquería Ana');
  });
});
