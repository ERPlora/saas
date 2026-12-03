// The eye of a password field: it shows and hides what was typed, and says which of the two it does in the language
// of the page, to a screen reader and on hover. Ionic's own (`ion-input-password-toggle`) always says it in English.
import { HubIcon } from '@erplora/ui/shell';
import { IonButton, IonInput } from '@ionic/vue';
import { describe, expect, it } from 'vitest';
import { defineComponent, h } from 'vue';

import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import { mountAccountPage } from '../__tests__/mount-account-page';
import PasswordToggle from './PasswordToggle.vue';

/** A password field whose hint changes, as the strength of the password does while it is typed. */
const Field = defineComponent({
  props: { hint: { type: String, default: '' } },
  setup: (props) => () => h(IonInput, { type: 'password', helperText: props.hint }, () => h(PasswordToggle)),
});

async function mountField(locale: 'en' | 'es') {
  const { wrapper } = await mountAccountPage(Field, { locale });
  const input = wrapper.get<HTMLElement & { type: string }>('ion-input').element;
  const button = wrapper.getComponent(IonButton);
  return { wrapper, input, button };
}

describe('PasswordToggle', () => {
  it.each([
    ['en', 'Show password', 'Hide password'],
    ['es', 'Mostrar contraseña', 'Ocultar contraseña'],
  ] as const)('shows and hides the password, and says what it does in the language of the page (%s)', async (locale, show, hide) => {
    const { input, button } = await mountField(locale);
    expect(iconAction(button.element)).toEqual(iconOnly(show));
    expect(input.type).toBe('password');

    await button.trigger('click');
    expect(input.type).toBe('text');
    expect(iconAction(button.element)).toEqual(iconOnly(hide));

    await button.trigger('click');
    expect(input.type).toBe('password');
    expect(iconAction(button.element)).toEqual(iconOnly(show));
  });

  it('sits at the end of the field, sends no form and paints the eye that says its action', async () => {
    const { button } = await mountField('en');
    expect([button.attributes('slot'), button.props('type'), button.props('color')]).toEqual(['end', 'button', 'primary']);
    const icon = () => button.getComponent(HubIcon).props('name');
    expect(icon()).toBe('ion:eye');
    await button.trigger('click');
    expect(icon()).toBe('ion:eye-off');
  });

  it('keeps the password in sight when the page paints the field again', async () => {
    const { wrapper, input, button } = await mountField('en');
    await button.trigger('click');
    await wrapper.setProps({ hint: 'Weak' });
    expect(input.type).toBe('text');
  });

  it('leaves the focus, and the phone’s keyboard, on the field', async () => {
    const { button } = await mountField('en');
    const press = new Event('pointerdown', { cancelable: true, bubbles: true });
    button.element.dispatchEvent(press);
    expect(press.defaultPrevented).toBe(true);
  });
});
