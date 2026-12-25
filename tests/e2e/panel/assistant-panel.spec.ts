// The panel's assistant (assistant/WORKBOOK.md, ASSISTANT-F25 and F26), in a browser against the panel's own Django:
// the sparkles «Assistant» at the end of the topbar opens the shared chat's panel, docked beside the screen from 768 px
// (pushing it) and over a veil on a phone; its empty conversation says the panel's sentence with three shortcuts; a
// read the model asks for runs alone and the answer names the account's business; a write stops at its card, which asks
// to type the word, and a «Cancel» changes nothing; the account's month (2 messages in this run, panel/project.ts) ends
// with the allowance spent and no «Upgrade plan». In Spanish and in English, at 390, 834 and 1440 (screenshots under
// `.artifacts/panel/`). Signed out, the panel sends to the sign-in and nobody sees the assistant; a session that ends
// in the middle of the conversation asks to sign in again. The panel closes with ×, Escape, the veil or its own button,
// and the device remembers it open. The model is assistant-provider.ts, a real HTTP server on 127.0.0.1 that speaks
// OpenAI's API, set to answer by assistant_seed.py «panel» (with `e2e-assistant-owner`, an account like any other with
// one business): no test reaches a real provider and no real key is ever typed.
// flow: ASSISTANT-F25 — the account asks the panel's assistant: reads alone, writes after the card.
// flow: ASSISTANT-F26 — the account's messages of the month, spent without a plan to upgrade.
// flow: BILLING-F13 — cancelling the plan: its card first says what Billing's dialog says (seed `paying`, no Stripe).
import { readMailsSince } from '@erplora/ui/testing/mail';
import type { Locator, Page } from '@playwright/test';

import { NEW_BUSINESS } from '../assistant-provider';

import { ask, DESKTOP_FIRST, localAssistant, OWNER } from './assistant-chat';
import { expect, test } from './fixtures';
import { waitForMail } from './mail';
import { watchPageErrors } from './page-events';
import { PANEL_MAIL_DIR } from './project';
import { expectNoSidewaysScroll, settled, shot, VIEWPORTS } from './screen';
import { signIn } from './session';

const BUSINESS = 'E2E Asistente Panel';

/** What the person sees, in each language (the package's words and the panel's, frontend/locale). */
const WORDS = {
  es: {
    empty: 'Pregúntame por tus negocios, tus facturas o tu cuenta.',
    shortcuts: ['¿Qué negocios tengo?', '¿Cuánto pago al mes?', '¿Cómo creo un negocio?'],
    answer: `Tienes 1 negocio: ${BUSINESS}.`,
    goTo: 'Ir a Negocios',
    create: `Crea un negocio llamado ${NEW_BUSINESS}`,
    word: 'CONFIRMAR',
    card: 'Crear negocio en Negocios. Revisa cada dato antes de seguir.',
    country: /País:?\s*España/,
    notCreated: 'No he creado el negocio: no ha cambiado nada.',
    receipt: 'No se hizo, cancelado: Crear negocio en Negocios',
    footerSpent: /^Has usado los 2 mensajes de este mes\. Se renuevan el 1 de \p{L}+\.$/u,
    third: '¿Cuánto pago al mes?',
    spent: 'Has usado todos los mensajes del asistente de este mes (2 de 2).',
    spentMail: /Has usado los 2 mensajes con el asistente de este mes\./,
    spentSubject: 'Has usado los mensajes del asistente de este mes',
    elsewhere: 'Cada negocio tiene su propio asistente, con sus propios mensajes: abre el negocio para seguir preguntando allí.',
    upgrade: /mejorar|plan/i,
    cancel: `Cancela el plan de ${BUSINESS}`,
    preview: [
      'Plan actual: Starter',
      /^Pagado hasta: .*\d.*$/,
      'Después pasa a: Gratis',
      /^Personas en Gratis: \d+$/,
      /^Dispositivos en Gratis: \d+$/,
      'Personas del negocio ahora: 1',
      'Factura sin pagar, sigue pendiente: 36,29 €',
    ],
    notCancelled: 'No he cancelado el plan: no ha cambiado nada.',
  },
  en: {
    empty: 'Ask me about your businesses, your invoices or your account.',
    shortcuts: ['Which businesses do I have?', 'How much do I pay a month?', 'How do I create a business?'],
    answer: `You have 1 business: ${BUSINESS}.`,
    goTo: 'Go to Businesses',
    create: `Create a business called ${NEW_BUSINESS}`,
    word: 'CONFIRM',
    card: 'Create business in Businesses. Check each detail before you continue.',
    country: /Country:?\s*Spain/,
    notCreated: 'I did not create the business: nothing changed.',
    receipt: 'Not done, cancelled: Create business in Businesses',
    footerSpent: /^You have used all 2 messages of this month\. They renew on \p{L}+ 1\.$/u,
    third: 'How much do I pay a month?',
    spent: "You have used all the assistant's messages of this month (2 of 2).",
    spentMail: /You have used all 2 messages with the assistant this month\./,
    spentSubject: "You have used this month's messages with the assistant",
    elsewhere: 'Each business has its own assistant, with its own messages: open the business to keep asking there.',
    upgrade: /upgrade|plan/i,
    cancel: `Cancel the plan of ${BUSINESS}`,
    preview: [
      'Current plan: Starter',
      /^Paid until: .*\d.*$/,
      'Then it moves to: Free',
      /^People on Free: \d+$/,
      /^Devices on Free: \d+$/,
      'People in the business now: 1',
      'Unpaid invoice, still owed: €36.29',
    ],
    notCancelled: 'I did not cancel the plan: nothing changed.',
  },
} as const;

const { seed } = localAssistant();

/** The panel's width and how far the pane is pushed from the right (0 when it is not). */
async function docking(page: Page): Promise<{ panel: number; pushed: number }> {
  return {
    panel: await page.getByTestId('assistant-panel').evaluate((element) => element.getBoundingClientRect().width),
    pushed: await page.locator('ion-app > ion-split-pane').evaluate((element) => parseFloat(getComputedStyle(element).right) || 0),
  };
}

/** The open panel with `visible` at the three sizes, each one's screenshot `assistant-panel-<name>-<size>-<language>`:
 *  docked beside the screen from 768 px, over a veil on a phone, nothing scrolling sideways. Ends back at 1440. */
async function atEachSize(page: Page, name: string, language: string, visible: Locator): Promise<void> {
  const panel = page.getByTestId('assistant-panel');
  for (const size of DESKTOP_FIRST) {
    await page.setViewportSize({ width: size.width, height: size.height });
    if (size.width >= 768) {
      await expect(page.locator('html')).toHaveClass(/assistant-docked/);
      await expect(page.getByTestId('assistant-veil')).toHaveCount(0);
      const pushed = await docking(page);
      expect(pushed.pushed).toBeCloseTo(pushed.panel, 0);
    } else {
      await expect(page.getByTestId('assistant-veil')).toBeVisible();
      await expect(page.locator('html')).not.toHaveClass(/assistant-docked/);
      await expect(panel).toHaveAttribute('aria-modal', 'true');
      expect((await docking(page)).panel).toBe(size.width);
    }
    await expect(visible).toBeVisible();
    await expectNoSidewaysScroll(page, `${size.width}: nothing scrolls sideways`);
    await settled(page);
    await page.screenshot({ path: shot(`assistant-panel-${name}-${size.width}-${language}`) });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
}

/** Signs `OWNER` in and opens the businesses at 1440, the panel closed. */
async function openBusinesses(page: Page): Promise<void> {
  await signIn(page.request, OWNER);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/dashboard/businesses');
  await expect(page.getByText(BUSINESS).first()).toBeVisible();
}

for (const language of ['es', 'en'] as const) {
  const words = WORDS[language];

  test(`the account asks the panel's assistant, a write waits for its card, and the month ends spent (${language})`, async ({
    page,
  }) => {
    await seed('panel', language);
    await signIn(page.request, OWNER);
    // From here on (the sign-in mails its code before), the only mail to the account is the month's last message's.
    const since = Date.now();
    const errors = watchPageErrors(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/dashboard/businesses');
    await expect(page.getByText(BUSINESS).first()).toBeVisible();

    // The sparkles at the end of the topbar open the panel, docked: the screen beside it is pushed, not covered.
    const button = page.getByTestId('assistant-button');
    await expect(button).toBeVisible();
    await button.click();
    const panel = page.getByTestId('assistant-panel');
    await expect(panel).toHaveAttribute('data-open', 'true');
    await expect(page.locator('html')).toHaveClass(/assistant-docked/);
    await expect(page.getByTestId('assistant-veil')).toHaveCount(0);
    const docked = await docking(page);
    expect(docked.pushed).toBeGreaterThan(300);
    expect(docked.pushed).toBeCloseTo(docked.panel, 0);

    // The empty conversation: the panel's sentence and its three shortcuts, at the three sizes.
    await expect(page.getByTestId('assistant-empty')).toContainText(words.empty);
    await expect(page.getByTestId('assistant-shortcut')).toHaveText([...words.shortcuts]);
    await atEachSize(page, 'empty', language, page.getByTestId('assistant-empty'));

    // A read runs alone: «writing» until the first words, then the account's business, and «Go to Businesses».
    await page.getByTestId('assistant-shortcut').first().click();
    await expect(page.getByTestId('assistant-bubble-user')).toHaveText(words.shortcuts[0]);
    await expect(page.getByTestId('assistant-writing')).toBeVisible();
    const answer = page.getByTestId('assistant-bubble-assistant').last();
    await expect(answer).toContainText(words.answer);
    await expect(page.getByTestId('assistant-go')).toContainText(words.goTo);
    // One of the month's two messages is half of it: under 80 % the foot says nothing of the allowance.
    await expect(page.getByTestId('assistant-stop')).toHaveCount(0);
    await expect(page.getByTestId('assistant-usage')).toHaveCount(0);

    // A write stops at its card: creating a business asks to type the word; «Cancel» changes nothing.
    await ask(page, words.create);
    const card = page.getByTestId('assistant-confirm');
    await expect(card).toBeVisible();
    await expect(card).toContainText(words.card);
    // A country by its name, never its code (saas#217).
    await expect(card).toContainText(words.country);
    await expect(card.getByText(words.word, { exact: true })).toBeVisible();
    // `ion-button` is no native button: Ionic says it is off on its host.
    await expect(page.getByTestId('assistant-confirm-submit')).toHaveAttribute('aria-disabled', 'true');
    await expect(page.getByTestId('assistant-confirm-input')).toBeVisible();
    await atEachSize(page, 'card', language, card);
    await page.getByTestId('assistant-confirm-cancel').click();
    await expect(card).toBeHidden();
    await expect(page.getByTestId('assistant-bubble-assistant').last()).toContainText(words.notCreated);
    await expect(page.getByTestId('assistant-receipt').last()).toHaveText(words.receipt);
    // Saying it did not create it is no claim of a change: no «the assistant said it made a change» under it.
    await expect(page.getByTestId('assistant-notice-claimed_change')).toHaveCount(0);
    const listed = (await (await page.request.get('/api/hubs/businesses')).json()) as { rows: { name: string }[] };
    expect(listed.rows.map((row) => row.name)).toEqual([BUSINESS]);

    // Two questions were the month's two messages (the card's answer cost none): the foot says it, and a third one is
    // refused with when they come back and where to keep asking, never «Upgrade plan».
    await expect(page.getByTestId('assistant-stop')).toHaveCount(0);
    await expect(page.getByTestId('assistant-usage')).toHaveText(words.footerSpent);
    await ask(page, words.third);
    const failure = page.getByTestId('assistant-failure').last();
    await expect(failure).toContainText(words.spent);
    await expect(failure).toContainText(words.elsewhere);
    await expect(failure).not.toContainText(words.upgrade);
    await expect(page.getByTestId('assistant-upgrade')).toHaveCount(0);
    // ASSISTANT-F29: the month's last message mailed the account, in its language, once: the refused third one
    // mails nothing more (at 1 of 2 there was no «messages left» mail: under 80 %).
    await waitForMail(OWNER.email, since, words.spentMail);
    const mailed = (await readMailsSince({ dir: PANEL_MAIL_DIR, since })).filter(
      (mail) => mail.writtenAt >= since && mail.to.includes(OWNER.email),
    );
    expect(mailed.map((mail) => mail.subject)).toEqual([words.spentSubject]);

    // The same conversation at the three sizes: docked from 768 px, over a veil on a phone.
    await atEachSize(page, 'spent', language, failure);

    // × closes it: the screen takes the whole width back.
    await page.getByTestId('assistant-close').click();
    await expect(panel).toHaveAttribute('data-open', 'false');
    await expect(page.locator('html')).not.toHaveClass(/assistant-docked/);
    expect(errors).toEqual([]);
  });

  test(`cancelling the plan from the assistant says first what will happen, and «Cancel» changes nothing (${language})`, async ({
    page,
  }) => {
    await seed('paying', language);
    await openBusinesses(page);
    const errors = watchPageErrors(page);
    await page.getByTestId('assistant-button').click();
    await expect(page.getByTestId('assistant-panel')).toHaveAttribute('data-open', 'true');

    // The model reads the account's businesses alone, then asks for the cancel: it stops at its card, which asks to
    // type the word and first says what Billing's «Cancel the plan» dialog says, read from the server.
    await ask(page, words.cancel);
    const card = page.getByTestId('assistant-confirm');
    await expect(card).toBeVisible();
    await expect(card.getByText(words.word, { exact: true })).toBeVisible();
    await expect(page.getByTestId('assistant-confirm-submit')).toHaveAttribute('aria-disabled', 'true');
    await expect(page.getByTestId('assistant-confirm-preview').locator('li')).toHaveText([...words.preview]);
    await atEachSize(page, 'cancel-card', language, card);

    await page.getByTestId('assistant-confirm-cancel').click();
    await expect(card).toBeHidden();
    await expect(page.getByTestId('assistant-bubble-assistant').last()).toContainText(words.notCancelled);
    expect(errors).toEqual([]);
  });
}

test('the panel closes with Escape, its own button or the veil, and the device remembers it open', async ({ page }) => {
  await seed('panel');
  await openBusinesses(page);
  const errors = watchPageErrors(page);
  const button = page.getByTestId('assistant-button');
  const panel = page.getByTestId('assistant-panel');
  await button.click();
  await expect(panel).toHaveAttribute('data-open', 'true');
  await expect(button).toHaveAttribute('aria-pressed', 'true');

  // Left open, the next visit on this device finds it open, docked.
  await page.reload();
  await expect(page.getByText(BUSINESS).first()).toBeVisible();
  await expect(panel).toHaveAttribute('data-open', 'true');
  await expect(page.locator('html')).toHaveClass(/assistant-docked/);

  // Escape closes it; its own button opens it and closes it again.
  await page.keyboard.press('Escape');
  await expect(panel).toHaveAttribute('data-open', 'false');
  await expect(button).toHaveAttribute('aria-pressed', 'false');
  await button.click();
  await expect(panel).toHaveAttribute('data-open', 'true');
  await button.click();
  await expect(panel).toHaveAttribute('data-open', 'false');

  // With a keyboard and a mouse it opens with the cursor in the box, and closing gives the focus back to its button.
  await button.click();
  await expect(page.getByTestId('assistant-input').locator('textarea')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(panel).toHaveAttribute('data-open', 'false');
  await expect(button).toBeFocused();

  // Left closed, the next visit finds it closed.
  await page.reload();
  await expect(page.getByText(BUSINESS).first()).toBeVisible();
  await expect(button).toBeVisible();
  await expect(panel).toHaveAttribute('data-open', 'false');

  // Narrower than 768 px it goes over the screen, and the veil beside it closes it (on a phone it takes the whole width).
  await page.setViewportSize({ width: 700, height: 1000 });
  await button.click();
  const veil = page.getByTestId('assistant-veil');
  await expect(veil).toBeVisible();
  await veil.click({ position: { x: 20, y: 500 } });
  await expect(panel).toHaveAttribute('data-open', 'false');
  await expect(veil).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('left open, it never covers the Entrance: on a phone its business opens with a tap, and the panel finds it as left', async ({
  page,
}) => {
  await seed('panel');
  await openBusinesses(page);
  const errors = watchPageErrors(page);
  const panel = page.getByTestId('assistant-panel');
  await page.getByTestId('assistant-button').click();
  await expect(panel).toHaveAttribute('data-open', 'true');

  // Back on erplora.com on a phone: the Entrance and its business, with nothing over them.
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto('/launch');
  const open = page.getByTestId('launch-open').first();
  await expect(open).toBeVisible();
  await open.click({ trial: true, timeout: 10_000 });
  await expect(panel).toHaveAttribute('data-open', 'false');
  await expect(page.getByTestId('assistant-veil')).toHaveCount(0);
  await expectNoSidewaysScroll(page, '375: nothing scrolls sideways');
  await settled(page);
  await page.screenshot({ path: shot('assistant-left-open-entrance-375') });

  // «Go to the panel»: the assistant is there as it was left, over the screen on a phone.
  await page.getByTestId('launch-panel').click();
  await expect(page).toHaveURL(/\/dashboard\/businesses$/);
  await expect(panel).toHaveAttribute('data-open', 'true');
  await expect(page.getByTestId('assistant-veil')).toBeVisible();

  // From 768 px it does not dock beside the Entrance either, nor push it.
  for (const size of [VIEWPORTS[1], VIEWPORTS[2]]) {
    await page.setViewportSize({ width: size.width, height: size.height });
    await page.goto('/launch');
    await expect(page.getByTestId('launch-open').first()).toBeVisible();
    await expect(panel).toHaveAttribute('data-open', 'false');
    await expect(page.locator('html')).not.toHaveClass(/assistant-docked/);
    await settled(page);
    await page.screenshot({ path: shot(`assistant-left-open-entrance-${size.width}`) });
  }
  expect(errors).toEqual([]);
});

test('a session that ends in the middle of the conversation asks to sign in again, and the sign-in follows', async ({
  page,
}) => {
  await seed('panel');
  await openBusinesses(page);
  await page.getByTestId('assistant-button').click();
  await expect(page.getByTestId('assistant-panel')).toHaveAttribute('data-open', 'true');

  // The session ends elsewhere (signed out in another tab, closed from «Sessions»): the browser keeps its CSRF cookie.
  await page.context().clearCookies({ name: 'sessionid' });
  await ask(page, WORDS.es.shortcuts[0]);
  const failure = page.getByTestId('assistant-failure').last();
  await expect(failure).toContainText('Tu sesión ha terminado. Vuelve a entrar para seguir hablando.');
  await page.getByTestId('assistant-sign-in').click();
  await expect(page).toHaveURL(/\/launch(\?|$)/);
  await expect(page.getByTestId('login-form')).toBeVisible();
  await expect(page.getByTestId('assistant-button')).toHaveCount(0);
});

test('signed out, the panel sends to the sign-in and nobody sees the assistant', async ({ page }) => {
  await page.goto('/dashboard/businesses');
  await expect(page).toHaveURL(/\/launch(\?|$)/);
  await expect(page.getByTestId('login-form')).toBeVisible();
  await expect(page.getByTestId('assistant-button')).toHaveCount(0);
  await expect(page.getByTestId('assistant-panel')).toHaveCount(0);
});
