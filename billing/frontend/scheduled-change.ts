// What the panel says of a downgrade that waits for the end of the paid period: the current plan's card in the Store
// and the business's row in Billing › Subscriptions.
import type { BillingInterval, ScheduledChangeOut } from '../../frontend/sdk-types/store';
import type { Speak } from './discount-text';
import { formatDate } from './format';

export interface PaidPlan {
  slug: string;
  name: string;
  interval: BillingInterval;
}

/** The change that waits, with the name of the plan it moves to. */
export type NamedChange = ScheduledChangeOut & { name: string };

/** «Downgrade scheduled: Starter billed annually until Dec 22, 2027, then monthly.»: the billing, only if it changes. */
export function scheduledChangeText({ t, locale }: Omit<Speak, 'money'>, plan: PaidPlan, change: NamedChange): string {
  const said = { plan: plan.name, date: formatDate(change.starts_at, locale), next: change.name };
  if (change.interval === plan.interval) return t('billing.plans.scheduled', said);
  const billings = { from: t(`billing.plans.periodName.${plan.interval}`), to: t(`billing.plans.periodName.${change.interval}`) };
  return t(change.plan === plan.slug ? 'billing.plans.scheduledBilling' : 'billing.plans.scheduledPlanAndBilling', { ...said, ...billings });
}
