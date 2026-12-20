// Who pays a purchase of the Store, the same in every checkout dialog: the payer on file, whether the details have to
// be asked first, and saving them with the server's refusal kept for the dialog.
import { describe, expect, it } from 'vitest';
import { defineComponent } from 'vue';

import { EMPTY_PROFILE, PROFILE } from './__tests__/checkout-modal';
import { apiError, describeCall, flush, mountBilling } from './__tests__/mount-billing';
import { DETAILS_CODES, needsDetails, useCheckoutPayer } from './checkout-payer';

type Payer = ReturnType<typeof useCheckoutPayer>;

async function setup(api: (call: ReturnType<typeof describeCall>) => Response) {
  let payer!: Payer;
  const Host = defineComponent({
    setup() {
      payer = useCheckoutPayer(() => 'cafe');
      return () => null;
    },
  });
  const m = await mountBilling(Host, { api: (call) => api(describeCall(call)) });
  return { ...m, payer };
}

describe('needsDetails', () => {
  it('asks the details without a name, a country or a postal code, or when another account pays', () => {
    expect(needsDetails(PROFILE)).toBe(false);
    expect(needsDetails(EMPTY_PROFILE)).toBe(true);
    expect(needsDetails({ ...PROFILE, billing_postal_code: '' })).toBe(true);
    expect(needsDetails({ ...PROFILE, paid_by_another_account: true })).toBe(true);
  });

  it('knows the refusals the payer’s details answer, and no other', () => {
    expect(DETAILS_CODES.has('billing.billing_location_required')).toBe(true);
    expect(DETAILS_CODES.has('billing.payer_required')).toBe(true);
    expect(DETAILS_CODES.has('billing.product_not_shipped_there')).toBe(false);
  });
});

describe('useCheckoutPayer', () => {
  it('reads the payer of the business and, once adopted, says whom the invoice goes to', async () => {
    const s = await setup(() => Response.json(PROFILE));
    const payer = await s.payer.read();
    expect(s.calls().map((c) => [c.method, c.path, c.query])).toEqual([['GET', '/api/hubs/billing-profile', { hub_id: 'cafe' }]]);
    expect(s.payer.invoiceTo.value).toBe('');
    s.payer.adopt(payer);
    expect(s.payer.invoiceTo.value).toBe('Café Central SL · ESB12345678');
    expect(s.payer.draft.value.billing_name).toBe('Café Central SL');
    expect(s.payer.detailsComplete.value).toBe(true);
  });

  it('saves the details for the business and keeps what the server answers', async () => {
    const s = await setup(({ method }) => Response.json(method === 'POST' ? { ...PROFILE, billing_name: 'Nuevo SL' } : EMPTY_PROFILE));
    s.payer.adopt(await s.payer.read());
    expect(s.payer.detailsComplete.value).toBe(false);
    s.payer.draft.value = { ...s.payer.draft.value, billing_name: 'Nuevo SL', billing_country: 'ES', billing_postal_code: '28001' };
    expect(s.payer.detailsComplete.value).toBe(true);
    expect(await s.payer.store()).toBe(true);
    expect(s.calls().at(-1)).toMatchObject({ method: 'POST', path: '/api/hubs/billing-profile', body: { hub_id: 'cafe', billing_name: 'Nuevo SL' } });
    expect(s.payer.invoiceTo.value).toBe('Nuevo SL · ESB12345678');
  });

  it('a refusal of the details is kept for the dialog, with its field, and cleared on the next try', async () => {
    let refuse = true;
    const s = await setup(({ method }) => {
      if (method === 'GET') return Response.json(PROFILE);
      return refuse ? apiError(422, 'invalid_payload', 'The tax ID is not valid.', { tax_id: 'Not valid.' }) : Response.json(PROFILE);
    });
    expect(await s.payer.store()).toBe(false);
    expect(s.payer.dialogError.value).toMatchObject({ message: 'The tax ID is not valid.', fields: { tax_id: 'Not valid.' } });
    refuse = false;
    const saving = s.payer.store();
    expect(s.payer.dialogError.value).toBeNull();
    expect(await saving).toBe(true);
    await flush();
  });
});
