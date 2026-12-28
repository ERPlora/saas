// «Accept and enter» an invitation: `hubs.invitation.accept` gives the business as the
// list shows it; then straight into it when it opens, or to Businesses when it does not open yet
// (being prepared, suspended), where its row says why. A refusal (expired, already answered) is said in
// an error toast. The business may open in a window of its own (installed as a web app) and leave this
// tab behind: once the person is back in it, nothing is being entered any more.
import { toastError, toastSuccess } from '@erplora/ui/shell';
import { useCommand } from '@erplora/ui/sdk';
import { onScopeDispose, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';

import { BUSINESSES } from '../../accounts/frontend/paths';
import type { BusinessRowOut, InvitationOut } from '../../frontend/sdk-types/hubs';
import { useErrorText } from './error-text';
import { useOpenBusiness } from './open-business';

export function useAcceptInvitation() {
  const { t } = useI18n();
  const router = useRouter();
  const command = useCommand('hubs.invitation.accept');
  const { open } = useOpenBusiness();
  const { text } = useErrorText();
  /** The invitation being accepted (its id), until the page leaves for the business. */
  const accepting = shallowRef<string | null>(null);
  /** The invitation accepted here (its id) and the business it gave. */
  const joined = shallowRef<{ invitation: string; business: BusinessRowOut } | null>(null);
  let left = false;

  function back(): void {
    if (!left || document.visibilityState !== 'visible') return;
    left = false;
    accepting.value = null;
  }
  document.addEventListener('visibilitychange', back);
  window.addEventListener('focus', back);
  onScopeDispose(() => {
    document.removeEventListener('visibilitychange', back);
    window.removeEventListener('focus', back);
  });

  /** Into the business just joined, or to Businesses when it does not open. */
  async function enter(): Promise<void> {
    if (!joined.value) return;
    const { invitation, business } = joined.value;
    accepting.value = invitation;
    if (business.can_open && (await open(business))) {
      left = true;
      return;
    }
    accepting.value = null;
    await router.push(BUSINESSES);
  }

  async function accept(invitation: InvitationOut): Promise<void> {
    accepting.value = invitation.id;
    let business;
    try {
      business = await command.run({ id: invitation.id });
    } catch {
      accepting.value = null;
      toastError(text(command.error.value));
      return;
    }
    joined.value = { invitation: invitation.id, business };
    toastSuccess(t('hubs.invitation.accepted', { name: business.name }));
    await enter();
  }

  return { accept, accepting, enter, joined, error: command.error };
}
