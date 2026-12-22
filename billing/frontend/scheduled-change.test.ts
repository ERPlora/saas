// What the Store's card and the row of Billing › Subscriptions say of a downgrade that waits for the end of the paid
// period. English and Spanish, from billing's catalogues.
// clock: data only — the date of the change is formatted, never compared with now.
import { describe, expect, it } from 'vitest';
import { createI18n } from 'vue-i18n';

import type { BillingInterval } from '../../frontend/sdk-types/store';
import en from './locale/en.json';
import es from './locale/es.json';
import { scheduledChangeText } from './scheduled-change';

function said(locale: 'en' | 'es', from: BillingInterval, next: { plan: string; name: string; interval: BillingInterval }): string {
  const { t } = createI18n({ legacy: false, locale, messages: { en, es } }).global;
  return scheduledChangeText({ t, locale }, { slug: 'standard', name: 'Standard', interval: from }, { ...next, starts_at: '2027-12-22T12:00:00Z' });
}

const STARTER = { plan: 'starter', name: 'Starter' };
const STANDARD = { plan: 'standard', name: 'Standard' };

describe('scheduledChangeText', () => {
  it.each([
    [
      'the same plan from annual to monthly names both billings',
      'year' as const,
      { ...STANDARD, interval: 'month' as const },
      'Downgrade scheduled: Standard billed annually until Dec 22, 2027, then monthly.',
      'Bajada programada: Standard con pago anual hasta el 22 dic 2027 y después mensual.',
    ],
    [
      'another plan that also changes the billing names the plans and the billings',
      'year' as const,
      { ...STARTER, interval: 'month' as const },
      'Downgrade scheduled: Standard billed annually until Dec 22, 2027, then Starter billed monthly.',
      'Bajada programada: Standard con pago anual hasta el 22 dic 2027 y después Starter con pago mensual.',
    ],
    [
      'another plan on the same monthly billing names only the plans',
      'month' as const,
      { ...STARTER, interval: 'month' as const },
      'Downgrade scheduled: Standard until Dec 22, 2027, then Starter.',
      'Bajada programada: Standard hasta el 22 dic 2027 y después Starter.',
    ],
    [
      'another plan on the same annual billing names only the plans',
      'year' as const,
      { ...STARTER, interval: 'year' as const },
      'Downgrade scheduled: Standard until Dec 22, 2027, then Starter.',
      'Bajada programada: Standard hasta el 22 dic 2027 y después Starter.',
    ],
  ])('%s', (_case, from, next, english, spanish) => {
    expect(said('en', from, next)).toBe(english);
    expect(said('es', from, next)).toBe(spanish);
  });
});
