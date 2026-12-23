// How a business's status reads everywhere (the launcher, Businesses, a business's page): the server's words with the
// tone of the ui's pill (`businessStatusPill`), danger when the Hub refused to prepare the business, and
// the catalogue key of the sentence that says why «Open» does not work or what to do. Inside the apps
// the sentence never invites to pay: it says to go to erplora.com, without a link. An unpaid invoice
// says its real deadline: the server suspends the business 7 days after the invoice went unpaid
// (`UNPAID_PLAN_GRACE` of `hubs/models/subscriptions.py`), so the date is `unpaid_since` + 7 days, said as a day (never
// «7 more days», never the minute).
import { businessStatusPill, type BusinessStatus, formatDateTime, type StatusPillSpec } from '@erplora/ui/components';

import { formatDate } from '../../billing/frontend/format';
import type { BusinessStatusCode, HubMaintenanceOut, OpenBlockedReason } from '../../frontend/sdk-types/hubs';

/** What both a row of the list and a business's detail carry. */
export interface BusinessState {
  status: BusinessStatusCode;
  open_blocked_reason?: OpenBlockedReason | null;
  hub_error?: string | null;
  maintenance?: HubMaintenanceOut | null;
  /** Since when its invoice is unpaid (past due or suspended). */
  unpaid_since?: string | null;
  /** Deleted: until when it can be recovered. */
  purge_after?: string | null;
  /** When the maintenance scheduled for its night starts, while it is still ahead. */
  move_scheduled_for?: string | null;
  /** Its time zone: that moment is said on its clock. */
  timezone?: string;
}

/**
 * The grace of an unpaid invoice before the business is suspended (`UNPAID_PLAN_GRACE` of
 * `hubs/models/subscriptions.py`).
 */
const GRACE_MS = 7 * 24 * 60 * 60 * 1000;

/** When a business unpaid since `since` is suspended (ISO 8601); `''` when unknown. */
export function unpaidDeadline(since: string | null | undefined): string {
  if (!since) return '';
  const start = Date.parse(since);
  return Number.isNaN(start) ? '' : new Date(start + GRACE_MS).toISOString();
}

/** The Hub refused to prepare it: a business being prepared with the Hub's last error. */
export function preparationFailed(business: BusinessState): boolean {
  return business.open_blocked_reason === 'error' || (business.status === 'preparing' && !!business.hub_error);
}

/** The pill of the business's status: its tone here, its words the server's (`status_label`), the ones its list
 *  downloads. */
export function statusPill(business: BusinessState & { status_label: string }): StatusPillSpec {
  const label = business.status_label;
  if (preparationFailed(business)) return { tone: 'danger', label, busy: false };
  if (business.maintenance?.frozen) return { tone: 'warning', label, busy: true };
  return { ...businessStatusPill(business.status as BusinessStatus), label };
}

/** The catalogue key of the sentence over the preparation of a business just created (the launcher's lead
 *  and the «Create business» dialog); `null` during a platform pause, which promises no seconds: the
 *  preparation's own notice says the pause, and the sentence comes back by itself when it lifts. */
export function preparingLeadKey(maintenance: HubMaintenanceOut | null | undefined): string | null {
  return maintenance?.frozen ? null : 'hubs.launch.preparing.lead';
}

/** The catalogue key of the sentence under a business that is not simply active; `null` if it is. */
export function reasonKey(business: BusinessState, inApp: boolean): string | null {
  if (preparationFailed(business)) return 'hubs.reason.error';
  if (business.maintenance?.frozen) return 'hubs.reason.maintenance';
  switch (business.status) {
    case 'preparing':
      return 'hubs.reason.preparing';
    case 'past_due':
      if (unpaidDeadline(business.unpaid_since)) return inApp ? 'hubs.reason.pastDueUntilApp' : 'hubs.reason.pastDueUntil';
      return inApp ? 'hubs.reason.pastDueApp' : 'hubs.reason.pastDue';
    case 'suspended':
      if (business.unpaid_since) return inApp ? 'hubs.reason.suspendedSinceApp' : 'hubs.reason.suspendedSince';
      return inApp ? 'hubs.reason.suspendedApp' : 'hubs.reason.suspended';
    case 'deleting':
      return 'hubs.reason.deleting';
    default:
      return business.move_scheduled_for ? 'hubs.reason.moveScheduled' : null;
  }
}

/** The `{date}` of the reason's sentence: the deadline of an unpaid invoice, since when a business is suspended
 *  (both a day), until when a deleted one can be recovered or when an active one's scheduled maintenance starts, on
 *  its clock; `''` for the rest. */
export function reasonDate(business: BusinessState, locale: string): string {
  switch (business.status) {
    case 'past_due':
      return formatDate(unpaidDeadline(business.unpaid_since), locale);
    case 'suspended':
      return formatDate(business.unpaid_since, locale);
    case 'deleting':
      return business.purge_after ? formatDateTime(business.purge_after, locale) : '';
    case 'active':
      return formatDateTime(business.move_scheduled_for, locale, { timeZone: business.timezone });
    default:
      return '';
  }
}

/** Suspended or deleted, «Open» is not offered at all; otherwise it is, disabled while it
 *  does not serve (`can.open`). */
export function opensAtAll(business: { status: BusinessStatusCode }): boolean {
  return business.status !== 'suspended' && business.status !== 'deleting';
}
