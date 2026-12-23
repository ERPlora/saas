// The Billing section's rules about an invoice, apart from the screen.
// clock: data only — no code under test compares these dates with now.
import { formatMoney } from '@erplora/ui/components';
import { describe, expect, it } from 'vitest';

import { invoiceRow } from './__tests__/billing-fixtures';
import { businessRow } from './__tests__/fixtures';
import { cardBrand, formatAmount, graceEnd, invoiceBusinesses, invoiceName, invoicePill, yearOptions } from './invoices';

describe('invoicePill', () => {
  it('a danger «Not collected» for an invoice Stripe could not charge, in the server’s words', () => {
    expect(invoicePill(invoiceRow('a', { payment_status: 'open', payment_status_label: 'No cobrada', fiscal_status: '' }))).toEqual({ tone: 'danger', label: 'No cobrada', busy: false });
  });

  it('a success «Paid» once the platform hub issued it, accepted or not by the AEAT yet', () => {
    for (const fiscal of ['issued', 'accepted', 'accepted_with_errors'] as const) {
      expect(invoicePill(invoiceRow('a', { fiscal_status: fiscal, payment_status_label: 'Pagada' }))).toEqual({ tone: 'success', label: 'Pagada', busy: false });
    }
  });

  it('a busy «Issuing» while a paid invoice waits for the platform hub (its PDF is not there yet)', () => {
    for (const fiscal of ['', 'issuing', 'rejected'] as const) {
      expect(invoicePill(invoiceRow('a', { fiscal_status: fiscal, payment_status_label: 'Emitiéndose' }))).toEqual({ tone: 'info', label: 'Emitiéndose', busy: true });
    }
  });

  it('a cancelled one, neutral', () => {
    expect(invoicePill(invoiceRow('a', { payment_status: 'void', payment_status_label: 'Anulada' }))).toEqual({ tone: 'neutral', label: 'Anulada', busy: false });
  });
});

describe('invoiceName', () => {
  it('is our number once paid, else Stripe’s reference', () => {
    expect(invoiceName(invoiceRow('a', { number: 'ERP-2026-00123' }))).toBe('ERP-2026-00123');
    expect(invoiceName(invoiceRow('a', { number: null, reference: 'A1B2C3-0004' }))).toBe('A1B2C3-0004');
  });
});

describe('graceEnd', () => {
  it('is 7 days after the invoice went unpaid', () => {
    expect(graceEnd('2026-10-10T08:00:00Z')).toBe('2026-10-17T08:00:00.000Z');
  });

  it('is empty without a date', () => {
    expect(graceEnd(null)).toBe('');
  });
});

describe('yearOptions', () => {
  it('offers this year and the four before it, the newest first', () => {
    expect(yearOptions(new Date('2026-10-14T10:00:00Z'))).toEqual([2026, 2025, 2024, 2023, 2022]);
  });
});

describe('invoiceBusinesses', () => {
  it('lists the businesses whose invoices the account sees: the ones it owns or pays, by name', () => {
    const rows = [
      businessRow('plaza', 'Bar La Plaza'),
      businessRow('salon', 'Peluquería Ana', { role: 'hub_manager', is_payer: false }),
      businessRow('bakery', 'Panadería López'),
      businessRow('norte', 'Bar Norte', { role: 'hub_admin', is_payer: true }),
    ];
    expect(invoiceBusinesses(rows, 'es').map((row) => row.id)).toEqual(['plaza', 'norte', 'bakery']);
  });

  it('leaves out ERPlora’s own business: it has no invoices of ours', () => {
    const own = businessRow('erp', 'ERPlora', { is_platform: true, plan: null, is_payer: false });
    expect(invoiceBusinesses([own, businessRow('plaza', 'Bar La Plaza')], 'es').map((row) => row.id)).toEqual(['plaza']);
  });
});

describe('formatAmount', () => {
  it('says cents in the invoice’s currency (Stripe writes it in lower case) and the person’s language', () => {
    expect(formatAmount(3629, 'eur', 'es')).toBe('36,29\u00a0€');
    expect(formatAmount(3629, 'EUR', 'en')).toBe('€36.29');
    expect(formatAmount(-1000, 'eur', 'en')).toBe('-€10.00');
  });

  it('falls back to euros without a currency', () => {
    expect(formatAmount(500, '', 'en')).toBe('€5.00');
  });

  it('groups the thousands from four digits, as every ledger of the market does', () => {
    expect(formatAmount(123456, 'eur', 'es')).toBe('1.234,56 €');
    expect(formatAmount(123456, 'eur', 'en')).toBe('€1,234.56');
  });

  it('says an amount the way the assistant’s card does', () => {
    for (const locale of ['es', 'en']) {
      expect(formatAmount(123456, 'eur', locale)).toBe(formatMoney(123456, locale, { currency: 'EUR', decimals: 2 }));
    }
  });
});

describe('cardBrand', () => {
  it('names the card as its brand writes itself', () => {
    expect(cardBrand('visa')).toBe('Visa');
    expect(cardBrand('mastercard')).toBe('Mastercard');
    expect(cardBrand('amex')).toBe('American Express');
    expect(cardBrand('diners')).toBe('Diners Club');
    expect(cardBrand('unionpay')).toBe('UnionPay');
    expect(cardBrand('jcb')).toBe('JCB');
    expect(cardBrand('discover')).toBe('Discover');
    expect(cardBrand('')).toBe('');
  });
});
