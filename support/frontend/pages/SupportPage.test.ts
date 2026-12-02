// «Support» (`/dashboard/support`, the user menu; SUPPORT-F01): the support chat of @erplora/ui on the account's own
// conversation. What the chat does on its own (its states, its box, its limits) is tested there; here, what the page
// hands it.
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { createWebHistory } from 'vue-router';

import { apiError, describeCall, flush, mountPanel, typeInto } from '../../../accounts/frontend/__tests__/mount-panel';
import { answer, message } from '../__tests__/messages';
import SupportPage from './SupportPage.vue';

beforeEach(() => {
  document.head.innerHTML = '<script type="application/json" id="support-email">"help@erplora.test"</script>';
});
afterEach(() => {
  document.head.innerHTML = '';
  document.body.innerHTML = '';
});

type Options = NonNullable<Parameters<typeof mountPanel>[1]>;

/** The page, opened from Billing on the panel's history. */
async function open(options: Options = {}) {
  const s = await mountPanel(SupportPage, { path: '/dashboard/billing/invoices', history: createWebHistory(), ...options });
  await s.router.push('/dashboard/support');
  const call = await s.live();
  const latest = (rows: ReturnType<typeof message>[], has_more = false) =>
    s.result(call, 'support.message.list', { messages: rows, has_more });
  return { ...s, latest };
}

/** Writes `text` in the box and sends it. */
async function write(s: Awaited<ReturnType<typeof open>>, text: string) {
  await typeInto(s.q('support-chat-input'), text);
  s.q('support-chat-send')!.click();
  await flush();
}

describe('SupportPage', () => {
  it.each([
    ['en', 'Support'],
    ['es', 'Soporte'],
  ] as const)('is named as its entry of the user menu (%s)', async (locale, title) => {
    await open({ locale });
    expect(document.querySelector('ion-title')?.textContent?.trim()).toBe(title);
  });

  it('paints the conversation, its files served by erplora.com', async () => {
    const s = await open();
    expect(s.q('support-chat-loading')).not.toBeNull();
    const photo = { id: 'f1', name: 'ticket.png', content_type: 'image/png', size: 2048 };
    await s.latest([message(1, { attachments: [photo] }), answer(2)]);
    const painted = [...document.querySelectorAll('[data-testid="support-chat-message"]')];
    expect(painted.map((one) => one.getAttribute('data-author'))).toEqual(['customer', 'agent']);
    expect(painted[0].querySelector('img')?.getAttribute('src')).toBe('/api/support/attachments/f1');
  });

  it('sends what is written with the page the person came from, and shows it', async () => {
    const s = await open({ api: () => Response.json(message(1, { text: 'The invoice is wrong' })) });
    await s.latest([]);
    expect(s.q('support-chat-empty')).not.toBeNull();
    await write(s, 'The invoice is wrong');
    expect(describeCall(s.net.api[0])).toEqual({
      method: 'POST',
      path: '/api/support/messages/send',
      body: { text: 'The invoice is wrong', attachments: [], page: '/dashboard/billing/invoices' },
    });
    expect(s.q('support-chat-message')?.textContent).toContain('The invoice is wrong');
  });

  it('says why a message did not leave and offers the address of support', async () => {
    const s = await open({ api: () => apiError(429, 'accounts.too_many_attempts', 'Too many attempts.') });
    await s.latest([]);
    await write(s, 'Hello');
    const failure = s.q('support-chat-send-failed')?.textContent;
    expect(failure).toContain('Too many attempts.');
    expect(failure).toContain('help@erplora.test');
  });

  it('asks for the earlier messages, and tries again what did not load', async () => {
    let answers = 0;
    const s = await open({
      api: () => (++answers === 1 ? apiError(503, 'unavailable', 'Try again') : Response.json({ messages: [message(1)], has_more: false })),
    });
    await s.latest([message(2)], true);
    s.q('support-chat-earlier')!.click();
    await flush();
    expect(s.q('support-chat-failed')).not.toBeNull();
    s.q('support-chat-retry')!.click();
    await flush();
    expect(document.querySelectorAll('[data-testid="support-chat-message"]')).toHaveLength(2);
    expect([s.q('support-chat-failed'), s.q('support-chat-earlier')]).toEqual([null, null]);
  });
});
