// erplora.com's Spanish addresses the person as «tú», never as «usted». What counts as «usted», and why «su» alone does
// not, is `formalMessages` of `@erplora/ui/testing`, the same the Hub uses; the server's catalogues have their guard in
// `base/tests/test_locale_informal.py`. This one reads every catalogue of the SPA: the panel's and each app's.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { formalMessages } from '@erplora/ui/testing';
import { describe, expect, it } from 'vitest';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

type Catalogue = { [key: string]: string | Catalogue };

function flatten(catalogue: Catalogue, prefix = ''): Map<string, string> {
  const out = new Map<string, string>();
  for (const [key, value] of Object.entries(catalogue)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'string') out.set(path, value);
    else for (const [k, v] of flatten(value, path)) out.set(k, v);
  }
  return out;
}

/** The Spanish catalogue of the panel and of each app that has one. */
function spanishCatalogues(): string[] {
  const apps = readdirSync(ROOT, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !['node_modules', 'packages', 'frontend'].includes(entry.name))
    .map((entry) => join(ROOT, entry.name, 'frontend', 'locale', 'es.json'));
  return [join(ROOT, 'frontend', 'locale', 'es.json'), ...apps].filter((path) => existsSync(path));
}

describe('the Spanish of the SPA', () => {
  it('reads the panel’s catalogue and every app’s', () => {
    const read = spanishCatalogues().map((path) => relative(ROOT, path));
    expect(read).toEqual(expect.arrayContaining(['frontend/locale/es.json', 'accounts/frontend/locale/es.json', 'billing/frontend/locale/es.json', 'hubs/frontend/locale/es.json']));
  });

  it('addresses the person as «tú» in every catalogue, never «usted»', () => {
    const found = spanishCatalogues().flatMap((path) =>
      formalMessages(flatten(JSON.parse(readFileSync(path, 'utf8')) as Catalogue)).map((said) => `${relative(ROOT, path)} ${said}`),
    );
    expect(found).toEqual([]);
  });
});
