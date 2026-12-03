// The card of the panel's assistant for the one preference asked (assistant/WORKBOOK.md, ASSISTANT-F25 step 5): a value
// of a closed list says which datum it is, also when it goes first. Asked only for the language, the line used to read
// «Cambiar las preferencias en Cuenta: English». In Spanish and in English, at every size of `seeCard` (screenshots
// under `.artifacts/panel/`); «Cancel» changes nothing. The model is assistant-provider.ts, set by assistant_seed.py «panel».
// flow: ASSISTANT-F25 — the card of a write names a value of a closed list by its datum.
import { seeCard } from './assistant-card';
import { localAssistant } from './assistant-chat';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';

const WORDS = {
  es: { ask: 'Ponme el panel en inglés', line: 'Cambiar las preferencias en Cuenta: Idioma: English', language: 'es' },
  en: { ask: 'Switch the panel to Spanish', line: 'Change preferences in Account: Language: Español', language: 'en' },
} as const;

const { seed } = localAssistant();

for (const language of ['es', 'en'] as const) {
  const words = WORDS[language];

  test(`the card of the one preference asked says which one it is (${language})`, async ({ page }) => {
    await seed('panel', language);
    const errors = watchPageErrors(page);
    const card = await seeCard(page, words, 'assistant-card-choice', language);

    await page.getByTestId('assistant-confirm-cancel').click();
    await expect(card).toBeHidden();
    const preferences = (await (await page.request.get('/api/accounts/preferences')).json()) as { language: string };
    expect(preferences.language).toBe(words.language);
    expect(errors).toEqual([]);
  });
}
