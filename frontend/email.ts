// Whether what was typed looks like an email address: a form's button waits for one instead of
// sending an empty or half-typed address. Only the shape; the server decides whether it is valid.
import type { FormModalError } from '@erplora/ui/components';
import { computed, type MaybeRefOrGetter, shallowRef, toValue } from 'vue';
import { useI18n } from 'vue-i18n';

/** One «@» with something before it and a domain with a dot after it, no spaces; trimmed first. */
const SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function looksLikeEmail(typed: string): boolean {
  return SHAPE.test(typed.trim());
}

/**
 * A dialog's email field whose button waits for an address (`sendable`). Once the person leaves the field or presses
 * Enter in it (`leave`), a mistyped address is said under the field (`fieldError`) and on top of the dialog
 * (`dialogError`) until it is fixed: a typo never reaches the server, so the server cannot say it. While the address
 * is typed the first time, and for an empty field, nothing is said. `reset` starts clean when the dialog opens again.
 */
export function useMistypedEmail(typed: MaybeRefOrGetter<string>) {
  const { t } = useI18n();
  const left = shallowRef(false);
  const sendable = computed(() => looksLikeEmail(toValue(typed)));
  const fieldError = computed(() => (left.value && toValue(typed).trim() && !sendable.value ? t('saas.email.invalid') : ''));
  const dialogError = computed<FormModalError | null>(() => (fieldError.value ? { message: t('saas.email.checkMarked') } : null));
  return {
    sendable,
    fieldError,
    dialogError,
    leave: () => {
      left.value = true;
    },
    reset: () => {
      left.value = false;
    },
  };
}
