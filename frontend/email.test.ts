// Whether what was typed looks like an email address, before a form sends it: only the
// shape — one «@», something before it, a domain with a dot after it, no spaces — so a button waits for an address;
// the server still decides whether it is valid and says why on the field. A dialog's email field says why the
// button waits once the person leaves it, and on top of the dialog, until the address is fixed.
import { createShellI18n } from '@erplora/ui/shell';
import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';
import { shallowRef } from 'vue';

import { looksLikeEmail, useMistypedEmail } from './email';
import en from './locale/en.json';
import es from './locale/es.json';

describe('looksLikeEmail', () => {
  it('takes an address, with the spaces around it trimmed', () => {
    expect(looksLikeEmail('jorge@example.com')).toBe(true);
    expect(looksLikeEmail('  ana.lópez+bar@sub.example.es ')).toBe(true);
  });

  it('refuses what is empty, half-typed or not one address', () => {
    for (const typed of ['', '   ', 'nope', 'jorge@', '@example.com', 'jorge@example', 'jo rge@example.com', 'a@b@example.com']) {
      expect(looksLikeEmail(typed), typed).toBe(false);
    }
  });
});

describe('useMistypedEmail', () => {
  function field(locale: 'en' | 'es' = 'en') {
    const typed = shallowRef('');
    let email!: ReturnType<typeof useMistypedEmail>;
    mount(
      {
        setup() {
          email = useMistypedEmail(typed);
          return () => null;
        },
      },
      { global: { plugins: [createShellI18n({ locale, messages: { en, es } })] } },
    );
    const said = () => ({ field: email.fieldError.value, dialog: email.dialogError.value });
    return { typed, email, said };
  }
  const SILENT = { field: '', dialog: null };
  const SAID = { field: 'Enter a valid email address.', dialog: { message: 'Check the highlighted details.' } };

  it('lets send only what looks like an address', () => {
    const { typed, email } = field();
    expect(email.sendable.value).toBe(false);
    typed.value = 'nope@x';
    expect(email.sendable.value).toBe(false);
    typed.value = ' jorge@example.com ';
    expect(email.sendable.value).toBe(true);
  });

  it('says nothing while the address is typed the first time, nor for an empty field once left', () => {
    const { typed, email, said } = field();
    typed.value = 'nope@x';
    expect(said()).toEqual(SILENT);
    typed.value = '  ';
    email.leave();
    expect(said()).toEqual(SILENT);
  });

  it('once left, says a mistyped address under the field and on top, until it is fixed', () => {
    const { typed, email, said } = field();
    typed.value = 'nope@x';
    email.leave();
    expect(said()).toEqual(SAID);
    typed.value = 'nope@x.co@';
    expect(said()).toEqual(SAID);
    typed.value = 'nope@x.com';
    expect(said()).toEqual(SILENT);
  });

  it('starts clean again after a reset', () => {
    const { typed, email, said } = field();
    typed.value = 'nope@x';
    email.leave();
    email.reset();
    expect(said()).toEqual(SILENT);
  });

  it('speaks Spanish', () => {
    const { typed, email, said } = field('es');
    typed.value = 'nope@x';
    email.leave();
    expect(said()).toEqual({ field: 'Introduce un correo válido.', dialog: { message: 'Revisa los datos marcados.' } });
  });
});
