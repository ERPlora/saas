<script setup lang="ts">
// What waits above the businesses list for the account's answer: a notice per pending invitation («Accept» enters
// the business; «Decline» is handed to the page, which holds its confirmation) and per ownership offer, accepted
// right here and declined after a confirmation: an ✕ at the end of a notice also reads as closing the notice.
import { ConfirmDialog, formatDateTime, InlineFeedback } from '@erplora/ui/components';
import { toastError, toastSuccess } from '@erplora/ui/shell';
import { useCommand } from '@erplora/ui/sdk';
import { ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';

import type { InvitationOut, OwnershipOfferOut } from '../../../frontend/sdk-types/hubs';
import { useErrorText } from '../error-text';
import { useAcceptInvitation } from '../invitations';
import AnswerButton from './AnswerButton.vue';

defineProps<{ invitations: InvitationOut[]; offers: OwnershipOfferOut[] }>();
const emit = defineEmits<{ decline: [invitation: InvitationOut] }>();

const { t } = useI18n();
const { text, forDialog } = useErrorText();
const { accept, accepting } = useAcceptInvitation();
const acceptOffer = useCommand('hubs.ownership.accept');
const declineOffer = useCommand('hubs.ownership.decline');
const declining = shallowRef<OwnershipOfferOut | null>(null);
const declineOpen = ref(false);

async function acceptTheOffer(offer: OwnershipOfferOut): Promise<void> {
  try {
    await acceptOffer.run({ id: offer.id });
    toastSuccess(t('hubs.list.ownership.accepted', { name: offer.hub.name }));
  } catch {
    toastError(text(acceptOffer.error.value));
  }
}

function askDeclineOffer(offer: OwnershipOfferOut): void {
  declineOffer.error.value = null;
  declining.value = offer;
  declineOpen.value = true;
}

async function declineTheOffer(): Promise<void> {
  if (!declining.value) return;
  try {
    await declineOffer.run({ id: declining.value.id });
  } catch {
    return; // `declineOffer.error` is shown in the dialog.
  }
  toastSuccess(t('hubs.list.ownership.declined'));
  declineOpen.value = false;
}
</script>

<template>
  <InlineFeedback
    v-for="invitation in invitations"
    :key="invitation.id"
    tone="info"
    icon="ion:mail-outline"
    :data-testid="`businesses-invitation-${invitation.id}`"
    :heading="$t('hubs.list.invitation.heading', { name: invitation.hub.name })"
  >
    {{
      invitation.invited_by
        ? $t('hubs.list.invitation.body', { inviter: invitation.invited_by, role: invitation.role_label })
        : $t('hubs.list.invitation.bodyNoInviter', { role: invitation.role_label })
    }}
    <template #actions>
      <AnswerButton
        data-testid="invitation-accept"
        answer="accept"
        size="small"
        :label="$t('hubs.invitation.accept')"
        :busy="accepting === invitation.id"
        :disabled="!!accepting"
        @click="accept(invitation)"
      />
      <AnswerButton
        data-testid="invitation-decline"
        answer="decline"
        size="small"
        :label="$t('hubs.invitation.decline')"
        :disabled="!!accepting"
        @click="emit('decline', invitation)"
      />
    </template>
  </InlineFeedback>

  <InlineFeedback
    v-for="offer in offers"
    :key="offer.id"
    tone="info"
    icon="ion:swap-vertical-outline"
    :data-testid="`businesses-offer-${offer.id}`"
    :heading="$t('hubs.list.ownership.heading', { from: offer.from_email, name: offer.hub.name })"
  >
    {{ $t('hubs.list.ownership.body', { date: formatDateTime(offer.expires_at, $i18n.locale) }) }}
    <template #actions>
      <AnswerButton
        data-testid="offer-accept"
        answer="accept"
        size="small"
        :label="$t('hubs.list.ownership.accept')"
        :busy="acceptOffer.pending.value"
        :disabled="acceptOffer.pending.value || declineOffer.pending.value"
        @click="acceptTheOffer(offer)"
      />
      <AnswerButton
        data-testid="offer-decline"
        answer="decline"
        size="small"
        :label="$t('hubs.list.ownership.decline')"
        :disabled="acceptOffer.pending.value || declineOffer.pending.value"
        @click="askDeclineOffer(offer)"
      />
    </template>
  </InlineFeedback>

  <ConfirmDialog
    v-model:open="declineOpen"
    testid="offer-decline-dialog"
    tone="danger"
    confirm-icon="ion:close-outline"
    :title="$t('hubs.list.ownership.declineTitle')"
    :message="declining ? $t('hubs.list.ownership.declineMessage', { from: declining.from_email, name: declining.hub.name }) : ''"
    :confirm-label="$t('hubs.list.ownership.decline')"
    :pending="declineOffer.pending.value"
    :error="forDialog(declineOffer.error.value)"
    @confirm="declineTheOffer"
    @cancel="declineOffer.error.value = null"
  />
</template>
