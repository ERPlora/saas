// The frame of every account screen: a back arrow (Lucide's) to home, the logo with «ERPlora Cloud» and a
// subtitle, a glass card with the screen's content, and an optional foot under the card. Full bleed, outside
// the shell's chrome.
import { ionIconSrc } from '@erplora/ui/shell';
import { IonButton, IonIcon } from '@ionic/vue';
import { afterEach, describe, expect, it } from 'vitest';

import { forgetRecaptcha, withRecaptcha } from '../__tests__/recaptcha-page';
import { mountAccountPage } from '../__tests__/mount-account-page';
import AuthShell from './AuthShell.vue';

const mountShell = (locale: 'en' | 'es' = 'en') =>
  mountAccountPage(AuthShell, {
    locale,
    props: { subtitle: 'Choose a business' },
    slots: { default: '<p class="probe">content</p>', foot: '<p class="probe-foot">foot</p>' },
  });

describe('AuthShell', () => {
  afterEach(forgetRecaptcha);

  it('keeps its last line clear of Google’s badge in the bottom right corner only while reCAPTCHA is on', async () => {
    const off = await mountShell();
    expect(off.wrapper.get('.login-shell').classes()).not.toContain('login-shell--protected');

    withRecaptcha();
    const on = await mountShell();
    expect(on.wrapper.get('.login-shell').classes()).toContain('login-shell--protected');
  });

  it('paints the logo, «ERPlora Cloud» and the subtitle it is given', async () => {
    const { wrapper } = await mountShell();
    const logo = wrapper.get('.erp-logo.lg');
    expect(logo.attributes('aria-label')).toBe('ERPlora Cloud');
    expect(logo.findAll('i')).toHaveLength(9);
    expect(wrapper.get('h1.biz-name').text()).toBe('ERPlora Cloud');
    expect(wrapper.get('.biz-sub').text()).toBe('Choose a business');
  });

  it('puts the screen in the glass card and the foot under it', async () => {
    const { wrapper } = await mountShell();
    expect(wrapper.get('ion-card.glass ion-card-content .probe').text()).toBe('content');
    expect(wrapper.find('ion-card .probe-foot').exists()).toBe(false);
    expect(wrapper.get('.auth-card > .probe-foot').text()).toBe('foot');
  });

  it("goes back home with the template's Lucide arrow, baked so it paints offline", async () => {
    const { wrapper } = await mountShell();
    const back = wrapper.findAllComponents(IonButton).find((b) => b.classes().includes('auth-back'))!;
    expect([back.props('href'), back.props('fill'), back.attributes('aria-label')]).toEqual(['/', 'clear', 'Back to home']);
    const icon = back.findComponent(IonIcon);
    expect(icon.attributes('slot')).toBe('icon-only');
    expect(icon.props('icon')).toBe(ionIconSrc('lucide:arrow-left'));
    expect(icon.props('icon')).toMatch(/^data:image\/svg\+xml;utf8,<svg /);
  });

  it('speaks Spanish', async () => {
    const { wrapper } = await mountShell('es');
    const back = wrapper.findAllComponents(IonButton).find((b) => b.classes().includes('auth-back'))!;
    expect(back.attributes('aria-label')).toBe('Volver al inicio');
  });
});
