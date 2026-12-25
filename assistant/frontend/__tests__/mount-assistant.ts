// Test helper of the panel's assistant (assistant/frontend): its pieces mounted as the shell mounts them — the SDK's
// live harness on the SaaS's op → route map (the fake network answers `base.assistant.usage`), the shell's i18n with the
// catalogues main.ts merges (the chat's words as the panel says them and the entry's `saas.*`), a session, the shell's
// config, a memory router with the panel's screens and the Entrance, Ionic's router API on it, and the chat configured as the panel's
// (`SAAS_ASSISTANT`). The tab's assistant is the test's own (`installAssistant`): its turns go to the test's `post`.
import { assistantMessages, createAssistant, installAssistant, type Assistant, configureAssistant } from '@erplora/ui/components';
import type { TurnBody, TurnFrame, TurnOptions } from '@erplora/ui/components';
import { createShellI18n, provideSession, provideShellConfig, type SessionMe } from '@erplora/ui/shell';
import { LIVE_CLIENT_KEY } from '@erplora/ui/sdk';
import { mount } from '@vue/test-utils';
import { vi } from 'vitest';
import { type Component, createApp, ref } from 'vue';
import { createMemoryHistory, createRouter, type RouteLocationRaw, type Router } from 'vue-router';

import { type ApiHandler, createTestClient } from '../../../packages/ui/src/sdk/__tests__/live-harness';
import { ACCOUNT, BILLING, BUSINESSES, LAUNCHER, STORE } from '../../../accounts/frontend/paths';
import { OPERATION_ROUTES } from '../../../frontend/generated/operation-routes';
import saasEn from '../../../frontend/locale/en.json';
import saasEs from '../../../frontend/locale/es.json';
import hubsRoutes from '../../../hubs/frontend/routes';
import { ASK, SAAS_ASSISTANT } from '../options';

export { flush } from '../../../packages/ui/src/sdk/__tests__/live-harness';

/** An account of the panel: it may ask the assistant (every account may). */
export const LENA: SessionMe = {
  user: { id: 'u1', label: 'Lena', email: 'lena@example.com' },
  permissions: ['accounts.view', 'hubs.view', ASK],
  menu: [
    {
      id: 'base',
      label: '',
      items: [
        { path: BUSINESSES, label: 'Businesses', icon: 'lucide:store' },
        { path: STORE, label: 'Store', icon: 'lucide:shopping-bag', webOnly: true },
        { path: BILLING, label: 'Billing', icon: 'lucide:receipt' },
        { path: ACCOUNT, label: 'Account', icon: 'lucide:circle-user' },
      ],
    },
  ],
  apps: [],
  language: 'en',
};

/** The month's allowance as `base.assistant.usage` answers it. */
export function usage(used: number, limit = 30) {
  return { used, limit, resets_at: '2026-11-01T00:00:00Z', demo: false };
}

/** A storage of its own for each test (the conversation, open or closed). */
export function memoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear: () => store.clear(),
    getItem: (key) => store.get(key) ?? null,
    key: (index) => [...store.keys()][index] ?? null,
    removeItem: (key) => void store.delete(key),
    setItem: (key, value) => void store.set(key, String(value)),
  };
}

/** The tab's assistant of a test: what it posts, and the frames each turn answers (`script`, in order). */
export function testAssistant(open = false): { assistant: Assistant; posted: TurnBody[]; script: TurnFrame[][] } {
  const posted: TurnBody[] = [];
  const script: TurnFrame[][] = [];
  const openStorage = memoryStorage();
  if (open) openStorage.setItem('erplora.assistant.open', '1');
  const assistant = createAssistant({
    storage: memoryStorage(),
    openStorage,
    post: async (body: TurnBody, options: TurnOptions) => {
      posted.push(JSON.parse(JSON.stringify(body)) as TurnBody);
      for (const frame of script.shift() ?? []) options.onFrame(frame);
    },
  });
  installAssistant(assistant);
  return { assistant, posted, script };
}

/** Forgets the test's assistant and configuration. */
export function forgetTestAssistant(): void {
  installAssistant(undefined);
  configureAssistant(undefined);
}

/** Ionic's router API (`useIonRouter`) as the shell's Ionic router provides it app-wide (`navManager`). */
function navManager(router: Router) {
  return {
    handleNavigate: vi.fn((location: RouteLocationRaw, action = 'push') =>
      action === 'replace' ? router.replace(location) : router.push(location),
    ),
    canGoBack: () => false,
    goBack: () => router.back(),
    goForward: () => router.forward(),
  };
}

export interface MountOptions {
  locale?: 'en' | 'es';
  /** `null`: nobody signed in. */
  session?: SessionMe | null;
  /** What the fake API answers (`base.assistant.usage`…). */
  onApi?: ApiHandler;
  stubs?: Record<string, Component | boolean>;
  /** The screen it is mounted on: a panel's screen (Businesses by default) or the Entrance. */
  path?: string;
}

const BLANK = { template: '<div />' };
/** The Entrance as the SaaS declares it: its own frame, without the panel's bar. */
const LAUNCH_META = hubsRoutes.find((route) => route.path === LAUNCHER)?.meta;

export async function mountAssistant(component: Component, options: MountOptions = {}) {
  configureAssistant(SAAS_ASSISTANT);
  const harness = createTestClient({ routes: OPERATION_ROUTES });
  if (options.onApi) harness.net.onApi(options.onApi);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      // The panel's screens need a session, as `main.ts` gives every route that does not say otherwise.
      ...[BUSINESSES, STORE, BILLING, ACCOUNT].map((path) => ({ path, component: BLANK, meta: { auth: true } })),
      { path: LAUNCHER, component: BLANK, meta: LAUNCH_META },
      { path: '/:pathMatch(.*)*', name: 'not-found', component: BLANK },
    ],
  });
  await router.push(options.path ?? BUSINESSES);
  await router.isReady();
  const app = createApp({});
  provideSession(ref(options.session === null ? undefined : (options.session ?? LENA)), ref('live'), { app });
  provideShellConfig({ homePath: BUSINESSES }, app);
  const messages = {
    en: { ...assistantMessages.en, ...saasEn },
    es: { ...assistantMessages.es, ...saasEs },
  };
  const wrapper = mount(component, {
    attachTo: document.body,
    global: {
      plugins: [router, createShellI18n({ locale: options.locale ?? 'en', messages })],
      provide: { ...app._context.provides, [LIVE_CLIENT_KEY as symbol]: harness.client, navManager: navManager(router) },
      stubs: options.stubs,
    },
  });
  return { ...harness, router, wrapper };
}
