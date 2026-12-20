<script setup lang="ts">
// The frame of a checkout dialog of the Store: what is bought and for whom, «Loading…» while the payer is read, the
// payer's details with «Continue» when they have to be asked, and then the paying step (the slot), which has no
// buttons of its own: Stripe's form pays.
import { FormModal, type FormModalError, InlineFeedback } from '@erplora/ui/components';
import { IonSpinner } from '@ionic/vue';

import BillingDetailsForm, { type BillingDetailsDraft } from './BillingDetailsForm.vue';

defineProps<{
  testid: string;
  title: string;
  /** «For Café Central · renews every year». */
  forLine: string;
  step: 'loading' | 'details' | 'pay';
  /** The details are being saved. */
  pending: boolean;
  submitDisabled: boolean;
  /** Why the details are asked, or what saving them got back. */
  error: FormModalError | null;
  /** The payer is still another account's (a business handed over). */
  anotherAccount: boolean;
}>();

const open = defineModel<boolean>('open', { default: false });
const draft = defineModel<BillingDetailsDraft>('draft', { required: true });
const emit = defineEmits<{ submit: [] }>();
</script>

<template>
  <FormModal
    v-model:open="open"
    :testid="testid"
    :title="title"
    :submit-label="$t('billing.details.continue')"
    submit-icon="ion:lock-closed-outline"
    :submit-disabled="submitDisabled"
    :pending="pending"
    :error="step === 'details' ? error : null"
    @submit="emit('submit')"
  >
    <template #default="{ fieldErrors }">
      <p
        class="checkout-for"
        data-testid="checkout-for"
      >
        {{ forLine }}
      </p>

      <div
        v-if="step === 'loading'"
        class="checkout-loading"
        role="status"
      >
        <ion-spinner
          name="crescent"
          aria-hidden="true"
        />
        {{ $t('billing.checkout.loading') }}
      </div>

      <template v-else-if="step === 'details'">
        <InlineFeedback
          v-if="anotherAccount"
          tone="warning"
          data-testid="checkout-another-account"
        >
          {{ $t('billing.details.anotherAccount') }}
        </InlineFeedback>
        <BillingDetailsForm
          v-model="draft"
          :field-errors="fieldErrors"
        />
      </template>

      <slot v-else />
    </template>

    <template
      v-if="step !== 'details'"
      #footer
    >
      <span />
    </template>
  </FormModal>
</template>

<style scoped>
.checkout-for {
  margin: 0 0 12px;
  font-size: 0.9rem;
  color: color-mix(in oklab, var(--ion-text-color) 75%, transparent);
}
.checkout-loading {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 16px 0;
  font-size: 0.9rem;
  color: color-mix(in oklab, var(--ion-text-color) 75%, transparent);
}
</style>
