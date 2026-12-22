<script setup lang="ts">
// The danger card of Account → Profile (mockups `account.html` «profile», «Eliminar tu cuenta»; on every surface:
// Google Play asks for it in the apps). It says up front which businesses hold the account — those it owns
// (transfer or delete them; ERPlora's own, which nobody deletes, only transfer it) and those it pays for without owning
// them (`is_payer`: their owner enters their own payment details) — named in one line, each linked to where it is let
// go, and keeps «Delete account» off meanwhile. A
// business in its 90 days of deletion holds nobody. Read from `hubs.business.list`, the operation the server reads
// for the same rule (`accounts.services.businesses_holding`); the server decides in the end
// (DeleteAccountDialog shows its 409 too). Until that list is known — loading, failed, or no answer in time —
// nothing says the account is free to go: «Delete account» stays off, and a failure is said with «Retry».
import { formatQuantity } from '@erplora/ui/components';
import { HubIcon } from '@erplora/ui/shell';
import { useLive } from '@erplora/ui/sdk';
import { IonButton, IonCard, IonCardContent } from '@ionic/vue';
import { computed, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';

import LoadFailed from '../../../frontend/LoadFailed.vue';
import { useLiveState } from '../../../frontend/live-state';
import type { ProfileOut } from '../../../frontend/sdk-types/accounts';
import type { BusinessRowOut } from '../../../frontend/sdk-types/hubs';
import { letGoPage } from '../paths';
import DeleteAccountDialog from './DeleteAccountDialog.vue';

defineProps<{
  profile: Pick<ProfileOut, 'email'>;
}>();

/** The businesses read at once: an account with more is rare, and the server checks all of them anyway. */
const BUSINESS_PAGE = 100;

const { locale } = useI18n();
const live = useLive('hubs.business.list', () => ({ limit: BUSINESS_PAGE, offset: 0 }));
const state = useLiveState(live, { isEmpty: (data) => data.rows.length === 0 });
/** The server answered which businesses there are: only then may the card say whether any holds the account. */
const known = computed(() => state.view.value === 'empty' || state.view.value === 'ready');
const rows = computed<BusinessRowOut[]>(() => live.data.value?.rows ?? []);
const kept = computed(() => rows.value.filter((row) => !row.deletion_requested_at));
const owned = computed(() => kept.value.filter((row) => row.role === 'hub_owner'));
const deletable = computed(() => owned.value.filter((row) => !row.is_platform));
const ownsPlatform = computed(() => owned.value.length > deletable.value.length);
const paid = computed(() => kept.value.filter((row) => row.role !== 'hub_owner' && row.is_payer));
const held = computed(() => owned.value.length > 0 || paid.value.length > 0);

/**
 * The businesses that hold the account, named in ONE line as the person's language joins them («A, B y C»),
 * each name a link to where it is let go: not a stack of links, so the page stays clean. The sentence above says what
 * to do.
 */
const heldParts = computed<Array<{ business?: BusinessRowOut; text?: string }>>(() => {
  const list = owned.value.length ? owned.value : paid.value;
  let next = 0;
  return new Intl.ListFormat(locale.value, { type: 'conjunction' })
    .formatToParts(list.map((business) => business.name))
    .map((part) => (part.type === 'element' ? { business: list[next++] } : { text: part.value }));
});
const deleting = shallowRef(false);
</script>

<template>
  <ion-card
    class="danger-card"
    data-testid="profile-danger"
  >
    <ion-card-content class="ion-padding">
      <div class="card-row">
        <div class="card-row__text">
          <h2 class="card-row__title">
            {{ $t('accounts.account.delete.title') }}
          </h2>
          <template v-if="owned.length">
            <p
              v-if="deletable.length"
              class="card-text"
            >
              {{ $t('accounts.account.delete.owns', { n: formatQuantity(deletable.length, locale) }, deletable.length) }}
            </p>
            <p
              v-if="ownsPlatform"
              class="card-text"
            >
              {{ $t('accounts.account.delete.ownsPlatform') }}
            </p>
          </template>
          <p
            v-else-if="paid.length"
            class="card-text"
          >
            {{ $t('accounts.account.delete.pays', { n: formatQuantity(paid.length, locale) }, paid.length) }}
          </p>
          <p
            v-else
            class="card-text"
          >
            {{ $t('accounts.account.delete.lead') }}
          </p>
          <LoadFailed
            v-if="state.failed.value"
            class="held-error"
            testid="profile-danger-error"
            retry-testid="profile-danger-retry"
            :heading="$t('accounts.account.delete.loadError')"
            :message="$t('accounts.account.delete.loadErrorBody')"
            @retry="state.retry()"
          />
          <p
            v-else-if="held"
            class="held-line"
            data-testid="profile-danger-businesses"
          >
            <template
              v-for="(part, index) in heldParts"
              :key="index"
            >
              <router-link
                v-if="part.business"
                data-testid="profile-danger-business"
                :to="letGoPage(part.business)"
              >
                {{ part.business.name }}
              </router-link>
              <template v-else>
                {{ part.text }}
              </template>
            </template>
          </p>
        </div>
        <ion-button
          data-testid="profile-delete"
          fill="outline"
          color="danger"
          :disabled="!known || held"
          :aria-label="$t('accounts.account.delete.confirm')"
          :title="$t('accounts.account.delete.confirm')"
          @click="deleting = true"
        >
          <HubIcon
            slot="icon-only"
            name="lucide:user-x"
            aria-hidden="true"
          />
        </ion-button>
      </div>
    </ion-card-content>
  </ion-card>
  <DeleteAccountDialog
    v-model:open="deleting"
    :profile="profile"
  />
</template>

<style scoped src="./account-card.css"></style>
<style scoped>
.danger-card {
  border: 1px solid color-mix(in oklab, var(--ion-color-danger) 35%, transparent);
}
.danger-card .card-row {
  padding: 0;
}
.held-error {
  margin-top: 8px;
}
.held-line {
  margin: 8px 0 0;
  font-size: 0.9rem;
  line-height: 1.5;
}
.held-line a {
  font-weight: 500;
  color: var(--ion-color-primary);
  text-decoration: none;
}
.held-line a:hover,
.held-line a:focus-visible {
  text-decoration: underline;
}
</style>
