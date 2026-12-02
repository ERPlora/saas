// Messages of the support chat as `support.message.list` answers them, for the tests of its page.
import type { SupportMessageOut } from '../../../frontend/sdk-types/support';

/** The id of the message number `n`, in the order they were written (UUIDv7). */
const idOf = (n: number) => `01980000-0000-7000-8000-${String(n).padStart(12, '0')}`;

export function message(n: number, overrides: Partial<SupportMessageOut> = {}): SupportMessageOut {
  return {
    id: idOf(n),
    author: 'customer',
    author_name: '',
    text: `message ${n}`,
    created_at: new Date(Date.UTC(2026, 11, 1, 9, n)).toISOString(),
    attachments: [],
    ...overrides,
  };
}

/** An answer of ERPlora's team. */
export const answer = (n: number, overrides: Partial<SupportMessageOut> = {}) =>
  message(n, { author: 'agent', author_name: 'Marta', text: `answer ${n}`, ...overrides });

/** The messages from `first` to `last`. */
export const messages = (first: number, last: number) =>
  Array.from({ length: last - first + 1 }, (_, index) => message(first + index));
