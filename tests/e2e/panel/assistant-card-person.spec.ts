// The card of the panel's assistant for a person of a business (assistant/WORKBOOK.md, ASSISTANT-F25 step 5): asked
// to withdraw Marina's invitation, the model lists the business's people and picks her row, and the card names her as
// that list said her name, never by the row's id. It used to read «Cancelar invitación en Negocios.», and with several
// invitations pending nobody could tell whose it was. In Spanish and in English, at 1440, 1280x665 (a tablet), 834 and
// 390 (screenshots under `.artifacts/panel/`); «Cancel» leaves the invitation pending. The model is
// assistant-provider.ts, set by assistant_seed.py «invited», which leaves Marina Soto invited.
// flow: ASSISTANT-F25, HUBS-F29 — the card of a write over a person names that person.
import type { Page } from '@playwright/test';

import { seeCard } from './assistant-card';
import { localAssistant } from './assistant-chat';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';

const PERSON = 'Marina Soto';
const WORDS = {
  es: { ask: `Quita la invitación de ${PERSON}`, line: `Cancelar invitación en Negocios: ${PERSON}` },
  en: { ask: `Withdraw the invitation of ${PERSON}`, line: `Cancel invitation in Businesses: ${PERSON}` },
} as const;

const { seed } = localAssistant();

/** The status of `PERSON`'s row on the business's members page. */
async function statusOfMarina(page: Page): Promise<string | undefined> {
  const listed = (await (await page.request.get('/api/hubs/businesses')).json()) as { rows: { id: string }[] };
  const people = (await (await page.request.get(`/api/hubs/members?hub_id=${listed.rows[0].id}`)).json()) as {
    rows: { name: string; status: string }[];
  };
  return people.rows.find((row) => row.name === PERSON)?.status;
}

for (const language of ['es', 'en'] as const) {
  test(`the card of a withdrawn invitation names its person (${language})`, async ({ page }) => {
    await seed('invited', language);
    const errors = watchPageErrors(page);
    const card = await seeCard(page, WORDS[language], 'assistant-card-person', language);

    await page.getByTestId('assistant-confirm-cancel').click();
    await expect(card).toBeHidden();
    expect(await statusOfMarina(page)).toBe('pending');
    expect(errors).toEqual([]);
  });
}
