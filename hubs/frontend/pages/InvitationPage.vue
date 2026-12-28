<script setup lang="ts">
// The invitation (`/invitation`, where the invitation email leads; `/invitations/:id` from the banners
// of the launcher and Businesses). A centred card, as the
// launcher, with every invitation waiting for the account's answer (the one asked for first): who
// invites and as what, «Accept and enter» (into the business at once) and «Decline» (confirmed). None
// waiting, or not the one asked for (expired after 7 days, already answered, sent to another email):
// «This invitation is no longer valid», with the panel and «Create my own business». Accepting takes the
// invitation out of the list too: the one accepted here says the person is part of the business, with «Open».
// Live data: `hubs.invitation.list_mine`, its states truthful (`useLiveState`): no answer
// in time is an error with «Retry», never a spinner for ever nor «no longer valid».
import { HubIcon, useSession } from '@erplora/ui/shell';
import { useLive } from '@erplora/ui/sdk';
import { IonButton, IonSpinner, onIonViewWillEnter } from '@ionic/vue';
import { computed, onMounted, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';

import { BUSINESSES, LAUNCHER } from '../../../accounts/frontend/paths';
import { useLiveState } from '../../../frontend/live-state';
import LoadFailed from '../../../frontend/LoadFailed.vue';
import type { InvitationOut } from '../../../frontend/sdk-types/hubs';
import AnswerButton from '../components/AnswerButton.vue';
import CardShell from '../components/CardShell.vue';
import DeclineDialog from '../components/DeclineDialog.vue';
import LaunchBusinesses from '../components/LaunchBusinesses.vue';
import { useAcceptInvitation } from '../invitations';

const props = defineProps<{
  /** The invitation asked for (a banner's link); every one without it (the email's link). */
  id?: string;
}>();

const { t } = useI18n();
const router = useRouter();
const session = useSession();
const live = useLive('hubs.invitation.list_mine', {});
const load = useLiveState(live);
const { accept, accepting, enter, joined: accepted } = useAcceptInvitation();

const declining = shallowRef<InvitationOut | null>(null);
const declineOpen = shallowRef(false);

/** The business joined from here, unless another invitation is asked for now. */
const joined = computed(() =>
  accepted.value && (!props.id || props.id === accepted.value.invitation) ? accepted.value.business : null,
);
/** While one is being accepted the list stays as it was: the live one may lose it before the answer comes. */
const waiting = computed<InvitationOut[]>((shown) =>
  accepting.value && accepting.value !== accepted.value?.invitation && shown ? shown : (live.data.value?.invitations ?? []),
);
const invitations = computed<InvitationOut[]>(() => {
  const all = waiting.value.filter((invitation) => invitation.id !== accepted.value?.invitation);
  const asked = all.find((invitation) => invitation.id === props.id);
  return asked ? [asked, ...all.filter((invitation) => invitation !== asked)] : all;
});
const loaded = computed(() => !!live.data.value);
/** Nothing to answer, or the one asked for is not waiting any more. */
const expired = computed(
  () => loaded.value && !joined.value && (invitations.value.length === 0 || (!!props.id && invitations.value[0]?.id !== props.id)),
);
const email = computed(() => session.user.value?.email ?? '');

const title = computed(() => {
  if (joined.value) return t('hubs.invitation.joined', { name: joined.value.name });
  return expired.value ? t('hubs.invitation.expired.title') : t('hubs.invitation.pageTitle');
});
const lead = computed(() => {
  if (joined.value) return '';
  return expired.value ? t('hubs.invitation.expired.lead') : t('hubs.invitation.lead');
});

function byLine(invitation: InvitationOut): string {
  return invitation.invited_by
    ? t('hubs.invitation.byLine', { inviter: invitation.invited_by, role: invitation.role_label })
    : invitation.role_label;
}

function decline(invitation: InvitationOut): void {
  declining.value = invitation;
  declineOpen.value = true;
}

/** The tab's name, each time the page comes on screen (Ionic reuses it). */
function entered(): void {
  document.title = `${t('hubs.invitation.pageTitle')} - ERPlora`;
}
onMounted(entered);
onIonViewWillEnter(entered);
</script>

<template>
  <CardShell
    icon="ion:mail-outline"
    :title="title"
    :lead="lead"
  >
    <!-- One stable element around the states: Ionic moves the dialog below out of the card while it
         is open, so Vue must never insert a state before it. -->
    <div class="card-body">
      <LoadFailed
        v-if="load.failed.value && !loaded"
        :heading="$t('hubs.invitation.loadError')"
        testid="invitation-error"
        retry-testid="invitation-retry"
        @retry="load.retry()"
      />

      <div
        v-else-if="!loaded"
        class="ion-text-center invite-loading"
        data-testid="invitation-loading"
      >
        <ion-spinner name="crescent" />
      </div>

      <LaunchBusinesses
        v-else-if="joined?.can_open"
        :rows="[joined]"
        :opening="accepting === accepted?.invitation ? joined.id : accepting"
        @open="enter"
      />

      <div
        v-else-if="expired || joined"
        class="ion-text-center"
        :data-testid="expired ? 'invitation-expired' : 'invitation-joined'"
      >
        <p
          v-if="expired"
          class="card-text"
        >
          {{ email ? $t('hubs.invitation.expired.body', { email }) : $t('hubs.invitation.expired.bodyNoEmail') }}
        </p>
        <ion-button
          data-testid="invitation-panel"
          expand="block"
          class="invite-main"
          @click="router.push(BUSINESSES)"
        >
          <HubIcon
            slot="start"
            name="ion:storefront-outline"
            aria-hidden="true"
          />
          {{ $t('hubs.common.goToPanel') }}
        </ion-button>
        <ion-button
          v-if="expired"
          data-testid="invitation-create-own"
          class="link-button"
          expand="block"
          fill="clear"
          @click="router.push(LAUNCHER)"
        >
          <HubIcon
            slot="start"
            name="ion:add-outline"
            aria-hidden="true"
          />
          {{ $t('hubs.invitation.expired.createOwn') }}
        </ion-button>
      </div>

      <template v-if="invitations.length && !expired">
        <div
          class="invite-list"
          :class="{ 'ion-margin-top': joined }"
        >
          <div
            v-for="invitation in invitations"
            :key="invitation.id"
            class="invite-card ion-padding"
            :data-testid="`invitation-${invitation.id}`"
          >
            <div class="invite-head">
              <HubIcon
                class="invite-icon"
                name="ion:storefront-outline"
                aria-hidden="true"
              />
              <div class="invite-text">
                <h2>{{ invitation.hub.name }}</h2>
                <p class="invite-by">
                  {{ byLine(invitation) }}
                </p>
              </div>
            </div>
            <div class="icon-pair">
              <AnswerButton
                data-testid="invitation-accept"
                answer="accept"
                class="icon-main"
                expand="block"
                :label="$t('hubs.invitation.accept')"
                :busy="accepting === invitation.id"
                :disabled="!!accepting"
                @click="accept(invitation)"
              />
              <AnswerButton
                data-testid="invitation-decline"
                answer="decline"
                class="icon-main"
                expand="block"
                :label="$t('hubs.invitation.decline')"
                :disabled="!!accepting"
                @click="decline(invitation)"
              />
            </div>
          </div>
        </div>
        <p
          class="shell-footnote ion-text-center"
          data-testid="invitation-foot"
        >
          {{ $t('hubs.invitation.foot') }}
        </p>
      </template>
    </div>

    <DeclineDialog
      v-model:open="declineOpen"
      :invitation="declining"
    />
  </CardShell>
</template>

<style scoped src="../components/buttons.css"></style>
<style scoped>
.card-text {
  margin: 0 0 16px;
  font-size: 0.9rem;
  line-height: 1.5;
  color: color-mix(in oklab, var(--ion-text-color) 70%, transparent);
}
.invite-loading {
  margin: 16px 0;
}
.invite-main {
  margin-top: 8px;
}
.invite-list {
  display: grid;
  gap: 12px;
}
.invite-card {
  border: 1px solid var(--ion-border-color);
  border-radius: 12px;
}
.invite-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 16px;
}
.invite-icon {
  flex: none;
  font-size: 22px;
  margin-top: 2px;
  color: color-mix(in oklab, var(--ion-text-color) 65%, transparent);
}
.invite-text {
  min-width: 0;
}
.invite-text h2 {
  margin: 0;
  font-size: 1rem;
  font-weight: 500;
  color: var(--ion-text-color);
}
.invite-by {
  margin: 2px 0 0;
  font-size: 0.8rem;
  color: color-mix(in oklab, var(--ion-text-color) 65%, transparent);
}
.shell-footnote {
  margin: 16px 0 0;
  font-size: 0.82rem;
  line-height: 1.5;
  color: color-mix(in oklab, var(--ion-text-color) 68%, transparent);
}
</style>
