// The physical products the Store sells and the orders they become.
//   - What is on sale comes in the person's language, so it is asked again when the language changes.
//   - Buying one starts its order right from its button: the session opens the payment dialog, a refusal the payer's
//     details answer opens it on them, and anything else that stops the purchase is said next to that button.
//   - The public web links to `/dashboard/store/products?buy=<slug>`: once the business and what is on sale are known,
//     that purchase starts by itself and the address loses `buy`, so a reload does not buy again.
//   - Stripe (or the dialog) comes back to Billing › Orders with `?checkout=`: a toast says the payment is complete; the
//     live list shows the order as soon as the webhook marks it paid.
import { type ApiError, useCommand, useLiveClient } from '@erplora/ui/sdk';
import { toastSuccess } from '@erplora/ui/shell';
import { onMounted, type Ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRoute, useRouter } from 'vue-router';

import { STORE } from '../../accounts/frontend/paths';
import type { OrderOut, OrderStartOut, ProductOut, ShippingDetails } from '../../frontend/sdk-types/billing-products';
import { useErrorText } from '../../hubs/frontend/error-text';
import { DETAILS_CODES } from './checkout-payer';

/** How the payment dialog of a product opens: with the order's session, or on the payer's details the server asked. */
export type ProductStart = { session: OrderStartOut } | { refused: ApiError };

interface Business {
  id: string;
  name: string;
}

/** An address in one line: «Calle Mayor 1, 2º B, 28001 Madrid». */
export function shippingAddress(shipping: ShippingDetails): string {
  const place = [shipping.postal_code, shipping.city].filter(Boolean).join(' ');
  return [shipping.line1, shipping.line2, place, shipping.state].filter(Boolean).join(', ');
}

/** A paid order waits for its shipment; a shipped one is done. */
export function orderTone(status: OrderOut['status']): 'info' | 'success' {
  return status === 'shipped' ? 'success' : 'info';
}

export function useProductList() {
  const client = useLiveClient();
  const { locale } = useI18n();
  const products = shallowRef<ProductOut[] | null>(null);
  const failed = shallowRef(false);
  let asked = 0;

  async function load(): Promise<void> {
    const mine = ++asked;
    failed.value = false;
    try {
      const answer = await client.api.call('billing.product.list');
      if (mine === asked) products.value = answer.products;
    } catch (error) {
      if (mine !== asked) return;
      console.error('billing: the products on sale could not be loaded', error);
      failed.value = true;
    }
  }

  watch(locale, () => void load());
  onMounted(() => void load());
  return { products, failed, retry: load };
}

export function useProductPurchase(business: () => Business | null) {
  const { t } = useI18n();
  const { text } = useErrorText();
  const start = useCommand('billing.order.start');
  /** The product whose order is on its way. */
  const buying = shallowRef<string | null>(null);
  /** By product: what stopped its purchase, said next to its button. */
  const refusals = shallowRef<Readonly<Record<string, string>>>({});
  const open = shallowRef(false);
  /** Kept while the dialog closes. */
  const opened = shallowRef<{ product: ProductOut; start: ProductStart } | null>(null);

  function show(product: ProductOut, how: ProductStart): void {
    opened.value = { product, start: how };
    open.value = true;
  }

  function refuse(slug: string, failure: ApiError | null): void {
    refusals.value = { ...refusals.value, [slug]: text(failure) || t('billing.load.reason') };
  }

  async function buy(product: ProductOut): Promise<void> {
    const hub = business();
    if (!hub || buying.value) return;
    buying.value = product.slug;
    const others = { ...refusals.value };
    delete others[product.slug];
    refusals.value = others;
    try {
      show(product, { session: await start.run({ hub_id: hub.id, product: product.slug }) });
    } catch {
      const failure = start.error.value;
      if (failure && DETAILS_CODES.has(failure.code)) show(product, { refused: failure });
      else refuse(product.slug, failure);
    } finally {
      buying.value = null;
    }
  }

  watch(
    () => business()?.id,
    () => (refusals.value = {}),
  );
  return { buying, refusals, open, opened, buy };
}

export function useBuyLink(products: Readonly<Ref<ProductOut[] | null>>, business: () => Business | null, buy: (product: ProductOut) => unknown) {
  const route = useRoute();
  const router = useRouter();
  watch(
    [products, business],
    () => {
      const slug = route.query.buy;
      if (route.path !== `${STORE}/products` || typeof slug !== 'string' || !products.value || !business()) return;
      const query = { ...route.query };
      delete query.buy;
      void router.replace({ path: route.path, query });
      const product = products.value.find((row) => row.slug === slug);
      if (product) void buy(product);
    },
    { immediate: true },
  );
}

export function useCheckoutReturn() {
  const { t } = useI18n();
  const route = useRoute();
  const router = useRouter();
  onMounted(() => {
    if (typeof route.query.checkout !== 'string') return;
    const query = { ...route.query };
    delete query.checkout;
    void router.replace({ path: route.path, query });
    toastSuccess(t('billing.orders.paid'));
  });
}
