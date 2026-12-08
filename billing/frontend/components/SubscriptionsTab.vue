<script setup lang="ts">
// Billing → Subscriptions: one row per business Stripe bills, live, in a server-side DataTable named by the business,
// searched and sorted on the server; a narrow table keeps the status and the next invoice longest. Per row only what
// the server computed (`actions`). Changing, keeping and cancelling are web only; inside the apps a sentence says
// where, without a link. A business handed over with its plan still on the previous owner's card says so and leads
// with «Keep it with my card»: the secure payment of that plan (CheckoutModal), billed from the end of the paid period.
import {
  businessStatusPill,
  DataTable,
  type DataTableAction,
  type DataTableActionEvent,
  type DataTableColumn,
  EmptyState,
  StatusPill,
  type StatusPillTone,
} from '@erplora/ui/components';
import { HubIcon, toastError, toastSuccess, useSurface, WebOnly } from '@erplora/ui/shell';
import { useCommand, useLive, useLiveClient } from '@erplora/ui/sdk';
import { IonButton } from '@ionic/vue';
import { computed, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';

import { BILLING, STORE } from '../../../accounts/frontend/paths';
import { useLiveState } from '../../../frontend/live-state';
import { MAX_ROWS, useServerTable } from '../../../frontend/server-table';
import { useErrorText } from '../../../hubs/frontend/error-text';
import type { SubscriptionAction, SubscriptionRowOut } from '../../../frontend/sdk-types/billing-subscriptions';
import type { PlanOut } from '../../../frontend/sdk-types/hubs-catalog';
import { carriedText } from '../discount-text';
import { formatDate } from '../format';
import { formatAmount } from '../invoices';
import { isFree } from '../store';
import CancelPlanDialog, { type PlanToCancel } from './CancelPlanDialog.vue';
import CheckoutModal, { type CheckoutPurchase } from './CheckoutModal.vue';

/** A row as the table keys and names it: by its business. */
type Row = SubscriptionRowOut & { id: string; name: string };

const PAGE_SIZES = [10, 25, 50, 100];
/** What sells or cancels: web only. */
const WEB_ONLY: ReadonlySet<SubscriptionAction> = new Set(['take_over', 'keep_plan', 'change_plan', 'cancel_plan']);
/** What may lead a row, with its icon: the server puts the one that applies first («View the invoice» with an unpaid
 *  one). No icon says these alone, so their words go beside it. */
const LEADS = [
  { id: 'view_invoice', icon: 'ion:document-outline', showLabel: true },
  { id: 'take_over', icon: 'ion:card-outline', showLabel: true },
  { id: 'keep_plan', icon: 'ion:arrow-undo-outline', showLabel: true },
  { id: 'change_plan', icon: 'ion:swap-horizontal-outline', showLabel: true },
] as const satisfies ReadonlyArray<Pick<DataTableAction<Row>, 'icon' | 'showLabel'> & { id: SubscriptionAction }>;
const TONES: Readonly<Record<string, StatusPillTone>> = {
  active: 'success',
  trialing: 'info',
  // Red, as the banner that explains it.
  past_due: 'danger',
  unpaid: 'danger',
  incomplete: 'warning',
};

const { t, locale } = useI18n();
const router = useRouter();
const client = useLiveClient();
const { text } = useErrorText();
const { isWeb, surface } = useSurface();
const keep = useCommand('billing.plan.keep');

const search = shallowRef('');
const table = useServerTable({ pageSize: 50, pageSizes: PAGE_SIZES, sorts: ['name', 'next_invoice', 'status'] });
const query = computed({
  get: () => search.value,
  set: (value: string) => {
    search.value = value;
    table.goToPage(0);
  },
});
const live = useLive('billing.subscription.list', () => ({
  ...table.params.value,
  ...(search.value.trim() ? { search: search.value.trim() } : {}),
}));
/** What the table's «Download» reads: the list as it is searched and sorted, without its page. */
const listQuery = computed(() => {
  const sort = table.params.value.sort;
  const params = { ...(search.value.trim() ? { search: search.value.trim() } : {}), ...(sort ? { sort } : {}) };
  return { operation: 'billing.subscription.list', params };
});
const rows = computed<Row[]>(() =>
  (live.data.value?.rows ?? []).map((row) => ({ ...row, id: row.business.id ?? row.business.name, name: row.business.name })),
);
const total = computed(() => live.data.value?.total ?? 0);
const searching = computed(() => search.value.trim() !== '');
table.followResult(live.data);
/** Loading, failed (the query, the stream, or nothing in time) or a real answer: never «All your businesses
 *  are on Free» on a failure. */
const state = useLiveState(live, { isEmpty: (data) => data.total === 0 });
const loadError = computed(() => (state.failed.value ? text(state.error.value) || t('billing.load.reason') : undefined));

// ── Names ───────────────────────────────────────────────────────────────────────────────────────
const moduleNames = shallowRef<Record<string, string>>({});
const plans = shallowRef<PlanOut[]>([]);

async function loadModuleNames(): Promise<void> {
  try {
    const { apps } = await client.api.call('apps.app.list', { premium: true });
    moduleNames.value = Object.fromEntries(apps.map((app) => [app.id, app.name]));
  } catch (error) {
    console.error('billing: the names of the modules could not be loaded', error);
  }
}
async function loadPlans(): Promise<void> {
  try {
    plans.value = (await client.api.call('hubs.plan.list')).plans;
  } catch (error) {
    console.error('billing: the plans could not be loaded', error);
  }
}
watch(locale, () => void loadModuleNames(), { immediate: true });
void loadPlans();

const freePlan = computed(() => plans.value.find((plan) => isFree(plan)) ?? null);
const planName = (slug: string) => plans.value.find((plan) => plan.slug === slug)?.name ?? slug;

// ── What each cell says ─────────────────────────────────────────────────────────────────────────
const day = (value: string | null | undefined) => formatDate(value ?? null, locale.value);
const money = (cents: number, currency = 'EUR') => formatAmount(cents, currency, locale.value);
const perPeriod = (cents: number, interval: string) =>
  t(interval === 'year' ? 'billing.modules.perYear' : 'billing.modules.perMonth', { price: money(cents) });

function moduleLines(row: Row) {
  return row.modules.map((module) => {
    const name = moduleNames.value[module.slug] ?? module.slug;
    return {
      slug: module.slug,
      text: module.price_cents === null ? name : `${name} · ${perPeriod(module.price_cents, module.interval)}`,
      until: module.valid_until ? t('billing.subscriptions.until', { date: day(module.valid_until) }) : '',
    };
  });
}

function statusPill(row: Row): { tone: StatusPillTone; label: string } {
  // A deleted business: the same pill as its own page.
  if (row.status === 'deleting') return businessStatusPill('deleting', locale.value);
  if (row.cancelling) return { tone: 'warning', label: t('billing.subscriptions.statusUntil', { date: day(row.ends_at) }) };
  return { tone: TONES[row.status] ?? 'neutral', label: row.status_label };
}

const columns = computed(() => [
  { key: 'name', label: t('billing.subscriptions.columns.business'), cell: 'business', exportKey: 'business.name', sortable: true },
  { key: 'plan', label: t('billing.subscriptions.columns.plan'), cell: 'plan', exportKey: 'plan.name', priority: 3, minWidth: '9rem' },
  { key: 'modules', label: t('billing.subscriptions.columns.modules'), cell: 'modules', exportKey: 'modules.name', priority: 4 },
  {
    key: 'next_invoice',
    label: t('billing.subscriptions.columns.next'),
    cell: 'next',
    exportKey: 'next_invoice.total_cents',
    priority: 2,
    sortable: true,
  },
  { key: 'status', label: t('billing.subscriptions.columns.status'), cell: 'status', exportKey: 'status_label', priority: 1, sortable: true },
] satisfies DataTableColumn<Row>[]);

const labels = computed(() => ({ loadError: t('billing.subscriptions.loadError'), retry: t('billing.subscriptions.retry') }));
const entityLabel = (count: number) => t('billing.subscriptions.entity', count);

/** The row's leading action: the first the server lists that this surface may take. */
function leadOf(row: Row): SubscriptionAction | null {
  return row.actions.find((id) => LEADS.some((lead) => lead.id === id) && (isWeb.value || !WEB_ONLY.has(id))) ?? null;
}
const offers = (row: Row, id: SubscriptionAction) => row.actions.includes(id) && (isWeb.value || !WEB_ONLY.has(id));
/** The row has a «⋮» (what cancels lives there): «View invoices» joins it, so the row shows one button. */
const hasMenu = (row: Row) => offers(row, 'cancel_plan');

/**
 * The row leads with one action that says what it does («View the invoice», «Keep it with my card», «Keep the plan» or
 * «Change plan»: one at a time); «Cancel plan», with its confirmation, lives in «⋮». «View invoices» goes into that
 * «⋮» when the row has one, so a row shows one button and its menu; without a «⋮» (nothing to cancel, or inside the
 * apps) it stays a button. Where the row is narrow they fold into «⋮», so the status still shows.
 */
const actions = computed<DataTableAction<Row>[]>(() => [
  ...LEADS.map((lead) => ({
    ...lead,
    label: t(`billing.subscriptions.actions.${lead.id}`),
    color: 'primary',
    hidden: (row: Row) => leadOf(row) !== lead.id,
    disabled: () => !!keeping.value,
    loading: (row: Row) => keeping.value === row.id,
  })),
  {
    id: 'view_invoices',
    label: t('billing.subscriptions.actions.view_invoices'),
    icon: 'ion:receipt-outline',
    color: 'primary',
    hidden: (row: Row) => !offers(row, 'view_invoices') || hasMenu(row),
  },
  {
    id: 'view_invoices_menu',
    label: t('billing.subscriptions.actions.view_invoices'),
    icon: 'ion:receipt-outline',
    color: 'primary',
    menuOnly: true,
    hidden: (row: Row) => !offers(row, 'view_invoices') || !hasMenu(row),
  },
  {
    id: 'cancel_plan',
    label: t('billing.subscriptions.actions.cancel_plan'),
    icon: 'ion:close-circle-outline',
    color: 'danger',
    menuOnly: true,
    hidden: (row: Row) => !offers(row, 'cancel_plan'),
  },
]);

// ── Actions ─────────────────────────────────────────────────────────────────────────────────────
const cancelling = shallowRef<PlanToCancel | null>(null);
const cancelOpen = shallowRef(false);
const keeping = shallowRef<string | null>(null);
/** «Keep it with my card»: the business and its plan, for the secure payment. */
const keepingWithCard = shallowRef<{ business: { id: string; name: string }; purchase: CheckoutPurchase } | null>(null);
const takeOverOpen = shallowRef(false);

function onAction({ actionId: picked, row }: DataTableActionEvent<Row>): void {
  const id = row.business.id;
  const actionId = picked === 'view_invoices_menu' ? 'view_invoices' : picked;
  if (!id) return;
  if (actionId === 'change_plan') void router.push({ path: `${STORE}/plans`, query: { business: id } });
  else if (actionId === 'view_invoices') void router.push({ path: `${BILLING}/invoices`, query: { business: id } });
  else if (actionId === 'view_invoice') void router.push({ path: `${BILLING}/invoices`, query: { business: id, status: 'open' } });
  else if (actionId === 'cancel_plan') {
    cancelling.value = {
      business: { id, name: row.name },
      planName: row.plan.name,
      endsAt: row.next_invoice?.date ?? row.ends_at,
      modules: row.modules.map((module) => moduleNames.value[module.slug] ?? module.slug),
      owes: row.unpaid_invoice_id !== null,
    };
    cancelOpen.value = true;
  } else if (actionId === 'keep_plan') void keepPlan(row, id);
  else if (actionId === 'take_over') {
    keepingWithCard.value = {
      business: { id, name: row.name },
      purchase: { kind: 'takeover', slug: row.plan.slug, name: row.plan.name, interval: row.plan.interval, from: row.ends_at },
    };
    takeOverOpen.value = true;
  }
}

async function keepPlan(row: Row, id: string): Promise<void> {
  keeping.value = row.id;
  try {
    await keep.run({ hub_id: id });
    toastSuccess(t('billing.subscriptions.kept', { business: row.name, plan: row.plan.name }));
  } catch {
    toastError(text(keep.error.value));
  } finally {
    keeping.value = null;
  }
}
</script>

<template>
  <DataTable
    v-model:search="query"
    testid="subscriptions"
    server-side
    searchable
    fill
    :title="$t('billing.subscriptions.title')"
    :rows="rows"
    :total="total"
    :columns="columns"
    :actions="actions"
    :search-placeholder="$t('billing.subscriptions.search')"
    :page="table.page.value"
    :page-size="table.pageSize.value"
    :page-size-options="PAGE_SIZES"
    :page-size-chooser="table.pageSizeChooser(total)"
    :max-window="MAX_ROWS"
    :sort="table.sorted.value?.sort"
    :sort-dir="table.sorted.value?.dir"
    hide-toolbar-when-empty
    :loading="state.loading.value"
    :error="loadError"
    :labels="labels"
    :entity-label="entityLabel"
    :list-query="listQuery"
    @page-change="table.goToPage"
    @load-more="table.loadMore"
    @page-size-change="table.setPageSize"
    @sort-change="table.setSort"
    @action="onAction"
    @retry="state.retry()"
  >
    <template #toolbar>
      <WebOnly>
        <template #app>
          <span
            class="subscriptions-hint"
            data-testid="subscriptions-app-hint"
          >
            <HubIcon
              name="ion:information-circle-outline"
              aria-hidden="true"
            />
            {{ surface === 'account' ? $t('billing.subscriptions.accountHint') : $t('billing.subscriptions.appHint') }}
          </span>
        </template>
      </WebOnly>
    </template>

    <template #business="{ row }">
      <strong class="cell-strong">{{ row.name }}</strong>
    </template>
    <template #plan="{ row }">
      <div class="cell-stack">
        <strong class="cell-strong">{{ row.plan.name }}</strong>
        <span class="cell-sub nowrap">{{ perPeriod(row.plan.price_cents, row.plan.interval) }}</span>
        <span
          v-if="row.scheduled_change"
          class="cell-sub"
          data-testid="subscription-scheduled"
        >{{ $t('billing.subscriptions.scheduled', { plan: planName(row.scheduled_change.plan), date: day(row.scheduled_change.starts_at) }) }}</span>
        <span
          v-if="row.discount"
          class="cell-sub"
          data-testid="subscription-discount"
        >{{ carriedText({ t, money }, row.discount, day) }}</span>
      </div>
    </template>
    <template #modules="{ row }">
      <div
        v-if="row.modules.length"
        class="cell-stack"
      >
        <span
          v-for="line in moduleLines(row)"
          :key="line.slug"
        >{{ line.text }}<template v-if="line.until">{{ ' ' }}<em
          class="nowrap"
          data-testid="subscription-until"
        >{{ line.until }}</em></template></span>
      </div>
      <span v-else>—</span>
    </template>
    <template #next="{ row }">
      <div
        v-if="row.cancelling"
        class="cell-stack"
      >
        <span>{{ $t('billing.subscriptions.freeFrom', { date: day(row.ends_at) }) }}</span>
        <span
          v-if="row.paid_by_another_account"
          class="cell-sub"
          data-testid="subscription-paid-by-another"
        >{{ $t('billing.subscriptions.paidByAnother') }}</span>
      </div>
      <div
        v-else-if="row.next_invoice"
        class="cell-stack"
      >
        <span>{{ row.next_invoice.total_cents === null ? day(row.next_invoice.date) : $t('billing.subscriptions.next', { date: day(row.next_invoice.date), amount: money(row.next_invoice.total_cents, row.next_invoice.currency) }) }}</span>
        <span
          v-if="row.next_invoice.total_cents !== null"
          class="cell-sub"
        >{{ $t('billing.subscriptions.withVat') }}</span>
        <span
          v-if="row.paid_by_another_account"
          class="cell-sub"
          data-testid="subscription-paid-by-another"
        >{{ $t('billing.subscriptions.paidByAnother') }}</span>
      </div>
      <span v-else>—</span>
    </template>
    <template #status="{ row }">
      <StatusPill
        v-bind="statusPill(row)"
        size="sm"
      />
    </template>

    <template #empty>
      <EmptyState
        v-if="searching"
        data-testid="subscriptions-no-results"
        icon="ion:file-tray-outline"
        :heading="$t('billing.subscriptions.noMatches')"
      >
        <template #action>
          <ion-button
            data-testid="subscriptions-show-all"
            fill="outline"
            @click="query = ''"
          >
            {{ $t('billing.subscriptions.showAll') }}
          </ion-button>
        </template>
      </EmptyState>
      <div
        v-else
        class="subscriptions-empty"
        data-testid="subscriptions-empty"
      >
        <span class="subscriptions-empty__icon"><HubIcon
          name="ion:sync-outline"
          aria-hidden="true"
        /></span>
        <strong>{{ $t('billing.subscriptions.empty.title') }}</strong>
        <span>{{ $t('billing.subscriptions.empty.body') }}</span>
        <WebOnly>
          <ion-button
            :router-link="`${STORE}/plans`"
            data-testid="subscriptions-empty-plans"
          >
            <HubIcon
              slot="start"
              name="lucide:layers"
              aria-hidden="true"
            />
            {{ $t('billing.subscriptions.empty.plans') }}
          </ion-button>
        </WebOnly>
      </div>
    </template>
  </DataTable>

  <WebOnly>
    <CancelPlanDialog
      v-model:open="cancelOpen"
      :target="cancelling"
      :free-plan="freePlan"
    />
    <CheckoutModal
      v-if="keepingWithCard"
      v-model:open="takeOverOpen"
      :business="keepingWithCard.business"
      :purchase="keepingWithCard.purchase"
      promo-code=""
    />
  </WebOnly>
</template>

<style scoped src="../../../hubs/frontend/components/buttons.css"></style>
<style scoped>
.cell-stack {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  /* A module's name and price wrap inside the cell instead of being cut. */
  white-space: normal;
  overflow-wrap: anywhere;
}
.cell-strong {
  font-weight: 600;
}
.cell-sub {
  font-size: 0.8rem;
  color: var(--ep-text-secondary, color-mix(in oklab, var(--ion-text-color) 68%, transparent));
}
.nowrap {
  white-space: nowrap;
}
em.nowrap {
  font-style: normal;
  color: var(--ep-text-secondary, color-mix(in oklab, var(--ion-text-color) 68%, transparent));
}
.subscriptions-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.85rem;
  color: var(--ep-text-secondary, color-mix(in oklab, var(--ion-text-color) 68%, transparent));
}
.subscriptions-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  max-width: 28rem;
  text-align: center;
}
.subscriptions-empty__icon {
  display: grid;
  place-items: center;
  width: 3.25rem;
  height: 3.25rem;
  border-radius: 999px;
  font-size: 26px;
  background: color-mix(in oklab, var(--ion-color-primary) 10%, transparent);
  color: var(--ion-color-primary);
}
.subscriptions-empty ion-button {
  margin: 0;
  text-transform: none;
}
</style>
