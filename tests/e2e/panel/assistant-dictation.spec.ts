// The dictation of the panel's assistant (assistant/WORKBOOK.md, ASSISTANT-F25), in a browser against the panel's own
// Django: the browser's own speech recognition hears it. A tap starts listening and the next one stops it; each
// sentence lands in the box for the person to read, sent by nobody and spending no message of the account's month. No
// recording leaves the browser: neither erplora.com nor its provider is asked anything. A microphone the browser
// refuses says where to allow it again, and a recognition that fails says so under the box, which stays as it was.
// In Spanish and in English, at 1440, 834 and 390 (screenshots under `.artifacts/panel/`). Headless Chromium has no
// speech recognition: `@erplora/ui/testing/speech` puts one in its place.
// flow: ASSISTANT-F25 — dictate to the assistant: the words land in the box, nothing is sent.
import type { Locator, Page } from '@playwright/test';

import { DESKTOP_FIRST, localAssistant, openPanel } from './assistant-chat';
import { expect, test } from './fixtures';
import { endDictation, failDictation, installSpeech, say } from '@erplora/ui/testing/speech';
import { watchPageErrors } from './page-events';
import { afterADoubleTap, expectNoSidewaysScroll, settled, shot } from './screen';

/** What the person sees, in each language (the package's words, `assistant.voice.*`). */
const WORDS = {
  es: {
    dictate: 'Dictar por voz',
    stop: 'Detener la grabación',
    denied: 'El acceso al micrófono está denegado. Permítelo en tu navegador para dictar.',
    failed: 'No se ha podido transcribir el audio. Inténtalo de nuevo.',
    empty: 'No se ha oído nada. Inténtalo de nuevo más cerca del micrófono.',
  },
  en: {
    dictate: 'Dictate by voice',
    stop: 'Stop recording',
    denied: 'Microphone access is blocked. Allow it in your browser to dictate.',
    failed: 'The audio could not be transcribed. Try again.',
    empty: 'Nothing was heard. Try again closer to the microphone.',
  },
} as const;

const SAID = 'Dos cafés y una tostada';

const { provider, seed } = localAssistant();

const mic = (panel: Locator): Locator => panel.getByTestId('assistant-mic');
const box = (panel: Locator): Locator => panel.getByTestId('assistant-input').locator('textarea');
const problem = (panel: Locator): Locator => panel.getByTestId('assistant-composer-problem');

/** Every request the page makes for a dictation or a reading in a server voice: there should be none. */
function speechRequests(page: Page): string[] {
  const seen: string[] = [];
  page.on('request', (request) => {
    if (/\/(?:api|internal)\/assistant\/(transcribe|speak)|\/internal\/speech\//.test(request.url())) seen.push(request.url());
  });
  return seen;
}

for (const language of ['es', 'en'] as const) {
  const words = WORDS[language];

  test(`the account dictates to the panel's assistant: the words land in the box and nothing is sent (${language})`, async ({
    page,
  }) => {
    await seed('panel', language);
    const errors = watchPageErrors(page);
    const asked = speechRequests(page);
    await installSpeech(page);
    const panel = await openPanel(page);

    const button = mic(panel);
    await expect(button).toBeVisible();
    // By role and name, what a screen reader hears: Ionic moves the first `aria-*` from the ion-button to its inner button.
    await expect(panel.getByRole('button', { name: words.dictate })).toBeVisible();

    const before = provider().seen.length;
    await button.click();
    await expect(button).toHaveAttribute('aria-pressed', 'true');
    await expect(panel.getByRole('button', { name: words.stop })).toBeVisible();
    await say(page, SAID);
    // The sentence is in the box while the browser still listens.
    await expect(box(panel)).toHaveValue(SAID);
    await expect(button).toHaveAttribute('aria-pressed', 'true');
    await button.click();
    await endDictation(page);
    await expect(button).toHaveAttribute('aria-pressed', 'false');
    await expect(problem(panel)).toHaveCount(0);

    // Nothing was sent by itself: no question in the conversation, none to the model, no message of the month.
    await expect(panel.getByTestId('assistant-empty')).toBeVisible();
    const usage = await page.request.get('/api/assistant/usage');
    expect((await usage.json()).used).toBe(0);
    expect([provider().seen.slice(before).map((seen) => seen.path), asked]).toEqual([[], []]);

    for (const size of DESKTOP_FIRST) {
      await page.setViewportSize({ width: size.width, height: size.height });
      await expect(box(panel)).toHaveValue(SAID);
      await expect(button).toBeVisible();
      await expectNoSidewaysScroll(page, `${size.width}: nothing scrolls sideways`);
      await settled(page);
      await page.screenshot({ path: shot(`assistant-dictation-${size.width}-${language}`) });
    }
    expect(errors).toEqual([]);
  });

  test(`a microphone the browser refuses says where to allow it again, and nothing is written (${language})`, async ({
    page,
  }) => {
    await seed('panel', language);
    const asked = speechRequests(page);
    await installSpeech(page, { error: 'not-allowed' });
    const panel = await openPanel(page);

    for (const size of DESKTOP_FIRST) {
      await page.setViewportSize({ width: size.width, height: size.height });
      await mic(panel).click();

      await expect(problem(panel)).toHaveText(words.denied);
      await expect(mic(panel)).not.toHaveAttribute('aria-pressed', 'true');
      await settled(page);
      await page.screenshot({ path: shot(`assistant-dictation-denied-${size.width}-${language}`) });
    }
    await expect(box(panel)).toHaveValue('');
    expect(asked).toEqual([]);
  });

  test(`a recognition that fails is said under the box, which stays as it was (${language})`, async ({ page }) => {
    await seed('panel', language);
    await installSpeech(page);
    const panel = await openPanel(page);
    await page.setViewportSize({ width: 1440, height: 900 });

    await mic(panel).click();
    await expect(mic(panel)).toHaveAttribute('aria-pressed', 'true');
    await failDictation(page, 'network');

    await expect(problem(panel)).toHaveText(words.failed);
    await expect(box(panel)).toHaveValue('');
    await expect(mic(panel)).toHaveAttribute('aria-pressed', 'false');
    await settled(page);
    await page.screenshot({ path: shot(`assistant-dictation-failed-${language}`) });

    // Nobody spoke: the browser ends the dictation by itself, and the box says so.
    await afterADoubleTap(page);
    await mic(panel).click();
    await expect(mic(panel)).toHaveAttribute('aria-pressed', 'true');
    await endDictation(page);

    await expect(problem(panel)).toHaveText(words.empty);
    await expect(box(panel)).toHaveValue('');
    await expect(mic(panel)).toHaveAttribute('aria-pressed', 'false');
    await settled(page);
    await page.screenshot({ path: shot(`assistant-dictation-empty-${language}`) });
  });
}
