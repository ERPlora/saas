<script setup lang="ts">
// Store › Products: the physical products on sale for the business chosen above (StoreShop's picker). «Buy» starts the
// order right from its card: the payment dialog opens with its session, and what stops the purchase is said under that
// button. The public web's buy link (`?buy=<slug>`) starts that purchase by itself once the business is known.
import { EmptyState, InlineFeedback } from '@erplora/ui/components';
import { HubIcon } from '@erplora/ui/shell';
import { IonButton, IonCard, IonCardContent, IonSkeletonText } from '@ionic/vue';

import { useBuyLink, useProductList, useProductPurchase } from '../product-orders';
import ProductCard from './ProductCard.vue';
import ProductCheckoutModal from './ProductCheckoutModal.vue';

const props = defineProps<{
  /** The business it sells to; `null` while the account's businesses load. */
  business: { id: string; name: string } | null;
  /** An unpaid invoice blocks what charges for the business. */
  blocked: boolean;
}>();

const { products, failed, retry } = useProductList();
const { buying, refusals, open, opened, buy } = useProductPurchase(() => props.business);
useBuyLink(products, () => props.business, buy);
</script>

<template>
  <section
    class="products"
    data-testid="store-products"
  >
    <InlineFeedback
      v-if="failed"
      tone="danger"
      :heading="$t('billing.products.loadError')"
      data-testid="products-error"
    >
      {{ $t('billing.load.reason') }}
      <template #actions>
        <ion-button
          size="small"
          data-testid="products-retry"
          @click="retry"
        >
          <HubIcon
            slot="start"
            name="ion:refresh-outline"
            aria-hidden="true"
          />
          {{ $t('billing.products.retry') }}
        </ion-button>
      </template>
    </InlineFeedback>

    <div
      v-else-if="!products || !business"
      class="products__grid"
      data-testid="products-loading"
      aria-busy="true"
    >
      <ion-card>
        <ion-card-content class="ion-padding">
          <ion-skeleton-text
            animated
            style="width: 50%; height: 18px"
          />
          <ion-skeleton-text
            animated
            style="width: 35%; height: 26px"
          />
          <ion-skeleton-text
            animated
            style="width: 100%; height: 44px"
          />
        </ion-card-content>
      </ion-card>
    </div>

    <EmptyState
      v-else-if="!products.length"
      icon="cube-outline"
      :heading="$t('billing.products.empty')"
      :message="$t('billing.products.emptyBody')"
      data-testid="products-empty"
    />

    <div
      v-else
      class="products__grid"
    >
      <ProductCard
        v-for="product in products"
        :key="product.slug"
        :product="product"
        :busy="buying === product.slug"
        :disabled="blocked"
        :refusal="refusals[product.slug] ?? ''"
        @buy="buy(product)"
      />
    </div>

    <ProductCheckoutModal
      v-if="business && opened"
      v-model:open="open"
      :business="business"
      :product="opened.product"
      :start="opened.start"
    />
  </section>
</template>

<style scoped>
.products {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.products__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 16px;
}
.products__grid > ion-card {
  margin: 0;
}
</style>
<style scoped src="../../../hubs/frontend/components/buttons.css"></style>
