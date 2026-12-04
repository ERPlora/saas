// The card of the panel's assistant for the one datum asked (assistant/WORKBOOK.md, ASSISTANT-F25 step 5): a value of a
// closed list says which datum it is, also when it goes first, and so does the account's surname alone. Asked only for
// the language, the line used to read «Cambiar las preferencias en Cuenta: English». In Spanish and in English, at 1440,
// 1280x665 (a tablet), 834 and 390 (screenshots under `.artifacts/panel/`); «Cancel» changes nothing. The model is
// assistant-provider.ts, set by assistant_seed.py «panel».
// flow: ASSISTANT-F25, ACCOUNTS-F21 — the card of a write names its one datum.
import type { Page } from '@playwright/test';

import { ask, DESKTOP_FIRST, localAssistant, openPanel } from './assistant-chat';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { expectNoSidewaysScroll, settled, shot } from './screen';

const LANGUAGES = ['es', 'en'] as const;
const PREFERENCE = {
  es: { ask: 'Ponme el panel en inglés', line: 'Cambiar las preferencias en Cuenta: Idioma: English' },
  en: { ask: 'Switch the panel to Spanish', line: 'Change preferences in Account: Language: Español' },
} as const;
const SURNAME = {
  es: { ask: 'Mi apellido es Batería Llorente', line: 'Cambiar el perfil en Cuenta: Apellidos: Batería Llorente', name: 'Batería Llorente' },
  en: { ask: 'My surname is Battery-Lowe', line: 'Change profile in Account: Last name: Battery-Lowe', name: 'Battery-Lowe' },
} as const;
const [DESKTOP, ...NARROWER] = DESKTOP_FIRST;
const SIZES = [DESKTOP, { width: 1280, height: 665 }, ...NARROWER];

const { seed } = localAssistant();

/** The card `words` opens, seen whole at every size (screenshots `<name>-<width>-<language>`). */
async function seeCard(page: Page, words: { ask: string; line: string }, name: string, language: string) {
  await openPanel(page);
  await ask(page, words.ask);
  const card = page.getByTestId('assistant-confirm');
  await expect(card).toBeVisible();
  for (const size of SIZES) {
    await page.setViewportSize({ width: size.width, height: size.height });
    await expect(card.getByText(words.line, { exact: true })).toBeVisible();
    await expectNoSidewaysScroll(page, `${size.width}: nothing scrolls sideways`);
    await settled(page);
    await page.screenshot({ path: shot(`${name}-${size.width}-${language}`) });
  }
  return card;
}

const read = async (page: Page, path: string) => (await (await page.request.get(path)).json()) as Record<string, string>;

for (const language of LANGUAGES) {
  test(`the card of the one preference asked says which one it is (${language})`, async ({ page }) => {
    await seed('panel', language);
    const errors = watchPageErrors(page);
    const card = await seeCard(page, PREFERENCE[language], 'assistant-card-choice', language);

    await page.getByTestId('assistant-confirm-cancel').click();
    await expect(card).toBeHidden();
    expect((await read(page, '/api/accounts/preferences')).language).toBe(language);
    expect(errors).toEqual([]);
  });

  test(`the card of the surname alone says it is the surname, and the first name stays (${language})`, async ({ page }) => {
    await seed('panel', language);
    const errors = watchPageErrors(page);
    const card = await seeCard(page, SURNAME[language], 'assistant-card-surname', language);
    const before = await read(page, '/api/accounts/profile');

    await page.getByTestId('assistant-confirm-submit').click();
    await expect(card).toBeHidden();
    await expect.poll(async () => (await read(page, '/api/accounts/profile')).last_name).toBe(SURNAME[language].name);
    expect((await read(page, '/api/accounts/profile')).first_name).toBe(before.first_name);
    expect(errors).toEqual([]);
  });
}
