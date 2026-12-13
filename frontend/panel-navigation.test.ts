// The panel's router is the library's, built on the @ionic/vue-router this repository installs: the library's fix to
// Ionic's navigation only reaches the panel when pnpm-workspace.yaml applies the library's patch.
import { createShellRouter, createShellSession, type SessionMe, type SessionStatus } from '@erplora/ui/shell';
import { flushPromises } from '@vue/test-utils';
import { createApp, inject, ref } from 'vue';
import { createMemoryHistory } from 'vue-router';
import { describe, expect, it } from 'vitest';

interface NavManager {
  navigate: (options: { routerLink: string; routerDirection: string }) => void;
  getCurrentRouteInfo: () => { pathname: string; routerDirection?: string };
}

const Page = { template: '<div />' };
const BUSINESSES = '/dashboard/businesses';
const ACCOUNT = '/dashboard/account';

async function panelRouter() {
  const me: SessionMe = { user: { id: 'u1', label: 'Ana' }, permissions: [], menu: [], apps: [], language: 'es' };
  const session = createShellSession(ref<SessionMe | undefined>(me), ref<SessionStatus>('live'));
  const router = createShellRouter(
    [
      { path: BUSINESSES, component: Page, meta: { auth: true } },
      { path: ACCOUNT, component: Page, meta: { auth: true } },
    ],
    { session, history: createMemoryHistory() },
  );
  await router.push(BUSINESSES);
  const app = createApp({ render: () => null });
  app.use(router);
  await router.isReady();
  const nav = app.runWithContext(() => inject('navManager')) as NavManager;
  return { router, nav };
}

describe('the navigation of the panel', () => {
  it('opens the next screen as a new one after a tap in the menu on the screen already in view', async () => {
    const { router, nav } = await panelRouter();
    nav.navigate({ routerLink: BUSINESSES, routerDirection: 'root' });
    await flushPromises();
    await router.push(ACCOUNT);
    expect(nav.getCurrentRouteInfo()).toMatchObject({ pathname: ACCOUNT, routerDirection: 'forward' });
  });
});
