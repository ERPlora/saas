// One answer to what waits for the account (an invitation, an ownership offer): ✓ accepts, ✕ declines, only its icon,
// named and titled with what it does. The caller says where it goes, its size and when it cannot be pressed.
import { describe, expect, it, vi } from 'vitest';

import { iconAction, iconOnly } from '../../../frontend/__tests__/icon-action';
import { ionProps, mountHubs } from '../__tests__/mount-hubs';
import AnswerButton from './AnswerButton.vue';

async function setup(answer: 'accept' | 'decline', extra: Record<string, unknown> = {}) {
  const m = await mountHubs(AnswerButton, { props: { answer, label: 'Accept the ownership', ...extra } });
  const button = m.wrapper.get('ion-button');
  return { button, icon: () => button.findComponent({ name: 'HubIcon' }).props('name') };
}

describe('AnswerButton', () => {
  it('is a filled ✓ to accept and an outlined ✕ to decline, without words, named and titled with its label', async () => {
    const accept = await setup('accept');
    const decline = await setup('decline', { label: 'Decline' });
    expect([accept.icon(), decline.icon()]).toEqual(['ion:checkmark-outline', 'ion:close-outline']);
    expect([iconAction(accept.button.element), iconAction(decline.button.element)]).toEqual([iconOnly('Accept the ownership'), iconOnly('Decline')]);
    expect([ionProps(accept.button, 'fill'), ionProps(decline.button, 'fill')]).toEqual([{ fill: 'solid' }, { fill: 'outline' }]);
  });

  it('is the button itself, so the caller gives it its id, its size, its state and what it does', async () => {
    const press = vi.fn();
    const { button } = await setup('accept', { 'data-testid': 'offer-accept', size: 'small', expand: 'block', disabled: true, onClick: press });
    expect(button.attributes('data-testid')).toBe('offer-accept');
    expect(ionProps(button, 'size', 'expand', 'disabled')).toEqual({ size: 'small', expand: 'block', disabled: true });
    await button.trigger('click');
    expect(press).toHaveBeenCalledTimes(1);
  });

  it('spins while its answer is being given, and keeps its name', async () => {
    const { button } = await setup('accept', { busy: true });
    expect(button.find('ion-spinner').exists()).toBe(true);
    expect(iconAction(button.element)).toEqual(iconOnly('Accept the ownership'));
  });
});
