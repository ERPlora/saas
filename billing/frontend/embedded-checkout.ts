// Stripe's Embedded Checkout inside a dialog of the Store, the same for every checkout. Stripe.js mounts the session's
// `client_secret` as soon as the dialog's place for it is on screen: Ionic may render a dialog's content only after
// Stripe answers, and then the place's arrival mounts it. Stripe allows one checkout at a time, so each attempt lets
// the earlier one go, and a late answer of an earlier attempt is destroyed instead of mounted.
import { onBeforeUnmount, type Ref, shallowRef, watch } from 'vue';

import { type EmbeddedCheckout, loadStripeJs } from './stripe-js';

/** Loading the checkout, on screen, «Paying…» once Stripe completes it, or failed. */
export type PayState = 'mounting' | 'mounted' | 'completing' | 'error';

/** The checkout Stripe created and the attempt it belongs to: a new attempt lets the earlier one go. */
function checkoutHolder() {
  let checkout: EmbeddedCheckout | null = null;
  let attempt = 0;

  function release(): void {
    const current = checkout;
    checkout = null;
    try {
      current?.destroy();
    } catch (failure) {
      console.error('billing: the Embedded Checkout could not be destroyed', failure);
    }
  }

  return {
    held: () => checkout,
    hold: (created: EmbeddedCheckout) => void (checkout = created),
    release,
    /** A new attempt; returns its number. */
    renew(): number {
      attempt += 1;
      release();
      return attempt;
    },
    current: () => attempt,
    isCurrent: (mine: number) => mine === attempt,
  };
}

export function useEmbeddedCheckout(place: Readonly<Ref<HTMLElement | null | undefined>>, onComplete: () => void) {
  const state = shallowRef<PayState>('mounting');
  /** What a failure says; empty when the dialog says its own «could not open». */
  const error = shallowRef('');
  const holder = checkoutHolder();
  const { renew, current, isCurrent } = holder;

  const waiting = (): void => void ((state.value = 'mounting'), (error.value = ''));
  const fail = (message: string): void => void ((state.value = 'error'), (error.value = message));

  function couldNotMount(failure: unknown): void {
    console.error('billing: the Embedded Checkout could not be mounted', failure);
    holder.release();
    fail('');
  }

  function mountInPlace(): void {
    const target = place.value;
    const checkout = holder.held();
    if (!target || !checkout) return;
    try {
      checkout.mount(target);
      state.value = 'mounted';
    } catch (failure) {
      couldNotMount(failure);
    }
  }

  /** Stripe's checkout for the session, kept only while `mine` is still the current attempt. */
  async function embed(publishableKey: string, secret: string, mine: number): Promise<void> {
    try {
      const Stripe = await loadStripeJs();
      const created = await Stripe(publishableKey).createEmbeddedCheckoutPage({ fetchClientSecret: () => Promise.resolve(secret), onComplete });
      if (!isCurrent(mine)) return created.destroy();
      holder.hold(created);
    } catch (failure) {
      if (isCurrent(mine)) couldNotMount(failure);
      return;
    }
    mountInPlace();
  }

  /** Stripe took the payment: «Paying…» while the page that follows takes over. */
  function completing(): void {
    state.value = 'completing';
    holder.release();
  }

  watch(place, mountInPlace, { flush: 'post' });
  onBeforeUnmount(renew);

  return { state, error, renew, current, isCurrent, waiting, fail, embed, completing };
}
