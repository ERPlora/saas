// reCAPTCHA Enterprise on the public web's forms (the contact form, the demo), score-based and invisible. Google's
// loader and the token are `@erplora/ui/sdk`'s; the server asks Google about the token (live.recaptcha). The public
// web's policy names Google's `/recaptcha/` paths (public/csp.py). Google's badge in the corner is the only notice:
// the script loads only on a page with a protected form, so the badge shows only there.
import { loadRecaptcha, RECAPTCHA_TOKEN_FIELD, type RecaptchaEnv, recaptchaToken } from '@erplora/ui/sdk';

/** The form's token field, added (hidden) when the template has none. */
function tokenField(form: HTMLFormElement): HTMLInputElement {
  const present = form.querySelector<HTMLInputElement>(`input[name="${RECAPTCHA_TOKEN_FIELD}"]`);
  if (present) return present;
  const field = form.ownerDocument.createElement('input');
  field.type = 'hidden';
  field.name = RECAPTCHA_TOKEN_FIELD;
  form.append(field);
  return field;
}

/**
 * The public web's forms with `data-recaptcha-action` and `data-recaptcha-site-key` (the contact form, the demo):
 * Google's script loads with the page (it scores what it sees), and every submit is held until the form's token is
 * in, then submitted again (`requestSubmit`) for the form's own checks and the post. Each submit asks a fresh token:
 * one lives two minutes and serves once. Listens on the document in the capture phase, before the form's own
 * listeners (the contact form's checks), which see only the second submit. Gives back what stops it (tests).
 */
export function protectForms(doc: Document, env: RecaptchaEnv = {}): () => void {
  const protectedForm = (target: EventTarget | null): HTMLFormElement | null =>
    target instanceof HTMLFormElement && target.dataset.recaptchaAction && target.dataset.recaptchaSiteKey ? target : null;
  const first = doc.querySelector<HTMLFormElement>('form[data-recaptcha-action][data-recaptcha-site-key]');
  if (!first) return () => undefined;
  loadRecaptcha(first.dataset.recaptchaSiteKey ?? '', env).catch((error: unknown) => {
    console.error('reCAPTCHA: the script did not load', error);
  });
  const onSubmit = (event: Event): void => {
      const form = protectedForm(event.target);
      if (!form) return;
      if (form.dataset.recaptchaReady === '1') {
        delete form.dataset.recaptchaReady;
        return;
      }
      event.preventDefault();
      event.stopImmediatePropagation();
      if (form.dataset.recaptchaPending === '1') return;
      form.dataset.recaptchaPending = '1';
      void recaptchaToken(form.dataset.recaptchaSiteKey ?? '', form.dataset.recaptchaAction ?? '', env).then((token) => {
        tokenField(form).value = token ?? '';
        delete form.dataset.recaptchaPending;
        form.dataset.recaptchaReady = '1';
        form.requestSubmit();
      });
  };
  doc.addEventListener('submit', onSubmit, { capture: true });
  return () => doc.removeEventListener('submit', onSubmit, { capture: true });
}
