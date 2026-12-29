// @vitest-environment node
// The Vite config is a contract with Django (`packages/live/live/spa.py` and `LIVE["spa"]` in
// `config/settings/web.py`): the dev server URLs and the manifest Django reads come from here. Node's
// environment: it loads the e2e's Playwright config (see «the tests that load Playwright» below).
import { spawnSync } from 'node:child_process';
import { existsSync, globSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build, createServer, type Plugin, type PluginOption } from 'vite';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { VITE_ROOT_HEADER } from './tests/e2e/panel/project';
import e2eConfig, { browserWindow } from './tests/e2e/playwright.config';
import config, { FRONTEND_APPS } from './vite.config';

// The real `readFileSync`, watched: the guardrail must read each module once (see `importsOf`).
vi.mock('node:fs', async (importOriginal) => {
  const fs = await importOriginal<typeof import('node:fs')>();
  return { ...fs, readFileSync: vi.fn(fs.readFileSync) };
});

const SAAS_DIR = dirname(fileURLToPath(import.meta.url));
/** The shell stylesheet `erplora:tailwind-sources` appends the project's frontends to. */
const SHELL_GLOBAL_CSS = join(SAAS_DIR, 'packages', 'ui', 'src', 'shell', 'theme', 'global.css');

function plugins(options: PluginOption[] | undefined): Plugin[] {
  return ((options ?? []).flat(Infinity as 1) as unknown[]).filter(Boolean) as Plugin[];
}

function pluginNames(options: PluginOption[] | undefined): string[] {
  return plugins(options).flatMap((p) => ('name' in p ? [p.name] : []));
}

/** The apps with a frontend: root directories next to `base/` holding a `frontend/` (there is no `apps/` folder). */
function rootAppsWithFrontend(): string[] {
  return readdirSync(SAAS_DIR, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && entry.name !== 'node_modules' && !entry.name.startsWith('.'))
    .filter((entry) => existsSync(join(SAAS_DIR, entry.name, 'frontend')))
    .map((entry) => entry.name);
}

/** The globs Tailwind reads class names from, relative to this directory (`not ` for an exclusion). */
function tailwindSources(): string[] {
  const sources = plugins(config.plugins).find((p) => p.name === 'erplora:tailwind-sources');
  if (!sources) throw new Error('plugin erplora:tailwind-sources not found');
  (sources.configResolved as unknown as (resolved: { root: string }) => void)({ root: SAAS_DIR });
  const transform = sources.transform as unknown as (code: string, id: string) => { code: string };
  const base = relative(dirname(SHELL_GLOBAL_CSS), SAAS_DIR);
  return [...transform('', SHELL_GLOBAL_CSS).code.matchAll(/^@source (not )?"([^"]+)";$/gm)].map(
    ([, not, glob]) => `${not ?? ''}${glob.slice(base.length + 1)}`,
  );
}

describe('vite.config', () => {
  it('runs every test file in a happy-dom with the browser behaviour Ionic relies on (vitest.setup.ts)', () => {
    expect(config.test?.setupFiles).toEqual(['./vitest.setup.ts']);
  });

  it("serves from the SaaS's directory under /static/spa/ (dev and build alike)", () => {
    expect(config.root).toBe(SAAS_DIR);
    expect(config.base).toBe('/static/spa/');
  });

  it('uses the shared ERPlora plugins (Vue, Tailwind, defines)', () => {
    expect(pluginNames(config.plugins)).toEqual(expect.arrayContaining(['vite:vue', 'erplora:defines']));
  });

  it("fails a build in which a page would end with one of Ionic's default colours instead of the theme's (theme-cascade.ts)", () => {
    expect(pluginNames(config.plugins)).toContain('erplora:theme-cascade');
  });

  it('builds the SPA and the public web into frontend/dist with the manifest Django reads', () => {
    const build = config.build ?? {};
    expect(build.outDir).toBe('frontend/dist');
    expect(build.emptyOutDir).toBe(true);
    // settings.LIVE["spa"]["manifest"] = SPA_DIST / ".vite" / "manifest.json"
    expect(build.manifest).toBe('.vite/manifest.json');
    expect(build.target).toBe('es2022');
    // The manifest keys of the two entries: settings.LIVE["spa"]["entry"] (the SPA) and
    // public.templatetags.public_assets.PUBLIC_ENTRY (the public web's Django templates).
    expect(build.rollupOptions?.input).toEqual(['frontend/main.ts', 'frontend/public.ts']);
  });

  it("never copies a public directory into the build: `public/` is the public web's Django app", async () => {
    // Vite's default publicDir is `<root>/public`, which here is Python code and tests: they would end
    // up in frontend/dist and be served under /static/spa/. A real build proves the setting holds.
    expect(config.publicDir).toBe(false);
    const work = mkdtempSync(join(tmpdir(), 'saas-public-dir-'));
    writeFileSync(join(work, 'entry.ts'), 'export const entry = 1;\n');
    await build({
      configFile: false,
      logLevel: 'silent',
      root: SAAS_DIR,
      publicDir: config.publicDir,
      build: { outDir: join(work, 'dist'), emptyOutDir: true, rollupOptions: { input: join(work, 'entry.ts') } },
    });
    const files = readdirSync(join(work, 'dist'), { recursive: true }).map(String);
    expect(files).not.toContain('apps.py');
    expect(files.filter((file) => file.startsWith('tests'))).toEqual([]);
    expect(files.filter((file) => file.endsWith('.js')).length).toBeGreaterThan(0);
  });

  describe('VITE_DEV_PORT (a second checkout beside another one whose Vite owns 5174, as the e2e of a branch)', () => {
    afterEach(() => {
      vi.unstubAllEnvs();
      vi.resetModules();
    });

    /** vite.config.ts as a process with `port` in VITE_DEV_PORT (`undefined`: not exported) loads it. */
    async function configWith(port: string | undefined) {
      vi.stubEnv('VITE_DEV_PORT', port);
      vi.resetModules();
      return (await import('./vite.config')).default;
    }

    it("runs the dev server on localhost:5174 only (the Hub's owns 5173), with absolute asset URLs and HMR there", async () => {
      // live/spa.py points DEBUG pages at http://localhost:5174/static/spa/{@vite/client,frontend/main.ts}.
      expect((await configWith(undefined)).server).toMatchObject({
        host: 'localhost',
        port: 5174,
        strictPort: true,
        origin: 'http://localhost:5174',
        hmr: { host: 'localhost', port: 5174 },
      });
    });

    it('moves the dev server, its asset URLs and HMR to that port, the one Django reads too', async () => {
      expect((await configWith('5224')).server).toMatchObject({
        host: 'localhost',
        port: 5224,
        strictPort: true,
        origin: 'http://localhost:5224',
        hmr: { host: 'localhost', port: 5224 },
      });
    });

    it.each(['0', '65536', '70000', '-1', '5174x', ''])('refuses %j, which is no TCP port', async (port) => {
      await expect(configWith(port)).rejects.toThrow(/^VITE_DEV_PORT must be a TCP port/);
    });
  });

  it('says on every dev response which checkout it serves, so the e2e never tests another tree (tests/e2e/panel/project.ts)', () => {
    expect(config.server?.headers).toEqual({ [VITE_ROOT_HEADER]: encodeURIComponent(SAAS_DIR) });
  });

  it('reads the dependencies where pnpm really keeps them, also from a tree whose node_modules links to another checkout', () => {
    // The pre-push checks the pushed commit in a temporary tree that borrows this checkout's node_modules by links:
    // a dependency Vitest transforms (ionicons, in Node's environment) is then outside the tree.
    expect(config.server?.fs?.allow).toEqual([SAAS_DIR, realpathSync(join(SAAS_DIR, 'node_modules', '.pnpm'))]);
  });

  it('keeps every Python environment (.venv) out of the dev server watcher, a nested one too, and still watches the frontends', async () => {
    // The Python packages are some 22 000 files: with a dozen test stacks on one machine, their Vites used up the
    // system's file watchers (ENOSPC) and the next one died at start.
    const root = realpathSync(mkdtempSync(join(tmpdir(), 'saas-vite-watch-')));
    for (const file of ['frontend/main.ts', '.venv/lib/site.py', 'packages/live/.venv/lib/site.py', 'packages/live/src/index.ts']) {
      mkdirSync(join(root, dirname(file)), { recursive: true });
      writeFileSync(join(root, file), '');
    }
    const server = await createServer({
      configFile: false,
      root,
      logLevel: 'silent',
      server: { watch: config.server?.watch, hmr: false, ws: false },
      optimizeDeps: { noDiscovery: true },
    });
    try {
      await vi.waitFor(() => expect(server.watcher.getWatched()[join(root, 'packages/live/src')]).toContain('index.ts'));
      const watched = server.watcher.getWatched();
      expect(watched[root]).toContain('frontend');
      expect(watched[root]).not.toContain('.venv');
      expect(watched[join(root, 'packages/live')]).not.toContain('.venv');
      expect(Object.keys(watched).filter((dir) => dir.split(sep).includes('.venv'))).toEqual([]);
    } finally {
      await server.close();
      rmSync(root, { recursive: true, force: true });
    }
  });

  it("lists the apps with a frontend: accounts, hubs, billing, fiscal and the panel's assistant (no marketplace; apps and public have none)", () => {
    expect(FRONTEND_APPS).toEqual(['accounts', 'hubs', 'billing', 'fiscal', 'assistant', 'support']);
  });

  it('knows every root app with a frontend/ (the SaaS has no apps/ folder)', () => {
    expect(FRONTEND_APPS).toContain('accounts');
    expect(rootAppsWithFrontend().filter((app) => !FRONTEND_APPS.includes(app))).toEqual([]);
  });

  it("has Tailwind read the entry's and every app's frontend, never apps/ (gone) nor tests", () => {
    expect(tailwindSources()).toEqual([
      'frontend/**/*.{vue,ts}',
      ...FRONTEND_APPS.map((app) => `${app}/frontend/**/*.{vue,ts}`),
      'not **/*.test.ts',
    ]);
  });

  it('tests the shell entry and every app frontend in happy-dom', () => {
    expect(config.test?.environment).toBe('happy-dom');
    expect(config.test?.include).toEqual(
      expect.arrayContaining([
        'frontend/**/*.test.ts',
        ...FRONTEND_APPS.map((app) => `${app}/frontend/**/*.test.ts`),
        'vite.config.test.ts',
        'eslint.config.test.ts',
        'tsconfig.test.ts',
        // The e2e's helpers (global-setup.test.ts); its Playwright specs (`*.spec.ts`) stay out.
        'tests/e2e/*.test.ts',
      ]),
    );
    expect(config.test?.include?.filter((glob) => glob.startsWith('apps/'))).toEqual([]);
    expect(config.test?.include?.filter((glob) => glob.includes('spec'))).toEqual([]);
    // Vitest's default `exclude` drops every `vite.config.*`, this test included.
    expect(config.test?.exclude).toEqual(['**/node_modules/**', '**/dist/**']);
  });
});

// The e2e's browser (tests/e2e/playwright.config.ts) is headless by default. A visible, slowed-down Chrome only when
// a run asks for it with E2E_HEADED=1 (`pnpm e2e:headed`); CI never opens one.
describe('e2e browser window', () => {
  it('is headless and at full speed by default', () => {
    expect(browserWindow({})).toEqual({ headless: true, slowMo: 0 });
  });

  it('is a visible Chrome, slowed down to follow it, only with E2E_HEADED=1', () => {
    expect(browserWindow({ E2E_HEADED: '1' })).toEqual({ headless: false, slowMo: 150 });
    expect(browserWindow({ E2E_HEADED: '0' })).toEqual({ headless: true, slowMo: 0 });
  });

  it('stays headless in CI even when a run asks for a window', () => {
    expect(browserWindow({ CI: '1', E2E_HEADED: '1' })).toEqual({ headless: true, slowMo: 0 });
  });

  it('is what the config uses for every project', () => {
    const window = browserWindow(process.env);
    expect(e2eConfig.use?.headless).toBe(window.headless);
    expect(e2eConfig.use?.launchOptions?.slowMo).toBe(window.slowMo);
    for (const project of e2eConfig.projects ?? []) expect(project.use?.headless).toBeUndefined();
  });

  it('refuses a focused test in CI: a `test.only` left in a spec would turn the required e2e green with that one test', () => {
    expect(e2eConfig.forbidOnly).toBe(Boolean(process.env.CI));
  });

  it('`pnpm e2e` runs headless, `e2e:headed` opens the window and `e2e:ci` is the CI run', () => {
    const scripts = (JSON.parse(readFileSync(join(SAAS_DIR, 'package.json'), 'utf8')) as { scripts: Record<string, string> }).scripts;
    expect(scripts.e2e).toBe('playwright test -c tests/e2e/playwright.config.ts');
    expect(scripts['e2e:headed']).toBe('E2E_HEADED=1 playwright test -c tests/e2e/playwright.config.ts');
    expect(scripts['e2e:ci']).toBe('CI=1 playwright test -c tests/e2e/playwright.config.ts');
  });
});

/** The modules a file loads: `import … from`, `import '…'`, `export … from` and `import('…')` (types load nothing). */
const RUNTIME_IMPORTS =
  /^(?:import|export) (?!type )[^;]*?\bfrom ['"]([^'"]+)['"]|^import ['"]([^'"]+)['"]|(?<!typeof )\bimport\(['"]([^'"]+)['"]\)/gm;

/** The file a relative import names: as written, with `.ts` or its directory's `index.ts`. */
function resolveRelative(from: string, specifier: string): string | undefined {
  const base = resolve(dirname(from), specifier);
  return [base, `${base}.ts`, join(base, 'index.ts')].find((path) => statSync(path, { throwIfNoEntry: false })?.isFile());
}

/** What a module loads: whether it imports `@playwright/test` itself, and the modules of the project it imports. */
interface ModuleImports {
  readonly playwright: boolean;
  readonly modules: readonly string[];
}

/**
 * Each module's imports, read once per run. The test files share their pages, components and helpers: walking
 * each test's imports from the disk again read thousands of files for a few hundred modules, and on a loaded
 * machine that took this guardrail past Vitest's 5 s.
 */
const importsByPath = new Map<string, ModuleImports>();

function importsOf(path: string): ModuleImports {
  const known = importsByPath.get(path);
  if (known) return known;
  const specifiers = [...readFileSync(path, 'utf8').matchAll(RUNTIME_IMPORTS)].map(([, ...found]) => found.find(Boolean) ?? '');
  const imports: ModuleImports = {
    playwright: specifiers.includes('@playwright/test'),
    modules: specifiers.flatMap((specifier) => (specifier.startsWith('.') ? (resolveRelative(path, specifier) ?? []) : [])),
  };
  importsByPath.set(path, imports);
  return imports;
}

/** Whether loading the module at `path` loads Playwright: it imports `@playwright/test` or a module of the project that does. */
function loadsPlaywright(path: string, seen = new Set<string>()): boolean {
  if (seen.has(path)) return false;
  seen.add(path);
  const { playwright, modules } = importsOf(path);
  return playwright || modules.some((module) => loadsPlaywright(module, seen));
}

/** The environment Vitest gives a test file: its docblock's (read anywhere in the file, as Vitest does), else the config's. */
function environmentOf(code: string): string | undefined {
  return code.match(/@(?:vitest|jest)-environment\s+([\w-]+)\b/)?.[1] ?? config.test?.environment;
}

// Playwright's bundled source-map-support takes a global `window` with an `XMLHttpRequest` for a browser: loaded in
// happy-dom, it fetched its own files by synchronous XHR from happy-dom's http://localhost:3000, and every request
// crashed a Node child process (`ECONNREFUSED 127.0.0.1:3000`) behind a green run. So whatever loads Playwright runs
// in Node's environment, as the other Node-side tests (eslint.config.test.ts, tsconfig.test.ts…) already do.
describe('the tests that load Playwright', () => {
  it("run this file in Node's environment, with no browser for Playwright to fetch from", () => {
    expect(['window', 'XMLHttpRequest'].filter((name) => name in globalThis)).toEqual([]);
  });

  // Reads every module the tests load from the disk, so its time depends on the machine: with `pnpm test` beside
  // other runs it took up to 4 s reading each module once (18.7 s when it read them again for each test file),
  // against Vitest's 5 s. 60 s, as the guardrail that type-checks the e2e (tests/e2e/typecheck.test.ts).
  it("give every test file that loads Playwright Node's environment", () => {
    const files = globSync(config.test?.include ?? [], { cwd: SAAS_DIR }).filter(
      (file) => !file.split(sep).includes('node_modules'),
    );
    const loading = files.filter((file) => loadsPlaywright(join(SAAS_DIR, file)));
    expect(loading).toEqual(expect.arrayContaining(['vite.config.test.ts', join('tests', 'e2e', 'django-env.test.ts')]));
    const outsideNode = loading.filter((file) => environmentOf(readFileSync(join(SAAS_DIR, file), 'utf8')) !== 'node');
    expect(outsideNode).toEqual([]);
  }, 60_000);

  it('see Playwright loaded through a helper or a dynamic import, and not through types', () => {
    const work = mkdtempSync(join(tmpdir(), 'saas-loads-playwright-'));
    // In a template, so that this file's own source does not read as a dynamic import of Playwright.
    const playwright = '@playwright/test';
    const modules: Record<string, string> = {
      'fixtures.ts': "import { test } from '@playwright/test';\nexport const fixture = test;\n",
      'playwright.config.ts': "import { defineConfig } from '@playwright/test';\nexport default defineConfig({});\n",
      'screens.ts': "import type { Page } from '@playwright/test';\nexport type Screen = Page;\nexport const kind = 'page';\n",
      'through-helper.test.ts': "import { fixture } from './fixtures';\n",
      'through-config.test.ts': "import config from './playwright.config.ts';\n",
      'dynamic.test.ts': `it('loads', async () => {\n  await import('${playwright}');\n});\n`,
      'types.test.ts': "import type { Screen } from './screens';\nimport { kind } from './screens';\nlet helper: typeof import('./fixtures');\n",
      'ping.ts': "import { pong } from './pong';\nexport const ping = 1;\n",
      'pong.ts': "import { ping } from './ping';\nexport const pong = 2;\n",
      'cycle.test.ts': "import { ping } from './ping';\n",
    };
    for (const [name, code] of Object.entries(modules)) writeFileSync(join(work, name), code);
    const tests = Object.keys(modules).filter((name) => name.endsWith('.test.ts'));
    expect(tests.filter((name) => loadsPlaywright(join(work, name)))).toEqual([
      'through-helper.test.ts',
      'through-config.test.ts',
      'dynamic.test.ts',
    ]);
  });

  it('read each module once, however many test files load it', () => {
    const work = mkdtempSync(join(tmpdir(), 'saas-loads-playwright-'));
    const modules: Record<string, string> = {
      'shared.ts': 'export const shared = 1;\n',
      'helper.ts': "import { shared } from './shared';\nexport const helper = shared;\n",
      'first.test.ts': "import { helper } from './helper';\n",
      'second.test.ts': "import { helper } from './helper';\nimport { shared } from './shared';\n",
    };
    for (const [name, code] of Object.entries(modules)) writeFileSync(join(work, name), code);
    vi.mocked(readFileSync).mockClear();
    expect(['first.test.ts', 'second.test.ts'].filter((name) => loadsPlaywright(join(work, name)))).toEqual([]);
    const read = vi.mocked(readFileSync).mock.calls.map(([path]) => relative(work, String(path)));
    expect(read.sort()).toEqual(['first.test.ts', 'helper.ts', 'second.test.ts', 'shared.ts']);
  });

  it('see Playwright through a module that another test file already walked', () => {
    const work = mkdtempSync(join(tmpdir(), 'saas-loads-playwright-'));
    const modules: Record<string, string> = {
      'page.ts': "import { test } from '@playwright/test';\nexport const page = test;\n",
      'helper.ts': "import { page } from './page';\nexport const helper = page;\n",
      'first.test.ts': "import { helper } from './helper';\n",
      'second.test.ts': "import { helper } from './helper';\n",
    };
    for (const [name, code] of Object.entries(modules)) writeFileSync(join(work, name), code);
    expect(['first.test.ts', 'second.test.ts'].filter((name) => loadsPlaywright(join(work, name)))).toEqual([
      'first.test.ts',
      'second.test.ts',
    ]);
  });
});

// The time a test has. A runner that stalls takes with it the test each worker is in, whatever that test does: in
// one CI run three tests that take under 0.5 s took 22.8–24.1 s and ended within the same second, one per worker, on a
// machine that took 113 s over a step that takes 3–10 s. A limit on those three would not help: the next stall takes
// three others. It also takes a hook, whose own limit was 10 s.
describe('the time a test has', () => {
  const WORST_STALL_MEASURED_MS = 24_100;

  it('outlasts a stalled runner, in a test and in a hook alike', ({ task }) => {
    expect(config.test?.testTimeout).toBeGreaterThan(WORST_STALL_MEASURED_MS);
    expect(config.test?.hookTimeout).toBe(config.test?.testTimeout);
    expect(task.timeout).toBe(config.test?.testTimeout);
  });

  // A test that hangs has to go red in time to read why: the job gives up at 30 minutes (`timeout-minutes`).
  it('stays short enough for a hung test to go red in time', () => {
    expect(config.test?.testTimeout).toBeLessThanOrEqual(60_000);
  });
});

// The e2e's helpers take their stack from the terminal that runs them (tests/e2e/stack.ts). A terminal with a stack of
// its own exported, or with the Hub's database of its e2e, turned their tests red or stopped them at the import, with
// nothing broken.
describe("the e2e helpers' tests", () => {
  const VITEST = join(SAAS_DIR, 'node_modules', 'vitest', 'vitest.mjs');
  const HELPER_TESTS = ['tests/e2e/django-env.test.ts', 'tests/e2e/global-setup.test.ts', 'tests/e2e/panel-project.test.ts'];

  it.each([{ E2E_SAAS_PORT: '13780' }, { DB_NAME: 'hub_e2e_20000' }])('pass the same in a terminal that exports %j', (stack) => {
    const run = spawnSync(process.execPath, [VITEST, 'run', ...HELPER_TESTS], {
      cwd: SAAS_DIR,
      env: { ...process.env, ...stack },
      encoding: 'utf8',
    });

    expect(run.status, `${run.stdout}\n${run.stderr}`).toBe(0);
  });
});
