<script setup lang="ts">
// Billing › Orders around its table: only an owner buys products and sees their orders, so the table follows the
// businesses the account owns: the one of the address (`?business=`, where Stripe comes back to after paying) or else
// the first. A business picked in the table goes into the address. Back from paying, a toast says it is complete.
import { EmptyState, InlineFeedback } from '@erplora/ui/components';
import { HubIcon } from '@erplora/ui/shell';
import { useLive } from '@erplora/ui/sdk';
import { IonButton, IonSkeletonText } from '@ionic/vue';
import { useRoute, useRouter } from 'vue-router';

import { useLiveState } from '../../../frontend/live-state';
import { useCheckoutReturn } from '../product-orders';
import { ownedBusinesses } from '../store';
import { useStoreBusiness } from '../store-business';
import OrdersTable from './OrdersTable.vue';

const route = useRoute();
const router = useRouter();

const list = useLive('hubs.business.list', { limit: 100 });
const listState = useLiveState(list, { isEmpty: (data) => ownedBusinesses(data.rows).length === 0 });
const asked = {
  get businessId() {
    const value = route.query.business;
    return typeof value === 'string' && value ? value : undefined;
  },
};
const { owned, chosenId } = useStoreBusiness(list, asked, (_event, id) => {
  void router.replace({ path: route.path, query: { ...route.query, business: id } });
});
useCheckoutReturn();
</script>

<template>
  <div class="orders panel-fill">
    <InlineFeedback
      v-if="listState.failed.value"
      tone="danger"
      :heading="$t('billing.store.businessesError')"
      data-testid="orders-businesses-error"
    >
      {{ $t('billing.load.reason') }}
      <template #actions>
        <ion-button
          size="small"
          data-testid="orders-businesses-retry"
          @click="listState.retry()"
        >
          <HubIcon
            slot="start"
            name="ion:refresh-outline"
            aria-hidden="true"
          />
          {{ $t('billing.orders.retry') }}
        </ion-button>
      </template>
    </InlineFeedback>

    <div
      v-else-if="listState.loading.value"
      class="orders-loading"
      data-testid="orders-loading"
      aria-busy="true"
    >
      <ion-skeleton-text
        v-for="line in 4"
        :key="line"
        animated
      />
    </div>

    <EmptyState
      v-else-if="listState.view.value === 'empty'"
      icon="cube-outline"
      :heading="$t('billing.orders.noBusiness.title')"
      :message="$t('billing.orders.noBusiness.body')"
      data-testid="orders-no-business"
    />

    <OrdersTable
      v-else-if="chosenId"
      v-model:business="chosenId"
      :businesses="owned"
    />
  </div>
</template>

<style scoped>
.orders {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.orders-loading {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.orders-loading ion-skeleton-text {
  height: 44px;
  margin: 0;
}
</style>
<style scoped src="../../../hubs/frontend/components/buttons.css"></style>
