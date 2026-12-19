<script setup lang="ts">
// One physical product on sale in the Store, an entity card: its name, its price without VAT with shipping included,
// «Buy», and what stopped buying it right under that button (it speaks of this product, so it is never a toast).
import { InlineFeedback } from '@erplora/ui/components';
import { HubIcon } from '@erplora/ui/shell';
import { IonButton, IonCard, IonCardContent, IonSpinner } from '@ionic/vue';
import { computed, useId } from 'vue';
import { useI18n } from 'vue-i18n';

import type { ProductOut } from '../../../frontend/sdk-types/billing-products';
import { formatCents } from '../format';

const props = defineProps<{
  product: ProductOut;
  /** Its order is on its way. */
  busy: boolean;
  /** The business cannot buy (an unpaid invoice, said above the Store). */
  disabled: boolean;
  /** What stopped its purchase; empty when nothing did. */
  refusal: string;
}>();

const emit = defineEmits<{ buy: [] }>();

const { locale } = useI18n();
const refusalId = useId();
const price = computed(() => formatCents(props.product.price_cents, locale.value));
</script>

<template>
  <ion-card
    class="product-card"
    :data-testid="`product-${product.slug}`"
  >
    <ion-card-content class="ion-padding product-card__content">
      <div class="product-card__head">
        <span class="tile-icon"><HubIcon
          name="ion:cube-outline"
          aria-hidden="true"
        /></span>
        <h2
          class="card-title"
          data-testid="product-name"
        >
          {{ product.name }}
        </h2>
      </div>
      <span
        class="product-card__price"
        data-testid="product-price"
      >{{ $t('billing.products.price', { price }) }}</span>
      <p class="card-text">
        {{ $t('billing.products.shipping') }}
      </p>
      <ion-button
        expand="block"
        :disabled="busy || disabled"
        :aria-describedby="refusal ? refusalId : undefined"
        data-testid="product-buy"
        @click="emit('buy')"
      >
        <ion-spinner
          v-if="busy"
          slot="start"
          name="crescent"
          aria-hidden="true"
        />
        {{ $t('billing.products.buy') }}
      </ion-button>
      <InlineFeedback
        v-if="refusal"
        :id="refusalId"
        tone="danger"
        role="alert"
        data-testid="product-refusal"
      >
        {{ refusal }}
      </InlineFeedback>
    </ion-card-content>
  </ion-card>
</template>

<style scoped>
.product-card {
  margin: 0;
  display: flex;
  flex-direction: column;
}
.product-card__content {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1 1 auto;
}
.product-card__head {
  display: flex;
  gap: 12px;
  align-items: center;
}
.tile-icon {
  display: inline-grid;
  place-items: center;
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 10px;
  font-size: 22px;
  color: var(--ion-color-primary);
  background: color-mix(in oklab, var(--ion-color-primary) 12%, transparent);
}
.card-title {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: var(--ion-text-color);
}
.card-text {
  margin: 0;
  font-size: 0.88rem;
  line-height: 1.45;
  color: color-mix(in oklab, var(--ion-text-color) 75%, transparent);
}
.product-card__price {
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--ion-text-color);
}
</style>
<style scoped src="../../../hubs/frontend/components/buttons.css"></style>
