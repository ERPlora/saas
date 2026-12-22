import { createShellI18n } from '@erplora/ui/shell';
import { describe, expect, it, vi } from 'vitest';

import { guardNumbers, takeRawNumbers } from './i18n-numbers-guard';

const messages = {
  en: {
    quota: 'AI assistant: {count} message a month | AI assistant: {count} messages a month',
    implicit: '{n} session | {n} sessions',
    seats: '{used} of {limit} people',
    silent: 'No message | Some messages',
  },
};

async function guarded() {
  const { createI18n } = await vi.importActual<typeof import('vue-i18n')>('vue-i18n');
  return guardNumbers(createI18n({ legacy: false, locale: 'en', messages }));
}

describe('a number that reaches a translated text raw', () => {
  it('is noted with its key and its name, and the text comes out as vue-i18n writes it', async () => {
    const { t } = (await guarded()).global;

    expect(t('quota', { count: 1000 }, 1000)).toBe('AI assistant: 1000 messages a month');
    expect(t('seats', { used: 3, limit: '1,000' })).toBe('3 of 1,000 people');
    expect(takeRawNumbers()).toEqual(['quota: count = 1000', 'seats: used = 3']);
  });

  it('is noted when it is the implicit plural the text prints', async () => {
    const { t } = (await guarded()).global;

    expect(t('implicit', 2000)).toBe('2000 sessions');
    expect(takeRawNumbers()).toEqual(['implicit: n = 2000']);
  });

  it('is noted when the plural comes after named values that leave the text’s {count} or {n} to it', async () => {
    const { t } = (await guarded()).global;

    expect(t('quota', {}, 1000)).toBe('AI assistant: 1000 messages a month');
    expect(t('implicit', { count: '1,000' }, 1000)).toBe('1000 sessions');
    expect(takeRawNumbers()).toEqual(['quota: n = 1000', 'implicit: n = 1000']);
  });
});

describe('a number written by the formatter', () => {
  it('passes, with the plural still chosen by the number', async () => {
    const { t } = (await guarded()).global;

    expect(t('quota', { count: '1,000' }, 1000)).toBe('AI assistant: 1,000 messages a month');
    expect(t('quota', { count: '1' }, 1)).toBe('AI assistant: 1 message a month');
    expect(takeRawNumbers()).toEqual([]);
  });

  it('passes a number that only chooses the plural or that the text does not print', async () => {
    const { t } = (await guarded()).global;

    expect(t('silent', 5)).toBe('Some messages');
    expect(t('silent', { count: 5 }, 5)).toBe('Some messages');
    expect(takeRawNumbers()).toEqual([]);
  });
});

describe('every i18n of a test of the SaaS', () => {
  it('is guarded, the shell’s too', () => {
    const { t } = createShellI18n({ locale: 'en', messages: { en: { quota: messages.en.quota } } }).global;

    t('quota', { count: 1000 }, 1000);
    expect(takeRawNumbers()).toEqual(['quota: count = 1000']);
  });

  it('starts with nothing noted', () => {
    expect(takeRawNumbers()).toEqual([]);
  });
});
