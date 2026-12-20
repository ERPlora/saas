// One physical product on sale in the Store: its name, its price without VAT with shipping included, «Buy», and what
// stops buying it right under that button (never a toast: it speaks of that product).
import { describe, expect, it } from 'vitest';

import { flush, mountBilling } from '../__tests__/mount-billing';
import ProductCard from './ProductCard.vue';

const DOCK = { slug: 'dock', name: 'The ERPlora dock', price_cents: 4500 };

/** Ionic moves `aria-describedby` from its host to the native button inside. */
const describedBy = (host: Element | null) =>
  host?.getAttribute('aria-describedby') ?? host?.shadowRoot?.querySelector('button')?.getAttribute('aria-describedby') ?? null;

async function setup(props: Record<string, unknown> = {}, locale: 'en' | 'es' = 'en') {
  const m = await mountBilling(ProductCard, { props: { product: DOCK, busy: false, disabled: false, refusal: '', ...props }, locale });
  await flush();
  return m;
}

describe('ProductCard', () => {
  it('names the product, says its price without VAT and that shipping is included, and offers «Buy»', async () => {
    const s = await setup();
    const card = s.q('product-dock')!;
    expect(card.querySelector('[data-testid="product-name"]')?.textContent?.trim()).toBe('The ERPlora dock');
    expect(card.querySelector('[data-testid="product-price"]')?.textContent?.trim()).toBe('€45.00 + VAT');
    expect(card.textContent).toContain('Shipping included to mainland Spain and the Balearic Islands');
    const buy = s.q('product-buy')!;
    expect(buy.textContent?.trim()).toBe('Buy');
    buy.click();
    expect(s.wrapper.emitted('buy')).toHaveLength(1);
  });

  it('while its order starts, «Buy» is off and turns', async () => {
    const s = await setup({ busy: true });
    expect(s.q('product-buy')?.disabled).toBe(true);
    expect(s.q('product-buy')?.querySelector('ion-spinner')).not.toBeNull();
  });

  it('a business that cannot buy has «Buy» off', async () => {
    const s = await setup({ disabled: true });
    expect(s.q('product-buy')?.disabled).toBe(true);
  });

  it('what stopped the purchase is said under its button, tied to it for a screen reader', async () => {
    const said = 'We only ship to mainland Spain and the Balearic Islands, so this product is not sold to this billing address.';
    const s = await setup({ refusal: said });
    const refusal = s.q('product-refusal')!;
    expect(refusal.textContent).toContain(said);
    expect(describedBy(s.q('product-buy'))).toBe(refusal.id);
  });

  it('without a refusal there is nothing under the button', async () => {
    const s = await setup();
    expect(s.q('product-refusal')).toBeNull();
    expect(describedBy(s.q('product-buy'))).toBeNull();
  });

  it('speaks Spanish, with the euro after the amount', async () => {
    const s = await setup({}, 'es');
    expect(s.q('product-price')?.textContent?.replace(/\s/g, ' ').trim()).toBe('45,00 € + IVA');
    expect(s.q('product-dock')?.textContent).toContain('Envío incluido a la Península y Baleares');
    expect(s.q('product-buy')?.textContent?.trim()).toBe('Comprar');
  });
});
