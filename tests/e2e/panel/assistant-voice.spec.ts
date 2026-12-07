// «Read aloud» of the panel's assistant (assistant/WORKBOOK.md, ASSISTANT-F25), in a browser against the panel's own Django.
// erplora.com has no voice of its own: the chat offers no choice of voice and reads each answer in the device's, and
// never asks the server for one. In Spanish and in English, at 1440, 834 and 390 (screenshots under `.artifacts/panel/`).
// The device's voice is the browser's `speechSynthesis`, which a headless Chrome cannot sound: the page's `speak` is
// replaced by a recorder that ends each utterance at once, as the fake microphone stands in for the dictation's.
// The model is assistant-provider.ts, a real HTTP server on 127.0.0.1 set by assistant_seed.py «panel».
// flow: ASSISTANT-F25 — read an answer aloud with the device's voice.
import type { Locator, Page } from '@playwright/test';

import { DESKTOP_FIRST, localAssistant, openPanel } from './assistant-chat';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot } from './screen';

/** What the person sees and hears, in each language (the package's words, `assistant.speech.*`). */
const WORDS = {
  es: {
    question: 'Hola',
    answer: 'Hola, soy el asistente de prueba.',
    listen: 'Leer en voz alta',
    device: 'es-ES',
  },
  en: {
    question: 'Hello',
    answer: 'Hello, I am the test assistant.',
    listen: 'Read aloud',
    device: 'en-US',
  },
} as const;

const { seed } = localAssistant();

test.beforeEach(async ({ page }) => {
  // The device's voice, recorded: what it was asked to read and in which language, each utterance ended at once.
  await page.addInitScript(() => {
    const spoken: Array<{ text: string; lang: string }> = [];
    Object.defineProperty(window, '__spoken', { value: spoken });
    window.speechSynthesis.speak = (utterance: SpeechSynthesisUtterance) => {
      spoken.push({ text: utterance.text, lang: utterance.lang });
      setTimeout(() => utterance.dispatchEvent(new Event('end')), 10);
    };
  });
});

/** What the device's voice was asked to read, in which language. */
function spoken(page: Page): Promise<Array<{ text: string; lang: string }>> {
  return page.evaluate(() => (window as unknown as { __spoken: Array<{ text: string; lang: string }> }).__spoken);
}

/** The console's errors, but the browser's own line for an answer that is not 2xx (the network's, not the page's). */
function watchConsoleErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.text().startsWith('Failed to load resource')) errors.push(message.text());
  });
  return errors;
}

/** Asks `question` and gives back the answer's «Read aloud», checked at every size. */
async function answerAndListen(page: Page, panel: Locator, words: (typeof WORDS)['es' | 'en'], shotName: string) {
  await panel.getByTestId('assistant-input').locator('textarea').fill(words.question);
  await panel.getByTestId('assistant-send').click();
  const answer = panel.getByTestId('assistant-bubble-assistant').last();
  await expect(answer).toContainText(words.answer);
  // Under the answer, beside «Report a problem» (outside its bubble).
  // Its icon alone: the words are its name and its title.
  const listen = panel.getByTestId('assistant-listen').last();
  await expect(listen).toHaveText('');
  await expect(listen.getByRole('button')).toHaveAccessibleName(words.listen);
  await expect(listen).toHaveAttribute('title', words.listen);
  for (const size of DESKTOP_FIRST) {
    await page.setViewportSize({ width: size.width, height: size.height });
    await expect(listen).toBeVisible();
    await settled(page);
    await page.screenshot({ path: shot(`${shotName}-${size.width}`) });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  return listen;
}

for (const language of ['es', 'en'] as const) {
  const words = WORDS[language];

  test(`the chat offers no voice but the device's, which reads the answer, and never asks the server (${language})`, async ({
    page,
  }) => {
    await seed('panel', language);
    const errors = watchPageErrors(page);
    const consoleErrors = watchConsoleErrors(page);
    const panel = await openPanel(page);

    // No choice of voice: the only voice is the device's.
    await expect(panel.getByTestId('assistant-voice')).toHaveCount(0);
    const listen = await answerAndListen(page, panel, words, `assistant-voice-device-answer-${language}`);
    await expect(panel.getByTestId('assistant-voice')).toHaveCount(0);

    await listen.click();
    await expect.poll(() => spoken(page)).toEqual([expect.objectContaining({ text: words.answer, lang: words.device })]);
    await expect(panel.getByTestId('assistant-listen-failed')).toHaveCount(0);
    await expect(listen).toHaveAttribute('title', words.listen);
    await settled(page);
    await page.screenshot({ path: shot(`assistant-voice-device-${language}`) });

    expect(errors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });}
