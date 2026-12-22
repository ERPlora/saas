// One brand blue, the logo's, and @erplora/ui is where it lives: the SaaS writes no other by hand, neither in its sheets
// (the fallback or the declared value of a primary token, or an older brand blue) nor as the colour the browser paints
// its bar with (`theme-color`). `offBrandBlues` is the reader @erplora/ui runs on itself; here it reads the SaaS's sheets.
import { globSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { BRAND_BLUE } from '@erplora/ui/shell';
import { offBrandBlues } from '@erplora/ui/testing';
import { describe, expect, it, onTestFinished } from 'vitest';

import config, { FRONTEND_APPS } from '../vite.config';

/** The root of the SaaS: the globs below are relative to it. */
const SAAS_DIR = join(dirname(fileURLToPath(import.meta.url)), '..');
/** Where the SaaS writes styles by hand: the panel's entry (not `frontend/dist`, where the build leaves its sheets), the
 *  frontend of every app, the public web and the shared sheets. */
const SHEETS = [
  'frontend/{*,!(dist)/**/*}.css',
  `{${FRONTEND_APPS.join(',')}}/frontend/**/*.{vue,css}`,
  'public/static/public/**/*.css',
  'static/css/*.css',
];

describe('guardrail: the SaaS paints no blue of its own', () => {
  it('every primary token its sheets write by hand holds a value of the theme, no older blue is left, and every glob reads something', async () => {
    expect(await offBrandBlues({ root: SAAS_DIR, sources: SHEETS })).toEqual({ offBrand: [], emptyGlobs: [] });
  });

  it('a blue is caught in any sheet written by hand under frontend/, and the sheets the build leaves there are not read', async () => {
    const root = mkdtempSync(join(tmpdir(), 'brand-colour-'));
    onTestFinished(() => rmSync(root, { recursive: true, force: true }));
    const sheets = [`${config.build?.outDir}/assets/main.css`, 'frontend/own.css', 'frontend/some/folder/own.css'];
    for (const sheet of sheets) {
      mkdirSync(dirname(join(root, sheet)), { recursive: true });
      writeFileSync(join(root, sheet), ':root { --ion-color-primary: #e8552a; }');
    }
    const { offBrand } = await offBrandBlues({ root, sources: SHEETS });
    expect(offBrand.map(({ file }) => file)).toEqual(['frontend/own.css', 'frontend/some/folder/own.css']);
  });

  it('every page that names a theme-color names the brand blue', () => {
    const pages = globSync('**/templates/**/*.html', { cwd: SAAS_DIR, exclude: (name) => name === 'node_modules' || name === 'packages' });
    const colours = pages.flatMap((page) =>
      [...readFileSync(join(SAAS_DIR, page), 'utf8').matchAll(/<meta name="theme-color" content="([^"]*)">/g)].map((m) => [page, m[1]]),
    );
    expect(colours.map(([page]) => page)).toContain('public/templates/public/public_base.html');
    expect(colours.filter(([, colour]) => colour !== BRAND_BLUE)).toEqual([]);
  });
});
