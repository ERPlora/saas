// The account's conversation with support, as its page holds it: the latest messages, live; the earlier ones, as they are
// asked for; what the person sends; and the answers, read once somebody sees them.
import { type SupportChatDraft, type SupportChatThread, withEarlier, withNewest, withSent } from '@erplora/ui/components';
import { useCommand, useLive, useLiveClient } from '@erplora/ui/sdk';
import { onIonViewDidLeave, onIonViewWillEnter } from '@ionic/vue';
import { computed, onBeforeUnmount, onMounted, type Ref, shallowRef, watch } from 'vue';

import { useLiveState } from '../../frontend/live-state';
import type { SupportMessageOut } from '../../frontend/sdk-types/support';

type Thread = SupportChatThread<SupportMessageOut>;

export type Conversation = ReturnType<typeof useConversation>;

/** Marks the conversation as read when an answer is on screen. One that could not be marked, or that came while nobody saw
 *  it (another tab, or another page over this one, which stays mounted), waits for the next answer or the next look. */
function useRead(thread: Readonly<Ref<Thread>>): void {
  const { api } = useLiveClient();
  let readUpTo: string | undefined;
  let inView = true;

  async function markRead(): Promise<void> {
    if (!inView || document.visibilityState === 'hidden') return;
    const lastAnswer = thread.value.messages.filter(({ author }) => author === 'agent').at(-1)?.id;
    if (lastAnswer === undefined || lastAnswer === readUpTo) return;
    readUpTo = lastAnswer;
    try {
      await api.call('support.message.read');
    } catch (error) {
      console.error('support: the conversation was not marked as read', error);
      readUpTo = undefined;
    }
  }

  const look = () => void markRead();
  watch(thread, look);
  onMounted(() => document.addEventListener('visibilitychange', look));
  onBeforeUnmount(() => document.removeEventListener('visibilitychange', look));
  onIonViewDidLeave(() => {
    inView = false;
  });
  onIonViewWillEnter(() => {
    inView = true;
    look();
  });
}

export function useConversation() {
  const { api } = useLiveClient();
  const thread = shallowRef<Thread>({ messages: [], hasMore: false });
  useRead(thread);

  const latest = useLive('support.message.list', {});
  const opening = useLiveState(latest);
  watch(latest.data, (page) => {
    if (page) thread.value = withNewest(thread.value, page);
  });

  const earlier = shallowRef<'idle' | 'loading' | 'failed'>('idle');
  async function loadEarlier(): Promise<void> {
    const first = thread.value.messages[0]?.id;
    if (first === undefined || earlier.value === 'loading') return;
    earlier.value = 'loading';
    try {
      const page = await api.call('support.message.list', { before: first });
      thread.value = withEarlier(thread.value, page, first);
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

  const sending = useCommand('support.message.send');
  /** Sends what the person wrote and the page they came from; a refusal rejects and adds nothing. */
  async function send(draft: SupportChatDraft, page: string | null): Promise<void> {
    const sent = await sending.run({ ...draft, page });
    thread.value = withSent(thread.value, sent);
  }

  return {
    thread,
    loading: computed(() => opening.loading.value || earlier.value === 'loading'),
    failed: computed(() => opening.failed.value || earlier.value === 'failed'),
    loadEarlier,
    retry,
    send,
  };
}
