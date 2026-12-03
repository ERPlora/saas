<script setup lang="ts">
// Invited, without a business of one's own, the entry's card is the invitation: accept and enter, decline, or create
// one's own. The page runs the acceptance and holds the decline dialog, so each button hands its answer back to it.
import { HubIcon } from '@erplora/ui/shell';
import { IonButton } from '@ionic/vue';

import type { InvitationOut } from '../../../frontend/sdk-types/hubs';
import AnswerButton from './AnswerButton.vue';

defineProps<{ invitation: InvitationOut; accepting: string | null }>();
const emit = defineEmits<{ accept: [invitation: InvitationOut]; decline: [invitation: InvitationOut]; createOwn: [] }>();
</script>

<template>
  <div class="button-pair launch-main">
    <AnswerButton
      data-testid="launch-accept"
      answer="accept"
      class="icon-main"
      expand="block"
      :label="$t('hubs.invitation.accept')"
      :busy="accepting === invitation.id"
      :disabled="!!accepting"
      @click="emit('accept', invitation)"
    />
    <AnswerButton
      data-testid="launch-decline"
      answer="decline"
      class="icon-main"
      expand="block"
      :label="$t('hubs.invitation.decline')"
      :disabled="!!accepting"
      @click="emit('decline', invitation)"
    />
  </div>
  <ion-button
    data-testid="launch-create-own"
    class="link-button"
    expand="block"
    fill="clear"
    @click="emit('createOwn')"
  >
    <HubIcon
      slot="start"
      name="ion:add-outline"
      aria-hidden="true"
    />
    {{ $t('hubs.launch.invited.createOwn') }}
  </ion-button>
</template>

<style scoped src="./buttons.css"></style>
<style scoped>
.launch-main {
  margin-top: 16px;
}
.link-button {
  margin-top: 10px;
}
</style>
