<script setup lang="ts">
// What waits above the businesses list for the account's answer: a notice per pending invitation («Accept» enters
// the business; «Decline» is handed to the page, which holds its confirmation) and per ownership offer, accepted or
// declined right here.
import { formatDateTime, InlineFeedback } from '@erplora/ui/components';
import { toastError, toastSuccess } from '@erplora/ui/shell';
import { useCommand } from '@erplora/ui/sdk';
import { useI18n } from 'vue-i18n';

import type { InvitationOut, OwnershipOfferOut } from '../../../frontend/sdk-types/hubs';
import { useErrorText } from '../error-text';
import { useAcceptInvitation } from '../invitations';
import AnswerButton from './AnswerButton.vue';

defineProps<{ invitations: InvitationOut[]; offers: OwnershipOfferOut[] }>();
const emit = defineEmits<{ decline: [invitation: InvitationOut] }>();

const { t } = useI18n();
const { text } = useErrorText();
const { accept, accepting } = useAcceptInvitation();
const acceptOffer = useCommand('hubs.ownership.accept');
const declineOffer = useCommand('hubs.ownership.decline');

async function answerOffer(offer: OwnershipOfferOut, yes: boolean): Promise<void> {
  const command = yes ? acceptOffer : declineOffer;
  try {
    await command.run({ id: offer.id });
    toastSuccess(yes ? t('hubs.list.ownership.accepted', { name: offer.hub.name }) : t('hubs.list.ownership.declined'));
  } catch {
    toastError(text(command.error.value));
  }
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
        @click="answerOffer(offer, true)"
      />
      <AnswerButton
        data-testid="offer-decline"
        answer="decline"
        size="small"
        :label="$t('hubs.list.ownership.decline')"
        :busy="declineOffer.pending.value"
        :disabled="acceptOffer.pending.value || declineOffer.pending.value"
        @click="answerOffer(offer, false)"
      />
    </template>
  </InlineFeedback>
</template>
