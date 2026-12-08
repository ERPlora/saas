// What the Billing section asks of the browser itself, in one place (the tests watch it instead of leaving
// the page):
//   - `assign`: a top-level navigation to Stripe (its page to pay an invoice, its Customer Portal);
//   - `download`: a file the API answers as an attachment (an invoice's PDF), saved only when the answer IS that file
//     (`frontend/download.ts`).
import type { InputOf, OpName } from '@erplora/ui/sdk';

import { downloadFile } from '../../frontend/download';
import { OPERATION_ROUTES } from '../../frontend/generated/operation-routes';

/** The files Billing downloads, by the type it asks for. */
export type FileType = 'application/pdf' | 'text/csv';

/** Its name when the server gives none. */
const FALLBACK_NAMES: Readonly<Record<FileType, string>> = {
  'application/pdf': 'invoice.pdf',
  'text/csv': 'invoices.csv',
};

export const browser = {
  assign(url: string): void {
    window.location.assign(url);
  },
  /** Downloads the file of `url` as `type`; throws the API's error (an `ApiError`) when the answer is not it. */
  download(url: string, type: FileType): Promise<void> {
    return downloadFile(url, type, FALLBACK_NAMES[type]);
  },
};

/** The address of a query `op` with `input` as its query string (`null`, `undefined` and `''` left out). */
export function operationUrl<Op extends OpName>(op: Op, input: InputOf<Op>): string {
  const route = OPERATION_ROUTES[op];
  if (!route || route.method !== 'get') throw new Error(`billing: ${op} is not a query, it cannot be downloaded`);
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries((input ?? {}) as Record<string, unknown>)) {
    if (value === null || value === undefined || value === '') continue;
    query.append(name, String(value));
  }
  const text = query.toString();
  return text ? `${route.path}?${text}` : route.path;
}
