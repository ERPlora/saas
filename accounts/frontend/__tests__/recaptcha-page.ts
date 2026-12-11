// Test helper of the sign-in's pages with reCAPTCHA on (accounts/frontend/recaptcha.ts): the page's site key in
// `spa-config` (as base/spa.py writes it) and Google's `grecaptcha` already loaded, answering `token-for-<action>`;
// its `ready` tells whether the page asked for Google's script.
// `forgetRecaptcha` in an `afterEach` undoes both (the stubbed global goes with `vi.unstubAllGlobals`).
import { resetRecaptcha } from '@erplora/ui/sdk';
import { vi } from 'vitest';

export const SITE_KEY = 'site-key';

export function withRecaptcha() {
  const config = document.createElement('script');
  config.id = 'spa-config';
  config.type = 'application/json';
  config.textContent = JSON.stringify({ recaptchaSiteKey: SITE_KEY });
  document.body.append(config);
  const execute = vi.fn(async (_key: string, { action }: { action: string }) => `token-for-${action}`);
  const ready = vi.fn((callback: () => void) => callback());
  vi.stubGlobal('grecaptcha', { enterprise: { ready, execute } });
  return { execute, ready };
}

export function forgetRecaptcha(): void {
  resetRecaptcha();
  document.getElementById('spa-config')?.remove();
}
