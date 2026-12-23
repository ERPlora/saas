// The Billing section's rules about an invoice, apart from the screen. A paid invoice reads «Paid» once the
// platform hub issued it (its PDF exists) and «Issuing» until then; our number names it once paid, Stripe's
// reference before.
import { formatMoney, invoiceStatusPill, type StatusPillSpec } from '@erplora/ui/components';

import type { InvoiceRowOut } from '../../frontend/sdk-types/billing-invoices';
import type { BusinessRowOut } from '../../frontend/sdk-types/hubs';

/** The grace of an unpaid invoice before the business is suspended. */
const GRACE_MS = 7 * 24 * 60 * 60 * 1000;
/** The years the filter offers: this one and the ones before it. */
const YEARS = 5;
/** What the platform hub answers once it issued the invoice (QR and PDF). */
const ISSUED = new Set(['issued', 'accepted', 'accepted_with_errors']);

/** Tone and label of an invoice's status: its tone here, its words the server's, the ones its list downloads. */
export function invoicePill(row: Pick<InvoiceRowOut, 'payment_status' | 'payment_status_label' | 'fiscal_status'>): StatusPillSpec {
  const label = row.payment_status_label;
  if (row.payment_status === 'open') return { ...invoiceStatusPill('failed'), label };
  if (row.payment_status === 'void') return { tone: 'neutral', label, busy: false };
  return { ...invoiceStatusPill(ISSUED.has(row.fiscal_status) ? 'paid' : 'issuing'), label };
}

/** What names the invoice: our number once paid, Stripe's reference before. */
export function invoiceName(row: Pick<InvoiceRowOut, 'number' | 'reference'>): string {
  return row.number ?? row.reference;
}

/** When a business with an invoice unpaid since `since` (ISO 8601) is suspended; `''` without a date. */
export function graceEnd(since: string | null | undefined): string {
  if (!since) return '';
  const start = Date.parse(since);
  return Number.isNaN(start) ? '' : new Date(start + GRACE_MS).toISOString();
}

/** The years the filter offers, the newest first. */
export function yearOptions(now: Date = new Date()): number[] {
  const year = now.getFullYear();
  return Array.from({ length: YEARS }, (_, index) => year - index);
}

/** The businesses whose invoices the account sees (it owns or pays them; ERPlora's own has none), by name in `locale`. */
export function invoiceBusinesses(rows: readonly BusinessRowOut[], locale: string): BusinessRowOut[] {
  return rows
    .filter((row) => !row.is_platform && (row.role === 'hub_owner' || row.is_payer))
    .sort((a, b) => a.name.localeCompare(b.name, locale));
}

/**
 * Cents in `currency` (Stripe writes it in lower case; euros without one), in the person's language, the way the
 * whole panel and the assistant's card say an amount (`formatMoney`: thousands grouped from four digits).
 */
export function formatAmount(cents: number, currency: string, locale: string): string {
  return formatMoney(cents, locale, { currency: (currency || 'eur').toUpperCase(), decimals: 2 });
}

/** How a card brand writes itself (Stripe sends `visa`, `mastercard`, `amex`…). */
const BRANDS: Readonly<Record<string, string>> = {
  amex: 'American Express',
  diners: 'Diners Club',
  jcb: 'JCB',
  unionpay: 'UnionPay',
};

export function cardBrand(brand: string): string {
  if (!brand) return '';
  return BRANDS[brand] ?? brand.charAt(0).toUpperCase() + brand.slice(1);
}
