// Vite of the SaaS (mirror of the Hub's). A contract with Django (`packages/live/live/spa.py`,
// `LIVE["spa"]` in `config/settings/web.py`): with DEBUG the shell loads
// `http://localhost:5174/static/spa/@vite/client` (`VITE_DEV_PORT` moves it) and
// `…/static/spa/frontend/main.ts` (Vite applies `base` in dev too); in production Django reads
// `frontend/dist/.vite/manifest.json` and links `/static/spa/assets/…` (WhiteNoise).
// `manage.py runserver` starts this dev server (`LIVE["vite"]`); `--novite` skips it.
import { realpathSync } from 'node:fs';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

import { erploraVite } from '@erplora/ui/vite';
import { defineConfig } from 'vitest/config';

import { themeCascade } from './theme-cascade';

const ROOT = dirname(fileURLToPath(import.meta.url));
const DEV_HOST = 'localhost';
// 5174 (the Hub's dev server owns 5173 and both run at once) unless a second checkout runs beside
// another one (the e2e of a branch): Django reads the same VITE_DEV_PORT (`config/settings/core.py`).
const DEV_PORT_TEXT = process.env.VITE_DEV_PORT ?? '5174';
const DEV_PORT = /^\d+$/.test(DEV_PORT_TEXT) ? Number(DEV_PORT_TEXT) : 0;
if (DEV_PORT <= 0 || DEV_PORT >= 65536) {
  throw new Error(`VITE_DEV_PORT must be a TCP port, not ${JSON.stringify(DEV_PORT_TEXT)}.`);
}
/**
 * The header every dev response carries with the checkout this server serves: the panel's e2e reuses a
 * running Vite only when it is this tree's (`VITE_ROOT_HEADER` of tests/e2e/panel/project.ts).
 */
const ROOT_HEADER = 'x-erplora-vite-root';

/**
 * The apps with a `frontend/`: at the project root, next to `base/` (there is no `apps/` folder). The app
 * catalogue is `apps`, and neither it nor `public` has a frontend.
 */
export const FRONTEND_APPS = ['accounts', 'hubs', 'billing', 'fiscal', 'assistant', 'support'];

export default defineConfig({
  // From the string: under happy-dom (tests) the global `URL` is not Node's.
  root: ROOT,
  base: '/static/spa/',
  // No public directory: Vite's default, `<root>/public`, is the public web's Django app (Python and
  // tests), which `vite build` would copy into frontend/dist and serve under /static/spa/.
  publicDir: false,
  plugins: [
    erploraVite({
      frontendSources: ['frontend/**/*.{vue,ts}', ...FRONTEND_APPS.map((app) => `${app}/frontend/**/*.{vue,ts}`)],
    }),
    themeCascade({ ionic: 'node_modules/@ionic/core/css/core.css', theme: 'packages/ui/src/shell/theme/variables.css' }),
  ],
  build: {
    outDir: 'frontend/dist',
    emptyOutDir: true,
    manifest: '.vite/manifest.json',
    target: 'es2022',
    // The SPA (LIVE["spa"]["entry"]) and the public web's Django templates (`{% public_assets %}`).
    rollupOptions: { input: ['frontend/main.ts', 'frontend/public.ts'] },
  },
  server: {
    host: DEV_HOST,
    port: DEV_PORT,
    // Django points the page at this port: another free one would serve a page that never loads.
    strictPort: true,
    // The page comes from `localhost:8001`: asset URLs must point back at this server.
    origin: `http://${DEV_HOST}:${DEV_PORT}`,
    hmr: { host: DEV_HOST, port: DEV_PORT },
    headers: { [ROOT_HEADER]: encodeURIComponent(ROOT) },
    // Vite only reads files under the checkout. The pre-push's temporary tree borrows this checkout's node_modules
    // by links, so the pnpm store it really reads from is elsewhere; in a plain checkout it is inside ROOT already.
    fs: { allow: [ROOT, realpathSync(`${ROOT}/node_modules/.pnpm`)] },
    // The Python packages hold no page code, and watching their files ran the machine out of file watchers once a
    // dozen test stacks ran at once (ENOSPC). Vite adds this to its own `.git`, `node_modules` and `test-results`.
    watch: { ignored: ['**/.venv/**'] },
  },
  test: {
    environment: 'happy-dom',
    // happy-dom with the browser behaviour Ionic relies on (vitest.setup.ts).
    setupFiles: ['./vitest.setup.ts'],
    // Long enough to outlast a runner that stalls: it took 24 s in a run where nothing was wrong (the measure is in
    // vite.config.test.ts). A failed assertion goes red at once whatever this says.
    testTimeout: 60_000,
    hookTimeout: 60_000,
    // The shared e2e stack, whatever the terminal exports: the e2e's helpers read their stack from these at import
    // (tests/e2e/stack.ts), and a test of another stack passes it explicitly.
    env: { E2E_SAAS_PORT: '', DB_NAME: '' },
    include: [
      'frontend/**/*.test.ts',
      ...FRONTEND_APPS.map((app) => `${app}/frontend/**/*.test.ts`),
      'vite.config.test.ts',
      'eslint.config.test.ts',
      'tsconfig.test.ts',
      'typecheck-declarations.test.ts',
      'theme-cascade.test.ts',
      // The e2e's helpers; its Playwright specs (`*.spec.ts`) run under Playwright only.
      'tests/e2e/*.test.ts',
    ],
    // Vitest's default `exclude` drops every `vite.config.*` and `eslint.config.*`.
    exclude: ['**/node_modules/**', '**/dist/**'],
  },
});
