// The SPA's support address (PUBLIC-F18): the one the SaaS embeds next to `spa-config` (`support-email`, base/spa.py,
// from `SUPPORT_EMAIL`), never a second one typed in a page.
import { afterEach, describe, expect, it } from 'vitest';

import { SUPPORT_EMAIL_ID, supportEmail, supportMailto } from './support';

function embed(json: string): void {
  const script = document.createElement('script');
  script.type = 'application/json';
  script.id = SUPPORT_EMAIL_ID;
  script.textContent = json;
  document.body.append(script);
}

afterEach(() => {
  document.getElementById(SUPPORT_EMAIL_ID)?.remove();
});

describe('supportEmail and supportMailto', () => {
  it('are the address the SaaS embedded, and the link that writes to it', () => {
    embed('"help@erplora.test"');

    expect(supportEmail()).toBe('help@erplora.test');
    expect(supportMailto()).toBe('mailto:help@erplora.test');
  });

  it.each(['', '""', '"not-an-address"', '42', 'null', 'not json'])('has none to offer when the page carries no valid address (%s)', (json) => {
    embed(json);

    expect(supportEmail()).toBe('');
    expect(supportMailto()).toBeUndefined();
  });

  it('has none to offer without the block', () => {
    expect(supportEmail()).toBe('');
    expect(supportMailto()).toBeUndefined();
  });
});
