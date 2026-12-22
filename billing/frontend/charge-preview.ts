// What confirming a change charges now. For a business Stripe bills already, `billing.checkout.start` answers
// `flow: "confirm"` with Stripe's prorated preview and the proration date the confirmation sends back, so the
// charge is the preview's to the cent; a business that does not pay yet answers `flow: "checkout"`.
import { type ApiError, useCommand } from '@erplora/ui/sdk';
import { computed, shallowRef } from 'vue';

import type { ChargePreviewOut, CheckoutStartIn } from '../../frontend/sdk-types/store';
import type { Speak } from './discount-text';

export type ChargePreviewState = 'idle' | 'loading' | 'ready' | 'checkout' | 'error';

/** The button that confirms a change of plan or of its billing: what it charges now, or just the change when that is nothing. */
export function planChangeLabel({ t, money }: Pick<Speak, 't' | 'money'>, preview: ChargePreviewOut | null): string {
  const due = preview?.amount_due_cents ?? 0;
  return due ? t('billing.proration.payAndChange', { amount: money(due) }) : t('billing.proration.change');
}

export function useChargePreview() {
  const start = useCommand('billing.checkout.start');
  const state = shallowRef<ChargePreviewState>('idle');
  const preview = shallowRef<ChargePreviewOut | null>(null);
  const error = shallowRef<ApiError | null>(null);
  /** The charge without its VAT. */
  const netCents = computed(() => (preview.value ? preview.value.amount_due_cents - preview.value.tax_cents : 0));

  async function load(input: CheckoutStartIn): Promise<void> {
    state.value = 'loading';
    preview.value = null;
    error.value = null;
    try {
      const answer = await start.run(input);
      preview.value = answer.preview;
      state.value = answer.flow === 'confirm' && answer.preview ? 'ready' : 'checkout';
    } catch {
      error.value = start.error.value;
      state.value = 'error';
    }
  }

  return { state, preview, error, netCents, load };
}
