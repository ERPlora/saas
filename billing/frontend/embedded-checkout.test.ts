// Stripe's Embedded Checkout in a dialog, the same for every checkout of the Store: mounted in its place as soon as both
// are there, one at a time, a late answer of an earlier attempt dropped, and every failure said.
// Stripe cannot run here: `window.Stripe` is a double (`__tests__/stripe-double.ts`).
import { mount } from '@vue/test-utils';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { defineComponent, h, nextTick, shallowRef } from 'vue';

vi.mock('./stripe-js', async (original) => (await import('./__tests__/stripe-double')).stripeJsWithLoadSpy(original));

import { playStripeJsEachTest } from './__tests__/checkout-modal';
import { flush } from './__tests__/mount-billing';
import { useEmbeddedCheckout } from './embedded-checkout';
import { loadStripeJs } from './stripe-js';

const stripe = playStripeJsEachTest();

function setup(shown = true) {
  let checkout!: ReturnType<typeof useEmbeddedCheckout>;
  const completed = vi.fn();
  const Host = defineComponent({
    props: { shown: { type: Boolean, default: true } },
    setup(props) {
      const place = shallowRef<HTMLElement | null>(null);
      checkout = useEmbeddedCheckout(place, completed);
      return () => (props.shown ? h('div', { ref: place, 'data-testid': 'place' }) : null);
    },
  });
  const wrapper = mount(Host, { props: { shown }, attachTo: document.body });
  return { wrapper, checkout, completed };
}

afterEach(() => {
  document.body.innerHTML = '';
});

describe('useEmbeddedCheckout', () => {
  it('mounts the checkout of the session in its place, with the publishable key and the client secret', async () => {
    const s = setup();
    expect(s.checkout.state.value).toBe('mounting');
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    expect(stripe.keys).toEqual(['pk_test_1']);
    expect(stripe.secrets).toEqual(['cs_secret_1']);
    expect(stripe.checkouts[0]?.mountedOn).toBe(s.wrapper.find('[data-testid="place"]').element);
    expect(s.checkout.state.value).toBe('mounted');
  });

  it('when Stripe answers before its place is on screen, mounts it as soon as the place arrives', async () => {
    const s = setup(false);
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    expect(stripe.checkouts[0]?.mountedOn).toBeNull();
    expect(s.checkout.state.value).toBe('mounting');
    await s.wrapper.setProps({ shown: true });
    await nextTick();
    expect(stripe.checkouts[0]?.mountedOn).toBe(s.wrapper.find('[data-testid="place"]').element);
    expect(s.checkout.state.value).toBe('mounted');
  });

  it('Stripe.js that does not load is a failure on screen, without a message of its own', async () => {
    vi.mocked(loadStripeJs).mockRejectedValueOnce(new Error('offline'));
    const s = setup();
    s.checkout.fail('earlier');
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    expect(s.checkout.state.value).toBe('error');
    expect(s.checkout.error.value).toBe('');
  });

  it('a checkout Stripe refuses to mount is let go and said', async () => {
    const s = setup(false);
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    stripe.checkouts[0]!.mount = () => {
      throw new Error('refused');
    };
    await s.wrapper.setProps({ shown: true });
    await nextTick();
    expect(s.checkout.state.value).toBe('error');
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
  });

  it('the answer of an earlier attempt is destroyed and never mounted', async () => {
    const s = setup();
    const first = s.checkout.renew();
    const late = s.checkout.embed('pk_test_1', 'cs_old', first);
    s.checkout.renew();
    await late;
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
    expect(stripe.checkouts[0]?.mountedOn).toBeNull();
    expect(s.checkout.isCurrent(first)).toBe(false);
  });

  it('a new attempt lets the mounted checkout go: Stripe allows one at a time', async () => {
    const s = setup();
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    s.checkout.renew();
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
  });

  it('Stripe’s completion runs the dialog’s own; «Paying…» lets the checkout go', async () => {
    const s = setup();
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    stripe.complete();
    expect(s.completed).toHaveBeenCalledOnce();
    s.checkout.completing();
    expect(s.checkout.state.value).toBe('completing');
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
  });

  it('says a failure with its words, and waits again without it', () => {
    const s = setup();
    s.checkout.fail('This product is not on sale.');
    expect([s.checkout.state.value, s.checkout.error.value]).toEqual(['error', 'This product is not on sale.']);
    s.checkout.waiting();
    expect([s.checkout.state.value, s.checkout.error.value]).toEqual(['mounting', '']);
  });

  it('leaving the page lets the checkout go, and a late answer after it is dropped', async () => {
    const s = setup();
    await s.checkout.embed('pk_test_1', 'cs_secret_1', s.checkout.renew());
    const pending = s.checkout.current();
    s.wrapper.unmount();
    expect(stripe.checkouts[0]?.destroyed).toBe(true);
    expect(s.checkout.isCurrent(pending)).toBe(false);
    await flush();
  });
});
