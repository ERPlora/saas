// The change of the sign-in email (accounts/README.md, «Correo por código propio»), in two steps of one dialog:
// the new address (`accounts.email.change`, which asks for a recent sign-in when it is another address), then the
// 6-digit code mailed to it, typed in this same session (`accounts.email.verify`). A wrong code is no error: the
// dialog says how many tries are left; with none, it asks for a new code. Proving the account's own address goes
// straight to the code.
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  IonModal: (await import('../__tests__/ion-modal-stub')).IonModalStub,
}));
vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import { fakeAllauth, ok } from '../__tests__/allauth-server';
import {
  type ApiCall,
  apiError,
  describeCall,
  fieldErrorText,
  fieldMarks,
  flush,
  ionProps,
  leaveField,
  mountDialog,
  profile,
  reauthRequired,
  typeInto,
} from '../__tests__/mount-panel';
import type { ProfileOut } from '../../../frontend/sdk-types/accounts';
import { onSessionChanged } from '../../../frontend/session-changed';
import EmailChangeFlow from './EmailChangeFlow.vue';

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
});

type Mode = 'change' | 'verify' | 'resume';

async function setup(
  api: (call: ApiCall) => Response | Promise<Response>,
  mode: Mode = 'change',
  me: ProfileOut = profile(),
  locale: 'en' | 'es' = 'en',
) {
  return mountDialog(EmailChangeFlow, { profile: me, mode }, { api, locale });
}

const verified = (email: string) => Response.json({ verified: true, attempts_left: 2, profile: profile({ email }) });

describe('EmailChangeFlow', () => {
  it('asks for the new address, then sends the code there and asks for it', async () => {
    const s = await setup(() => Response.json(profile({ pending_email: 'laura@new.example' })));
    expect(s.q('email-change')?.getAttribute('aria-label')).toBe('Change your email');
    expect(ionProps(s.q('email-change-address'), 'type', 'mode', 'fill', 'autocomplete')).toEqual({
      type: 'email',
      mode: 'md',
      fill: 'outline',
      autocomplete: 'email',
    });
    expect(ionProps(s.q('email-change-submit'), 'disabled')).toEqual({ disabled: true });
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    s.q('email-change-submit')?.click();
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/accounts/email/change', { email: 'laura@new.example' }]]);
    expect(s.q('email-change')?.getAttribute('aria-label')).toBe('Enter the code');
    expect(s.q('email-change')?.textContent).toContain('laura@new.example');
    expect(s.q('code')).not.toBeNull();
  });

  it('«Send code» waits for an address that looks like one, so nothing (not even «Confirm it’s you») opens on a typo', async () => {
    const s = await setup(() => reauthRequired());
    await typeInto(s.q('email-change-address'), 'no-es-un-correo');
    expect(ionProps(s.q('email-change-submit'), 'disabled')).toEqual({ disabled: true });
    s.q('email-change-submit')?.click();
    await flush();
    expect(s.calls()).toEqual([]);
    expect(s.q('reauth-modal')?.querySelector('.ion-delegate-host') ?? null).toBeNull();
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    expect(ionProps(s.q('email-change-submit'), 'disabled')).toEqual({ disabled: false });
  });

  describe('a mistyped address is said under its field once the person leaves it or presses Enter, until it is fixed (saas#801)', () => {
    async function pressEnter(el: Element | null): Promise<void> {
      if (!el) throw new Error('no field');
      el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      await flush();
    }

    it.each(['nope@x', 'nope@@x.com'])('leaving «%s» marks the field and says on top to check it; nothing is sent', async (typo) => {
      const s = await setup(() => reauthRequired());
      await typeInto(s.q('email-change-address'), typo);
      await leaveField(s.q('email-change-address'));
      expect(fieldErrorText(s.q('email-change-address'))).toBe('Enter a valid email address.');
      expect(fieldMarks(s.q('email-change-address'))).toEqual(['ion-invalid', 'ion-touched']);
      expect(s.q('email-change-error')?.textContent).toContain('Check the highlighted details.');
      expect(ionProps(s.q('email-change-submit'), 'disabled')).toEqual({ disabled: true });
      expect(s.calls()).toEqual([]);
    });

    it('says nothing while the address is still being typed, nor for an empty field', async () => {
      const s = await setup(() => Response.json(profile()));
      await typeInto(s.q('email-change-address'), 'laura@');
      expect(fieldErrorText(s.q('email-change-address'))).toBe('');
      expect(fieldMarks(s.q('email-change-address'))).toEqual([]);
      expect(s.q('email-change-error')).toBeNull();
      await typeInto(s.q('email-change-address'), '');
      await leaveField(s.q('email-change-address'));
      expect(fieldErrorText(s.q('email-change-address'))).toBe('');
      expect(s.q('email-change-error')).toBeNull();
    });

    it('Enter on a mistyped address says it too, and sends nothing', async () => {
      const s = await setup(() => reauthRequired());
      await typeInto(s.q('email-change-address'), 'nope@x');
      await pressEnter(s.q('email-change-address'));
      expect(fieldErrorText(s.q('email-change-address'))).toBe('Enter a valid email address.');
      expect(s.q('email-change-error')?.textContent).toContain('Check the highlighted details.');
      expect(s.calls()).toEqual([]);
    });

    it('stays while it is still wrong and goes once the address is fixed', async () => {
      const s = await setup(() => Response.json(profile()));
      await typeInto(s.q('email-change-address'), 'nope@x');
      await leaveField(s.q('email-change-address'));
      await typeInto(s.q('email-change-address'), 'nope@x.c');
      await typeInto(s.q('email-change-address'), 'nope@x.co@');
      expect(fieldErrorText(s.q('email-change-address'))).toBe('Enter a valid email address.');
      expect(s.q('email-change-error')?.textContent).toContain('Check the highlighted details.');
      await typeInto(s.q('email-change-address'), 'nope@x.com');
      expect(fieldErrorText(s.q('email-change-address'))).toBe('');
      expect(fieldMarks(s.q('email-change-address'))).toEqual([]);
      expect(s.q('email-change-error')).toBeNull();
      expect(ionProps(s.q('email-change-submit'), 'disabled')).toEqual({ disabled: false });
    });

    it('opening the dialog again starts clean', async () => {
      const s = await setup(() => Response.json(profile()));
      await typeInto(s.q('email-change-address'), 'nope@x');
      await leaveField(s.q('email-change-address'));
      s.open.value = false;
      await flush();
      s.open.value = true;
      await flush();
      await typeInto(s.q('email-change-address'), 'nope@x');
      expect(fieldErrorText(s.q('email-change-address'))).toBe('');
      expect(s.q('email-change-error')).toBeNull();
    });

    it('speaks Spanish', async () => {
      const s = await setup(() => Response.json(profile()), 'change', profile(), 'es');
      await typeInto(s.q('email-change-address'), 'nope@x');
      await leaveField(s.q('email-change-address'));
      expect(fieldErrorText(s.q('email-change-address'))).toBe('Introduce un correo válido.');
      expect(s.q('email-change-error')?.textContent).toContain('Revisa los datos marcados.');
    });
  });

  it('confirms it’s you first when the server asks, then sends the code', async () => {
    const server = fakeAllauth({ 'POST /auth/reauthenticate': ok({}) });
    let asked = 0;
    const s = await setup(() => (asked++ === 0 ? reauthRequired() : Response.json(profile({ pending_email: 'laura@new.example' }))));
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    s.q('email-change-submit')?.click();
    await flush();
    expect(s.q('reauth-modal')?.querySelector('.ion-delegate-host')).not.toBeNull();
    expect(s.q('email-change-error')).toBeNull();
    await typeInto(s.q('reauth-password'), 'owner-secret');
    s.q('reauth-modal-submit')?.click();
    await flush();
    expect(server.callsTo('POST /auth/reauthenticate')).toHaveLength(1);
    expect(s.calls().map((c) => c.path)).toEqual(['/api/accounts/email/change', '/api/accounts/email/change']);
    expect(s.q('email-change')?.getAttribute('aria-label')).toBe('Enter the code');
  });

  it('switches the account to the new address with the right code, says so and closes', async () => {
    const s = await setup((call) => (describeCall(call).path.endsWith('/verify') ? verified('laura@new.example') : Response.json(profile())));
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    s.q('email-change-submit')?.click();
    await flush();
    await typeInto(s.q('code'), ' 123456 ');
    s.q('email-change-submit')?.click();
    await flush();
    expect(s.calls().at(-1)).toMatchObject({ path: '/api/accounts/email/verify', body: { code: '123456' } });
    expect(toastSuccess).toHaveBeenCalledWith('Your email is now laura@new.example');
    expect(s.open.value).toBe(false);
  });

  it.each([
    ['en', 'Your email is now laura@new.example'],
    ['es', 'Tu correo ahora es laura@new.example'],
  ] as const)(
    'says the new address (%s) also when the live profile shows it before the answer to the code arrives (saas#366)',
    async (locale, said) => {
      let answer: (() => void) | undefined;
      const s = await setup(
        (call) =>
          describeCall(call).path.endsWith('/verify')
            ? new Promise<Response>((resolve) => (answer = () => resolve(verified('laura@new.example'))))
            : Response.json(profile()),
        'change',
        profile(),
        locale,
      );
      await typeInto(s.q('email-change-address'), 'laura@new.example');
      s.q('email-change-submit')?.click();
      await flush();
      await typeInto(s.q('code'), '123456');
      s.q('email-change-submit')?.click();
      await flush();
      // The verify's `PROFILE_UPDATED` re-runs `accounts.profile.get`: its push can land before the command's answer.
      await s.setProps({ profile: profile({ email: 'laura@new.example' }) });
      answer?.();
      await flush();
      expect(toastSuccess).toHaveBeenCalledTimes(1);
      expect(toastSuccess).toHaveBeenCalledWith(said);
      expect(s.open.value).toBe(false);
    },
  );

  it('proving the account’s own address with its code says it is verified, not changed', async () => {
    const s = await setup(
      (call) => (describeCall(call).path.endsWith('/verify') ? verified('laura@example.com') : Response.json(profile({ email_verified: false }))),
      'verify',
      profile({ email_verified: false }),
    );
    await typeInto(s.q('code'), '123456');
    s.q('email-change-submit')?.click();
    await flush();
    expect(toastSuccess).toHaveBeenCalledTimes(1);
    expect(toastSuccess).toHaveBeenCalledWith('Your email is verified');
    expect(s.open.value).toBe(false);
  });

  it('once the address is switched, says the session changed: the user menu shows the new one (saas#292)', async () => {
    const heard = vi.fn();
    const stop = onSessionChanged(heard);
    const s = await setup((call) => (describeCall(call).path.endsWith('/verify') ? verified('laura@new.example') : Response.json(profile())));
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    s.q('email-change-submit')?.click();
    await flush();
    expect(heard).not.toHaveBeenCalled();
    await typeInto(s.q('code'), '123456');
    s.q('email-change-submit')?.click();
    await flush();
    expect(heard).toHaveBeenCalledTimes(1);
    stop();
  });

  it('says a wrong code and the tries left; with none left, asks for a new code (the session stays as it was)', async () => {
    const heard = vi.fn();
    const stop = onSessionChanged(heard);
    let tries = 2;
    const s = await setup((call) =>
      describeCall(call).path.endsWith('/verify')
        ? Response.json({ verified: false, attempts_left: --tries, profile: profile() })
        : Response.json(profile()),
    );
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    s.q('email-change-submit')?.click();
    await flush();
    await typeInto(s.q('code'), '000000');
    s.q('email-change-submit')?.click();
    await flush();
    expect(ionProps(s.q('code'), 'errorText')).toEqual({ errorText: 'That code is not right. Tries left: 1.' });
    s.q('email-change-submit')?.click();
    await flush();
    expect(s.q('email-change-error')?.textContent).toContain('That code no longer works: ask for a new one.');
    expect(s.q('email-change')?.getAttribute('aria-label')).toBe('Change your email');
    expect(ionProps(s.q('email-change-address'), 'value')).toEqual({ value: 'laura@new.example' });
    expect(s.open.value).toBe(true);
    expect(heard).not.toHaveBeenCalled();
    stop();
  });

  it('sends a new code on demand', async () => {
    const s = await setup(() => Response.json(profile()));
    await typeInto(s.q('email-change-address'), 'laura@new.example');
    s.q('email-change-submit')?.click();
    await flush();
    s.q('email-change-resend')?.click();
    await flush();
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([
      ['/api/accounts/email/change', { email: 'laura@new.example' }],
      ['/api/accounts/email/change', { email: 'laura@new.example' }],
    ]);
    expect(toastSuccess).toHaveBeenCalledWith('We sent a new code to laura@new.example');
  });

  it('keeps a refusal in the dialog: a taken address under its field, too many codes on top', async () => {
    const answers = [
      apiError(422, 'invalid_payload', 'Invalid payload', { fields: { email: 'This email is already used by another account.' } }),
      apiError(429, 'accounts.too_many_codes', 'That address already got several codes in the last hour: try again later.'),
    ];
    const s = await setup(() => answers.shift()!);
    await typeInto(s.q('email-change-address'), 'carlos@example.com');
    s.q('email-change-submit')?.click();
    await flush();
    expect(ionProps(s.q('email-change-address'), 'errorText')).toEqual({ errorText: 'This email is already used by another account.' });
    s.q('email-change-submit')?.click();
    await flush();
    expect(s.q('email-change-error')?.textContent).toContain('several codes in the last hour');
    expect(s.q('email-change')?.getAttribute('aria-label')).toBe('Change your email');
  });

  it('proves the account’s own address: the code goes there at once', async () => {
    const s = await setup(() => Response.json(profile({ email_verified: false })), 'verify', profile({ email_verified: false }));
    expect(s.calls().map((c) => [c.path, c.body])).toEqual([['/api/accounts/email/change', { email: 'laura@example.com' }]]);
    expect(s.q('email-change')?.getAttribute('aria-label')).toBe('Enter the code');
    expect(s.q('email-change')?.textContent).toContain('laura@example.com');
  });

  it('resumes a change waiting for its code without sending another', async () => {
    const s = await setup(() => Response.json(profile()), 'resume', profile({ pending_email: 'laura@new.example' }));
    expect(s.calls()).toEqual([]);
    expect(s.q('email-change')?.textContent).toContain('laura@new.example');
  });
});
