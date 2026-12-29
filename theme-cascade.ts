// Every `vite build` checks that each page ends up with the brand blue. A stylesheet both entries (the panel
// and the public web) import goes to a shared file the page links before the entry's own, so it loses a tie
// with the entry's rules whatever the import order in the source: that is how Ionic's default blue beat the
// @erplora/ui theme on erplora.com while the sources looked right (saas#1085).
import type { Plugin, Rollup } from 'vite';

import { BRAND_BLUE } from './packages/ui/src/shell/brandbook';

/** What this check reads of a chunk of Vite's manifest (`build.manifest`), the file Django links the pages from. */
export type ManifestChunk = { file: string; css?: string[]; imports?: string[]; isEntry?: boolean };
export type ViteManifest = Record<string, ManifestChunk>;

const PRIMARY = '--ion-color-primary';
const MANIFEST_FILE = '.vite/manifest.json';
const COMMENT = /\/\*[\s\S]*?\*\//g;
const STRING = /"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g;

type Rule = { prelude: string; body: string; nested: boolean };

/** The top-level rules of a stylesheet. Braces inside strings do not count; an at-rule comes out whole, `nested`. */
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
      const nested = masked.slice(bodyStart, i).includes('{');
      rules.push({ prelude: text.slice(preludeStart, bodyStart - 1).trim(), body: text.slice(bodyStart, i), nested });
      preludeStart = i + 1;
    } else if (char === ';' && depth === 0) {
      preludeStart = i + 1;
    }
  }
  return rules;
}

/**
 * The value a stylesheet leaves `property` with on the plain `:root`, the selector a page in light mode with no
 * palette chosen gets: the last declaration wins. Other selectors and anything inside an at-rule are not read.
 */
export function rootValue(css: string, property: string): string | undefined {
  let value: string | undefined;
  for (const rule of topLevelRules(css)) {
    if (rule.prelude !== ':root' || rule.nested) continue;
    for (const declaration of rule.body.split(';')) {
      const colon = declaration.indexOf(':');
      if (colon > 0 && declaration.slice(0, colon).trim() === property) value = declaration.slice(colon + 1).trim();
    }
  }
  return value;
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

/** One line per entry whose stylesheets, read in link order, leave `:root` with another primary than the brand blue. */
export function themeCascadeProblems(manifest: ViteManifest, read: (file: string) => string): string[] {
  const problems: string[] = [];
  for (const [entry, chunk] of Object.entries(manifest)) {
    if (!chunk.isEntry) continue;
    const sheets = pageStylesheets(manifest, entry);
    const primary = rootValue(sheets.map(read).join('\n'), PRIMARY);
    if (primary?.toLowerCase() === BRAND_BLUE.toLowerCase()) continue;
    problems.push(
      `${entry}: on :root the page ends with ${PRIMARY} ${primary ?? '(none)'}, not the brand blue ${BRAND_BLUE}` +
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

/** Fails `vite build` when a page of the build would show another primary colour than the brand blue. */
export function themeCascade(): Plugin {
  return {
    name: 'erplora:theme-cascade',
    apply: 'build',
    writeBundle(_options, bundle) {
      const manifest = assetText(bundle, MANIFEST_FILE);
      if (manifest === undefined) {
        this.error(`erplora:theme-cascade: no ${MANIFEST_FILE} in the build to read the pages' stylesheets from`);
      }
      const problems = themeCascadeProblems(JSON.parse(manifest) as ViteManifest, (file) => assetText(bundle, file) ?? '');
      if (problems.length > 0) {
        this.error(`The @erplora/ui theme loses to Ionic's default colours:\n  ${problems.join('\n  ')}`);
      }
    },
  };
}
