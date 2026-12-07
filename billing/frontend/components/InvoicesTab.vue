<script setup lang="ts">
// Billing → Invoices: ERPlora's invoices of every business the account owns or pays, live, in a server-side
// DataTable named by their number and sorted on the server; a narrow table keeps the status and the amount longest.
//   - A credit note shows «Credit note» and the invoice it rectifies, with its VeriFactu type and reason.
//   - The filters (business, status, year), behind the table's funnel, live in the address, so Subscriptions links
//     here with them; an unknown `?business=` shows every invoice, saying so.
//   - «Download PDF (n)» is its icon and the count of the issued ones; a note above the list names the ones without
//     a PDF: unpaid (none until it is paid) or still being issued.
//   - «Download Excel» is the CSV of everything the filters show. When it falls to a second line it folds to its
//     icon and the search narrows (`toolbar-fit.ts`); on a phone it reads «Excel».
// Files are saved only when the answer is the file (`browser.ts`): one still being issued (404) says so, the
// invoice service down (503) says it, and nothing is ever saved as `pdf.json`.
import {
  DataTable,
  type DataTableAction,
  type DataTableActionEvent,
  type DataTableColumn,
  type DataTableFilterField,
  type DataTableFilters,
  InlineFeedback,
  StatusPill,
} from '@erplora/ui/components';
import { HubIcon, toastError, useSurface, WebOnly } from '@erplora/ui/shell';
import { type ApiError, useLive, useLiveClient } from '@erplora/ui/sdk';
import { IonButton } from '@ionic/vue';
import { type ComponentPublicInstance, computed, shallowRef, useTemplateRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRoute, useRouter } from 'vue-router';

import { BILLING, STORE } from '../../../accounts/frontend/paths';
import { useLiveState } from '../../../frontend/live-state';
import { MAX_ROWS, useServerTable } from '../../../frontend/server-table';
import { useErrorText } from '../../../hubs/frontend/error-text';
import type { InvoiceFilterIn, InvoicePaymentStatus, InvoiceRowOut } from '../../../frontend/sdk-types/billing-invoices';
import { browser, operationUrl } from '../browser';
import { formatDate } from '../format';
import { useInvoicePdfs, useSelectedPdfs } from '../invoice-pdfs';
import { formatAmount, invoiceBusinesses, invoiceName, invoicePill, yearOptions } from '../invoices';
import { usePayInvoice } from '../pay';
import { useToolbarFit } from '../toolbar-fit';

const PAGE_SIZES = [10, 25, 50];
const STATUSES: InvoicePaymentStatus[] = ['paid', 'open'];
/** The filters the address keeps. */
const FILTER_KEYS = ['business', 'status', 'year'] as const;

const { t, locale } = useI18n();
const route = useRoute();
const router = useRouter();
const { text } = useErrorText();
const { isWeb } = useSurface();
const { pay, paying } = usePayInvoice();
const client = useLiveClient();

// ── The filters, in the address ─────────────────────────────────────────────────────────────────
const businessList = useLive('hubs.business.list', { limit: 100 });
const options = computed(() => invoiceBusinesses(businessList.data.value?.rows ?? [], locale.value));

const asked = computed(() => (typeof route.query.business === 'string' && route.query.business) || null);
const unknownBusiness = computed(() => !!asked.value && !!businessList.data.value && !options.value.some((row) => row.id === asked.value));
const hubId = computed(() => (unknownBusiness.value ? null : asked.value));
const status = computed(() => {
  const value = route.query.status;
  return typeof value === 'string' && (STATUSES as string[]).includes(value) ? (value as InvoicePaymentStatus) : null;
});
const year = computed(() => {
  const value = Number(route.query.year);
  return Number.isInteger(value) && value >= 2000 ? value : null;
});
const years = yearOptions();

const search = shallowRef('');
const table = useServerTable({ pageSize: 25, pageSizes: PAGE_SIZES, sorts: ['number', 'date', 'business', 'total_cents', 'status'] });

const query = computed({
  get: () => search.value,
  set: (value: string) => {
    search.value = value;
    table.goToPage(0);
  },
});

const filterFields = computed<DataTableFilterField[]>(() => [
  {
    key: 'business',
    type: 'select',
    label: t('billing.invoices.filters.business'),
    options: options.value.map((business) => ({ value: business.id, label: business.name })),
  },
  {
    key: 'status',
    type: 'select',
    label: t('billing.invoices.filters.status'),
    options: STATUSES.map((value) => ({ value, label: t(`billing.invoices.filters.${value}`) })),
  },
  { key: 'year', type: 'select', label: t('billing.invoices.filters.year'), options: years.map((y) => ({ value: String(y), label: String(y) })) },
]);
/** The filters of the address, as the table shows them: an unknown business is none. */
const tableFilters = computed<DataTableFilters>(() => ({
  ...(hubId.value ? { business: hubId.value } : {}),
  ...(status.value ? { status: status.value } : {}),
  ...(year.value ? { year: String(year.value) } : {}),
}));

/** The table's filters into the address (the search stays: it is the table's own box). */
function setFilters(next: DataTableFilters): void {
  const address = { ...route.query };
  for (const key of FILTER_KEYS) {
    if (next[key]) address[key] = next[key];
    else delete address[key];
  }
  void router.replace({ path: route.path, query: address });
}

function showAll(): void {
  const next = { ...route.query };
  delete next.business;
  delete next.status;
  delete next.year;
  search.value = '';
  void router.replace({ path: route.path, query: next });
}

const filters = computed<InvoiceFilterIn>(() => ({
  ...(hubId.value ? { hub_id: hubId.value } : {}),
  ...(status.value ? { status: status.value } : {}),
  ...(year.value ? { year: year.value } : {}),
  ...(search.value.trim() ? { search: search.value.trim() } : {}),
}));
const filtered = computed(() => Object.keys(filters.value).length > 0);

// Other filters, other invoices: from the first page, nothing selected.
watch(
  () => [hubId.value, status.value, year.value],
  () => {
    table.goToPage(0);
    selected.value = [];
  },
);

// ── The list ────────────────────────────────────────────────────────────────────────────────────
const live = useLive('billing.invoice.list', () => ({ ...filters.value, ...table.params.value }));
const rows = computed<InvoiceRowOut[]>(() => live.data.value?.rows ?? []);
/** Loading, failed (the query, the stream, or nothing in time) or a real answer: never «No invoices yet» on a
 *  failure. The businesses only feed the filter: their failure blocks nothing. */
const state = useLiveState(live, { isEmpty: (data) => data.total === 0 });
const loadError = computed(() => (state.failed.value ? text(state.error.value) || t('billing.load.reason') : undefined));

table.followResult(live.data);

const columns = computed(() => [
  {
    key: 'number',
    label: t('billing.invoices.columns.number'),
    cell: 'number',
    format: (_: unknown, row: InvoiceRowOut) => invoiceName(row),
    sortable: true,
  },
  {
    key: 'date',
    label: t('billing.invoices.columns.date'),
    priority: 3,
    minWidth: '7.5rem',
    format: (_: unknown, row: InvoiceRowOut) => formatDate(row.date, locale.value, 'UTC'),
    sortable: true,
  },
  {
    key: 'business',
    label: t('billing.invoices.columns.business'),
    priority: 4,
    format: (_: unknown, row: InvoiceRowOut) => row.business.name,
    sortable: true,
  },
  {
    key: 'total_cents',
    label: t('billing.invoices.columns.amount'),
    align: 'right',
    priority: 2,
    minWidth: '6.5rem',
    format: (_: unknown, row: InvoiceRowOut) => formatAmount(row.total_cents, row.currency, locale.value),
    sortable: true,
  },
  { key: 'status', label: t('billing.invoices.columns.status'), cell: 'status', priority: 1, sortable: true },
] satisfies DataTableColumn<InvoiceRowOut>[]);

const labels = computed(() => ({ loadError: t('billing.invoices.loadError'), retry: t('billing.invoices.retry') }));
const entityLabel = (count: number) => t('billing.invoices.entity', count);

/** Per row, what the server says (`actions`). On a phone they fold into «⋮», «Pay» too, so the status fits. */
const actions = computed<DataTableAction<InvoiceRowOut>[]>(() => [
  {
    id: 'pay',
    label: t('billing.invoices.pay'),
    icon: 'ion:card-outline',
    color: 'primary',
    showLabel: true,
    hidden: (row) => !isWeb.value || !row.actions.includes('pay'),
    disabled: (row) => !row.can.pay || !!paying.value,
    loading: (row) => paying.value === row.id,
  },
  {
    id: 'pdf',
    label: t('billing.invoices.pdf'),
    icon: 'ion:download-outline',
    color: 'primary',
    hidden: (row) => !row.actions.includes('pdf'),
    disabled: (row) => notIssued.value.has(row.id),
    loading: (row) => fetching.value.has(row.id),
  },
  {
    // Its page: lines, totals and who it is made out to.
    id: 'view',
    label: t('billing.invoicePage.view'),
    icon: 'ion:receipt-outline',
    color: 'medium',
  },
]);

function onAction({ actionId, row }: DataTableActionEvent<InvoiceRowOut>): void {
  if (actionId === 'pay' && row.can.pay) void pay(row);
  else if (actionId === 'pdf') void downloadPdfs([row]);
  else if (actionId === 'view') void router.push(`${BILLING}/invoices/${row.id}`);
}

// ── Credit notes ────────────────────────────────────────────────────────────────────────────────
/** What each credit note on screen rectifies (its number), asked once per credit note: the list does not
 *  carry it, its detail does (`billing.invoice.get`). */
const rectified = shallowRef(new Map<string, string>());
const lookedUp = new Set<string>();

async function lookUpRectified(id: string): Promise<void> {
  try {
    const detail = await client.api.call('billing.invoice.get', { id });
    if (detail.rectifies) rectified.value = new Map(rectified.value).set(id, detail.rectifies.number);
  } catch (error) {
    console.error('billing: what a credit note rectifies could not be read', error);
  }
}
watch(
  rows,
  (now) => {
    for (const row of now) {
      if (row.kind !== 'credit_note' || lookedUp.has(row.id)) continue;
      lookedUp.add(row.id);
      void lookUpRectified(row.id);
    }
  },
  { immediate: true },
);

/** What a credit note is: its VeriFactu type and reason («Credit note R1 · Duplicate charge»), or the server's
 *  word for it when it carries no type. */
function creditNoteLabel(row: InvoiceRowOut): string {
  const rectification = row.rectification;
  if (!rectification) return row.kind_label;
  return rectification.reason
    ? t('billing.invoices.rectification', { type: rectification.type, reason: rectification.reason })
    : t('billing.invoices.rectificationNoReason', { type: rectification.type });
}

/** The invoice a credit note rectifies, found by its number. */
function showRectified(number: string): void {
  query.value = number;
}

// ── Files ───────────────────────────────────────────────────────────────────────────────────────
/** The selection, kept across pages. */
const selected = shallowRef<string[]>([]);
const { notIssued, fetching, downloadPdfs } = useInvoicePdfs(rows);
const { selection, selectionNote } = useSelectedPdfs(rows, selected, notIssued);
const pdfSelectedName = computed(() => t('billing.invoices.pdfSelected', { count: selection.value.issued.length }));

function downloadSelected(): void {
  if (selection.value.issued.length) void downloadPdfs(selection.value.issued);
}

// ── The toolbar on one line ─────────────────────────────────────────────────────────────────────
const csvButton = useTemplateRef<ComponentPublicInstance>('csvButton');
const fit = useToolbarFit(computed(() => (csvButton.value?.$el as Element | undefined) ?? null));
// «Download PDF (n)» comes and goes with the selection: the full toolbar may fit again, or not.
watch(
  () => selected.value.length > 0,
  () => fit.retry(),
);

async function downloadCsv(): Promise<void> {
  try {
    await browser.download(operationUrl('billing.invoice.csv', filters.value), 'text/csv');
  } catch (error) {
    console.error('billing: the invoices CSV could not be downloaded', error);
    toastError(text(error as ApiError));
  }
}

// ── Empty ───────────────────────────────────────────────────────────────────────────────────────
/** Only a business on Free is filtered: it has no invoices, and says so. */
const freeBusiness = computed(() => {
  if (!hubId.value || status.value || year.value || search.value.trim()) return null;
  const row = options.value.find((business) => business.id === hubId.value);
  return row?.plan?.slug === 'free' ? row : null;
});
</script>

<template>
  <div :class="['invoices', 'panel-fill', { 'invoices--compact': fit.compact.value }]">
    <InlineFeedback
      v-if="unknownBusiness"
      tone="neutral"
      role="status"
      data-testid="invoices-unknown-business"
    >
      {{ $t('billing.invoices.unknownBusiness') }}
    </InlineFeedback>

    <InlineFeedback
      v-if="selectionNote"
      id="invoices-selection-note"
      tone="neutral"
      role="status"
      data-testid="invoices-selection-note"
    >
      {{ selectionNote }}
    </InlineFeedback>

    <DataTable
      v-model:search="query"
      v-model:selected="selected"
      testid="invoices"
      server-side
      searchable
      selectable
      fill
      :title="$t('billing.invoices.title')"
      :rows="rows"
      :total="live.data.value?.total ?? 0"
      :page="table.page.value"
      :page-size="table.pageSize.value"
      :page-size-options="PAGE_SIZES"
      :max-window="MAX_ROWS"
      :page-size-chooser="table.pageSizeChooser(live.data.value?.total ?? 0)"
      :sort="table.sorted.value?.sort"
      :sort-dir="table.sorted.value?.dir"
      :filters="tableFilters"
      :filter-fields="filterFields"
      :hide-toolbar-when-empty="!filtered"
      :loading="state.loading.value"
      :error="loadError"
      :search-placeholder="$t('billing.invoices.search')"
      :labels="labels"
      :entity-label="entityLabel"
      :columns="columns"
      :actions="actions"
      @page-change="table.goToPage"
      @load-more="table.loadMore"
      @page-size-change="table.setPageSize"
      @sort-change="table.setSort"
      @update:filters="setFilters"
      @action="onAction"
      @retry="state.retry()"
    >
      <template #toolbar>
        <ion-button
          v-if="selected.length"
          class="invoices-tool icon-action"
          size="small"
          fill="outline"
          data-testid="invoices-pdf-selected"
          :disabled="!selection.issued.length"
          :aria-label="pdfSelectedName"
          :title="pdfSelectedName"
          :aria-describedby="selectionNote ? 'invoices-selection-note' : undefined"
          @click="downloadSelected"
        >
          <HubIcon
            slot="start"
            name="ion:download-outline"
            aria-hidden="true"
          />
          <span aria-hidden="true">{{ selection.issued.length }}</span>
        </ion-button>
        <ion-button
          ref="csvButton"
          class="invoices-tool invoices-csv"
          size="small"
          fill="outline"
          data-testid="invoices-csv"
          :title="$t('billing.invoices.csvHint')"
          :aria-label="$t('billing.invoices.csv')"
          @click="downloadCsv"
        >
          <HubIcon
            slot="start"
            name="ion:download-outline"
            aria-hidden="true"
          />
          <span class="csv-label--long">{{ $t('billing.invoices.csv') }}</span>
          <span
            class="csv-label--short"
            aria-hidden="true"
          >{{ $t('billing.invoices.csvShort') }}</span>
        </ion-button>
      </template>

      <template #number="{ row }">
        <span class="invoice-number">
          <span class="invoice-number__name">{{ invoiceName(row) }}</span>
          <span
            v-if="row.kind === 'credit_note'"
            class="invoice-number__kind"
            data-testid="invoice-kind"
            :title="creditNoteLabel(row)"
          >{{ creditNoteLabel(row) }}</span>
          <button
            v-if="rectified.get(row.id)"
            type="button"
            class="invoice-number__link"
            data-testid="invoice-rectifies"
            @click="showRectified(rectified.get(row.id) ?? '')"
          >{{ $t('billing.invoices.rectifies', { number: rectified.get(row.id) }) }}</button>
        </span>
      </template>
      <template #status="{ row }">
        <StatusPill
          v-bind="invoicePill(row, locale)"
          size="sm"
        />
      </template>

      <template #empty>
        <div
          class="invoices-empty"
          data-testid="invoices-empty"
        >
          <span class="invoices-empty__icon"><HubIcon
            :name="filtered ? 'ion:file-tray-outline' : 'ion:receipt-outline'"
            aria-hidden="true"
          /></span>
          <template v-if="filtered">
            <span>{{ freeBusiness ? $t('billing.invoices.empty.freeBusiness', { name: freeBusiness.name }) : $t('billing.invoices.noMatches') }}</span>
            <ion-button
              fill="outline"
              size="small"
              data-testid="invoices-show-all"
              @click="showAll"
            >
              <HubIcon
                slot="start"
                name="ion:close-outline"
                aria-hidden="true"
              />
              {{ $t('billing.invoices.showAll') }}
            </ion-button>
          </template>
          <template v-else>
            <strong class="invoices-empty__title">{{ $t('billing.invoices.empty.title') }}</strong>
            <span>{{ $t('billing.invoices.empty.body') }}</span>
            <WebOnly>
              <ion-button
                :router-link="`${STORE}/plans`"
                data-testid="invoices-empty-plans"
              >
                <HubIcon
                  slot="start"
                  name="lucide:layers"
                  aria-hidden="true"
                />
                {{ $t('billing.invoices.empty.plans') }}
              </ion-button>
            </WebOnly>
          </template>
        </div>
      </template>
    </DataTable>
  </div>
</template>

<style scoped src="../../../hubs/frontend/components/buttons.css"></style>
<style scoped>
.invoices {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.invoices-tool {
  margin: 0;
  text-transform: none;
}
/* «Download Excel», «Excel» on a phone: there the toolbar stays on two lines (search, then the rest). */
.csv-label--short {
  display: none;
}
/* Folded (`toolbar-fit.ts`): «Download Excel» is its icon, named by its aria-label, and the search narrows
   (DataTable's own box: 22rem, at least 12rem), so the toolbar keeps one line from 641 px. */
@media (min-width: 641px) {
  .invoices--compact .csv-label--long {
    display: none;
  }
  .invoices--compact .invoices-csv > ion-icon {
    margin-inline-end: 0;
  }
  .invoices--compact :deep(.data-table__search) {
    flex-basis: 14rem;
  }
}
@media (max-width: 640px) {
  .csv-label--long {
    display: none;
  }
  .csv-label--short {
    display: inline;
  }
  /* A real tap target on a phone. */
  .invoices-tool {
    min-height: 44px;
  }
}
.invoice-number {
  display: inline-flex;
  flex-direction: column;
  min-width: 0;
}
/* The number names the row: on a narrow table it breaks at its hyphens instead of being cut. */
.invoice-number__name {
  font-weight: 600;
  overflow-wrap: anywhere;
}
.invoice-number__kind {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.78rem;
  color: var(--ep-text-secondary, color-mix(in oklab, var(--ion-text-color) 68%, transparent));
}
.invoice-number__link {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  font-size: 0.78rem;
  text-align: start;
  color: var(--ion-color-primary);
  text-decoration: underline;
  cursor: pointer;
}
.invoices-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  max-width: 28rem;
  text-align: center;
}
.invoices-empty__icon {
  display: grid;
  place-items: center;
  width: 3.25rem;
  height: 3.25rem;
  border-radius: 999px;
  font-size: 26px;
  background: color-mix(in oklab, var(--ion-color-primary) 10%, transparent);
  color: var(--ion-color-primary);
}
.invoices-empty__title {
  font-size: 1rem;
}
.invoices-empty ion-button {
  margin: 0;
  text-transform: none;
}
</style>
