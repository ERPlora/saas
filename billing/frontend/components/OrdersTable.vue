<script setup lang="ts">
// Billing › Orders: the paid and shipped orders of the business chosen in the toolbar, live and newest first (the
// server's order), in the panel's one server-side table. A narrow table keeps the status longest; the rest waits under
// the row. «Download» takes the list as it shows, with the address in its parts and the status in words.
import {
  DataTable,
  type DataTableColumn,
  StatusPill,
  tablePaging,
  useLiveList,
  useServerTable,
} from '@erplora/ui/components';
import { HubIcon, WebOnly } from '@erplora/ui/shell';
import { IonButton, IonSelect, IonSelectOption } from '@ionic/vue';
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';

import { STORE } from '../../../accounts/frontend/paths';
import { useLiveState } from '../../../frontend/live-state';
import type { OrderOut } from '../../../frontend/sdk-types/billing-products';
import type { BusinessRowOut } from '../../../frontend/sdk-types/hubs';
import { useErrorText } from '../../../hubs/frontend/error-text';
import { formatCents, formatDate } from '../format';
import { orderTone, shippingAddress } from '../product-orders';

defineProps<{
  /** The businesses the account owns: only an owner buys products and sees their orders. */
  businesses: BusinessRowOut[];
}>();

const business = defineModel<string>('business', { required: true });

const { t, locale } = useI18n();
const { text } = useErrorText();

const table = useServerTable({ pageSize: 25, filters: () => ({ hub_id: business.value }) });
const paging = tablePaging(table);
const live = useLiveList('billing.order.list', () => ({ ...table.query.value, hub_id: business.value }), () => table.windows.value);
const rows = computed<OrderOut[]>(() => live.data.value?.rows ?? []);
/** Loading, failed (the query, the stream, or nothing in time) or a real answer: never «No orders yet» on a failure. */
const state = useLiveState(live, { isEmpty: (data) => data.total === 0 });
const loadError = computed(() => (state.failed.value ? text(state.error.value) || t('billing.load.reason') : undefined));

const NONE = '—';
const day = (value: string | null) => (value ? formatDate(value, locale.value) : NONE);

/** What was bought, its status, when it was paid and for how much. */
const purchase = computed(() => [
  {
    key: 'product',
    label: t('billing.orders.columns.product'),
    format: (_: unknown, row: OrderOut) => row.product.name,
    exportKey: 'product.name',
  },
  {
    key: 'status',
    label: t('billing.orders.columns.status'),
    cell: 'status',
    priority: 1,
    exportOptions: (['paid', 'shipped'] as const).map((value) => ({ value, label: t(`billing.orders.status.${value}`) })),
  },
  {
    key: 'paid_at',
    label: t('billing.orders.columns.paidAt'),
    priority: 3,
    minWidth: '7.5rem',
    format: (_: unknown, row: OrderOut) => day(row.paid_at),
  },
  {
    key: 'net_cents',
    label: t('billing.orders.columns.amount'),
    align: 'right',
    priority: 2,
    minWidth: '6.5rem',
    format: (_: unknown, row: OrderOut) => formatCents(row.net_cents, locale.value),
  },
] satisfies DataTableColumn<OrderOut>[]);

/** Where it goes and how it is on its way. */
const delivery = computed(() => [
  {
    key: 'shipping',
    label: t('billing.orders.columns.shipping'),
    priority: 5,
    minWidth: '12rem',
    format: (_: unknown, row: OrderOut) => shippingAddress(row.shipping),
    exportKey: 'shipping.line1',
  },
  { key: 'shipping.postal_code', label: t('billing.orders.columns.postalCode'), exportOnly: true },
  { key: 'shipping.city', label: t('billing.orders.columns.city'), exportOnly: true },
  {
    key: 'tracking',
    label: t('billing.orders.columns.tracking'),
    priority: 4,
    format: (_: unknown, row: OrderOut) => row.tracking || NONE,
  },
  {
    key: 'shipped_at',
    label: t('billing.orders.columns.shippedAt'),
    priority: 6,
    minWidth: '7.5rem',
    format: (_: unknown, row: OrderOut) => day(row.shipped_at),
  },
] satisfies DataTableColumn<OrderOut>[]);
const columns = computed(() => [...purchase.value, ...delivery.value]);

const labels = computed(() => ({ loadError: t('billing.orders.loadError'), retry: t('billing.orders.retry') }));
const entityLabel = (count: number) => t('billing.orders.entity', count);
const productsLink = computed(() => `${STORE}/products?business=${encodeURIComponent(business.value)}`);
</script>

<template>
  <DataTable
    testid="orders"
    server-side
    fill
    :title="$t('billing.orders.title')"
    :rows="rows"
    :total="live.data.value?.total ?? 0"
    v-bind="paging"
    :loading="state.loading.value"
    :error="loadError"
    :labels="labels"
    :entity-label="entityLabel"
    :columns="columns"
    :list-query="{ operation: 'billing.order.list', params: { ...table.query.value } }"
    route-query
    @retry="state.retry()"
  >
    <template #filters>
      <ion-select
        class="orders-business"
        interface="popover"
        :aria-label="$t('billing.orders.business')"
        :value="business"
        data-testid="orders-business"
        @ion-change="business = String($event.detail.value)"
      >
        <ion-select-option
          v-for="row in businesses"
          :key="row.id"
          :value="row.id"
        >
          {{ row.name }}
        </ion-select-option>
      </ion-select>
    </template>

    <template #status="{ row }">
      <StatusPill
        :tone="orderTone(row.status)"
        :label="$t(`billing.orders.status.${row.status}`)"
        size="sm"
      />
    </template>

    <template #empty>
      <div
        class="orders-empty"
        data-testid="orders-empty"
      >
        <span class="orders-empty__icon"><HubIcon
          name="ion:cube-outline"
          aria-hidden="true"
        /></span>
        <strong class="orders-empty__title">{{ $t('billing.orders.empty.title') }}</strong>
        <span>{{ $t('billing.orders.empty.body') }}</span>
        <WebOnly>
          <ion-button
            :router-link="productsLink"
            data-testid="orders-empty-products"
          >
            {{ $t('billing.orders.empty.products') }}
          </ion-button>
        </WebOnly>
      </div>
    </template>
  </DataTable>
</template>

<style scoped>
.orders-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  max-width: 28rem;
  text-align: center;
}
.orders-empty__icon {
  display: grid;
  place-items: center;
  width: 3.25rem;
  height: 3.25rem;
  border-radius: 999px;
  font-size: 26px;
  background: color-mix(in oklab, var(--ion-color-primary) 10%, transparent);
  color: var(--ion-color-primary);
}
.orders-empty__title {
  font-size: 1rem;
}
.orders-empty ion-button {
  margin: 0;
  text-transform: none;
}
</style>
