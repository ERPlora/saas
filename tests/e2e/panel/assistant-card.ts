// The card «Run this action?» of the panel's assistant as its specs look at it: the question that opens it and its line,
// read whole at every size, with a screenshot of each under `.artifacts/panel/`.
import type { Locator, Page } from '@playwright/test';

import { ask, DESKTOP_FIRST, openPanel } from './assistant-chat';
import { expect } from './fixtures';
import { expectNoSidewaysScroll, settled, shot } from './screen';

const [DESKTOP, ...NARROWER] = DESKTOP_FIRST;
/** The panel's three sizes and a tablet's short one. */
const SIZES = [DESKTOP, { width: 1280, height: 665 }, ...NARROWER];

/** The card `words` opens, seen whole at every size (screenshots `<name>-<width>-<language>`). */
export async function seeCard(page: Page, words: { ask: string; line: string }, name: string, language: string): Promise<Locator> {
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
