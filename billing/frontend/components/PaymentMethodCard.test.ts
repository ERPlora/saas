// Billing → Payment details: the card of one payer. «Change card» (Stripe's Customer Portal) only on the web;
// inside the apps, how to change it, without a button nor a link.
// clock: data only — no code under test compares these dates with now.
import { applySurface } from '@erplora/ui/shell';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { paymentMethod } from '../__tests__/billing-fixtures';
import { flush, ionProps, mountBilling } from '../__tests__/mount-billing';
import { browser } from '../browser';
import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import PaymentMethodCard from './PaymentMethodCard.vue';

afterEach(() => {
  applySurface('web');
  vi.restoreAllMocks();
  document.body.innerHTML = '';
});

async function card(method = paymentMethod(), locale: 'en' | 'es' = 'en', api?: () => Response) {
  const s = await mountBilling(PaymentMethodCard, { props: { method }, locale, api });
  return { ...s, q: (id: string) => s.wrapper.find(`[data-testid="${id}"]`) };
}

describe('PaymentMethodCard', () => {
  it('says the card, when it expires and which businesses it pays', async () => {
    const s = await card();
    expect(s.q('payment-card').text()).toBe('Visa •••• 4242');
    expect(s.q('payment-card-detail').text()).toBe('Expires 08/28 · pays Panadería López and Bar La Plaza');
    expect(s.q('payment-failed').exists()).toBe(false);
    expect(ionProps(s.q('payment-change'), 'fill')).toEqual({ fill: 'outline' });
    expect(iconAction(s.q('payment-change').element)).toEqual(iconOnly('Change card'));
    expect(s.q('payment-secure').text()).toBe('The secure payment page opens.');
  });

  it('after a failed charge it says when and of which business, and «Change card» is the main action', async () => {
    const s = await card(paymentMethod({ last_failure: { at: '2026-10-10T08:00:00Z', business: 'Bar La Plaza' } }));
    expect(s.q('payment-failed').find('.status-pill').text()).toBe('The last charge failed');
    expect(s.q('payment-failed').find('.card-text').text()).toBe('Oct 10, 2026 · Bar La Plaza');
    expect(ionProps(s.q('payment-change'), 'fill')).toEqual({ fill: 'solid' });
  });

  it('«Change card» opens the Customer Portal of that payer', async () => {
    const assign = vi.spyOn(browser, 'assign').mockImplementation(() => {});
    const s = await card(paymentMethod(), 'en', () => Response.json({ url: 'https://billing.stripe.com/p/session/x' }));
    await s.q('payment-change').trigger('click');
    await flush();
    expect(s.calls()).toEqual([{ method: 'POST', path: '/api/billing/portal', body: { hub_id: 'bakery' }, query: {} }]);
    expect(assign).toHaveBeenCalledWith('https://billing.stripe.com/p/session/x');
  });

  it('Stripe away, or no card: it says so', async () => {
    for (const billed of [true, false]) {
      expect((await card(paymentMethod({ card: null, unavailable: true, billed }))).q('payment-card-detail').text()).toBe(
        'We cannot show the card right now: try again in a few minutes.',
      );
    }
    // A plan Stripe bills without a card on file: it still says what it pays, and the card can be put there.
    const none = await card(paymentMethod({ card: null }));
    expect(none.q('payment-card').text()).toBe('No card saved yet.');
    expect(none.q('payment-card-detail').text()).toBe('Pays Panadería López and Bar La Plaza');
    expect(none.q('payment-change').exists()).toBe(true);
  });

  it.each([
    ['web', 'en', 'No card saved yet.'],
    ['web', 'es', 'Aún no hay ninguna tarjeta guardada.'],
    ['desktop', 'es', 'Aún no hay ninguna tarjeta guardada.'],
  ] as const)('before the first payment, on the %s surface in %s, it only says there is no card yet', async (surface, locale, text) => {
    applySurface(surface);
    const s = await card(paymentMethod({ card: null, billed: false }), locale);
    expect(s.q('payment-card').text()).toBe(text);
    // Nothing to change and nothing paid: no «Pays …» naming a business on Free, no «Change card», no word on how.
    for (const id of ['payment-card-detail', 'payment-change', 'payment-secure', 'payment-app']) {
      expect(s.q(id).exists(), id).toBe(false);
    }
  });

  it.each(['desktop', 'mobile', 'account'] as const)('on the %s surface it says how to change it, without a button nor a link', async (surface) => {
    applySurface(surface);
    const s = await card();
    expect(s.q('payment-change').exists()).toBe(false);
    // Already in the browser (the account the app opens): its own reason.
    expect(s.q('payment-app').text()).toBe(
      surface === 'account'
        ? 'This account was opened from the app: the card is not changed from here.'
        : 'To change the card, go to erplora.com in your browser.',
    );
    expect(s.wrapper.findAll('[href]')).toEqual([]);
  });

  it('speaks Spanish', async () => {
    const s = await card(paymentMethod({ card: { brand: 'mastercard', last4: '5454', exp_month: 11, exp_year: 2029 } }), 'es');
    expect(s.q('payment-card').text()).toBe('Mastercard •••• 5454');
    expect(s.q('payment-card-detail').text()).toBe('Caduca 11/29 · paga Panadería López y Bar La Plaza');
    expect(iconAction(s.q('payment-change').element)).toEqual(iconOnly('Cambiar tarjeta'));
  });
});
