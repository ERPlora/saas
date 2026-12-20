// Who pays a purchase of the Store, the same in every checkout dialog: the payer on file («Invoice to …»), whether its
// details have to be asked before paying, and saving them with the server's refusal kept for the dialog.
import type { FormModalError } from '@erplora/ui/components';
import { useCommand, useLiveClient } from '@erplora/ui/sdk';
import { computed, shallowRef } from 'vue';

import type { BillingProfileOut } from '../../frontend/sdk-types/store';
import { useErrorText } from '../../hubs/frontend/error-text';
import { type BillingDetailsDraft, draftFromProfile, emptyDraft } from './components/BillingDetailsForm.vue';

/** Where the server sends a sale it cannot tax: the payer's details answer it. */
export const DETAILS_CODES: ReadonlySet<string> = new Set([
  'billing.billing_location_required',
  'billing.tax_id_required',
  'billing.payer_required',
  'billing.uk_business_required',
  'billing.country_not_sold',
  'billing.business_required',
]);

/** Without a name, a country and a postal code, or when the payer is another account's (after a transfer). */
export function needsDetails(payer: BillingProfileOut): boolean {
  return payer.paid_by_another_account || !payer.billing_name || !payer.billing_country || !payer.billing_postal_code;
}

export function useCheckoutPayer(hubId: () => string) {
  const client = useLiveClient();
  const { forDialog } = useErrorText();
  const save = useCommand('hubs.billing_profile.update');

  const profile = shallowRef<BillingProfileOut | null>(null);
  const draft = shallowRef<BillingDetailsDraft>(emptyDraft());
  const dialogError = shallowRef<FormModalError | null>(null);

  const invoiceTo = computed(() => {
    const payer = profile.value;
    return payer ? [payer.billing_name, payer.tax_id].filter(Boolean).join(' · ') : '';
  });
  const detailsComplete = computed(() => {
    const d = draft.value;
    const named = d.same_as_business || (!!d.billing_name.trim() && !!d.billing_country);
    return named && !!d.billing_postal_code.trim();
  });

  /** The payer on file; the dialog adopts it only if the answer is still the one it waits for. */
  const read = () => client.api.call('hubs.billing_profile.get', { hub_id: hubId() });

  function adopt(payer: BillingProfileOut): void {
    profile.value = payer;
    draft.value = draftFromProfile(payer);
  }

  /** Saves the draft; `false` with the refusal in `dialogError`. */
  async function store(): Promise<boolean> {
    dialogError.value = null;
    try {
      profile.value = await save.run({ hub_id: hubId(), ...draft.value });
      return true;
    } catch {
      dialogError.value = forDialog(save.error.value);
      return false;
    }
  }

  return { profile, draft, dialogError, invoiceTo, detailsComplete, saving: save.pending, read, adopt, store };
}
