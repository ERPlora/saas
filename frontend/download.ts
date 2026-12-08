// A file the API answers as an attachment (an invoice's PDF, a downloaded list), asked for by the SDK (`fetchFile`: the
// session cookie, its `Accept`) and saved only when the answer IS that file: a plain link with `download` would save a
// 503 as `pdf.json`, and the page would say nothing. Any other answer is thrown as the API's error, and no answer at all
// as the SDK's `network_error` in the person's language, for the page to say it.
import { fetchFile } from '@erplora/ui/sdk';

/** How long the saved file's object URL lives: the browser has started the download well before. */
export const REVOKE_AFTER_MS = 10_000;

/** Saves `blob` as `name` through a same-origin link, and lets its object URL go afterwards. */
function save(blob: Blob, name: string): void {
  const href = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = href;
  link.download = name;
  link.rel = 'noopener';
  link.hidden = true;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), REVOKE_AFTER_MS);
}

/** Downloads the file of `url` as `type`, under the server's name or `fallback`; throws the API's error (an
 *  `ApiError`) when the answer is not it. */
export async function downloadFile(url: string, type: string, fallback: string): Promise<void> {
  const file = await fetchFile(url, type);
  save(file.blob, file.name || fallback);
}
