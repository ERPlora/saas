// The payment dialog belongs to the business it was opened for. The Store behind it may pick another one while it is
// on screen: once paid, the Store is left behind in the stack and loses its `?business=`. The dialog keeps naming,
// and paying for, the business it opened with; opened again, it is the payment of the one chosen then.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { reactive } from 'vue';

vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));
vi.mock('../stripe-js', async (original) => (await import('../__tests__/stripe-double')).stripeJsWithLoadSpy(original));
vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));

import { toastSuccess } from '@erplora/ui/shell';

import { completeWhileThePageIsOnItsWay, happy, type Handler, PLAN, playStripeJsEachTest, PROFILE, setup } from '../__tests__/checkout-modal';
import { flush } from '../__tests__/mount-billing';
import { loadStripeJs } from '../stripe-js';

const stripe = playStripeJsEachTest();

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

const CAFE = { id: 'cafe', name: 'Café Central' };
const NORTE = { id: 'norte', name: 'Bar Norte' };
const STARTER_YEARLY = { plan: 'starter', interval: 'year', promo_code: 'SPRING' };

describe('CheckoutModal, for the business it was opened for', () => {
  it('while «Paying…», names the business paid for, though the Store behind moves to another one', async () => {
    const shown = reactive({ business: CAFE, declinedFor: null as string | null });
    const s = await setup(happy, PLAN, shown);
    const arrive = await completeWhileThePageIsOnItsWay(s.router, stripe);
    shown.business = NORTE;
    shown.declinedFor = 'Bar La Plaza';
    await flush();
    expect(s.q('checkout-paying')?.textContent?.trim()).toBe('Paying…');
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('For Café Central · renews every year');
    expect(s.q('checkout-declined')).toBeNull();
    await arrive();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
    expect(toastSuccess).toHaveBeenCalledWith('Café Central is now on Starter');
  });

  it('opens the payment for the business it names, though the Store moves to another one before the payment opens', async () => {
    let answer = (): void => undefined;
    const slowPayer: Handler = (call) =>
      call.path === '/api/hubs/billing-profile' ? new Promise((resolve) => (answer = () => resolve(Response.json(PROFILE)))) : happy(call);
    const shown = reactive({ business: CAFE });
    const s = await setup(slowPayer, PLAN, shown);
    shown.business = NORTE;
    answer();
    await flush();
    await flush();
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('For Café Central · renews every year');
    expect(s.calls().map((c) => c.body ?? c.query)).toEqual([{ hub_id: 'cafe' }, { hub_id: 'cafe', ...STARTER_YEARLY }]);
  });

  it('saves the payer’s details for the business it names, though the Store moves to another one meanwhile', async () => {
    const noCountry: Handler = (call) =>
      call.path === '/api/hubs/billing-profile' && call.method === 'GET' ? Response.json({ ...PROFILE, billing_country: '' }) : happy(call);
    const shown = reactive({ business: CAFE });
    const s = await setup(noCountry, PLAN, shown);
    s.q('details-country')?.dispatchEvent(new CustomEvent('ionChange', { detail: { value: 'ES' } }));
    shown.business = NORTE;
    await flush();
    s.q('checkout-modal-submit')?.click();
    await flush();
    await flush();
    const writes = s.calls().filter((c) => c.method !== 'GET');
    expect(writes.map((c) => (c.body as { hub_id: string }).hub_id)).toEqual(['cafe', 'cafe']);
  });

  it('after a payment that could not open, «Retry» and the payment are still the business’s it names', async () => {
    vi.mocked(loadStripeJs).mockImplementationOnce(() => Promise.reject(new Error('Stripe.js could not be loaded')));
    const shown = reactive({ business: CAFE });
    const s = await setup(happy, PLAN, shown);
    shown.business = NORTE;
    await flush();
    s.q('checkout-retry')?.click();
    await flush();
    await flush();
    expect(s.calls().slice(-2).map((c) => c.body ?? c.query)).toEqual([{ hub_id: 'cafe' }, { hub_id: 'cafe', ...STARTER_YEARLY }]);
    stripe.complete();
    await flush();
    expect(s.router.currentRoute.value.fullPath).toBe('/dashboard/businesses/cafe/summary');
    expect(toastSuccess).toHaveBeenCalledWith('Café Central is now on Starter');
  });

  it('opened again after the Store picked another business, it is that business’s payment', async () => {
    const shown = reactive({ business: CAFE, declinedFor: null as string | null });
    const s = await setup(happy, PLAN, shown);
    s.open.value = false;
    await flush();
    shown.business = NORTE;
    shown.declinedFor = 'Bar La Plaza';
    s.open.value = true;
    await flush();
    await flush();
    expect(s.q('checkout-for')?.textContent?.trim()).toBe('For Bar Norte · renews every year');
    expect(s.q('checkout-declined')?.textContent).toContain('The card that pays for Bar La Plaza was declined');
    expect(s.calls().slice(-2).map((c) => c.body ?? c.query)).toEqual([{ hub_id: 'norte' }, { hub_id: 'norte', ...STARTER_YEARLY }]);
  });
});
