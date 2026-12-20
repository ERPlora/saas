<script setup lang="ts">
// The paying step of a checkout dialog of the Store: whom the invoice goes to with «Change», the dialog's own notices
// (its slot), Stripe's place and what the payment is doing. Every failure is said with «Retry»: a silent spinner is the
// most expensive failure. The dialog keeps the Embedded Checkout (`useEmbeddedCheckout`) and mounts it in `place`.
import { InlineFeedback, StatusPill } from '@erplora/ui/components';
import { HubIcon } from '@erplora/ui/shell';
import { IonButton, IonItem, IonLabel, IonSpinner } from '@ionic/vue';
import { useTemplateRef } from 'vue';

import type { PayState } from '../embedded-checkout';

defineProps<{
  /** «Café Central SL · ESB12345678»; empty without a payer on file. */
  invoiceTo: string;
  state: PayState;
  /** What a failure says; empty for «Nothing was charged…». */
  error: string;
  /** What paying accepts, under the payment. */
  terms: string;
}>();

const emit = defineEmits<{ change: []; retry: [] }>();

const place = useTemplateRef<HTMLElement>('place');
defineExpose({ place });
</script>

<template>
  <ion-item
    v-if="invoiceTo"
    lines="none"
    class="checkout-invoice-to"
    data-testid="checkout-invoice-to"
  >
    <ion-label class="ion-text-wrap">
      <p class="checkout-muted">
        {{ $t('billing.checkout.invoiceTo') }}
      </p>
      {{ invoiceTo }}
    </ion-label>
    <ion-button
      slot="end"
      fill="clear"
      size="small"
      data-testid="checkout-change-details"
      :aria-label="$t('billing.checkout.change')"
      :title="$t('billing.checkout.change')"
      @click="emit('change')"
    >
      <HubIcon
        slot="icon-only"
        name="ion:create-outline"
        aria-hidden="true"
      />
    </ion-button>
  </ion-item>
  <slot />
  <div class="checkout-stripe">
    <span class="checkout-secure">
      <HubIcon
        name="ion:lock-closed-outline"
        aria-hidden="true"
      />
      {{ $t('billing.checkout.secure') }}
    </span>
    <InlineFeedback
      v-if="state === 'error'"
      tone="danger"
      :heading="$t('billing.checkout.loadError')"
      data-testid="checkout-error"
    >
      {{ error || $t('billing.checkout.loadErrorBody') }}
      <template #actions>
        <ion-button
          size="small"
          fill="outline"
          data-testid="checkout-retry"
          @click="emit('retry')"
        >
          <HubIcon
            slot="start"
            name="ion:refresh-outline"
            aria-hidden="true"
          />
          {{ $t('billing.checkout.retry') }}
        </ion-button>
      </template>
    </InlineFeedback>
    <div
      v-else-if="state === 'mounting'"
      class="checkout-loading"
      role="status"
    >
      <ion-spinner
        name="crescent"
        aria-hidden="true"
      />
      {{ $t('billing.checkout.loading') }}
    </div>
    <p
      v-else-if="state === 'completing'"
      class="checkout-paying"
      role="status"
    >
      <StatusPill
        tone="info"
        busy
        :label="$t('billing.checkout.paying')"
        data-testid="checkout-paying"
      />
    </p>
    <div
      v-show="state === 'mounted' || state === 'mounting'"
      ref="place"
      class="checkout-stripe__mount"
      data-testid="checkout-stripe"
    />
  </div>
  <p class="checkout-muted checkout-terms">
    {{ terms }}
  </p>
</template>

<style scoped>
.checkout-loading {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 16px 0;
  font-size: 0.9rem;
  color: color-mix(in oklab, var(--ion-text-color) 75%, transparent);
}
.checkout-invoice-to {
  --background: transparent;
  --padding-start: 12px;
  --inner-padding-end: 4px;
  --min-height: 0;
  margin-bottom: 12px;
  border: 1px solid var(--ion-border-color);
  border-radius: var(--ep-radius-sm, 10px);
  font-size: 0.9rem;
}
.checkout-invoice-to ion-label {
  margin: 8px 0;
  color: var(--ion-text-color);
}
.checkout-invoice-to .checkout-muted {
  margin: 0 0 2px;
}
.checkout-muted {
  font-size: 0.82rem;
  color: color-mix(in oklab, var(--ion-text-color) 72%, transparent);
}
.checkout-stripe {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}
.checkout-secure {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.82rem;
  font-weight: 600;
  color: color-mix(in oklab, var(--ion-text-color) 72%, transparent);
}
.checkout-stripe__mount {
  min-height: 0;
}
.checkout-paying {
  margin: 8px 0;
}
.checkout-terms {
  margin: 12px 0 0;
}
</style>
<style scoped src="../../../hubs/frontend/components/buttons.css"></style>
