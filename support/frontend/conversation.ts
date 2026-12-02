// The account's conversation with support, as its page holds it. The server gives its latest messages, live, and the
// earlier ones by pages: here they are one list, from the oldest shown to the newest, with no gap and no repeat.
import type { SupportChatDraft } from '@erplora/ui/components';
import { useCommand, useLive, useLiveClient } from '@erplora/ui/sdk';
import { computed, shallowRef, watch } from 'vue';

import { useLiveState } from '../../frontend/live-state';
import type { MessageListOut, SupportMessageOut } from '../../frontend/sdk-types/support';

export type Conversation = ReturnType<typeof useConversation>;

/** The messages on screen and whether there are older ones. */
function useThread() {
  const messages = shallowRef<readonly SupportMessageOut[]>([]);
  const hasMore = shallowRef(false);

  /** The latest page: it takes the place of what it repeats, and what was before it stays. One that repeats nothing
   *  starts over, since whatever was written in between is not here. */
  function showLatest(page: MessageListOut): void {
    const repeatedFrom = messages.value.findIndex((known) => known.id === page.messages[0]?.id);
    if (repeatedFrom <= 0) hasMore.value = page.has_more;
    messages.value = [...messages.value.slice(0, Math.max(repeatedFrom, 0)), ...page.messages];
  }

  /** The page before the message `first`, unless the thread starts at another one by now. */
  function showEarlier(page: MessageListOut, first: string): void {
    if (messages.value[0]?.id !== first) return;
    messages.value = [...page.messages, ...messages.value];
    hasMore.value = page.has_more;
  }

  function showSent(sent: SupportMessageOut): void {
    if (!messages.value.some((known) => known.id === sent.id)) messages.value = [...messages.value, sent];
  }

  return { messages, hasMore, showLatest, showEarlier, showSent };
}

export function useConversation() {
  const client = useLiveClient();
  const { messages, hasMore, showLatest, showEarlier, showSent } = useThread();

  const latest = useLive('support.message.list', {});
  const opening = useLiveState(latest);
  watch(latest.data, (page) => page && showLatest(page), { immediate: true });

  const earlier = shallowRef<'idle' | 'loading' | 'failed'>('idle');
  async function loadEarlier(): Promise<void> {
    const first = messages.value[0]?.id;
    if (first === undefined || earlier.value === 'loading') return;
    earlier.value = 'loading';
    try {
      showEarlier(await client.api.call('support.message.list', { before: first }), first);
      earlier.value = 'idle';
    } catch (error) {
      console.error('support: the earlier messages did not load', error);
      earlier.value = 'failed';
    }
  }

  function retry(): void {
    if (opening.failed.value) opening.retry();
    if (earlier.value === 'failed') void loadEarlier();
  }

  // An answer on screen is read; the next one shown reads the conversation again, also when this one could not.
  const lastAnswer = computed(() => messages.value.filter((message) => message.author === 'agent').at(-1)?.id);
  watch(lastAnswer, (answer) => {
    if (answer === undefined) return;
    client.api
      .call('support.message.read')
      .catch((error: unknown) => console.error('support: the conversation was not marked as read', error));
  });

  const sending = useCommand('support.message.send');
  /** Sends what the person wrote and the page they came from; a refusal rejects and adds nothing. */
  async function send(draft: SupportChatDraft, page: string | null): Promise<void> {
    showSent(await sending.run({ ...draft, page }));
  }

  return {
    messages,
    hasMore,
    loading: computed(() => opening.loading.value || earlier.value === 'loading'),
    failed: computed(() => opening.failed.value || earlier.value === 'failed'),
    loadEarlier,
    retry,
    send,
  };
}
