<script setup lang="ts">
// The Members of a business: the live `hubs.member.list` in a server-side DataTable — name (the account's own row
// marked), email, role, status and last access, a narrow table keeping the status and the role longest — and, per
// row, ONLY the actions the server computed for the account (`actions`: change role, remove, resend, cancel the
// invitation, transfer the ownership), two as buttons and the rest in «⋮». «Invite» when the account may invite
// (`invitable_roles`). Under the table, the places of the plan and what each role may do; above it, a pending
// ownership offer the owner can withdraw. Each action is a dialog of its own; «Resend» needs none. The list fills the
// section (a nested `.panel-fill` of the business's page) and sorts by any column on the server. The list needs only
// the business's id, so it is asked for when the tab mounts, with the page's own query (one `/api/live` stream); the
// tab shows once the business is there, since its pending offer and its dialogs need it.
import {
  businessStatusPill,
  DataTable,
  type DataTableAction,
  type DataTableActionEvent,
  type DataTableColumn,
  formatDateTime,
  InlineFeedback,
  StatusPill,
  type StatusPillSpec,
} from '@erplora/ui/components';
import { HubIcon, toastError, toastSuccess } from '@erplora/ui/shell';
import { useCommand, useLive } from '@erplora/ui/sdk';
import { IonButton } from '@ionic/vue';
import { computed, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';

import { useLiveState } from '../../../frontend/live-state';
import { MAX_ROWS, useServerTable } from '../../../frontend/server-table';
import type { BusinessDetailOut } from '../../../frontend/sdk-types/hubs';
import type { MemberAction, MemberRowOut } from '../../../frontend/sdk-types/hubs-members';
import { useErrorText } from '../error-text';
import { memberTexts } from '../member-texts';
import InviteModal from './InviteModal.vue';
import RemoveDialog from './RemoveDialog.vue';
import RoleModal from './RoleModal.vue';
import TransferDialog from './TransferDialog.vue';

const props = defineProps<{
  /** The business (`Hub.id`), from the address: all the list needs. */
  id: string;
  /** The business once `hubs.business.get` answers; nothing is shown until then. */
  business?: Pick<BusinessDetailOut, 'id' | 'name' | 'is_platform' | 'pending_transfer'>;
}>();

const PAGE_SIZES = [10, 25, 50, 100];

/** How each server action is painted: its icon, its short text (also its name for a screen reader) and its tone. */
const ACTIONS: Record<MemberAction, { icon: string; label: string; danger?: boolean }> = {
  change_role: { icon: 'ion:create-outline', label: 'hubs.members.actions.changeRole' },
  remove: { icon: 'ion:trash-outline', label: 'hubs.members.actions.remove', danger: true },
  resend: { icon: 'ion:mail-outline', label: 'hubs.members.actions.resend' },
  cancel: { icon: 'ion:close-outline', label: 'hubs.members.actions.cancel', danger: true },
  transfer: { icon: 'ion:swap-vertical-outline', label: 'hubs.members.actions.transfer' },
};

const { t, locale } = useI18n();
const resend = useCommand('hubs.member.resend');
const withdraw = useCommand('hubs.ownership.cancel');
const { text } = useErrorText();

const table = useServerTable({ pageSize: 50, pageSizes: PAGE_SIZES, sorts: ['name', 'email', 'role', 'status', 'last_opened_at'] });
const live = useLive('hubs.member.list', () => ({ hub_id: props.id, ...table.params.value }));
/** What the table's «Download» reads: the whole team in its order, without its page. */
const listQuery = computed(() => {
  const sort = table.params.value.sort;
  return { operation: 'hubs.member.list', params: { hub_id: props.id, ...(sort ? { sort } : {}) } };
});
// Truthful states: the stream down or no answer in time is the table's error.
const load = useLiveState(live);
const loadError = computed(() => (load.failed.value ? text(live.error.value) || t('saas.load.body') : undefined));
const rows = computed<MemberRowOut[]>(() => live.data.value?.rows ?? []);
const seats = computed(() => live.data.value?.seats ?? { used: 0, limit: null });
const invitableRoles = computed(() => live.data.value?.invitable_roles ?? []);
const freeRoles = computed(() => live.data.value?.free_roles ?? []);
const texts = computed(() => memberTexts(props.business));
table.followResult(live.data);

const columns = computed(() => [
  { key: 'name', label: t('hubs.members.columns.name'), cell: 'name', sortable: true },
  { key: 'email', label: t('hubs.members.columns.email'), cell: 'email', priority: 4, sortable: true },
  {
    key: 'role',
    label: t('hubs.members.columns.role'),
    format: (_: unknown, row: MemberRowOut) => row.role_label,
    exportKey: 'role_label',
    priority: 2,
    minWidth: '7rem',
    sortable: true,
  },
  { key: 'status', label: t('hubs.members.columns.status'), cell: 'status', exportKey: 'status_label', priority: 1, sortable: true },
  { key: 'last_opened_at', label: t('hubs.members.columns.lastAccess'), cell: 'last', priority: 3, sortable: true },
] satisfies DataTableColumn<MemberRowOut>[]);
const labels = computed(() => ({
  add: t('hubs.members.invite'),
  loadError: t('hubs.members.loadError'),
  retry: t('hubs.common.retry'),
}));
const entityLabel = computed(() => ({ one: t('hubs.members.recordSingular'), many: t('hubs.members.recordPlural') }));

/** The server's actions of each row (`row.actions`), for the table to fold: its first two are the row's buttons, so an
 *  invitation shows «Resend» and «Cancel invitation» and keeps «Change role» in «⋮», and a member shows «Change role»
 *  and «Remove». «Transfer ownership» lives only in «⋮» (delicate, and confirmed). */
const ORDER: MemberAction[] = ['resend', 'cancel', 'change_role', 'remove', 'transfer'];
const actions = computed<DataTableAction<MemberRowOut>[]>(() =>
  ORDER.map((id) => ({
    id,
    label: t(ACTIONS[id].label),
    icon: ACTIONS[id].icon,
    color: ACTIONS[id].danger ? 'danger' : 'primary',
    menuOnly: id === 'transfer',
    hidden: (row: MemberRowOut) => !row.actions.includes(id),
    loading: id === 'resend' ? (row: MemberRowOut) => resend.pending.value && target.value?.id === row.id : undefined,
  })),
);

function pill(row: MemberRowOut): StatusPillSpec {
  if (row.status === 'active') return businessStatusPill('active', locale.value);
  if (row.status === 'pending') return businessStatusPill('pending_invitation', locale.value);
  return { tone: 'neutral', label: row.status_label, busy: false };
}

function lastAccess(row: MemberRowOut): string {
  if (row.status !== 'active' && row.invited_at) return t('hubs.members.invitedOn', { date: formatDateTime(row.invited_at, locale.value) });
  return row.last_opened_at ? formatDateTime(row.last_opened_at, locale.value) : '—';
}

// ── The dialogs ───────────────────────────────────────────────────────────────────────────────
const inviting = shallowRef(false);
const target = shallowRef<MemberRowOut | null>(null);
const roleOpen = shallowRef(false);
const removeOpen = shallowRef(false);
const transferOpen = shallowRef(false);

function onAction({ actionId, row }: DataTableActionEvent<MemberRowOut>): void {
  void act(actionId as MemberAction, row);
}

async function act(action: MemberAction, row: MemberRowOut): Promise<void> {
  target.value = row;
  if (action === 'change_role') roleOpen.value = true;
  else if (action === 'remove' || action === 'cancel') removeOpen.value = true;
  else if (action === 'transfer') transferOpen.value = true;
  else await sendAgain(row);
}

async function sendAgain(row: MemberRowOut): Promise<void> {
  try {
    const sent = await resend.run({ id: row.id });
    toastSuccess(t('hubs.members.resent', { email: sent.email }));
  } catch {
    toastError(text(resend.error.value));
  }
}

async function withdrawOffer(id: string): Promise<void> {
  try {
    await withdraw.run({ id });
    toastSuccess(t('hubs.members.pendingTransfer.cancelled'));
  } catch {
    toastError(text(withdraw.error.value));
  }
}
</script>

<template>
  <div
    v-if="business"
    class="members-stack panel-fill"
  >
    <InlineFeedback
      v-if="business.pending_transfer"
      tone="warning"
      icon="ion:swap-vertical-outline"
      data-testid="members-transfer"
      :heading="$t('hubs.members.pendingTransfer.heading', { email: business.pending_transfer.to_email })"
    >
      {{ $t('hubs.members.pendingTransfer.body', { date: formatDateTime(business.pending_transfer.expires_at, locale) }) }}
      <template #actions>
        <ion-button
          data-testid="members-transfer-cancel"
          size="small"
          fill="outline"
          :disabled="withdraw.pending.value"
          @click="withdrawOffer(business.pending_transfer.id)"
        >
          <HubIcon
            slot="start"
            name="ion:close-outline"
            aria-hidden="true"
          />
          {{ $t('hubs.members.pendingTransfer.cancel') }}
        </ion-button>
      </template>
    </InlineFeedback>

    <DataTable
      testid="members"
      server-side
      fill
      :title="$t('hubs.members.title')"
      :rows="rows"
      :total="live.data.value?.total ?? 0"
      :page="table.page.value"
      :page-size="table.pageSize.value"
      :page-size-options="PAGE_SIZES"
      :page-size-chooser="table.pageSizeChooser(live.data.value?.total ?? 0)"
      :max-window="MAX_ROWS"
      :sort="table.sorted.value?.sort"
      :sort-dir="table.sorted.value?.dir"
      :loading="load.loading.value"
      :error="loadError"
      :addable="invitableRoles.length > 0"
      :labels="labels"
      :entity-label="entityLabel"
      :columns="columns"
      :list-query="listQuery"
      :actions="actions"
      @page-change="table.goToPage"
      @load-more="table.loadMore"
      @page-size-change="table.setPageSize"
      @sort-change="table.setSort"
      @add="inviting = true"
      @action="onAction"
      @retry="load.retry()"
    >
      <template #name="{ row }">
        <span class="member-name">
          <strong>{{ row.name }}</strong>
          <span
            v-if="row.is_me"
            class="member-you"
            data-testid="member-you"
          >{{ $t('hubs.members.you') }}</span>
        </span>
      </template>
      <template #email="{ row }">
        <span class="member-email">{{ row.email }}</span>
      </template>
      <template #status="{ row }">
        <StatusPill v-bind="pill(row)" />
      </template>
      <template #last="{ row }">
        <!-- A div, not the span DataTable clips with «…»: «Invited on Oct 11, 2026, 19:28» may wrap. -->
        <div
          class="member-last"
          data-testid="member-last"
        >
          {{ lastAccess(row) }}
        </div>
      </template>
    </DataTable>

    <p
      v-if="seats.limit !== null"
      class="members-seats"
      data-testid="members-seats"
    >
      {{ $t('hubs.members.seats', { used: seats.used, limit: seats.limit }) }}
    </p>

    <InlineFeedback
      tone="neutral"
      data-testid="members-roles"
      :heading="$t('hubs.members.rolesHeading')"
    >
      <span
        v-for="key in texts.roles"
        :key="key"
        class="roles-line"
      >{{ $t(key) }}</span>
    </InlineFeedback>

    <InviteModal
      v-model:open="inviting"
      :business="business"
      :invitable-roles="invitableRoles"
      :free-roles="freeRoles"
      :seats="seats"
      :free-role-text="texts.freeRole"
    />
    <RoleModal
      v-model:open="roleOpen"
      :member="target"
    />
    <RemoveDialog
      v-model:open="removeOpen"
      :member="target"
      :business-name="business.name"
    />
    <TransferDialog
      v-model:open="transferOpen"
      :member="target"
      :business="business"
      :billing-text="texts.transferBilling"
    />
  </div>
</template>

<style scoped src="./buttons.css"></style>
<style scoped>
.members-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.member-name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
/* An invitation is named by its address: a long one breaks at the edge of its cell instead of spilling past it. */
.member-name > strong {
  min-width: 0;
  overflow-wrap: anywhere;
}
/* Never narrower than its word: beside a name that takes two lines it would break a letter per line. */
.member-you {
  flex: none;
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: color-mix(in oklab, var(--ion-text-color) 60%, transparent);
}
.member-email {
  overflow-wrap: anywhere;
}
.row-action {
  --color: var(--ion-color-primary);
  white-space: nowrap;
  text-transform: none;
}
.member-last {
  min-width: 0;
  white-space: normal;
}
.row-action.is-danger {
  --color: var(--ion-color-danger);
}
.members-seats {
  margin: -6px 0 0;
  font-size: 0.82rem;
  color: color-mix(in oklab, var(--ion-text-color) 65%, transparent);
}
.roles-line {
  display: block;
}
</style>
