// Every `vite build` checks that each page ends up with the @erplora/ui theme's colours, not Ionic's defaults.
// A stylesheet both entries (the panel and the public web) import goes to a shared file the page links before
// the entry's own, so it loses a tie with the entry's rules whatever the import order in the source: that is how
// Ionic's default blue beat the theme on erplora.com while the sources looked right (saas#1085).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import type { Plugin, Rollup } from 'vite';

/** What this check reads of a chunk of Vite's manifest (`build.manifest`), the file Django links the pages from. */
export type ManifestChunk = { file: string; css?: string[]; imports?: string[]; isEntry?: boolean };
export type ViteManifest = Record<string, ManifestChunk>;

/** Ionic's core.css and the theme's variables.css, as text. */
export type ThemeSources = { ionic: string; theme: string };

const MANIFEST_FILE = '.vite/manifest.json';
const COMMENT = /\/\*[\s\S]*?\*\//g;
const STRING = /"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g;

type Rule = { prelude: string; body: string };

/** The top-level rules of a stylesheet; braces inside strings do not count, and an at-rule comes out whole. */
function topLevelRules(css: string): Rule[] {
  const text = css.replace(COMMENT, '');
  const masked = text.replace(STRING, (literal) => ' '.repeat(literal.length));
  const rules: Rule[] = [];
  let depth = 0;
  let preludeStart = 0;
  let bodyStart = 0;
  for (let i = 0; i < masked.length; i++) {
    const char = masked[i];
    if (char === '{' && depth++ === 0) {
      bodyStart = i + 1;
    } else if (char === '}' && depth > 0 && --depth === 0) {
      rules.push({ prelude: text.slice(preludeStart, bodyStart - 1).trim(), body: text.slice(bodyStart, i) });
      preludeStart = i + 1;
    } else if (char === ';' && depth === 0) {
      preludeStart = i + 1;
    }
  }
  return rules;
}

/**
 * The custom properties a stylesheet leaves on the plain `:root`, the selector a page in light mode with no palette
 * chosen gets: the last declaration of each wins. Other selectors and anything inside an at-rule are not read.
 * Values are lower-cased and their spaces collapsed, so the same colour reads the same minified or not.
 */
export function rootDeclarations(css: string): Map<string, string> {
  const tokens = new Map<string, string>();
  for (const rule of topLevelRules(css)) {
    if (rule.prelude !== ':root') continue;
    for (const declaration of rule.body.split(';')) {
      const colon = declaration.indexOf(':');
      const name = declaration.slice(0, colon).trim();
      if (colon > 0 && name.startsWith('--')) tokens.set(name, declaration.slice(colon + 1).trim().replace(/\s+/g, ' ').toLowerCase());
    }
  }
  return tokens;
}

/**
 * The stylesheets of an entry in the order Django links them (`live.spa.ViteManifest.entry`, as Vite does in its own
 * HTML): the CSS of what a chunk imports before its own, each once.
 */
export function pageStylesheets(manifest: ViteManifest, entry: string): string[] {
  const sheets: string[] = [];
  const seen = new Set<string>();
  const visit = (key: string) => {
    if (seen.has(key)) return;
    seen.add(key);
    const chunk = manifest[key];
    for (const imported of chunk.imports ?? []) visit(imported);
    for (const sheet of chunk.css ?? []) if (!sheets.includes(sheet)) sheets.push(sheet);
  };
  visit(entry);
  return sheets;
}

/**
 * One line per entry whose stylesheets, read in link order, leave `:root` with another value than the theme's for a
 * token Ionic's core.css declares there too.
 */
export function themeCascadeProblems(manifest: ViteManifest, read: (file: string) => string, sources: ThemeSources): string[] {
  const ionic = rootDeclarations(sources.ionic);
  const theme = rootDeclarations(sources.theme);
  const shared = [...theme.keys()].filter((token) => ionic.has(token));
  if (shared.length === 0) {
    return ['Ionic and the @erplora/ui theme declare no token in common on :root: the check reads the wrong stylesheets'];
  }
  const problems: string[] = [];
  for (const [entry, chunk] of Object.entries(manifest)) {
    if (!chunk.isEntry) continue;
    const sheets = pageStylesheets(manifest, entry);
    const page = rootDeclarations(sheets.map(read).join('\n'));
    const lost = shared.filter((token) => page.get(token) !== theme.get(token));
    if (lost.length === 0) continue;
    const values = lost.map((token) => `${token} (${page.get(token) ?? 'none'}, not ${theme.get(token)})`);
    problems.push(
      `${entry}: on :root the page does not end with the @erplora/ui theme's value of ${values.join(', ')}` +
        ` (its stylesheets in link order: ${sheets.join(', ')})`,
    );
  }
  return problems;
}

function assetText(bundle: Rollup.OutputBundle, fileName: string): string | undefined {
  const output = bundle[fileName];
  if (output?.type !== 'asset') return undefined;
  return typeof output.source === 'string' ? output.source : new TextDecoder().decode(output.source);
}

/**
 * Fails `vite build` when a page would show one of Ionic's default colours instead of the theme's. `ionic` and `theme`
 * are the paths, from the project's root, of Ionic's core.css and of the theme's variables.css.
 */
export function themeCascade(paths: ThemeSources): Plugin {
  let root = '';
  return {
    name: 'erplora:theme-cascade',
    apply: 'build',
    configResolved(config) {
      root = config.root;
    },
    writeBundle(_options, bundle) {
      const manifest = assetText(bundle, MANIFEST_FILE);
      if (manifest === undefined) {
        this.error(`erplora:theme-cascade: no ${MANIFEST_FILE} in the build to read the pages' stylesheets from`);
      }
      const sources = { ionic: readFileSync(resolve(root, paths.ionic), 'utf8'), theme: readFileSync(resolve(root, paths.theme), 'utf8') };
      const problems = themeCascadeProblems(JSON.parse(manifest) as ViteManifest, (file) => assetText(bundle, file) ?? '', sources);
      if (problems.length > 0) {
        this.error(`The @erplora/ui theme loses to Ionic's default colours:\n  ${problems.join('\n  ')}`);
      }
    },
  };
}
