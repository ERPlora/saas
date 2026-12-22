// Runs before every test file of the SaaS (`vite.config.ts`, `test.setupFiles`): happy-dom made to behave
// as a browser where Ionic's runtime reaches it (`@erplora/ui/testing`, `fillHappyDomGaps`), so its
// elements connect without Stencil logging a TypeError that buries the real failures. The shell's icons
// registered as `createShell` registers them, so a test that paints one has nothing to prepare. And nothing a
// test mounted outlives it. The last two are checked in `frontend/test-run.test.ts`.
// A test that puts a raw number into a translated text fails (`frontend/i18n-numbers-guard.ts`), except on the fiscal
// app's screens, whose code only changes under the review of the person who validated it.
import { fillHappyDomGaps, registerShellIcons } from '@erplora/ui/testing';
import { enableAutoUnmount } from '@vue/test-utils';
import { afterEach, expect, vi } from 'vitest';
import type { I18nOptions } from 'vue-i18n';

import { takeRawNumbers } from './frontend/i18n-numbers-guard';

vi.mock('vue-i18n', async (importOriginal) => {
  const vueI18n = await importOriginal<typeof import('vue-i18n')>();
  const { guardNumbers } = await import('./frontend/i18n-numbers-guard');
  const createI18n = (options: I18nOptions) => guardNumbers(vueI18n.createI18n(options));
  return { ...vueI18n, createI18n };
});

fillHappyDomGaps();
registerShellIcons();
enableAutoUnmount(afterEach);

afterEach(() => {
  const raw = takeRawNumbers();
  if (expect.getState().testPath?.includes('/fiscal/frontend/')) return;
  expect(raw, 'write each number with formatQuantity or formatMoney of @erplora/ui/components').toEqual([]);
});
