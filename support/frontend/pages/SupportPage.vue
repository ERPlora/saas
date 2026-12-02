<script setup lang="ts">
// «Support» (`/dashboard/support`, the user menu): the account's conversation with ERPlora's support, the same one the
// Hubs of its businesses show, in the chat both share.
import { SupportChat, type SupportChatAttachment, type SupportChatDraft } from '@erplora/ui/components';
import { AppPage } from '@erplora/ui/shell';
import { useRouter } from 'vue-router';

import { supportEmail } from '../../../accounts/frontend/support';
import { OPERATION_ROUTES } from '../../../frontend/generated/operation-routes';
import { useConversation } from '../conversation';

const router = useRouter();
const { thread, loading, failed, loadEarlier, retry, send } = useConversation();

const attachmentUrl = (attachment: SupportChatAttachment) =>
  OPERATION_ROUTES['support.attachment.get'].path.replace('{id}', encodeURIComponent(attachment.id));

/** The panel's page the person came from, as the router remembers it (`null` when this one was opened on its own). */
const cameFrom = () => (router.options.history.state.back as string | null | undefined) ?? null;

const write = (draft: SupportChatDraft) => send(draft, cameFrom());
</script>

<template>
  <AppPage
    :title="$t('saas.support')"
    content-layout="detail-fill"
  >
    <SupportChat
      :messages="thread.messages"
      :loading="loading"
      :failed="failed"
      :has-more="thread.hasMore"
      :support-email="supportEmail()"
      :attachment-url="attachmentUrl"
      :send="write"
      @retry="retry"
      @load-more="loadEarlier"
    />
  </AppPage>
</template>
