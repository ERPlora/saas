// The entry (`/launch`) and the invitations that wait for the account: every one is told, above the businesses or,
// without any business, as the card itself; and answering one, or losing it with the page open, leaves the others.
// clock: data only — no code under test compares these dates with now.
import { describe, expect, it, vi } from 'vitest';

import { toastError } from '@erplora/ui/shell';

import { business } from '../__tests__/businesses';
import { INVITATION, OPENED, page, setUpLaunchPage, showing } from '../__tests__/launch-page';
import { apiError, describeCall, flush, type MountOptions } from '../__tests__/mount-hubs';

vi.mock('@erplora/ui/shell', async (original) => (await import('../__tests__/module-mocks')).shellWithToastSpies(original));

setUpLaunchPage();

// Declining asks in a dialog, which only presents itself in a real browser.
vi.mock('@ionic/vue', async (original) => (await import('../__tests__/module-mocks')).ionicWithModalStub(original));

const NAMES = ['Peluquería Ana', 'Bar Norte', 'Café Central', 'Frutería Sol', 'Taller Ruiz'];
const invitations = (count: number) =>
  NAMES.slice(0, count).map((name, index) => ({ ...INVITATION, id: `m${index + 1}`, hub: { id: `h${index + 1}`, slug: `h${index + 1}`, name } }));
const BAKERY = business('bakery', 'Panadería López');
const SALON = business('salon', 'Salón Aurora');

type Shown = Awaited<ReturnType<typeof showing>>;
/** What a notice says, its parts one after another. */
function said(notice: Element): string {
  const parts: string[] = [];
  const walker = document.createTreeWalker(notice, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) parts.push(walker.currentNode.textContent?.trim() ?? '');
  return parts.filter(Boolean).join(' ');
}
const notices = (s: Shown) => s.wrapper.findAll('[data-testid="launch-invitation"]').map((notice) => said(notice.element));
const toAnswer = (s: Shown) => s.wrapper.findAll('[data-testid^="businesses-invitation-"]').map((card) => card.attributes('data-testid'));
const press = async (s: Shown, card: string, answer: string) => {
  await s.wrapper.get(`[data-testid="${card}"] [data-testid="${answer}"]`).trigger('click');
  await flush();
};

describe('LaunchPage: invitations above the businesses', () => {
  it('none: no notice', async () => {
    const s = await showing(page([BAKERY]));
    expect(notices(s)).toEqual([]);
  });

  it('one: names its business and leads to it', async () => {
    const s = await showing(page([BAKERY], invitations(1)));
    expect(notices(s)).toEqual(['You have been invited to Peluquería Ana See the invitation']);
    await s.testid('launch-invitation-open').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.path).toBe('/invitations/m1');
  });

  it.each([
    ['en', 2, 'You have 2 invitations Peluquería Ana and Bar Norte See the invitations'],
    ['es', 2, 'Tienes 2 invitaciones Peluquería Ana y Bar Norte Ver las invitaciones'],
    ['en', 5, 'You have 5 invitations Peluquería Ana, Bar Norte, Café Central, Frutería Sol, and Taller Ruiz See the invitations'],
    ['es', 5, 'Tienes 5 invitaciones Peluquería Ana, Bar Norte, Café Central, Frutería Sol y Taller Ruiz Ver las invitaciones'],
  ] as const)('in %s, %i: one notice counts them, names every business and leads to all of them', async (locale, count, text) => {
    const s = await showing(page([BAKERY, SALON], invitations(count)), { locale });
    expect(notices(s)).toEqual([text]);
    await s.testid('launch-invitation-open').trigger('click');
    await flush();
    expect(s.router.currentRoute.value.path).toBe('/invitation');
  });

  it('one answered, expired or withdrawn with the page open: the other stays, then none', async () => {
    const [first, second] = invitations(2);
    const s = await showing(page([BAKERY], [first, second]));
    await s.result(s.call, 'hubs.business.list', page([BAKERY], [second]), 2);
    expect(notices(s)).toEqual(['You have been invited to Bar Norte See the invitation']);
    await s.result(s.call, 'hubs.business.list', page([BAKERY]), 3);
    expect(notices(s)).toEqual([]);
  });
});

describe('LaunchPage: several invitations, without a business of one’s own', () => {
  const invited = (count: number, options: MountOptions = {}) => showing(page([], invitations(count)), options);

  it.each([
    ['en', 2, 'You have been invited', 'Someone gave you access to their business. Accept to enter.'],
    ['es', 5, 'Te han invitado', 'Alguien te ha dado acceso a su negocio. Acepta para entrar.'],
  ] as const)('in %s, %i: the card is all of them, each with its answers, or one’s own business', async (locale, count, title, lead) => {
    const s = await invited(count, { locale });
    expect([s.title(), s.wrapper.get('.shell-lead').text()]).toEqual([title, lead]);
    expect(toAnswer(s)).toEqual(invitations(count).map(({ id }) => `businesses-invitation-${id}`));
    expect(s.testid('launch-accept').exists()).toBe(false);
    await s.testid('launch-create-own').trigger('click');
    await flush();
    expect(s.testid('create-name').exists()).toBe(true);
  });

  it('accepting the second enters its business, and the first still waits above it', async () => {
    const [first, second] = invitations(2);
    const s = await invited(2, {
      api: (call) => {
        const { path } = describeCall(call);
        if (path === '/api/hubs/invitations/accept') return Response.json({ ...second.hub, can_open: true });
        return Response.json(path === '/api/hubs/businesses/open' ? OPENED : {});
      },
    });
    await press(s, 'businesses-invitation-m2', 'invitation-accept');
    expect(s.calls().find((c) => c.path === '/api/hubs/invitations/accept')?.body).toEqual({ id: 'm2' });
    expect(s.opened()).toEqual([{ id: 'h2', next: '/' }]);
    await s.result(s.call, 'hubs.business.list', page([business('h2', 'Bar Norte')], [first]), 2);
    expect(notices(s)).toEqual(['You have been invited to Peluquería Ana See the invitation']);
  });

  it('declining the second asks naming it, and the first becomes the card', async () => {
    const [first] = invitations(2);
    const s = await invited(2);
    await press(s, 'businesses-invitation-m2', 'invitation-decline');
    expect(document.querySelector('[data-testid="decline-dialog"]')?.textContent).toContain('Carlos Ruiz invited you to Bar Norte.');
    document.querySelector<HTMLElement>('[data-testid="decline-dialog-submit"]')!.click();
    await flush();
    expect(s.calls().find((c) => c.path === '/api/hubs/invitations/decline')?.body).toEqual({ id: 'm2' });
    await s.result(s.call, 'hubs.business.list', page([], [first]), 2);
    expect(s.title()).toBe('You have been invited to Peluquería Ana');
    expect(s.testid('launch-accept').exists()).toBe(true);
  });

  it('one that expired meanwhile says so, and the other can still be answered', async () => {
    const s = await invited(2, { api: () => apiError(409, 'hubs.invitation_expired', 'This invitation expired.') });
    await press(s, 'businesses-invitation-m1', 'invitation-accept');
    expect(vi.mocked(toastError).mock.calls).toEqual([['This invitation expired.']]);
    const other = s.wrapper.get('[data-testid="businesses-invitation-m2"] [data-testid="invitation-accept"]');
    expect((other.element as HTMLElement & { disabled?: boolean }).disabled).toBe(false);
  });
});
