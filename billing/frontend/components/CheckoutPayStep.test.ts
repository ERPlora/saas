// The paying step of every checkout dialog of the Store: whom the invoice goes to with «Change», the dialog's own
// notices, Stripe's place, and every state of the payment said (loading, failed with «Retry», «Paying…»).
import { applySurface } from '@erplora/ui/shell';
import { afterEach, describe, expect, it } from 'vitest';
import { defineComponent, h, useTemplateRef } from 'vue';

import { flush, mountBilling } from '../__tests__/mount-billing';
import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import type { PayState } from '../embedded-checkout';
import CheckoutPayStep from './CheckoutPayStep.vue';

interface Props {
  invoiceTo?: string;
  state?: PayState;
  error?: string;
}

async function setup(props: Props = {}, locale: 'en' | 'es' = 'en') {
  const events: string[] = [];
  let place: () => HTMLElement | null = () => null;
  const Host = defineComponent({
    setup() {
      const step = useTemplateRef<InstanceType<typeof CheckoutPayStep>>('step');
      place = () => step.value?.place ?? null;
      return () =>
        h(
          CheckoutPayStep,
          {
            ref: 'step',
            invoiceTo: 'Café Central SL · ESB12345678',
            state: 'mounted',
            error: '',
            terms: 'By paying you accept the Terms.',
            ...props,
            onChange: () => events.push('change'),
            onRetry: () => events.push('retry'),
          },
          { default: () => h('p', { 'data-testid': 'own-notice' }, 'A notice of the dialog') },
        );
    },
  });
  const m = await mountBilling(Host, { locale });
  await flush();
  return { ...m, events, place: () => place() };
}

afterEach(() => {
  applySurface('web');
  document.body.innerHTML = '';
});

describe('CheckoutPayStep', () => {
  it('says whom the invoice goes to, with «Change» as its icon, and the dialog’s own notice under it', async () => {
    const s = await setup();
    expect(s.q('checkout-invoice-to')?.textContent?.replace(/\s+/g, ' ')).toContain('Invoice to Café Central SL · ESB12345678');
    const change = s.q('checkout-change-details')!;
    expect(iconAction(change)).toEqual(iconOnly('Change the billing details'));
    change.click();
    expect(s.events).toEqual(['change']);
    expect(s.q('own-notice')?.textContent).toBe('A notice of the dialog');
    expect(s.wrapper.text()).toContain('By paying you accept the Terms.');
  });

  it('without a payer on file there is no «Invoice to»', async () => {
    const s = await setup({ invoiceTo: '' });
    expect(s.q('checkout-invoice-to')).toBeNull();
  });

  it('gives the dialog Stripe’s place, on screen while loading and once mounted', async () => {
    const s = await setup({ state: 'mounting' });
    expect(s.place()).toBe(s.q('checkout-stripe'));
    expect(s.wrapper.find('[role="status"]').text()).toBe('Loading the secure payment…');
    expect(s.q('checkout-stripe')?.style.display).toBe('');
  });

  it('a failure is said with its words and «Retry», and Stripe’s place is hidden', async () => {
    const s = await setup({ state: 'error', error: 'This product is not on sale.' });
    expect(s.q('checkout-error')?.textContent).toContain('We could not open the secure payment');
    expect(s.q('checkout-error')?.textContent).toContain('This product is not on sale.');
    expect(s.q('checkout-stripe')?.style.display).toBe('none');
    s.q('checkout-retry')!.click();
    expect(s.events).toEqual(['retry']);
  });

  it('a failure without words of its own says nothing was charged', async () => {
    const s = await setup({ state: 'error' });
    expect(s.q('checkout-error')?.textContent).toContain('Nothing was charged. Check your connection and try again.');
  });

  it('once Stripe takes the payment: «Paying…»', async () => {
    const s = await setup({ state: 'completing' });
    expect(s.q('checkout-paying')?.textContent).toContain('Paying…');
    expect(s.q('checkout-stripe')?.style.display).toBe('none');
  });

  it('speaks Spanish', async () => {
    const s = await setup({ state: 'error' }, 'es');
    expect(s.q('checkout-invoice-to')?.textContent).toContain('Factura a nombre de');
    expect(s.q('checkout-retry')?.textContent?.trim()).toBe('Reintentar');
  });
});
