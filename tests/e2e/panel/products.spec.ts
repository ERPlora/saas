// BILLING-F42 and BILLING-F43 · Store › Products and Billing › Orders in Chrome, against the panel's own Django
// (project.ts) and the rows of products_seed.py, in Spanish (the account's language), at the three sizes. Stripe cannot
// run here: the spec plays its Stripe.js (`playStripe`, a placeholder where the Embedded Checkout mounts) and answers
// `billing.order.start` at the API's edge, so it proves the page up to the checkout's mount; the paid order then comes
// through the webhook's own path (`products_seed.py pay`), as Stripe's notice would, and the live list shows it.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

import type { Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { runSeed } from './django';
import { expect, seededAndSignedIn, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, toast } from './screen';
import { payInStripe, playStripe, stripeState } from './stripe';

const SHOTS_DIR = process.env.ORDERS_SHOTS_DIR ?? '/tmp/orders-shots';
mkdirSync(SHOTS_DIR, { recursive: true });

const SIZES = [
  { width: 390, height: 844 },
  { width: 820, height: 1180 },
  { width: 1440, height: 900 },
] as const;

seededAndSignedIn('products_seed.py', qaAccount('PRODUCTS', panelAccount('products')));

/** `billing.order.start` answered at the API's edge with the session `id`; returns the bodies the page sent. */
async function answerOrderStart(page: Page, id: string): Promise<unknown[]> {
  const started: unknown[] = [];
  await page.route('**/api/billing/orders/start', async (route) => {
    started.push(route.request().postDataJSON());
    await route.fulfill({ json: { order_id: `order-${id}`, session_id: id, client_secret: `${id}_secret`, publishable_key: 'pk_test_e2e' } });
  });
  return started;
}

async function capture(page: Page, name: string, width: number): Promise<void> {
  await settled(page);
  await page.screenshot({ path: join(SHOTS_DIR, `${name}-${width}.png`) });
}

test.describe('products and orders', () => {
  test('BILLING-F42: with nothing on sale, Store › Products says so', async ({ page }) => {
    const errors = watchPageErrors(page);
    for (const size of SIZES) {
      await page.setViewportSize(size);
      await page.goto('/dashboard/store/products');
      await expect(page.getByTestId('products-empty')).toContainText('Ahora no hay productos a la venta');
      await capture(page, 'products-empty', size.width);
    }
    expect(errors).toEqual([]);
  });

  test('BILLING-F42 and BILLING-F43: «Comprar» opens the payment of the order, and the paid order shows in Pedidos', async ({ page }) => {
    const errors = watchPageErrors(page);
    runSeed('products_seed.py', 'on');
    const cafe = await businessIdOf(page.request, 'Café Central');
    await playStripe(page);
    for (const size of SIZES) {
      const session = `cs_test_e2e_${size.width}`;
      const started = await answerOrderStart(page, session);
      await page.setViewportSize(size);
      await page.goto('/dashboard/store/products');
      const card = page.getByTestId('product-e2e-dock');
      await expect(card.getByTestId('product-price')).toHaveText(/45,00\s€ \+ IVA/);
      await capture(page, 'products-on-sale', size.width);

      await card.getByTestId('product-buy').click();
      const dialog = page.getByTestId('product-checkout');
      await expect(dialog.getByTestId('checkout-for')).toHaveText(/Para Café Central · 45,00\s€ \+ IVA, envío incluido/);
      await expect(dialog.getByTestId('checkout-invoice-to')).toContainText('Café Central SL · ESB12345678');
      await expect(dialog.getByTestId('stripe-double')).toBeVisible();
      expect(started).toEqual([{ hub_id: cafe, product: 'e2e-dock' }]);
      expect((await stripeState(page)).secrets.at(-1)).toBe(`${session}_secret`);
      await capture(page, 'products-checkout', size.width);

      await payInStripe(page);
      await expect(page).toHaveURL(new RegExp(`/dashboard/billing/orders\\?business=${cafe}$`));
      await expect(toast(page, 'Pago completado. Tu pedido sale aquí en cuanto Stripe lo confirme.')).toBeVisible();
      runSeed('products_seed.py', ['pay', session]);
      const rows = page.getByTestId('orders-row');
      await expect(rows).toHaveCount(SIZES.indexOf(size) + 1);
      await expect(rows.first()).toContainText('El dock de ERPlora');
      await expect(rows.first()).toContainText('Pagado');
      await capture(page, 'orders-list', size.width);
      await page.unroute('**/api/billing/orders/start');
    }
    expect(errors).toEqual([]);
  });

  test('BILLING-F42: the public web’s buy link opens that purchase, and the address loses it', async ({ page }) => {
    const errors = watchPageErrors(page);
    runSeed('products_seed.py', 'on');
    await playStripe(page);
    const started = await answerOrderStart(page, 'cs_test_e2e_link');
    await page.goto('/dashboard/store/products?buy=e2e-dock');
    await expect(page.getByTestId('product-checkout').getByTestId('stripe-double')).toBeVisible();
    expect(started).toHaveLength(1);
    await expect(page).toHaveURL(/\/dashboard\/store\/products(\?business=[^&]+)?$/);
    expect(errors).toEqual([]);
  });

  test('BILLING-F42: without a session the buy link goes through the sign-in and keeps where it was going', async ({ page }) => {
    await page.context().clearCookies();
    await page.goto('/dashboard/store/products?buy=e2e-dock');
    await expect(page).toHaveURL(/next=%2Fdashboard%2Fstore%2Fproducts%3Fbuy%3De2e-dock/);
  });
});
