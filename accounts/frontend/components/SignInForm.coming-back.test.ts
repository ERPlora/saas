// The form shown again after its login went on to the mailed code or to the authenticator app (ACCOUNTS-F02): Ionic
// keeps the launcher mounted, and the email and the password of that login must not be there for the next person.
import { IonInput } from '@ionic/vue';
import { flushPromises } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import {
  type Answer,
  fakeAllauth,
  pendingEmailVerification,
  pendingLoginCode,
  pendingSecondFactor,
} from '../__tests__/allauth-server';
import { type Control, mountForm, setUpSignInForm } from '../__tests__/sign-in-form';

setUpSignInForm();

type Mounted = Awaited<ReturnType<typeof mountForm>>;

const typed = ({ input }: Mounted) => [input('email').props('modelValue'), input('password').props('modelValue')];

async function arriveAt({ router }: Mounted, path: string): Promise<void> {
  await router.replace(path);
  await flushPromises();
}

const HANDED_OVER: Array<{ what: string; start: string; request: string; answer: Answer; at: string }> = [
  { what: 'a sign-up', start: '/launch?tab=signup', request: 'POST /auth/signup', answer: pendingEmailVerification, at: '/verify-email' },
  { what: 'a never proven address', start: '/launch', request: 'POST /auth/login', answer: pendingEmailVerification, at: '/verify-email' },
  { what: 'a sign-in', start: '/launch', request: 'POST /auth/login', answer: pendingLoginCode, at: '/verify-email' },
  { what: 'a second factor', start: '/launch', request: 'POST /auth/login', answer: pendingSecondFactor, at: '/2fa/authenticate' },
];

describe('SignInForm: coming back to it after its login was handed over', () => {
  it.each(HANDED_OVER)('is empty on both tabs after $what', async ({ start, request, answer, at }) => {
    fakeAllauth({ [request]: answer });
    const mounted = await mountForm({ path: start });
    await mounted.signIn('typo@exmaple.com', 'a long password');
    expect(mounted.router.currentRoute.value.path).toBe(at);

    await arriveAt(mounted, '/launch');

    expect([mounted.tab(), ...typed(mounted)]).toEqual(['signin', '', '']);
    mounted.chooseTab('signup');
    await flushPromises();
    expect([mounted.tab(), ...typed(mounted)]).toEqual(['signup', '', '']);
  });

  it('is empty too when the code ran out, and says why', async () => {
    fakeAllauth({ 'POST /auth/login': pendingLoginCode });
    const mounted = await mountForm();
    await mounted.signIn();

    await arriveAt(mounted, '/launch?notice=code_expired');

    expect(typed(mounted)).toEqual(['', '']);
    expect(mounted.wrapper.find('[data-testid="login-notice"]').exists()).toBe(true);
  });

  it('keeps what was typed on the way out: the leaving page does not change while it is still on screen', async () => {
    fakeAllauth({ 'POST /auth/login': pendingLoginCode });
    const mounted = await mountForm();
    await mounted.signIn('owner@example.com', 'owner');
    expect(typed(mounted)).toEqual(['owner@example.com', 'owner']);
  });

  it('hides the password again when the eye was left open', async () => {
    fakeAllauth({ 'POST /auth/login': pendingLoginCode });
    const mounted = await mountForm();
    const { wrapper, input, signIn } = mounted;
    await wrapper.get('[data-testid="password-toggle"]').trigger('click');
    expect((input('password').element as Control & { type: string }).type).toBe('text');
    await signIn();

    await arriveAt(mounted, '/launch');

    expect(input('password').props('type')).toBe('password');
    expect((input('password').element as Control & { type?: string }).type).not.toBe('text');
    expect(wrapper.get('[data-testid="password-toggle"]').attributes('aria-label')).toBe('Show password');
  });

  it('sends what is typed anew, not what was handed over', async () => {
    const server = fakeAllauth({ 'POST /auth/login': pendingLoginCode });
    const mounted = await mountForm();
    await mounted.signIn('typo@exmaple.com', 'first');
    await arriveAt(mounted, '/launch');

    await mounted.signIn('owner@example.com', 'second');

    expect(server.callsTo('POST /auth/login').map((c) => c.body)).toEqual([
      { email: 'typo@exmaple.com', password: 'first' },
      { email: 'owner@example.com', password: 'second' },
    ]);
  });

  it('empties itself once: what is typed after coming back stays when the tab changes', async () => {
    fakeAllauth({ 'POST /auth/login': pendingLoginCode });
    const mounted = await mountForm();
    await mounted.signIn('typo@exmaple.com', 'first');
    await arriveAt(mounted, '/launch');

    await mounted.input('email').setValue('owner@example.com');
    mounted.chooseTab('signup');
    await flushPromises();

    expect(typed(mounted)).toEqual(['owner@example.com', '']);
  });

  it('keeps what was typed when nothing was handed over («Forgot your password?» and back, a tab)', async () => {
    const mounted = await mountForm();
    await mounted.input('email').setValue('owner@example.com');

    mounted.chooseTab('signup');
    await flushPromises();
    await arriveAt(mounted, '/password/reset');
    await arriveAt(mounted, '/launch');

    expect(mounted.input('email').props('modelValue')).toBe('owner@example.com');
    expect(mounted.wrapper.findAllComponents(IonInput)).toHaveLength(2);
  });
});
