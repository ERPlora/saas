import { SUPPORT_EMAIL_ID } from '../support';

/** Embeds the support address as the SaaS does beside spa-config (base/spa.py, `SUPPORT_EMAIL`); `null` takes it away. */
export function embedSupportEmail(email: string | null): void {
  document.getElementById(SUPPORT_EMAIL_ID)?.remove();
  if (email === null) return;
  const script = document.createElement('script');
  script.type = 'application/json';
  script.id = SUPPORT_EMAIL_ID;
  script.textContent = JSON.stringify(email);
  document.body.append(script);
}
