<script setup lang="ts">
// «Cancel plan», from Subscriptions and from the Store: a ConfirmDialog that speaks of THAT business and its own
// dates. Open, it asks the people of the business and, if it owes one, its invoice: an unpaid invoice stays pending
// (cancelling does not cancel it), and that is said even when its details did not load. Web only.
import { type ConfirmConsequence, ConfirmDialog, formatQuantity } from '@erplora/ui/components';
import { toastSuccess } from '@erplora/ui/shell';
import { useCommand, useLiveClient } from '@erplora/ui/sdk';
import { computed, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';

import { useErrorText } from '../../../hubs/frontend/error-text';
import type { InvoiceRowOut } from '../../../frontend/sdk-types/billing-invoices';
import type { PlanOut } from '../../../frontend/sdk-types/hubs-catalog';
import type { SubscriptionOut } from '../../../frontend/sdk-types/store';
import { formatDate } from '../format';
import { formatAmount } from '../invoices';
import { oldestByBusiness } from '../unpaid';

/** The plan that is cancelled, with what the screen already knows of its business. */
export interface PlanToCancel {
  business: { id: string; name: string };
  planName: string;
  /** When the paid period ends. */
  endsAt: string | null;
  /** The names of the modules that end with it. */
  modules: string[];
  /** It has an unpaid invoice. */
  owes: boolean;
}

const props = defineProps<{
  target: PlanToCancel | null;
  /** The Free plan (`hubs.plan.list`): what it covers. */
  freePlan: Pick<PlanOut, 'max_users' | 'max_devices'> | null;
}>();

const open = defineModel<boolean>('open', { default: false });
const emit = defineEmits<{ done: [out: SubscriptionOut] }>();

const { t, locale } = useI18n();
const { forDialog } = useErrorText();
const client = useLiveClient();
const cancel = useCommand('billing.plan.cancel');

/** People on the business now (members and live invitations); `null` until known. */
const people = shallowRef<number | null>(null);
/** The invoice the business owes; `null` until known. */
const unpaid = shallowRef<InvoiceRowOut | null>(null);
let asking = 0;

async function askPeople(id: string, mine: number): Promise<void> {
  try {
    const business = await client.api.call('hubs.business.get', { id });
    if (mine === asking) people.value = business.seats.used;
  } catch (error) {
    console.error('billing: the people of the business could not be read for «Cancel plan»', error);
  }
}

async function askUnpaid(id: string, mine: number): Promise<void> {
  try {
    const { rows } = await client.api.call('billing.invoice.list', { hub_id: id, status: 'open', limit: 100 });
    if (mine === asking) unpaid.value = oldestByBusiness(rows).get(id) ?? null;
  } catch (error) {
    console.error('billing: the unpaid invoice of the business could not be read for «Cancel plan»', error);
  }
}

watch(
  [open, () => props.target?.business.id],
  ([isOpen, id]) => {
    if (!isOpen || !id) return;
    cancel.error.value = null;
    people.value = null;
    unpaid.value = null;
    const mine = ++asking;
    void askPeople(id, mine);
    if (props.target?.owes) void askUnpaid(id, mine);
  },
  { immediate: true },
);

const date = computed(() => formatDate(props.target?.endsAt ?? null, locale.value));
const plan = computed(() => props.target?.planName ?? '');
const name = computed(() => props.target?.business.name ?? '');

function list(names: string[]): string {
  return new Intl.ListFormat(locale.value, { style: 'long', type: 'conjunction' }).format(names);
}

const consequences = computed<ConfirmConsequence[]>(() => {
  const target = props.target;
  if (!target) return [];
  const lines: ConfirmConsequence[] = [
    {
      icon: 'ion:calendar-outline',
      text: date.value ? t('billing.cancelPlan.until', { plan: plan.value, date: date.value }) : t('billing.cancelPlan.untilNoDate', { plan: plan.value }),
    },
  ];
  const { modules } = target;
  if (modules.length) {
    const values = { modules: list(modules), date: date.value };
    lines.push({
      icon: 'ion:apps-outline',
      text: date.value ? t('billing.subscriptions.cancel.modules', values, modules.length) : t('billing.subscriptions.cancel.modulesNoDate', values, modules.length),
    });
  }
  const free = props.freePlan;
  if (free && free.max_users && free.max_devices) {
    let text = t('billing.cancelPlan.limits', {
      users: t('billing.cancelPlan.users', { count: formatQuantity(free.max_users, locale.value) }, free.max_users),
      devices: t('billing.cancelPlan.devices', { count: formatQuantity(free.max_devices, locale.value) }, free.max_devices),
    });
    if (people.value !== null) {
      const values = { name: name.value, people: t('billing.subscriptions.cancel.people', { count: formatQuantity(people.value, locale.value) }, people.value), date: date.value };
      let seats: string;
      if (people.value <= free.max_users) seats = t('billing.subscriptions.cancel.seatsFit', values);
      else seats = date.value ? t('billing.subscriptions.cancel.seatsOver', values) : t('billing.subscriptions.cancel.seatsOverNoDate', values);
      text = `${text} ${seats}`;
    }
    lines.push({ icon: 'ion:people-outline', text });
  }
  const invoice = unpaid.value;
  if (invoice) {
    lines.push({
      icon: 'ion:card-outline',
      text: t('billing.subscriptions.cancel.unpaid', {
        date: formatDate(invoice.date, locale.value, 'UTC'),
        amount: formatAmount(invoice.total_cents, invoice.currency, locale.value),
      }),
    });
  } else if (target.owes) {
    // Its details did not load: the debt is still said, without its date.
    lines.push({ icon: 'ion:card-outline', text: t('billing.cancelPlan.unpaid') });
  }
  lines.push({ icon: 'ion:refresh-outline', text: t('billing.cancelPlan.undo') });
  return lines;
});

async function confirm(): Promise<void> {
  const target = props.target;
  if (!target) return;
  try {
    const out = await cancel.run({ hub_id: target.business.id });
    const until = formatDate(out.current_period_end, locale.value);
    const values = { business: target.business.name, plan: target.planName, date: until };
    toastSuccess(until ? t('billing.subscriptions.cancel.done', values) : t('billing.subscriptions.cancel.doneNoDate', values));
    open.value = false;
    emit('done', out);
  } catch {
    // `cancel.error`: the dialog says it.
  }
}
</script>

<template>
  <ConfirmDialog
    v-model:open="open"
    testid="cancel-plan"
    tone="danger"
    confirm-icon="ion:close-circle-outline"
    size="md"
    :title="$t('billing.cancelPlan.title')"
    :message="target ? $t('billing.cancelPlan.subject', { business: name, plan }) : ''"
    :consequences="consequences"
    :confirm-label="$t('billing.cancelPlan.confirm')"
    :cancel-label="$t('billing.cancelPlan.back')"
    :pending="cancel.pending.value"
    :error="forDialog(cancel.error.value)"
    @confirm="confirm"
  />
</template>
