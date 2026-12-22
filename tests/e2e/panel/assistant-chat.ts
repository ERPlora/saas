// The panel's assistant for its specs: the e2e's own model and its seed for a spec's file (`localAssistant`), the panel
// open for an account (`openPanel`) and a question typed in the composer (`ask`); and, for the staff's specs
// (assistant-admin.spec.ts, assistant-gateway.spec.ts), the Python double of a provider (`startFakeProvider`).
import { type ChildProcess, spawn } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Locator, Page } from '@playwright/test';

import { type Provider, startProvider } from '../assistant-provider';
import { djangoEnv } from '../django-env';
import { STACK } from '../stack';
import { runSeedWarm, warmDjango } from './django';
import { expect, test } from './fixtures';
import { expectNoSidewaysScroll, settled, shot, VIEWPORTS } from './screen';
import { signIn } from './session';

const SAAS_DIR = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');

/** The account `assistant_seed.py panel` makes, with its one business. */
export const OWNER = { email: 'e2e-assistant-owner@example.com', password: process.env.QA_PANEL_PASSWORD ?? 'e2e-panel' };
/**
 * The panel's three sizes (`VIEWPORTS`) from the desktop down, for a spec's screenshots. The assistant's specs open the
 * panel at 1440 (`openPanel`) and walk down from there: docked beside the screen, still docked at 834, over its veil at
 * 390. Their checks and captures follow that order (each size reached from the wider one, as a window shrinks); phone
 * first, the docked sizes would be reached from the veil, another walk.
 */
export const DESKTOP_FIRST = [...VIEWPORTS].reverse();

/** The address of `assistant.tests.fake_provider`, on its own port in the run's block (stack.ts): +8 is reCAPTCHA's double. */
export const FAKE_PROVIDER_URL = `http://127.0.0.1:${STACK.aiProviderPort}/v1`;

/** `assistant.tests.fake_provider` started on its port and answering its models (stopped again if it never does). */
export async function startFakeProvider(): Promise<ChildProcess> {
  const provider = spawn('uv', ['run', 'python', '-m', 'assistant.tests.fake_provider', '--port', String(STACK.aiProviderPort)], {
    cwd: SAAS_DIR,
    env: djangoEnv(true),
    stdio: 'ignore',
  });
  try {
    await expect
      .poll(
        async () => {
          try {
            return (await fetch(`${FAKE_PROVIDER_URL}/models`)).status;
          } catch {
            return 0;
          }
        },
        { timeout: 30_000, message: `the fake provider on :${STACK.aiProviderPort}` },
      )
      .toBe(200);
  } catch (error) {
    provider.kill();
    throw error;
  }
  return provider;
}

/** The e2e's own model for the tests of a spec's file, on `port` (0: any free one): started before them and, with what
 *  the seed left, gone after them. `seed` is `assistant_seed.py <action> <its address> <language>`: always from scratch,
 *  run by this worker's warm Django (`runSeedWarm`), so a test that seeds pays no Django boot and never blocks this
 *  process, where the model it talks to lives (saas#355). */
export function localAssistant(port = 0): {
  provider: () => Provider;
  seed: (action: 'clear' | 'panel' | 'invited' | 'paying', language?: 'es' | 'en') => Promise<void>;
} {
  let provider: Provider | undefined;
  const seed = async (action: 'clear' | 'panel' | 'invited' | 'paying', language: 'es' | 'en' = 'es'): Promise<void> => {
    await runSeedWarm('assistant_seed.py', [action, provider?.url ?? '', language]);
  };
  test.beforeAll(async () => {
    // The warm Django boots here, on no test's clock.
    [provider] = await Promise.all([startProvider(port), warmDjango()]);
  });
  test.afterAll(async () => {
    await seed('clear');
    await provider?.close();
  });
  return { provider: () => provider!, seed };
}

/** `OWNER` signed in on the businesses at 1440, with the assistant's panel open: that panel. */
export async function openPanel(page: Page): Promise<Locator> {
  await signIn(page.request, OWNER);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/dashboard/businesses');
  await page.getByTestId('assistant-button').click();
  const panel = page.getByTestId('assistant-panel');
  await expect(panel).toHaveAttribute('data-open', 'true');
  return panel;
}

/** Writes `text` in the composer and sends it, once the turn before is over. */
export async function ask(page: Page, text: string): Promise<void> {
  await expect(page.getByTestId('assistant-stop')).toHaveCount(0);
  await page.getByTestId('assistant-input').locator('textarea').fill(text);
  await page.getByTestId('assistant-send').click();
}

/** `answer` in sight at each size, from the desktop down, with nothing scrolling sideways; a screenshot of each, called
 *  as `name` says for its width. */
export async function seenAtEverySize(page: Page, answer: Locator, name: (width: number) => string): Promise<void> {
  for (const size of DESKTOP_FIRST) {
    await page.setViewportSize({ width: size.width, height: size.height });
    await expect(answer).toBeVisible();
    await expectNoSidewaysScroll(page, `${size.width}: nothing scrolls sideways`);
    await settled(page);
    await page.screenshot({ path: shot(name(size.width)) });
  }
}
