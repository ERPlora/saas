// The assistant and the agent told apart on the public web: the section of «Features», the replies of each plan in the
// table of «Pricing» and its questions, in both languages, at the width of a phone, a tablet and a desktop.
// flow: PUBLIC-F02 PUBLIC-F06
import type { Locator, Page } from '@playwright/test';

import { expect, test } from './public-test';
import { captureAtEveryWidth, watch } from './public-web';

test.use({ reducedMotion: 'reduce' });

const FOLDER = 'assistant-agent';
const LANGUAGES = [
  {
    code: 'en',
    features: '/en/features/',
    pricing: '/en/pricing/',
    title: ['One helps you work.', 'The other works for you.'],
    column: 'AI agent',
    replies: ['Not included', ...['1,000', '2,000', '1,000', '2,000', '5,000'].map((count) => `${count} replies a month`)],
    never: 'What the agent never does on its own',
    apology: 'short apology',
  },
  {
    code: 'es',
    features: '/es/caracteristicas/',
    pricing: '/es/precios/',
    title: ['Uno te ayuda a trabajar.', 'El otro trabaja para ti.'],
    column: 'Agente de IA',
    replies: ['No incluido', ...['1.000', '2.000', '1.000', '2.000', '5.000'].map((count) => `${count} respuestas al mes`)],
    never: 'Lo que el agente nunca hace solo',
    apology: 'disculpa breve',
  },
] as const;

/** How far the plan table goes past the surface that holds it. */
function spillOf(page: Page) {
  return page.locator('#plan-compare').evaluate((table) => table.scrollWidth - (table.parentElement?.clientWidth ?? 0));
}

/** The text of an element as the browser broke it into lines. */
function linesOf(element: Locator) {
  return element.evaluate((node) => {
    const text = node.firstChild!;
    const lines = new Map<number, string>();
    for (const { index, 0: word } of (text.textContent ?? '').matchAll(/\S+/g)) {
      const range = document.createRange();
      range.setStart(text, index);
      range.setEnd(text, index + word.length);
      const top = Math.round(range.getBoundingClientRect().top);
      lines.set(top, [lines.get(top), word].filter(Boolean).join(' '));
    }
    return [...lines.values()];
  });
}

for (const { code, features, pricing, title, column, replies, never, apology } of LANGUAGES) {
  test(`PUBLIC-F06 the features tell the assistant and the agent apart in ${code}`, async ({ page }) => {
    const clean = await watch(page);
    await page.goto(features);
    const cards = page.locator('#assistant-and-agent .ep-feature-card');

    await captureAtEveryWidth(page, { folder: FOLDER, name: `features-${code}` }, async (shown) => {
      await expect(cards).toHaveCount(3);
      const [assistant, agent] = await Promise.all([cards.nth(0).boundingBox(), cards.nth(1).boundingBox()]);
      // One above the other on a phone; side by side, and as tall as each other, from the tablet on.
      const phone = shown.viewportSize()!.width < 768;
      expect(assistant!.y === agent!.y).toBe(!phone);
      if (!phone) expect(Math.round(assistant!.height)).toBe(Math.round(agent!.height));
    });

    await expect(cards.nth(2).getByRole('heading')).toHaveText(never);
    expect(await linesOf(page.locator('#assistant-and-agent .ep-section-title'))).toEqual(title);
    await cards.nth(1).getByRole('link').click();
    await expect(page).toHaveURL(new RegExp(`${pricing}#plan-compare$`));
    await clean(features);
  });

  test(`PUBLIC-F02 the plans compare the agent's replies and answer about it in ${code}`, async ({ page }) => {
    const clean = await watch(page);
    await page.goto(pricing);
    const table = page.locator('#plan-compare');

    await captureAtEveryWidth(page, { folder: FOLDER, name: `pricing-${code}` }, async () => {
      await expect(table.locator(`tbody td[data-title="${column}"]`)).toHaveText(replies);
      expect(await spillOf(page), 'the plan table spills out of its surface').toBeLessThanOrEqual(0);
    });

    await page.locator('ion-accordion[value="agent_quota"] ion-item').click();
    await expect(page.locator('ion-accordion[value="agent_quota"] [slot="content"]')).toContainText(apology);
    await page.locator(`a[href="${features}#assistant-and-agent"]`).click();
    await expect(page.locator('#assistant-and-agent')).toBeInViewport();
    await clean(pricing);
  });

  test(`PUBLIC-F02 the plan table fits its surface from the width where it stops stacking in ${code}`, async ({ page }) => {
    for (const width of [768, 1024, 1099, 1100]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(pricing);
      await page.evaluate(() => document.fonts.ready);
      expect(await spillOf(page), `at ${width}px`).toBeLessThanOrEqual(0);
    }
  });
}
