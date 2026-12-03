// The card of the panel's assistant for one billing detail of a business (assistant/WORKBOOK.md, ASSISTANT-F25 step 5;
// billing/WORKBOOK.md, BILLING-F01): asked only for the email, the line says the business and the email, and «Run it»
// keeps the name, the tax ID and the address; asked to remove the tax ID, the line says it goes before it is accepted.
// In Spanish and in English, at 1440, 1280x665 (a tablet), 834 and 390 (screenshots under `.artifacts/panel/`). The
// model is assistant-provider.ts, set by assistant_seed.py «panel».
// flow: ASSISTANT-F25, BILLING-F01 — the card of one billing detail changes it and nothing else.
import type { Page } from '@playwright/test';

import { ask, DESKTOP_FIRST, localAssistant, openPanel } from './assistant-chat';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { expectNoSidewaysScroll, settled, shot } from './screen';

const BUSINESS = 'E2E Asistente Panel';
const PAYER = {
  billing_name: 'Bar Lena SL',
  tax_id: 'B12345674',
  billing_address: 'Calle Mayor 1',
  billing_city: 'Madrid',
  billing_postal_code: '28001',
  billing_country: 'ES',
  billing_email: 'lena@example.com',
  same_as_business: false,
};
const WORDS = {
  es: {
    email: {
      ask: `El correo de facturación de ${BUSINESS} es administracion@example.com`,
      line: `Cambiar los datos de facturación en Negocios: ${BUSINESS} · Correo de facturación: administracion@example.com`,
    },
    taxId: {
      ask: `Quita el NIF de facturación de ${BUSINESS}`,
      line: `Cambiar los datos de facturación en Negocios: ${BUSINESS} · NIF: —`,
    },
  },
  en: {
    email: {
      ask: `The billing email of ${BUSINESS} is administracion@example.com`,
      line: `Change billing details in Businesses: ${BUSINESS} · Billing email: administracion@example.com`,
    },
    taxId: {
      ask: `Remove the billing tax ID of ${BUSINESS}`,
      line: `Change billing details in Businesses: ${BUSINESS} · Tax ID: —`,
    },
  },
} as const;
const CASES = [
  { key: 'email', name: 'assistant-card-payer-email', change: { billing_email: 'administracion@example.com' } },
  { key: 'taxId', name: 'assistant-card-payer-tax-id', change: { tax_id: '' } },
] as const;
const [DESKTOP, ...NARROWER] = DESKTOP_FIRST;
const SIZES = [DESKTOP, { width: 1280, height: 665 }, ...NARROWER];

const { seed } = localAssistant();

/** The id of the account's business, with every billing detail given as the Billing screen gives them. */
async function payerGiven(page: Page): Promise<string> {
  const listed = (await (await page.request.get('/api/hubs/businesses')).json()) as { rows: { id: string; name: string }[] };
  const id = listed.rows.find((row) => row.name === BUSINESS)?.id ?? '';
  const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'csrftoken')?.value ?? '';
  const saved = await page.request.post('/api/hubs/billing-profile', { headers: { 'X-CSRFToken': csrf }, data: { hub_id: id, ...PAYER } });
  expect(saved.status(), await saved.text()).toBe(200);
  return id;
}

/** The billing details stored, as the Billing screen reads them. */
async function payerOf(page: Page, id: string) {
  const { hub_id: _id, paid_by_another_account: _other, ...details } = (await (
    await page.request.get(`/api/hubs/billing-profile?hub_id=${id}`)
  ).json()) as Record<string, unknown>;
  return details;
}

for (const language of ['es', 'en'] as const) {
  for (const { key, name, change } of CASES) {
    test(`the card says the one billing detail that changes and the rest stay: ${key} (${language})`, async ({ page }) => {
      await seed('panel', language);
      const errors = watchPageErrors(page);
      const words = WORDS[language][key];
      await openPanel(page);
      const id = await payerGiven(page);

      await ask(page, words.ask);
      const card = page.getByTestId('assistant-confirm');
      await expect(card).toBeVisible();
      for (const size of SIZES) {
        await page.setViewportSize({ width: size.width, height: size.height });
        await expect(card.getByText(words.line, { exact: true })).toBeVisible();
        await expectNoSidewaysScroll(page, `${size.width}: nothing scrolls sideways`);
        await settled(page);
        await page.screenshot({ path: shot(`${name}-${size.width}x${size.height}-${language}`) });
      }

      await page.getByTestId('assistant-confirm-submit').click();
      await expect(card).toBeHidden();
      await expect.poll(() => payerOf(page, id)).toEqual({ ...PAYER, ...change });
      expect(errors).toEqual([]);
    });
  }
}
