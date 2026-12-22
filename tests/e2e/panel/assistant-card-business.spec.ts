// The card of the panel's assistant for a write on one business (assistant/WORKBOOK.md, ASSISTANT-F25 step 5): each
// datum by the name its screen gives it and in its words. The time zone used to read «Atlantic/Canary», and the cards
// that delete a business or move its address «Registro: …», «Confirm Name: …» and «Identificador: …». In Spanish and in
// English, at 1440, 1280x665 (a tablet), 834 and 390 (screenshots under `.artifacts/panel/`); «Cancel» changes nothing.
// The model is assistant-provider.ts, set by assistant_seed.py «panel».
// flow: ASSISTANT-F25, HUBS-F15, HUBS-F16, HUBS-F18 — the card names the business and each datum as the panel does.
import { seeCard } from './assistant-card';
import { localAssistant } from './assistant-chat';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';

const BUSINESS = 'E2E Asistente Panel';
const CARDS = {
  es: {
    zone: {
      ask: `Pon ${BUSINESS} en hora de Canarias`,
      lines: [`Cambiar el negocio en Negocios: ${BUSINESS} · Zona horaria: Canarias (hora de Europa occidental)`],
    },
    address: { ask: `Cambia la dirección web de ${BUSINESS} a e2e-bar-lena`, lines: [`Negocio: ${BUSINESS}`, /^Dirección web: e2e-bar-lena\../] },
    delete: { ask: `Elimina ${BUSINESS}`, lines: [`Negocio: ${BUSINESS}`] },
  },
  en: {
    zone: {
      ask: `Put ${BUSINESS} on Canary time`,
      lines: [`Change the business in Businesses: ${BUSINESS} · Time zone: Canaries (Western European Time)`],
    },
    address: { ask: `Change the web address of ${BUSINESS} to e2e-bar-lena`, lines: [`Business: ${BUSINESS}`, /^Web address: e2e-bar-lena\../] },
    delete: { ask: `Delete ${BUSINESS}`, lines: [`Business: ${BUSINESS}`] },
  },
} as const;

const { seed } = localAssistant();

for (const language of ['es', 'en'] as const) {
  for (const write of ['zone', 'address', 'delete'] as const) {
    test(`the card says the business and each datum as its screen does (${write}, ${language})`, async ({ page }) => {
      await seed('panel', language);
      const errors = watchPageErrors(page);
      const { ask, lines } = CARDS[language][write];
      const card = await seeCard(page, { ask, line: lines[0] }, `assistant-card-business-${write}`, language);

      for (const line of lines) await expect(card.getByText(line, { exact: true })).toBeVisible();
      await expect(card).not.toContainText(/Registro|Record|Identifi|Confirm Name|Atlantic\//);
      await page.getByTestId('assistant-confirm-cancel').click();
      await expect(card).toBeHidden();
      expect(errors).toEqual([]);
    });
  }
}
