// @vitest-environment node
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it, vi } from 'vitest';

import { pageStylesheets, rootDeclarations, themeCascade, themeCascadeProblems, type ViteManifest } from './theme-cascade';

/** Ionic's core.css and the @erplora/ui theme (variables.css), cut down to what these tests need. */
const IONIC = ':root{--ion-color-primary:#0054e9;--ion-color-medium:#636469;--ion-color-tertiary:#6030ff}';
const THEME = ':root {\n  --ion-color-primary: #0091ce;\n  --ion-color-medium: #6b7280;\n  --ep-radius: 12px;\n}';
const SOURCES = { ionic: IONIC, theme: THEME };

/** The two entries as `vite build` splits them: what both import goes to a shared chunk, linked first. */
const MANIFEST: ViteManifest = {
  'frontend/main.ts': { file: 'assets/main.js', isEntry: true, css: ['assets/main.css'], imports: ['_shared.js', '_vendor.js'] },
  'frontend/public.ts': { file: 'assets/public.js', isEntry: true, css: ['assets/public.css'], imports: ['_shared.js'] },
  '_shared.js': { file: 'assets/shared.js', css: ['assets/shared.css'], imports: ['_vendor.js'] },
  '_vendor.js': { file: 'assets/vendor.js', css: ['assets/vendor.css'] },
  // A page loaded on demand is not an entry: its stylesheet comes with it, after the entry's.
  'frontend/lazy-page.ts': { file: 'assets/lazy.js', css: ['assets/lazy.css'] },
};

function reader(sheets: Record<string, string>): (file: string) => string {
  return (file) => {
    if (!(file in sheets)) throw new Error(`no stylesheet ${file}`);
    return sheets[file];
  };
}

describe('rootDeclarations', () => {
  it('reads the custom properties of :root, the last declaration of each winning, minified or not', () => {
    const css = ':root{--ion-color-primary: #0054e9;--a:1}\n:root {\n  --ion-color-primary:  #0091CE ;\n  color: red;\n}';
    expect(Object.fromEntries(rootDeclarations(css))).toEqual({ '--ion-color-primary': '#0091ce', '--a': '1' });
  });

  it('only counts the plain :root, which is what a page in light mode with no palette chosen gets', () => {
    const css = [
      ':root{--ion-color-primary: #0091ce}',
      ':root.ion-palette-dark{--ion-color-primary: #4d8dff}',
      ':root[data-ep-contrast=aa]{--ion-color-primary: #006f9e}',
      '.ion-palette-dark{--ion-color-primary: #4d8dff}',
      'html{--ion-color-primary: #111111}',
      ':root .card{--ion-color-primary: #222222}',
    ].join('');
    expect(Object.fromEntries(rootDeclarations(css))).toEqual({ '--ion-color-primary': '#0091ce' });
  });

  it('ignores a :root inside an at-rule, which only applies under its condition', () => {
    const css = ':root{--ion-color-primary: #0091ce}@media (prefers-contrast:more){:root{--ion-color-primary: #000000}}@layer base{:root{--ion-color-primary: #333333}}';
    expect(rootDeclarations(css).get('--ion-color-primary')).toBe('#0091ce');
  });

  it('skips comments and strings that hold braces', () => {
    const css = '.a::after{content:"{"}/* :root{--ion-color-primary: #0054e9} */:root{--ion-color-primary: #0091ce}';
    expect(rootDeclarations(css).get('--ion-color-primary')).toBe('#0091ce');
  });
});

describe('pageStylesheets', () => {
  it('lists the stylesheets as Django links them: what a chunk imports before its own, each once', () => {
    expect(pageStylesheets(MANIFEST, 'frontend/main.ts')).toEqual(['assets/vendor.css', 'assets/shared.css', 'assets/main.css']);
    expect(pageStylesheets(MANIFEST, 'frontend/public.ts')).toEqual(['assets/vendor.css', 'assets/shared.css', 'assets/public.css']);
  });
});

describe('themeCascadeProblems', () => {
  it("names the page whose stylesheets end with Ionic's colours on :root, the reproduction of saas#1085", () => {
    // The theme in the shared chunk, linked first; Ionic's core.css in the entry's own sheet, linked after: it wins.
    const read = reader({
      'assets/vendor.css': '',
      'assets/shared.css': THEME,
      'assets/main.css': `${IONIC}${THEME}`,
      'assets/public.css': IONIC,
    });
    expect(themeCascadeProblems(MANIFEST, read, SOURCES)).toEqual([
      "frontend/public.ts: on :root the page does not end with the @erplora/ui theme's value of" +
        ' --ion-color-primary (#0054e9, not #0091ce), --ion-color-medium (#636469, not #6b7280)' +
        ' (its stylesheets in link order: assets/vendor.css, assets/shared.css, assets/public.css)',
    ]);
  });

  it('checks every token both declare on :root, not only the primary colour', () => {
    const read = reader({
      'assets/vendor.css': '',
      'assets/shared.css': '',
      'assets/main.css': `${IONIC}${THEME}`,
      'assets/public.css': `${THEME}:root{--ion-color-medium:#636469}`,
    });
    expect(themeCascadeProblems(MANIFEST, read, SOURCES)).toEqual([
      "frontend/public.ts: on :root the page does not end with the @erplora/ui theme's value of --ion-color-medium" +
        ' (#636469, not #6b7280) (its stylesheets in link order: assets/vendor.css, assets/shared.css, assets/public.css)',
    ]);
  });

  it("finds nothing when every page's theme comes after Ionic's CSS, whatever the case and spacing of the values", () => {
    const read = reader({
      'assets/vendor.css': '',
      'assets/shared.css': IONIC,
      'assets/main.css': THEME,
      'assets/public.css': `${IONIC}:root{--ion-color-primary:#0091CE;--ion-color-medium:  #6b7280}`,
    });
    expect(themeCascadeProblems(MANIFEST, read, SOURCES)).toEqual([]);
  });

  it('names a page that never sets a token the theme does', () => {
    const read = reader({ 'assets/vendor.css': '', 'assets/shared.css': '', 'assets/main.css': THEME, 'assets/public.css': ':root{--ion-color-medium:#6b7280}' });
    expect(themeCascadeProblems(MANIFEST, read, SOURCES)).toEqual([
      "frontend/public.ts: on :root the page does not end with the @erplora/ui theme's value of --ion-color-primary" +
        ' (none, not #0091ce) (its stylesheets in link order: assets/vendor.css, assets/shared.css, assets/public.css)',
    ]);
  });

  it('refuses to pass when Ionic and the theme share no token, which would check nothing', () => {
    const read = reader({ 'assets/vendor.css': '', 'assets/shared.css': '', 'assets/main.css': '', 'assets/public.css': '' });
    expect(themeCascadeProblems(MANIFEST, read, { ionic: IONIC, theme: ':root{--ep-radius: 12px}' })).toEqual([
      'Ionic and the @erplora/ui theme declare no token in common on :root: the check reads the wrong stylesheets',
    ]);
  });
});

describe('the erplora:theme-cascade plugin', () => {
  type Context = { error: (message: string) => never };
  type Hooks = {
    configResolved: (config: { root: string }) => void;
    writeBundle: (this: Context, options: object, bundle: object) => void;
  };

  /** The plugin on a project whose Ionic and theme stylesheets are the fixtures above. */
  function pluginOnFixtures(): Hooks {
    const root = mkdtempSync(join(tmpdir(), 'theme-cascade-'));
    writeFileSync(join(root, 'ionic.css'), IONIC);
    writeFileSync(join(root, 'theme.css'), THEME);
    const plugin = themeCascade({ ionic: 'ionic.css', theme: 'theme.css' }) as unknown as Hooks;
    plugin.configResolved({ root });
    return plugin;
  }

  function runWriteBundle(bundle: object): ReturnType<typeof vi.fn> {
    const error = vi.fn((message: string) => {
      throw new Error(message);
    });
    try {
      pluginOnFixtures().writeBundle.call({ error }, {}, bundle);
    } catch {
      // `this.error` throws, as Rollup's does; the spy keeps the message.
    }
    return error;
  }

  function asset(fileName: string, source: string | Uint8Array) {
    return { type: 'asset', fileName, source };
  }

  it('runs on `vite build` only, after the files are written', () => {
    const plugin = themeCascade({ ionic: 'ionic.css', theme: 'theme.css' });
    expect(plugin.name).toBe('erplora:theme-cascade');
    expect(plugin.apply).toBe('build');
    expect(plugin.writeBundle).toBeTypeOf('function');
  });

  it('fails the build with the problems it finds in the manifest the build wrote', () => {
    const error = runWriteBundle({
      '.vite/manifest.json': asset('.vite/manifest.json', JSON.stringify(MANIFEST)),
      'assets/vendor.css': asset('assets/vendor.css', ''),
      'assets/shared.css': asset('assets/shared.css', THEME),
      'assets/main.css': asset('assets/main.css', `${IONIC}${THEME}`),
      'assets/public.css': asset('assets/public.css', IONIC),
    });
    expect(error).toHaveBeenCalledOnce();
    expect(error.mock.calls[0][0]).toMatch(/^The @erplora\/ui theme loses to Ionic's default colours:\n {2}frontend\/public\.ts: on :root /);
  });

  it("lets a build through whose pages end with the theme's values", () => {
    const error = runWriteBundle({
      '.vite/manifest.json': asset('.vite/manifest.json', JSON.stringify(MANIFEST)),
      'assets/vendor.css': asset('assets/vendor.css', ''),
      'assets/shared.css': asset('assets/shared.css', IONIC),
      'assets/main.css': asset('assets/main.css', THEME),
      'assets/public.css': asset('assets/public.css', new TextEncoder().encode(THEME)),
    });
    expect(error).not.toHaveBeenCalled();
  });

  it('fails the build when there is no manifest to read, rather than passing unchecked', () => {
    const error = runWriteBundle({ 'assets/main.css': asset('assets/main.css', THEME) });
    expect(error).toHaveBeenCalledWith(expect.stringMatching(/no \.vite\/manifest\.json/));
  });
});
