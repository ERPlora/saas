// The support address of the SPA's «Contact Support» (PUBLIC-F18: the sign-in's errors and the panel's «not found») and
// of its support chat (SUPPORT-F01): base/spa.py
// embeds `SUPPORT_EMAIL` as the JSON block `support-email`, beside `spa-config`; the public web's footer and contact page
// write the same one.

export const SUPPORT_EMAIL_ID = 'support-email';

/** The support address, or `''` when the page carries none (never an address typed here). */
export function supportEmail(doc: Document = document): string {
  const text = doc.getElementById(SUPPORT_EMAIL_ID)?.textContent;
  if (!text) return '';
  try {
    const email: unknown = JSON.parse(text);
    return typeof email === 'string' && email.includes('@') ? email : '';
  } catch {
    return '';
  }
}

/** `mailto:` the support address, or `undefined` when the page carries none. */
export function supportMailto(doc: Document = document): string | undefined {
  const email = supportEmail(doc);
  return email ? `mailto:${email}` : undefined;
}
