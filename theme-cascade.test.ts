// @vitest-environment node
import { BRAND_BLUE } from '@erplora/ui/shell';
import { describe, expect, it, vi } from 'vitest';

import { pageStylesheets, rootValue, themeCascade, themeCascadeProblems, type ViteManifest } from './theme-cascade';

const IONIC_DEFAULT = ':root{--ion-color-primary: #0054e9;--ion-color-primary-rgb: 0, 84, 233}';
const THEME = `:root{--ion-color-primary: ${BRAND_BLUE};--ion-color-primary-rgb: 0, 145, 206}`;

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

describe('rootValue', () => {
  it('reads the last declaration of a property on :root, minified or not', () => {
    const css = `:root{--ion-color-primary: #0054e9}\n:root {\n  --other: 1;\n  --ion-color-primary: ${BRAND_BLUE};\n}`;
    expect(rootValue(css, '--ion-color-primary')).toBe(BRAND_BLUE);
  });

  it('only counts the plain :root, which is what a page in light mode with no palette chosen gets', () => {
    const css = [
      `:root{--ion-color-primary: ${BRAND_BLUE}}`,
      ':root.ion-palette-dark{--ion-color-primary: #4d8dff}',
      ':root[data-ep-contrast=aa]{--ion-color-primary: #006f9e}',
      '.ion-palette-dark{--ion-color-primary: #4d8dff}',
      'html{--ion-color-primary: #111111}',
      ':root .card{--ion-color-primary: #222222}',
    ].join('');
    expect(rootValue(css, '--ion-color-primary')).toBe(BRAND_BLUE);
  });

  it('ignores a :root inside an at-rule, which only applies under its condition', () => {
    const css = `:root{--ion-color-primary: ${BRAND_BLUE}}@media (prefers-contrast:more){:root{--ion-color-primary: #000000}}@layer base{:root{--ion-color-primary: #333333}}`;
    expect(rootValue(css, '--ion-color-primary')).toBe(BRAND_BLUE);
  });

  it('tells a property from a longer one that starts the same', () => {
    expect(rootValue(':root{--ion-color-primary-rgb: 0, 84, 233}', '--ion-color-primary')).toBeUndefined();
    expect(rootValue(':root{--ion-color-primary-rgb: 0, 84, 233}', '--ion-color-primary-rgb')).toBe('0, 84, 233');
  });

  it('skips comments and strings that hold braces', () => {
    const css = `.a::after{content:"{"}/* :root{--ion-color-primary: #0054e9} */:root{--ion-color-primary: ${BRAND_BLUE}}`;
    expect(rootValue(css, '--ion-color-primary')).toBe(BRAND_BLUE);
  });
});

describe('pageStylesheets', () => {
  it('lists the stylesheets as Django links them: what a chunk imports before its own, each once', () => {
    expect(pageStylesheets(MANIFEST, 'frontend/main.ts')).toEqual(['assets/vendor.css', 'assets/shared.css', 'assets/main.css']);
    expect(pageStylesheets(MANIFEST, 'frontend/public.ts')).toEqual(['assets/vendor.css', 'assets/shared.css', 'assets/public.css']);
  });
});

describe('themeCascadeProblems', () => {
  it("names the page whose stylesheets end with Ionic's default blue on :root, the reproduction of saas#1085", () => {
    // The theme in the shared chunk, linked first; Ionic's core.css in the entry's own sheet, linked after: it wins.
    const read = reader({
      'assets/vendor.css': '',
      'assets/shared.css': THEME,
      'assets/main.css': `${IONIC_DEFAULT}${THEME}`,
      'assets/public.css': IONIC_DEFAULT,
    });
    expect(themeCascadeProblems(MANIFEST, read)).toEqual([
      `frontend/public.ts: on :root the page ends with --ion-color-primary #0054e9, not the brand blue ${BRAND_BLUE}` +
        ' (its stylesheets in link order: assets/vendor.css, assets/shared.css, assets/public.css)',
    ]);
  });

  it("finds nothing when every page's theme comes after Ionic's CSS, whatever the case of its hex digits", () => {
    const read = reader({
      'assets/vendor.css': '',
      'assets/shared.css': '',
      'assets/main.css': `${IONIC_DEFAULT}${THEME}`,
      'assets/public.css': `${IONIC_DEFAULT}:root{--ion-color-primary: ${BRAND_BLUE.toUpperCase()}}`,
    });
    expect(themeCascadeProblems(MANIFEST, read)).toEqual([]);
  });

  it('names a page that never sets the primary colour on :root', () => {
    const read = reader({ 'assets/vendor.css': '', 'assets/shared.css': '', 'assets/main.css': THEME, 'assets/public.css': '' });
    expect(themeCascadeProblems(MANIFEST, read)).toEqual([
      `frontend/public.ts: on :root the page ends with --ion-color-primary (none), not the brand blue ${BRAND_BLUE}` +
        ' (its stylesheets in link order: assets/vendor.css, assets/shared.css, assets/public.css)',
    ]);
  });
});

describe('the erplora:theme-cascade plugin', () => {
  type WriteBundle = (this: { error: (message: string) => never }, options: object, bundle: object) => void;

  function runWriteBundle(bundle: object): ReturnType<typeof vi.fn> {
    const plugin = themeCascade();
    const error = vi.fn((message: string) => {
      throw new Error(message);
    });
    try {
      (plugin.writeBundle as unknown as WriteBundle).call({ error }, {}, bundle);
    } catch {
      // `this.error` throws, as Rollup's does; the spy keeps the message.
    }
    return error;
  }

  function asset(fileName: string, source: string) {
    return { type: 'asset', fileName, source };
  }

  it('runs on `vite build` only, after the files are written', () => {
    const plugin = themeCascade();
    expect(plugin.name).toBe('erplora:theme-cascade');
    expect(plugin.apply).toBe('build');
    expect(plugin.writeBundle).toBeTypeOf('function');
  });

  it('fails the build with the problems it finds in the manifest the build wrote', () => {
    const error = runWriteBundle({
      '.vite/manifest.json': asset('.vite/manifest.json', JSON.stringify(MANIFEST)),
      'assets/vendor.css': asset('assets/vendor.css', ''),
      'assets/shared.css': asset('assets/shared.css', THEME),
      'assets/main.css': asset('assets/main.css', `${IONIC_DEFAULT}${THEME}`),
      'assets/public.css': asset('assets/public.css', IONIC_DEFAULT),
    });
    expect(error).toHaveBeenCalledOnce();
    expect(error.mock.calls[0][0]).toMatch(/^The @erplora\/ui theme loses to Ionic's default colours:\n {2}frontend\/public\.ts: on :root /);
  });

  it('lets a build whose pages end with the brand blue through', () => {
    const error = runWriteBundle({
      '.vite/manifest.json': asset('.vite/manifest.json', JSON.stringify(MANIFEST)),
      'assets/vendor.css': asset('assets/vendor.css', ''),
      'assets/shared.css': asset('assets/shared.css', IONIC_DEFAULT),
      'assets/main.css': asset('assets/main.css', THEME),
      'assets/public.css': asset('assets/public.css', THEME),
    });
    expect(error).not.toHaveBeenCalled();
  });

  it('fails the build when there is no manifest to read, rather than passing unchecked', () => {
    const error = runWriteBundle({ 'assets/main.css': asset('assets/main.css', THEME) });
    expect(error).toHaveBeenCalledWith(expect.stringMatching(/no \.vite\/manifest\.json/));
  });
});
