// The panel's assistant (assistant/WORKBOOK.md, ASSISTANT-F25) after a turn that only read: the account asks it to check
// its business and leave it running if it already is, the model reads the businesses, writing beside the read a working
// note in English as the real model does, and answers that the business is already created and running. The answer is
// its last message alone: the note is not left in the bubble. Nothing changed and the answer says no change of its own,
// so no notice that the assistant said it made a change goes under it: in Spanish, «ya está creado» after a read tells
// how the read found the business, as «is already created» does in English. In Spanish and in English, at 1440, 834 and 390 (screenshots under
// `.artifacts/panel/`). The model is assistant-provider.ts, set to answer by assistant_seed.py «panel».
// flow: ASSISTANT-F25 — the account asks the panel's assistant: an answer that only tells how things are carries no notice.
import { WORKING_NOTE } from '../assistant-provider';
import { ask, DESKTOP_FIRST, localAssistant, openPanel } from './assistant-chat';
import { expect, test } from './fixtures';
import { expectNoSidewaysScroll, settled, shot } from './screen';

const BUSINESS = 'E2E Asistente Panel';

const WORDS = {
  es: { question: `Comprueba ${BUSINESS} y déjalo funcionando si ya está`, answer: `${BUSINESS} ya está creado y funcionando.` },
  en: { question: `Check ${BUSINESS} and leave it running if it already is`, answer: `${BUSINESS} is already created and running.` },
};

const { seed } = localAssistant();

for (const language of ['es', 'en'] as const) {
  const words = WORDS[language];

  test(`an answer that only tells how the read found the business carries no notice (${language})`, async ({ page }) => {
    await seed('panel', language);
    await openPanel(page);
    await ask(page, words.question);
    const answer = page.getByTestId('assistant-bubble-assistant').last();
    await expect(answer).toContainText(words.answer);
    // The notices are painted once the turn is over: the stop button gone, the answer is whole.
    await expect(page.getByTestId('assistant-stop')).toHaveCount(0);
    await expect(answer).not.toContainText(WORKING_NOTE);
    await expect(page.locator('[data-testid^="assistant-notice-"]')).toHaveCount(0);
    for (const size of DESKTOP_FIRST) {
      await page.setViewportSize({ width: size.width, height: size.height });
      await expect(answer).toBeVisible();
      await expectNoSidewaysScroll(page, `${size.width}: nothing scrolls sideways`);
      await settled(page);
      await page.screenshot({ path: shot(`assistant-read-only-${size.width}-${language}`) });
    }
  });
}
