// The frame of every checkout dialog of the Store: what is bought and for whom, «Loading…», the payer's details with
// «Continue» when they are asked, and the paying step (its slot) without buttons of its own.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { h, ref } from 'vue';

vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));

import { PROFILE } from '../__tests__/checkout-modal';
import { flush, mountBilling } from '../__tests__/mount-billing';
import BillingDetailsForm, { draftFromProfile } from './BillingDetailsForm.vue';
import CheckoutDialog from './CheckoutDialog.vue';

type Step = 'loading' | 'details' | 'pay';

async function setup(step: Step, extra: Record<string, unknown> = {}, locale: 'en' | 'es' = 'en') {
  const open = ref(true);
  const draft = ref(draftFromProfile(PROFILE));
  const submitted = vi.fn();
  const Host = {
    render: () =>
      h(
        CheckoutDialog,
        {
          testid: 'some-checkout',
          title: 'Buy The ERPlora dock',
          forLine: 'For Café Central',
          step,
          pending: false,
          submitDisabled: false,
          error: { message: 'Say where the business is billed.', code: 'billing.billing_location_required', status: 409 },
          anotherAccount: false,
          ...extra,
          open: open.value,
          'onUpdate:open': (value: boolean) => (open.value = value),
          draft: draft.value,
          'onUpdate:draft': (value: typeof draft.value) => (draft.value = value),
          onSubmit: submitted,
        },
        { default: () => h('div', { 'data-testid': 'pay-step' }, 'Stripe goes here') },
      ),
  };
  const m = await mountBilling(Host, { locale });
  await flush();
  return { ...m, open, draft, submitted };
}

afterEach(() => {
  document.body.innerHTML = '';
});

describe('CheckoutDialog', () => {
  it('says what is bought and for whom, and «Loading…» until the payer is known', async () => {
    const s = await setup('loading');
    expect(s.q('some-checkout')?.getAttribute('aria-label')).toBe('Buy The ERPlora dock');
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('For Café Central');
    expect(s.wrapper.find('[role="status"]').text()).toBe('Loading the secure payment…');
    expect(s.q('pay-step')).toBeNull();
  });

  it('asks the payer’s details with the reason the server gave, and «Continue» submits them', async () => {
    const s = await setup('details');
    const form = s.wrapper.findComponent(BillingDetailsForm);
    expect(form.props('modelValue')).toMatchObject({ billing_name: 'Café Central SL' });
    form.vm.$emit('update:modelValue', { ...form.props('modelValue'), billing_name: 'Otro SL' });
    await flush();
    expect(s.draft.value.billing_name).toBe('Otro SL');
    expect(s.q('some-checkout-error')?.textContent).toContain('Say where the business is billed.');
    expect(s.q('checkout-another-account')).toBeNull();
    s.q('some-checkout-submit')!.click();
    expect(s.submitted).toHaveBeenCalledOnce();
  });

  it('when another account pays, says the details have to be the new owner’s', async () => {
    const s = await setup('details', { anotherAccount: true });
    expect(s.q('checkout-another-account')).not.toBeNull();
  });

  it('the paying step is the dialog’s own slot, without the details’ refusal nor buttons', async () => {
    const s = await setup('pay');
    expect(s.q('pay-step')?.textContent).toBe('Stripe goes here');
    expect(s.q('some-checkout-error')).toBeNull();
    expect(s.q('some-checkout-submit')).toBeNull();
  });

  it('speaks Spanish', async () => {
    const s = await setup('details', {}, 'es');
    expect(s.q('some-checkout-submit')?.textContent?.trim()).toBe('Continuar al pago');
  });
});
