// «Invite» (mockups `business.html` «members-invite»): a dialog with the email, the role (only those the
// account may hand out) and an optional message; `hubs.member.invite`, a toast naming who was invited.
// With every place of the plan taken it says so and does not send, save to a role that takes no place. A mistyped
// email is said under its field once the person leaves it, and on top, until it is fixed.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { h, ref } from 'vue';

vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  IonModal: (await import('../__tests__/ion-modal-stub')).IonModalStub,
}));
vi.mock('@erplora/ui/shell', async (original) => (await import('../__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import { apiError, flush, ionProps, mountHubs } from '../__tests__/mount-hubs';
import { member } from '../__tests__/members';
import InviteModal from './InviteModal.vue';

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

async function setup(api: () => Response, extra: Record<string, unknown> = {}, locale: 'en' | 'es' = 'en') {
  const open = ref(true);
  const Host = {
    render: () =>
      h(InviteModal, {
        business: { id: 'h1', name: 'Panadería López' },
        invitableRoles: ['hub_admin', 'hub_manager', 'hub_employee', 'hub_accountant'],
        freeRoles: ['hub_accountant'],
        seats: { used: 2, limit: 3 },
        freeRoleText: 'hubs.members.inviteModal.freeRole',
        ...extra,
        open: open.value,
        'onUpdate:open': (v: boolean) => (open.value = v),
      }),
  };
  const m = await mountHubs(Host, { api, locale });
  await flush();
  const q = (id: string) => document.querySelector(`[data-testid="${id}"]`) as HTMLElement & Record<string, unknown>;
  async function fire(id: string, event: string, value: string) {
    q(id).dispatchEvent(new CustomEvent(event, { detail: { value } }));
    await flush();
  }
  return { ...m, open, q, fire };
}

/** The person leaves the email field (a tab or a tap elsewhere: Ionic's `ionBlur`). */
async function leaveEmail(s: Awaited<ReturnType<typeof setup>>) {
  s.q('invite-email').dispatchEvent(new CustomEvent('ionBlur'));
  await flush();
}

/** What the email field says under it (Vue leaves `''` where an error text was) and how it is painted. */
const emailMark = (s: Awaited<ReturnType<typeof setup>>) => ({
  text: (ionProps({ element: s.q('invite-email') }, 'errorText').errorText as string | undefined) || '',
  marks: ['ion-invalid', 'ion-touched'].filter((c) => s.q('invite-email').classList.contains(c)),
});

/** The dialog once the server refused the invitation for the plan's places (someone took the last one meanwhile). */
async function refusedForSeats() {
  const s = await setup(() => apiError(409, 'hubs.seat_limit', 'This plan covers 3 people and they are all taken.'));
  await s.fire('invite-email', 'ionInput', 'a@example.com');
  s.q('invite-modal-submit').click();
  await flush();
  return s;
}

describe('InviteModal', () => {
  it('asks the email, the role among those one may hand out (employee first picked) and a message', async () => {
    const s = await setup(() => Response.json(member('jorge')));
    expect(s.q('invite-modal').getAttribute('aria-label')).toBe('Invite to Panadería López');
    expect(ionProps({ element: s.q('invite-email') }, 'type', 'mode', 'fill', 'label')).toEqual({ type: 'email', mode: 'md', fill: 'outline', label: 'Email' });
    expect(ionProps({ element: s.q('invite-role') }, 'value')).toEqual({ value: 'hub_employee' });
    expect([...s.q('invite-role').querySelectorAll('ion-select-option')].map((o) => o.textContent?.trim())).toEqual(['Admin', 'Manager', 'Employee', 'Accountant']);
    expect(ionProps({ element: s.q('invite-message') }, 'mode', 'fill')).toEqual({ mode: 'md', fill: 'outline' });
    expect(s.q('invite-modal').textContent).toContain('We send an email with the link. The invitation lasts 7 days.');
    expect(s.q('invite-seats').textContent).toBe('2 of 3 places on the plan');
    expect(s.q('invite-free-role')).toBeNull();
  });

  it('sends the invitation, says to whom, and closes', async () => {
    const s = await setup(() => Response.json(member('jorge', { email: 'jorge@example.com' })));
    await s.fire('invite-email', 'ionInput', 'jorge@example.com');
    await s.fire('invite-role', 'ionChange', 'hub_manager');
    await s.fire('invite-message', 'ionInput', 'Welcome');
    s.q('invite-modal-submit').click();
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([
      ['/api/hubs/members/invite', { hub_id: 'h1', email: 'jorge@example.com', role: 'hub_manager', message: 'Welcome' }],
    ]);
    expect(toastSuccess).toHaveBeenCalledWith('Invitation sent to jorge@example.com');
    expect(s.open.value).toBe(false);
  });

  it('«Send invitation» waits for an email that looks like one: empty or half-typed, it is off', async () => {
    const s = await setup(() => Response.json(member('jorge')));
    expect(s.q('invite-modal-submit').disabled).toBe(true);
    await s.fire('invite-email', 'ionInput', 'nope');
    expect(s.q('invite-modal-submit').disabled).toBe(true);
    await s.fire('invite-email', 'ionInput', '  jorge@example.com ');
    expect(s.q('invite-modal-submit').disabled).toBe(false);
    s.q('invite-modal-submit').click();
    await flush();
    expect(s.calls()).toHaveLength(1);
  });

  describe('a mistyped email is said under its field once the person leaves it or presses Enter, until it is fixed', () => {
    const SAID = { text: 'Enter a valid email address.', marks: ['ion-invalid', 'ion-touched'] };
    const SILENT = { text: '', marks: [] };

    it.each(['nope@x', 'nope@@x.com'])('leaving «%s» marks the field and says on top to check it; nothing is sent', async (typo) => {
      const s = await setup(() => Response.json(member('jorge')));
      await s.fire('invite-email', 'ionInput', typo);
      await leaveEmail(s);
      expect(emailMark(s)).toEqual(SAID);
      expect(s.q('invite-modal-error')?.textContent).toContain('Check the highlighted details.');
      expect(s.q('invite-modal-submit').disabled).toBe(true);
      expect(s.calls()).toEqual([]);
    });

    it('says nothing while the email is still being typed, nor for an empty field', async () => {
      const s = await setup(() => Response.json(member('jorge')));
      await s.fire('invite-email', 'ionInput', 'jorge@');
      expect(emailMark(s)).toEqual(SILENT);
      expect(s.q('invite-modal-error')).toBeNull();
      await s.fire('invite-email', 'ionInput', '');
      await leaveEmail(s);
      expect(emailMark(s)).toEqual(SILENT);
      expect(s.q('invite-modal-error')).toBeNull();
    });

    it('Enter on a mistyped email says it too, and sends nothing', async () => {
      const s = await setup(() => Response.json(member('jorge')));
      await s.fire('invite-email', 'ionInput', 'nope@x');
      s.q('invite-email').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      await flush();
      expect(emailMark(s)).toEqual(SAID);
      expect(s.q('invite-modal-error')?.textContent).toContain('Check the highlighted details.');
      expect(s.calls()).toEqual([]);
    });

    it('stays while it is still wrong and goes once the email is fixed', async () => {
      const s = await setup(() => Response.json(member('jorge')));
      await s.fire('invite-email', 'ionInput', 'nope@x');
      await leaveEmail(s);
      await s.fire('invite-email', 'ionInput', 'nope@x.co@');
      expect(emailMark(s)).toEqual(SAID);
      expect(s.q('invite-modal-error')?.textContent).toContain('Check the highlighted details.');
      await s.fire('invite-email', 'ionInput', 'nope@x.com');
      expect(emailMark(s)).toEqual(SILENT);
      expect(s.q('invite-modal-error')).toBeNull();
      expect(s.q('invite-modal-submit').disabled).toBe(false);
    });

    it('opening the dialog again starts clean', async () => {
      const s = await setup(() => Response.json(member('jorge')));
      await s.fire('invite-email', 'ionInput', 'nope@x');
      await leaveEmail(s);
      s.open.value = false;
      await flush();
      s.open.value = true;
      await flush();
      await s.fire('invite-email', 'ionInput', 'nope@x');
      expect(emailMark(s)).toEqual(SILENT);
      expect(s.q('invite-modal-error')).toBeNull();
    });

    it('speaks Spanish', async () => {
      const s = await setup(() => Response.json(member('jorge')), {}, 'es');
      await s.fire('invite-email', 'ionInput', 'nope@x');
      await leaveEmail(s);
      expect(emailMark(s).text).toBe('Introduce un correo válido.');
      expect(s.q('invite-modal-error')?.textContent).toContain('Revisa los datos marcados.');
    });
  });

  it('puts an email the server refuses on its field and keeps the dialog', async () => {
    // The client only checks the shape: the server still decides, and says why on the field.
    const s = await setup(() => apiError(422, 'invalid_payload', 'Invalid payload', { email: 'Enter a valid email address.' }));
    await s.fire('invite-email', 'ionInput', 'jorge@example.con');
    s.q('invite-modal-submit').click();
    await flush();
    expect(ionProps({ element: s.q('invite-email') }, 'errorText')).toEqual({ errorText: 'Enter a valid email address.' });
    expect(s.open.value).toBe(true);
  });

  it('says the server’s seat limit as it says it', async () => {
    const s = await refusedForSeats();
    expect(s.q('invite-modal-error').textContent).toContain('This plan covers 3 people and they are all taken.');
  });

  it('when the server says every place is taken, it says so and stops sending', async () => {
    const s = await refusedForSeats();
    expect(s.q('invite-full').textContent).toContain('The plan has no free places left');
    expect(s.q('invite-modal-submit').disabled).toBe(true);
  });

  it('a lost connection is said in the person’s language', async () => {
    const s = await setup(() => Promise.reject(new TypeError('Failed to fetch')) as never);
    await s.fire('invite-email', 'ionInput', 'a@example.com');
    s.q('invite-modal-submit').click();
    await flush();
    expect(s.q('invite-modal-error').textContent).toContain('We could not reach ERPlora. Check your connection and try again.');
  });

  it('with every place taken, says so and does not send', async () => {
    const s = await setup(() => Response.json({}), { seats: { used: 3, limit: 3 } });
    expect(s.q('invite-full').textContent).toContain('The plan has no free places left');
    expect(s.q('invite-modal-submit').disabled).toBe(true);
  });

  it('with every place taken, still sends to the accountancy firm, which takes none', async () => {
    const s = await setup(() => Response.json(member('firm', { email: 'firm@example.com', role: 'hub_accountant' })), { seats: { used: 3, limit: 3 } });
    await s.fire('invite-email', 'ionInput', 'firm@example.com');
    expect(s.q('invite-modal-submit').disabled).toBe(true);
    await s.fire('invite-role', 'ionChange', 'hub_accountant');
    expect(s.q('invite-full')).toBeNull();
    expect(s.q('invite-free-role').textContent).toBe('An accountancy firm takes no place on the plan.');
    s.q('invite-modal-submit').click();
    await flush();
    expect(s.calls().map((c) => c.body)).toEqual([{ hub_id: 'h1', email: 'firm@example.com', role: 'hub_accountant', message: '' }]);
  });

  it('after the server’s seat limit, the accountancy firm can still be sent', async () => {
    const s = await refusedForSeats();
    await s.fire('invite-role', 'ionChange', 'hub_accountant');
    expect(s.q('invite-full')).toBeNull();
    expect(s.q('invite-modal-submit').disabled).toBe(false);
  });

  it('says nothing of the plan when it invites the accountancy firm where there is none', async () => {
    const s = await setup(() => Response.json({}), { freeRoleText: null, seats: { used: 2, limit: null } });
    await s.fire('invite-role', 'ionChange', 'hub_accountant');
    expect(s.q('invite-free-role')).toBeNull();
    expect(s.q('invite-modal').textContent).not.toMatch(/plan/i);
  });

  it('says the accountancy firm takes no place, also on a plan without a cap of places', async () => {
    const s = await setup(() => Response.json({}), { seats: { used: 2, limit: null } });
    await s.fire('invite-role', 'ionChange', 'hub_accountant');
    expect(s.q('invite-free-role').textContent).toBe('An accountancy firm takes no place on the plan.');
  });
});
