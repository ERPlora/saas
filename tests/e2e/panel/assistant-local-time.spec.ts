// The panel's assistant (assistant/WORKBOOK.md, ASSISTANT-F25) says an hour on the clock of the person's browser, the one
// the screens use: asked in New York since when this session is open, it answers with New York's hour, not UTC's. In Spanish
// and in English, at 1440, 834 and 390 (screenshots under `.artifacts/panel/`). The model is assistant-provider.ts, which
// repeats the hour as the tool gives it.
// flow: ASSISTANT-F25 — the account asks the panel's assistant for an hour: it is the one of its clock.
import { ask, localAssistant, openPanel, seenAtEverySize } from './assistant-chat';
import { expect, test } from './fixtures';

const ZONE = 'America/New_York';
const QUESTIONS = { es: '¿Desde qué hora tengo abierta esta sesión?', en: 'Since what time is this session open?' };

test.use({ timezoneId: ZONE });

const { seed } = localAssistant();

for (const language of ['es', 'en'] as const) {
  test(`an hour is said on the clock of the browser (${language})`, async ({ page }) => {
    await seed('panel', language);
    await openPanel(page);
    const sessions = (await (await page.request.get('/api/accounts/sessions')).json()) as {
      rows: { created_at: string; is_current: boolean }[];
    };
    const opened = new Date(sessions.rows.find((row) => row.is_current)!.created_at);
    const hour = new Intl.DateTimeFormat('en-GB', { timeStyle: 'short', timeZone: ZONE }).format(opened);

    await ask(page, QUESTIONS[language]);

    const answer = page.getByTestId('assistant-bubble-assistant').last();
    await expect(answer).toContainText(language === 'es' ? `Desde las ${hour}.` : `Since ${hour}.`);
    await expect(page.getByTestId('assistant-stop')).toHaveCount(0);
    await seenAtEverySize(page, answer, (width) => `assistant-local-time-${width}-${language}`);
  });
}
