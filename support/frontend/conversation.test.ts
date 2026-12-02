// The account's conversation with support as its page holds it: the latest messages, live; the earlier ones, as they are
// asked for; what the person sends, at once; and the answers, read as they are shown.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { defineComponent } from 'vue';

import { apiError, flush, LIVE_TIMEOUT_MS, mountPanel } from '../../accounts/frontend/__tests__/mount-panel';
import { answer, message, messages } from './__tests__/messages';
import { type Conversation, useConversation } from './conversation';

// Ionic tells a page it is under another one only inside its outlet; here the hooks are kept and called by hand.
const ionic = vi.hoisted(() => ({ enter: [] as (() => void)[], leave: [] as (() => void)[] }));
vi.mock('@ionic/vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@ionic/vue')>()),
  onIonViewWillEnter: (hook: () => void) => void ionic.enter.push(hook),
  onIonViewDidLeave: (hook: () => void) => void ionic.leave.push(hook),
}));

afterEach(() => {
  ionic.enter.length = 0;
  ionic.leave.length = 0;
  document.body.innerHTML = '';
  vi.restoreAllMocks();
});

type Api = NonNullable<NonNullable<Parameters<typeof mountPanel>[1]>['api']>;

async function open(api?: Api) {
  let conversation!: Conversation;
  const Host = defineComponent({
    setup() {
      conversation = useConversation();
      return () => null;
    },
  });
  const s = await mountPanel(Host, { api });
  const call = await s.live();
  const shown = () => conversation.thread.value.messages.map((one) => one.text);
  const latest = (rows: ReturnType<typeof messages>, has_more = false, rev = 1) =>
    s.result(call, 'support.message.list', { messages: rows, has_more }, rev);
  const asked = (path: string) => s.net.api.map((one) => one.url).filter((url) => url.startsWith(path));
  return { ...s, conversation, shown, latest, asked };
}

const READ = '/api/support/messages/read';

describe('useConversation', () => {
  it('waits for the latest messages and follows what arrives', async () => {
    const s = await open();
    expect([s.conversation.loading.value, s.conversation.failed.value]).toEqual([true, false]);

    await s.latest([message(1), answer(2)]);
    expect(s.shown()).toEqual(['message 1', 'answer 2']);
    expect([s.conversation.loading.value, s.conversation.thread.value.hasMore]).toEqual([false, false]);

    await s.latest([message(1), answer(2), message(3)], false, 2);
    expect(s.shown()).toEqual(['message 1', 'answer 2', 'message 3']);
  });

  it('marks the conversation as read when it shows an answer, and only then', async () => {
    const s = await open();
    await s.latest([message(1)]);
    expect(s.asked(READ)).toEqual([]);
    await s.latest([message(1), answer(2)], false, 2);
    expect(s.asked(READ)).toHaveLength(1);
    await s.latest([message(1), answer(2), message(3)], false, 3);
    expect(s.asked(READ)).toHaveLength(1);
    await s.latest([message(1), answer(2), message(3), answer(4)], false, 4);
    expect(s.asked(READ)).toHaveLength(2);
  });

  it('leaves an answer unread while nobody sees the tab, and reads it when they look', async () => {
    const tab = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    const s = await open();
    await s.latest([answer(1)]);
    expect(s.asked(READ)).toEqual([]);
    tab.mockReturnValue('visible');
    document.dispatchEvent(new Event('visibilitychange'));
    await flush();
    expect(s.asked(READ)).toHaveLength(1);
    document.dispatchEvent(new Event('visibilitychange'));
    await flush();
    expect(s.asked(READ)).toHaveLength(1);
  });

  it('leaves unread an answer that comes while the page is kept under another, until the person comes back to it', async () => {
    const s = await open();
    await s.latest([message(1)]);
    for (const hook of ionic.leave) hook();
    // Its live query goes on for a moment after the page is left.
    await s.latest([message(1), answer(2)], false, 2);
    document.dispatchEvent(new Event('visibilitychange'));
    await flush();
    expect(s.shown()).toEqual(['message 1', 'answer 2']);
    expect(s.asked(READ)).toEqual([]);

    for (const hook of ionic.enter) hook();
    await flush();
    expect(s.asked(READ)).toHaveLength(1);
  });

  it('stops looking at the tab once the page is gone', async () => {
    const tab = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    const s = await open();
    await s.latest([answer(1)]);
    s.wrapper.unmount();
    tab.mockReturnValue('visible');
    document.dispatchEvent(new Event('visibilitychange'));
    await flush();
    expect(s.asked(READ)).toEqual([]);
  });

  it('keeps the conversation on screen when it could not be marked as read', async () => {
    const log = vi.spyOn(console, 'error').mockImplementation(() => {});
    const s = await open(() => apiError(503, 'unavailable', 'Try again'));
    await s.latest([answer(1)]);
    expect(s.shown()).toEqual(['answer 1']);
    expect(s.conversation.failed.value).toBe(false);
    expect(log).toHaveBeenCalledOnce();
    // Still unread: the next look at it tries again.
    document.dispatchEvent(new Event('visibilitychange'));
    await flush();
    expect(s.asked(READ)).toHaveLength(2);
  });

  it('puts the earlier messages before the ones on screen, and keeps them when new ones push the page forward', async () => {
    const s = await open(() => Response.json({ messages: messages(1, 2), has_more: false }));
    await s.latest(messages(3, 5), true);
    expect(s.conversation.thread.value.hasMore).toBe(true);

    const loading = s.conversation.loadEarlier();
    expect(s.conversation.loading.value).toBe(true);
    await loading;
    expect(s.asked('/api/support/messages')).toEqual([`/api/support/messages?before=${message(3).id}`]);
    expect(s.shown()).toEqual(['message 1', 'message 2', 'message 3', 'message 4', 'message 5']);
    expect([s.conversation.thread.value.hasMore, s.conversation.loading.value]).toEqual([false, false]);

    // The page holds three: a new message leaves the third one out of it, and it stays on screen.
    await s.latest(messages(4, 6), true, 2);
    expect(s.shown()).toEqual(['message 1', 'message 2', 'message 3', 'message 4', 'message 5', 'message 6']);
    expect(s.conversation.thread.value.hasMore).toBe(false);
  });

  it('starts over from the latest page when it no longer touches what was on screen: never a gap in the middle', async () => {
    const s = await open();
    await s.latest(messages(1, 3));
    await s.latest(messages(7, 9), true, 2);
    expect(s.shown()).toEqual(['message 7', 'message 8', 'message 9']);
    expect(s.conversation.thread.value.hasMore).toBe(true);
  });

  it('drops the earlier messages that arrive once the conversation started over', async () => {
    let reply: (response: Response) => void = () => {};
    const s = await open(() => new Promise<Response>((resolve) => (reply = resolve)));
    await s.latest(messages(3, 5), true);
    const loading = s.conversation.loadEarlier();
    await flush();
    await s.latest(messages(9, 11), true, 2);
    reply(Response.json({ messages: messages(1, 2), has_more: false }));
    await loading;
    expect(s.shown()).toEqual(['message 9', 'message 10', 'message 11']);
    expect(s.conversation.thread.value.hasMore).toBe(true);
  });

  it('says it when the earlier ones do not load, keeps the rest, and «Retry» asks for them again', async () => {
    let answers = 0;
    const s = await open(() => (++answers === 1 ? apiError(503, 'unavailable', 'Try again') : Response.json({ messages: messages(1, 2), has_more: false })));
    await s.latest(messages(3, 5), true);
    await s.conversation.loadEarlier();
    expect([s.conversation.failed.value, s.conversation.loading.value]).toEqual([true, false]);
    expect(s.shown()).toEqual(['message 3', 'message 4', 'message 5']);

    s.conversation.retry();
    expect([s.conversation.failed.value, s.conversation.loading.value]).toEqual([false, true]);
    await flush();
    expect(s.shown()).toHaveLength(5);
    expect(s.conversation.failed.value).toBe(false);
  });

  it('says it when the conversation does not arrive, and «Retry» opens it again', async () => {
    const s = await open();
    await s.clock.advance(LIVE_TIMEOUT_MS);
    expect([s.conversation.failed.value, s.conversation.loading.value]).toEqual([true, false]);

    s.conversation.retry();
    expect([s.conversation.failed.value, s.conversation.loading.value]).toEqual([false, true]);
    const again = await s.live();
    await s.result(again, 'support.message.list', { messages: [message(1)], has_more: false });
    expect(s.shown()).toEqual(['message 1']);
    expect(s.conversation.failed.value).toBe(false);
  });

  it('shows what was sent at once, and a single time when the live page brings it too', async () => {
    const s = await open(() => Response.json(message(2)));
    await s.latest([message(1)]);
    await s.conversation.send({ text: 'message 2', attachments: [] }, '/dashboard/billing');
    expect(s.calls()).toEqual([
      { method: 'POST', path: '/api/support/messages/send', body: { text: 'message 2', attachments: [], page: '/dashboard/billing' } },
    ]);
    expect(s.shown()).toEqual(['message 1', 'message 2']);
    await s.latest([message(1), message(2)], false, 2);
    expect(s.shown()).toEqual(['message 1', 'message 2']);
  });

  it('shows it a single time too when the live page brings it before the answer', async () => {
    let reply: (response: Response) => void = () => {};
    const s = await open(() => new Promise<Response>((resolve) => (reply = resolve)));
    await s.latest([message(1)]);
    const sending = s.conversation.send({ text: 'message 2', attachments: [] }, null);
    await flush();
    await s.latest([message(1), message(2)], false, 2);
    reply(Response.json(message(2)));
    await sending;
    expect(s.shown()).toEqual(['message 1', 'message 2']);
  });

  it('hands a refusal to whoever sends, with nothing added', async () => {
    const s = await open(() => apiError(429, 'accounts.too_many_attempts', 'Too many attempts.'));
    await s.latest([message(1)]);
    await expect(s.conversation.send({ text: 'x', attachments: [] }, null)).rejects.toThrow('Too many attempts.');
    expect(s.shown()).toEqual(['message 1']);
  });
});
